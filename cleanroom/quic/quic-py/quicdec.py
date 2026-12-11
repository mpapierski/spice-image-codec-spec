"""Entry point of the quic-py command line: python3 [-I] quicdec.py decode <in> <out> [<as-type>]
[--trace <file>]. See quicpy/cli.py.

Implementation choice IC21: `python3 -I` does not put the script's directory on sys.path, so the
script adds its own directory itself. The entry point then works with or without -I, from any
working directory.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from quicpy.cli import main  # noqa: E402  (after the sys.path change above)

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
