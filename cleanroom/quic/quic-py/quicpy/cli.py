"""Command line: quicdec.py decode <in.quic> <out.raw> [<as-type>] [--trace <file>]

The command line follows the --decoder contract of spec 8.5 (also given in cleanroom/README.md
and by `quic_fuzz.py --help`):
- exit 0: the stream is valid, and <out.raw> holds the image in the spec 8.1 layout of <as-type>,
  or of the stream's own type when <as-type> is omitted;
- exit 1: the stream is rejected; stderr has `reject <code> <bit-position>` (spec 7.1, 7.2);
- exit 2: the request is refused (an <as-type> not offered, spec 6.4; a resource limit, spec 7.4;
  a usage or I/O error), with nothing written.
"""

import sys
import traceback

from .decoder import DecodeOptions, decode_stream
from .errors import Rejected, RequestError
from .layouts import LAYOUT_NAMES, to_layout

# Implementation choice IC18: usage text.
USAGE = "usage: quicdec.py decode <in.quic> <out.raw> [<as-type>] [--trace <file>]"

# Implementation choice IC20: an internal error (a bug) exits with 3, so that it cannot be taken
# for a rejection (1) or a refused request (2). The contract counts any other status as a crash.
EXIT_INTERNAL_ERROR = 3


def main(argv):
    try:
        return run(argv)
    except Exception:
        traceback.print_exc()
        return EXIT_INTERNAL_ERROR


def run(argv):
    # Implementation choice IC18: plain positional arguments; `--trace <file>` may appear anywhere.
    positional = []
    trace_path = None
    i = 0
    while i < len(argv):
        if argv[i] == "--trace":
            if i + 1 >= len(argv):
                print(USAGE, file=sys.stderr)
                return 2
            trace_path = argv[i + 1]
            i = i + 2
        else:
            positional.append(argv[i])
            i = i + 1
    if len(positional) < 3 or len(positional) > 4 or positional[0] != "decode":
        # Spec 8.5: a usage error exits 2.
        print(USAGE, file=sys.stderr)
        return 2
    in_path = positional[1]
    out_path = positional[2]
    requested = None
    if len(positional) == 4:
        requested = positional[3]
        if requested not in LAYOUT_NAMES:
            # Spec 8.5: a usage error exits 2.
            print("quicdec: unknown <as-type> " + requested, file=sys.stderr)
            return 2

    try:
        with open(in_path, "rb") as handle:
            data = handle.read()
    except OSError as error:
        # Spec 8.5: an I/O error exits 2.
        print("quicdec: cannot read " + in_path + ": " + str(error), file=sys.stderr)
        return 2

    # Implementation choice IC19: the command line sets no resource limit (spec 7.4 SHOULD is met
    # by the library option), so that it decodes every stream the specification accepts.
    options = DecodeOptions(trace=trace_path is not None)
    outcome = decode_stream(data, options)

    # Implementation choice IC16: the trace (spec 8.2) is written whether or not the stream is
    # rejected.
    if trace_path is not None:
        try:
            with open(trace_path, "w") as handle:
                for line in outcome.trace:
                    handle.write(line + "\n")
        except OSError as error:
            print("quicdec: cannot write " + trace_path + ": " + str(error), file=sys.stderr)
            return 2

    if outcome.error is not None:
        if isinstance(outcome.error, Rejected):
            # Spec 7.2 MUST: report the rejection; spec 8.5: exit 1 and
            # `reject <code> <bit-position>`. Spec 7.2 MUST NOT present the image: nothing is
            # written to <out.raw>.
            print(str(outcome.error), file=sys.stderr)
            return 1
        # Spec 7.4: a resource limit is a refused request, not a rejection; spec 8.5: exit 2.
        print("quicdec: " + str(outcome.error), file=sys.stderr)
        return 2

    image = outcome.image
    # Spec 8.5: the stream's own type when <as-type> is omitted.
    layout = requested
    if layout is None:
        layout = image.type_name
    try:
        raw = to_layout(image, layout)
    except RequestError as error:
        # Spec 6.4: a layout not offered for the stream's type is an error in the request, not a
        # rejection; spec 8.5: exit 2, nothing written.
        print("quicdec: " + str(error), file=sys.stderr)
        return 2

    try:
        with open(out_path, "wb") as handle:
            handle.write(raw)
    except OSError as error:
        print("quicdec: cannot write " + out_path + ": " + str(error), file=sys.stderr)
        return 2
    # Spec 8.5: exit 0 with the decoded image.
    return 0
