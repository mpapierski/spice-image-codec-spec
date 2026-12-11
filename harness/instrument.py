#!/usr/bin/env python3
"""Copy the QUIC sources out of a spice-common checkout, optionally adding trace hooks.

    instrument.py <spice-common>/common <outdir> [--trace]

Without --trace the copy is byte-identical to upstream. With --trace, four
hooks are added that only record what the decoder does and change no
behaviour:

  * decode_eatbits() adds the consumed length to a global bit counter;
  * golomb_decoding_{8,5}bpc() is wrapped to log one "G" line per codeword;
  * decode_state_run() is wrapped to log one "R" line per run code;
  * each per-channel model update is followed by one "U" line giving the
    context, the symbol, and the bucket's rank and counters after the update.

Each anchor must occur exactly once, so an upstream change makes this fail
loudly instead of silently mis-instrumenting. Part of the reference-side
harness (LGPL-2.1-or-later).
"""
import pathlib
import shutil
import sys

FILES = ["quic.c", "quic.h", "quic_config.h", "quic_tmpl.c", "quic_family_tmpl.c",
         "log.h", "macros.h", "verify.h"]


def insert(text, anchor, new, where, name):
    count = text.count(anchor)
    if count != 1:
        sys.exit(f"instrument: anchor for {name} found {count} times")
    if where == "after":
        return text.replace(anchor, anchor + new)
    if where == "before":
        return text.replace(anchor, new + anchor)
    if where == "replace":
        return text.replace(anchor, new)
    raise ValueError(where)


def main():
    src = pathlib.Path(sys.argv[1])
    out = pathlib.Path(sys.argv[2])
    trace = "--trace" in sys.argv[3:]
    out.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copyfile(src / name, out / name)
    if not trace:
        return

    q = (out / "quic.c").read_text()
    q = insert(q, '#include "log.h"\n',
               '#include <stdio.h>\n'
               'extern FILE *quic_trace_fp;\n'
               'extern unsigned long long quic_trace_pos;\n',
               "after", "trace globals")
    q = insert(q, "static inline void decode_eatbits(Encoder *encoder, int len)\n{\n    int delta;\n",
               "    quic_trace_pos += len;\n", "after", "eatbits counter")
    q = insert(q, "static int decode_state_run(Encoder *encoder, CommonState *state)\n",
               "static int decode_state_run_raw(Encoder *encoder, CommonState *state)\n",
               "replace", "run decoder rename")
    q = insert(q, "static inline void init_decode_io(Encoder *encoder)\n", (
        "static int decode_state_run(Encoder *encoder, CommonState *state)\n"
        "{\n"
        "    unsigned long long p0 = quic_trace_pos;\n"
        "    int ms = state->melcstate;\n"
        "    int r = decode_state_run_raw(encoder, state);\n"
        "    if (quic_trace_fp) {\n"
        "        char id[8] = \"rgb\";\n"
        "        int c;\n"
        "        for (c = 0; c < MAX_CHANNELS; c++) {\n"
        "            if (state == &encoder->channels[c].state) {\n"
        "                snprintf(id, sizeof(id), \"c%d\", c);\n"
        "            }\n"
        "        }\n"
        "        fprintf(quic_trace_fp, \"R %llu %s %d %d %llu\\n\", p0, id, ms, r,\n"
        "                quic_trace_pos - p0);\n"
        "    }\n"
        "    return r;\n"
        "}\n\n"), "before", "run decoder wrapper")
    q = insert(q, "#define ONE_BYTE\n#include \"quic_tmpl.c\"\n", (
        "static void quic_trace_update(Encoder *encoder, CommonState *state, Channel *channel,\n"
        "                              unsigned int ctx, unsigned int sym, unsigned int bpc)\n"
        "{\n"
        "    char id[8] = \"rgb\";\n"
        "    int c;\n"
        "    unsigned int i;\n"
        "    s_bucket *bucket;\n"
        "    if (!quic_trace_fp) {\n"
        "        return;\n"
        "    }\n"
        "    for (c = 0; c < MAX_CHANNELS; c++) {\n"
        "        if (state == &encoder->channels[c].state) {\n"
        "            snprintf(id, sizeof(id), \"c%d\", c);\n"
        "        }\n"
        "    }\n"
        "    bucket = channel->_buckets_ptrs[ctx & ((1U << bpc) - 1)];\n"
        "    fprintf(quic_trace_fp, \"U %llu %s %d %u %u %u \", quic_trace_pos, id,\n"
        "            (int)(channel - encoder->channels), ctx, sym, bucket->bestcode);\n"
        "    for (i = 0; i < bpc; i++) {\n"
        "        fprintf(quic_trace_fp, i ? \",%u\" : \"%u\", bucket->pcounters[i]);\n"
        "    }\n"
        "    fputc('\\n', quic_trace_fp);\n"
        "}\n\n"), "before", "update trace function")
    (out / "quic.c").write_text(q)

    t = (out / "quic_tmpl.c").read_text()
    t = insert(t, ("    update_model(state, find_bucket(channel_##channel, correlate_row_##channel[index - 1]), \\\n"
                   "                 correlate_row_##channel[index])\n"), (
        "    update_model(state, find_bucket(channel_##channel, correlate_row_##channel[index - 1]), \\\n"
        "                 correlate_row_##channel[index]);                                           \\\n"
        "    quic_trace_update(encoder, state, channel_##channel,                                   \\\n"
        "                      correlate_row_##channel[index - 1], correlate_row_##channel[index], BPC)\n"),
        "replace", "update trace hook")
    (out / "quic_tmpl.c").write_text(t)

    f = (out / "quic_family_tmpl.c").read_text()
    f = insert(f, "static unsigned int FNAME(golomb_decoding)(const unsigned int l, const unsigned int bits,\n",
               "static unsigned int FNAME(golomb_decoding_raw)(const unsigned int l, const unsigned int bits,\n",
               "replace", "golomb decoder rename")
    f = insert(f, "/* update the bucket using just encoded curval */\n", (
        "static unsigned int FNAME(golomb_decoding)(const unsigned int l, const unsigned int bits,\n"
        "                                           unsigned int * const codewordlen)\n"
        "{\n"
        "    unsigned int v = FNAME(golomb_decoding_raw)(l, bits, codewordlen);\n"
        "    if (quic_trace_fp) {\n"
        "        fprintf(quic_trace_fp, \"G %llu %d %u %u %u\\n\", quic_trace_pos, BPC, l, v,\n"
        "                *codewordlen);\n"
        "    }\n"
        "    return v;\n"
        "}\n\n"), "before", "golomb decoder wrapper")
    (out / "quic_family_tmpl.c").write_text(f)


if __name__ == "__main__":
    main()
