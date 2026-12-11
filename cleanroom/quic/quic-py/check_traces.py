"""Compare `quicdec.py --trace` with traces/<name>.trace for every corpus case (spec 8.2, 8.4).

Run from cleanroom/:  python3 -I quic-py/check_traces.py
Each case is decoded through the command line, as quic_fuzz.py runs it. Exit 0 when every trace
is identical.

Implementation choice IC22: the cases run in parallel, in a thread pool that starts one decoder
process per case, and temporary files go to TMPDIR.
"""

import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CLEANROOM = os.path.dirname(HERE)
DECODER = os.path.join(HERE, "quicdec.py")


def check(name, scratch):
    stream = os.path.join(CLEANROOM, "corpus", name + ".quic")
    out = os.path.join(scratch, name + ".raw")
    trace = os.path.join(scratch, name + ".trace")
    proc = subprocess.run([sys.executable, "-I", DECODER, "decode", stream, out, "--trace", trace],
                          capture_output=True, text=True)
    with open(os.path.join(CLEANROOM, "traces", name + ".trace")) as handle:
        expected = handle.read()
    try:
        with open(trace) as handle:
            actual = handle.read()
    except OSError:
        actual = ""
    for path in (out, trace):
        if os.path.exists(path):
            os.remove(path)
    if proc.returncode != 0:
        return name, "exit " + str(proc.returncode) + ": " + proc.stderr.strip()
    if actual != expected:
        expected_lines = expected.splitlines()
        actual_lines = actual.splitlines()
        i = 0
        while i < len(expected_lines) and i < len(actual_lines) and \
                expected_lines[i] == actual_lines[i]:
            i = i + 1
        return name, "first difference at line " + str(i + 1)
    return name, None


def main():
    names = sorted(f[:-len(".quic")] for f in os.listdir(os.path.join(CLEANROOM, "corpus"))
                   if f.endswith(".quic"))
    failures = []
    with tempfile.TemporaryDirectory() as scratch:
        with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count()) as pool:
            for name, problem in pool.map(lambda n: check(n, scratch), names):
                if problem is not None:
                    failures.append(name)
                    print("DIFF " + name + ": " + problem)
    print("traces: " + str(len(names) - len(failures)) + " identical, " + str(len(failures))
          + " different")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
