# SPDX-License-Identifier: MIT OR Apache-2.0
# Copyright (c) 2026 The enc-py authors
"""Shared helpers of the tests: paths, and the black-box decoders.

The package's clean-room decoders (decoders/) and the reference drivers'
``decode`` command (bin/) are run as commands, never read (package README,
rules 4 and 5). The reference drivers are given only streams that the
encoders' ``encode`` functions wrote; streams that a test assembles by hand
from the encoders' item writers go only to the package's decoders.
"""

import os
import platform
import subprocess
import sys
import tempfile

TESTS = os.path.dirname(os.path.abspath(__file__))
ENC_PY = os.path.dirname(TESTS)
PACKAGE = os.path.dirname(ENC_PY)

# The encoders are single files next to this folder.
if ENC_PY not in sys.path:
    sys.path.insert(0, ENC_PY)

WORK = os.environ.get("TMPDIR") or os.path.join(PACKAGE, "work")


def scratch_dir():
    os.makedirs(WORK, exist_ok=True)
    return tempfile.mkdtemp(prefix="enc-py-test-", dir=WORK)


def decoder(name):
    """The command of the package's decoder of a format."""
    script = {"quic": "quic-py/quicdec.py", "lz": "lz-py/lzdec.py",
              "glz": "glz-py/glzdec.py"}[name]
    return [sys.executable, "-B", "-I", os.path.join(PACKAGE, "decoders", script)]


def reference(name):
    """The reference driver of a format for this machine, or None."""
    system, machine = platform.system(), platform.machine()
    if system == "Darwin" and machine == "arm64":
        path = os.path.join(PACKAGE, "bin", name + "ref")
    elif system == "Linux" and machine == "x86_64":
        path = os.path.join(PACKAGE, "bin", name + "ref-linux-x86_64")
    else:
        return None
    return [path] if os.path.exists(path) else None


def run(command, timeout=600):
    return subprocess.run(command, capture_output=True, timeout=timeout)


def write(path, data):
    with open(path, "wb") as f:
        f.write(data)


def read(path):
    with open(path, "rb") as f:
        return f.read()
