#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Spec-side GLZ decoder, written from spec/glz-decoder-spec.md (draft 0.1; draft 0.3 for the
order in which pending streams resume, §4.5; draft 0.4 for the command line, §8.4).

Usage:
  python3 -I tools/glz_decode.py decode [--base <id>] <list> <out-dir>
  python3 -I tools/glz_decode.py check <corpus-dir>

decode: the command-line contract of spec §8.4. <list> names the streams of one session in
arrival order, one a line: <stream> [<as-type> [<palette>]]. The output of the k-th line
(counting from 0) goes to <out-dir>/<k>.raw, and one status line is printed when the stream
completes: "<k> ok <id>", "<k> reject <code> <offset>" or "<k> error <message>".

check: decodes every case of a corpus made by harness/glz/gen_corpus.py in its arrival order,
and compares the SHA-256 of every output in its manifest.
"""
import hashlib
import json
import os
import sys
from collections import deque

TYPES = {1: "PLT1_LE", 2: "PLT1_BE", 3: "PLT4_LE", 4: "PLT4_BE", 5: "PLT8", 6: "RGB16",
         7: "RGB24", 8: "RGB32", 9: "RGBA", 10: "XXXA", 11: "A8"}
NAMES = {v: k for k, v in TYPES.items()}
PPB = {1: 8, 2: 8, 3: 2, 4: 2, 5: 1}            # pixels per byte (palette types, §2.2)
BITS = {1: 1, 2: 1, 3: 4, 4: 4, 5: 8}
STRIDE_BYTES = {6: 2, 7: 3, 8: 4, 9: 4, 10: 4, 11: 1}
# Unit sizes of each pass (§3.1): RGBA has a colour pass and an alpha pass.
PASSES = {1: [1], 2: [1], 3: [1], 4: [1], 5: [1], 6: [2], 7: [3], 8: [3], 9: [3, 1],
          10: [1], 11: [1]}
BETA = {1: 2, 2: 1, 3: 0}                       # length bias by unit size (§3.3)
# Output types offered for each stream type (§5.3).
AS_TYPES = {1: [1, 8], 2: [2, 8], 3: [3, 8], 4: [4, 8], 5: [5, 8], 6: [6, 8], 7: [7, 8], 8: [8],
            9: [9], 10: [10], 11: [11, 8]}
HEADER = 33
SIZE_LIMIT = (1 << 25) - 1                     # this decoder's limit on W * H (§2.5): SPICE's


class Reject(Exception):
    def __init__(self, code, offset):
        super().__init__(f"{code} {offset}")
        self.code, self.offset = code, offset


class RequestError(Exception):
    pass


def word(d, p):
    return d[p] << 24 | d[p + 1] << 16 | d[p + 2] << 8 | d[p + 3]


class Header:
    """§2: the fields of a stream's header, validated by the rules of §2.3."""

    def __init__(self, d):
        if len(d) < HEADER:
            raise Reject("truncated", 0)
        if word(d, 0) != 0x20205A4C:
            raise Reject("magic", 0)
        if word(d, 4) != 0x00010001:
            raise Reject("version", 4)
        self.type = d[8] & 15
        if self.type not in TYPES:
            raise Reject("type", 8)
        order = d[8] >> 4
        if order > 1:
            raise Reject("order", 8)
        self.top_down = order
        self.w, self.h, self.s = word(d, 9), word(d, 13), word(d, 17)
        if self.w == 0 or self.h == 0:
            raise Reject("empty", 9 if self.w == 0 else 13)
        t = self.type
        if t in PPB:
            if self.s != (self.w + PPB[t] - 1) // PPB[t]:
                raise Reject("stride", 17)
        elif self.s != self.w * STRIDE_BYTES[t]:
            raise Reject("stride", 17)
        self.id = word(d, 21) << 32 | word(d, 25)
        self.head = word(d, 29)
        self.n = self.s * self.h if t in PPB else self.w * self.h


class Image:
    """A decoded image (§4.2): its header and the units of each pass."""

    def __init__(self, hdr, passes):
        self.hdr, self.passes = hdr, passes


def decode_stream(session, d, hdr):
    """§3: decodes the payload. A generator: it yields the id of an image it must wait for
    (§4.5), and returns the image's passes."""
    t, N = hdr.type, hdr.n
    p, passes = HEADER, []
    for pi, u in enumerate(PASSES[t]):
        beta = BETA[u]
        buf = bytearray()
        n = 0
        while n < N:
            at = p
            if p >= len(d):
                raise Reject("truncated", len(d))
            c = d[p]
            p += 1
            if c < 32:                                  # §3.2 literal run
                m = c + 1
                if n + m > N:
                    raise Reject("literal-past-end", at)
                if p + m * u > len(d):
                    raise Reject("truncated", at)
                buf += d[p:p + m * u]
                p += m * u
                n += m
                continue
            ell = c >> 5                                 # §3.3 match
            if ell == 7:
                while True:
                    if p >= len(d):
                        raise Reject("truncated", at)
                    b = d[p]
                    p += 1
                    ell += b
                    if b != 255:
                        break
            if p + 2 > len(d):
                raise Reject("truncated", at)
            o = (c & 15) | d[p] << 4
            b2 = d[p + 1]
            p += 2
            k = b2 >> 6
            if c & 16:
                o |= (b2 & 31) << 12
                need = k + ((b2 >> 5) & 1)
            else:
                need = k
            if p + need > len(d):
                raise Reject("truncated", at)
            if c & 16:
                D = 0
                for i in range(k):
                    D |= d[p + i] << (8 * i)
                if b2 & 32:
                    o |= d[p + k] << 17
            else:
                D = b2 & 63
                for i in range(k):
                    D += d[p + i] << (6 + 8 * i)
            p += need
            L = ell + beta
            if D == 0:                                   # §3.4 within the image
                dist = o + 1
                if dist > n:
                    raise Reject("match-before-start", at)
                if n + L > N:
                    raise Reject("match-past-end", at)
                start = (n - dist) * u
                if dist >= L:
                    buf += buf[start:start + L * u]
                else:
                    pat = bytes(buf[start:n * u])
                    reps = -(-L // dist)
                    buf += (pat * reps)[:L * u]
            else:                                        # §4.3 from another image
                if D > hdr.head or D > hdr.id - session.base:
                    raise Reject("ref-distance", at)
                if n + L > N:
                    raise Reject("match-past-end", at)
                x = hdr.id - D
                while True:
                    if x < session.release:
                        raise Reject("ref-released", at)
                    if x in session.images or x in session.failed:
                        break
                    yield x                              # §4.5 pending
                ref = session.images.get(x)
                if ref is None:
                    raise Reject("ref-missing", at)
                if ref.hdr.type != t:
                    raise Reject("ref-type", at)
                if o + L > ref.hdr.n:
                    raise Reject("ref-past-end", at)
                buf += ref.passes[pi][o * u:(o + L) * u]
            n += L
        passes.append(bytes(buf))
    if p != len(d):
        raise Reject("trailing", p)                       # §3.5
    return passes


class Session:
    """§4: the images of one session, the release bound, and pending streams."""

    def __init__(self, base=0, size_limit=SIZE_LIMIT):
        self.base, self.size_limit = base, size_limit
        self.received = set()       # ids of streams whose header was accepted
        self.images = {}            # stored images by id
        self.failed = set()         # settled ids whose stream failed
        self.heads = {}             # settled id -> head distance
        self.mark = base - 1        # every id from base to mark is settled (§4.4)
        self.release = base         # R: ids below it are released (§4.4)
        self.waiting = {}           # id -> [(job, k, hdr, request)]
        self.queue = deque()        # §4.5: (job, k, hdr, request, stored) to resume or reject
        self.done = []              # completions not yet collected

    def submit(self, k, data, as_type=None, palette=None):
        """Starts stream k; returns the completions it caused: (k, kind, ...)."""
        try:
            hdr = Header(data)
        except Reject as e:
            return [(k, "reject", e.code, e.offset, None)]
        if hdr.id < self.base or hdr.id in self.received:
            return [(k, "reject", "id", 21, None)]
        self.received.add(hdr.id)
        if hdr.w * hdr.h > self.size_limit:
            self._settle(hdr, None)
            self._drain()
            return self._collect([(k, "reject", "size", 9, None)])
        try:
            check_request(hdr, as_type, palette)
        except RequestError as e:
            self._settle(hdr, None)
            self._drain()
            return self._collect([(k, "error", str(e), None, None)])
        job = decode_stream(self, data, hdr)
        self._run(job, k, hdr, (as_type, palette))
        self._drain()
        return self._collect([])

    def finish(self):
        """§4.5: at the end of the session, every pending stream fails, the earliest to arrive
        first; a stream pending on it then fails in turn."""
        while self.waiting:
            x, i = min(((x, i) for x, ws in self.waiting.items() for i in range(len(ws))),
                       key=lambda xi: self.waiting[xi[0]][xi[1]][1])
            job, k, hdr, req = self.waiting[x].pop(i)
            if not self.waiting[x]:
                del self.waiting[x]
            self._fail_pending(job, k, hdr)
            self._drain()
        return self._collect([])

    def _fail_pending(self, job, k, hdr):
        at = job_offset(job)
        job.close()
        self.done.append((k, "reject", "ref-missing", at, None))
        self._settle(hdr, None)

    def _drain(self):
        """§4.5 (draft 0.3): one stream at a time, first in, first out. A stored image resumes
        the streams pending on it, from §4.3 condition 1; a failed one rejects them."""
        while self.queue:
            job, k, hdr, req, stored = self.queue.popleft()
            if stored:
                self._run(job, k, hdr, req)
            else:
                self._fail_pending(job, k, hdr)

    def _collect(self, first):
        out, self.done = first + self.done, []
        return out

    def _run(self, job, k, hdr, req, value=None):
        try:
            x = job.send(value)
        except StopIteration as stop:
            img = Image(hdr, stop.value)
            self.done.append((k, "ok", hdr.id, None, (img, req)))
            self._settle(hdr, img)
            return
        except Reject as e:
            self.done.append((k, "reject", e.code, e.offset, None))
            self._settle(hdr, None)
            return
        self.waiting.setdefault(x, []).append((job, k, hdr, req))

    def _settle(self, hdr, img):
        """§4.4: an id is settled when its stream is stored or has failed."""
        if img is not None:
            self.images[hdr.id] = img
        else:
            self.failed.add(hdr.id)
        self.heads[hdr.id] = hdr.head
        moved = False
        while self.mark + 1 in self.heads:
            self.mark += 1
            moved = True
        if moved:
            r = self.mark - self.heads[self.mark]
            if r > self.release:
                for x in [x for x in self.images if x < r]:
                    del self.images[x]
                self.failed = {x for x in self.failed if x >= r}
                for x in [x for x in self.heads if x < r]:
                    del self.heads[x]
                self.release = r
        for job, k, h2, req in sorted(self.waiting.pop(hdr.id, []), key=lambda w: w[1]):
            self.queue.append((job, k, h2, req, img is not None))


def job_offset(job):
    """The offset of the item a pending job waits at: kept in its frame."""
    f = job.gi_frame
    return f.f_locals.get("at", -1) if f is not None else -1


# ------------------------------------------------------------------ output (§5)

def check_request(hdr, as_type, palette):
    t = hdr.type
    if as_type is None:
        return
    if as_type not in AS_TYPES[t]:
        raise RequestError(f"output type {as_type} not offered for {TYPES[t]}")
    if t in PPB and as_type == 8 and (palette is None or len(palette) < 2):
        raise RequestError("RGB32 from a palette type needs a palette of at least 2 entries")


def expand5(c):
    return (c << 3) | (c >> 2)


_RGB16 = None


def output(img, as_type, palette=None):
    """§5.3: the output of a stored image as an output type."""
    t = img.hdr.type
    if as_type is None:
        as_type = t
    u = img.passes[0]
    if as_type == t and t in PPB or as_type in (7, 11) and as_type == t:
        return u
    if t in PPB:
        bits, per, P = BITS[t], PPB[t], len(palette)
        mask = (1 << bits) - 1
        table = []
        for b in range(256):
            px = bytearray()
            for j in range(per):
                sh = bits * j if t in (1, 3) else bits * (per - 1 - j)
                i = (b >> sh) & mask
                e = palette[i] if t in (1, 2) else palette[i % P]
                px += bytes((e & 255, (e >> 8) & 255, (e >> 16) & 255, 0))
            table.append(bytes(px))
        return b"".join(table[b] for b in u)
    if t == 6:
        if as_type == 6:
            out = bytearray(len(u))
            out[0::2], out[1::2] = u[1::2], u[0::2]
            return bytes(out)
        global _RGB16
        if _RGB16 is None:
            _RGB16 = [bytes((expand5(v & 31), expand5((v >> 5) & 31), expand5((v >> 10) & 31), 0))
                      for v in range(65536)]
        return b"".join(_RGB16[u[i] << 8 | u[i + 1]] for i in range(0, len(u), 2))
    if t in (7, 8, 9):
        n = len(u) // 3
        out = bytearray(4 * n)
        out[0::4], out[1::4], out[2::4] = u[0::3], u[1::3], u[2::3]
        if t == 9:
            out[3::4] = img.passes[1]
        return bytes(out)
    if t in (10, 11):
        out = bytearray(4 * len(u))
        out[3::4] = u
        return bytes(out)
    raise ValueError((t, as_type))


# ------------------------------------------------------------------ command line

def parse_type(s):
    if s.isascii() and s.isdigit():
        return int(s)
    return NAMES.get(s.upper(), -1)


def palette_entries(b):
    if len(b) % 4:
        raise RequestError("palette length is not a multiple of 4")
    return [int.from_bytes(b[i:i + 4], "little") for i in range(0, len(b), 4)]


def read_palette(path):
    return palette_entries(open(path, "rb").read())


def usage(msg):
    print(f"glz_decode: {msg}", file=sys.stderr)
    return 4


def cmd_decode(args):
    """§8.4 (draft 0.4): options before <list>, each at most once, and only --base here; a
    <list> or <out-dir> that begins with "--" is a usage error. Every line of the list is read,
    and every file it names, before anything is decoded."""
    base = None
    while args and args[0].startswith("--"):
        if args[0] != "--base":
            return usage(f"unknown option {args[0]}")
        if base is not None:
            return usage("--base given twice")
        if len(args) < 2 or not (args[1].isascii() and args[1].isdigit()) \
                or int(args[1]) >= 1 << 64:
            return usage("--base takes a decimal id from 0 to 2^64 - 1")
        base, args = int(args[1]), args[2:]
    if len(args) != 2 or any(a.startswith("--") for a in args):
        return usage("usage: glz_decode.py decode [--base <id>] <list> <out-dir>")
    base = base or 0
    lst, outdir = args
    try:
        lines = [ln.split() for ln in open(lst) if ln.strip()]
        for f in lines:
            if len(f) > 3:
                return usage(f"a line of the list has {len(f)} fields")
        files = [(open(f[0], "rb").read(), open(f[2], "rb").read() if len(f) > 2 else None)
                 for f in lines]
        os.makedirs(outdir, exist_ok=True)
    except OSError as e:
        return usage(str(e))
    s = Session(base)

    def report(done):
        for k, kind, a, b, extra in done:
            if kind == "ok":
                img, (as_type, pal) = extra
                with open(os.path.join(outdir, f"{k}.raw"), "wb") as f:
                    f.write(output(img, as_type, pal))
                print(f"{k} ok {a}", flush=True)
            elif kind == "reject":
                print(f"{k} reject {a} {b}", flush=True)
            else:
                print(f"{k} error {a}", flush=True)

    for k, (f, (data, pal_bytes)) in enumerate(zip(lines, files)):
        try:
            as_type = parse_type(f[1]) if len(f) > 1 else None
            pal = palette_entries(pal_bytes) if pal_bytes is not None else None
        except RequestError as e:
            report([(k, "error", str(e), None, None)])
            continue
        if as_type is not None and as_type not in TYPES:
            as_type = -1
        report(s.submit(k, data, as_type, pal))
    report(s.finish())
    return 0


def sha(b):
    return hashlib.sha256(b).hexdigest()


def cmd_check(args):
    if len(args) != 1:
        sys.exit(__doc__)
    root = args[0]
    m = json.load(open(os.path.join(root, "manifest.json")))
    cases = images = outputs = bad = 0
    for case in m["cases"]:
        cases += 1
        s = Session()
        got = {}
        imgs = case["images"]
        for k in case["order"]:
            d = open(os.path.join(root, imgs[k]["stream"]), "rb").read()
            for kk, kind, a, b, extra in s.submit(k, d):
                got[kk] = (kind, a, b, extra)
        for kk, kind, a, b, extra in s.finish():
            got[kk] = (kind, a, b, extra)
        for k, im in enumerate(imgs):
            images += 1
            kind, a, b, extra = got.get(k, ("missing", None, None, None))
            if kind != "ok":
                print(f"FAIL {case['name']}/{k}: {kind} {a} {b}")
                bad += 1
                continue
            img = extra[0]
            pal = read_palette(os.path.join(root, im["palette"])) if im["palette"] else None
            if (img.hdr.id, img.hdr.top_down) != (im["id"], im["top_down"]):
                print(f"FAIL {case['name']}/{k}: header fields")
                bad += 1
            for name, want in im["outputs"].items():
                outputs += 1
                if sha(output(img, NAMES[name], pal)) != want:
                    print(f"FAIL {case['name']}/{k}: output {name}")
                    bad += 1
    print(f"{cases} cases, {images} images, {outputs} outputs: "
          f"{'all match' if not bad else f'{bad} failures'}")
    return 1 if bad else 0


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("decode", "check"):
        print(__doc__, file=sys.stderr)
        sys.exit(4)
    sys.exit({"decode": cmd_decode, "check": cmd_check}[sys.argv[1]](sys.argv[2:]))


if __name__ == "__main__":
    main()
