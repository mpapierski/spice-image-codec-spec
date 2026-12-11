#!/bin/sh
# Runs check, probes and fuzz in ~/lz-cleanroom, one after the other.
cd ~/lz-cleanroom || exit 1
export TMPDIR="$HOME/lz-cleanroom/tmp"
DEC="python3 -B -I lz-py/lzdec.py"
run() {
  name=$1; shift
  {
    echo "\$ $*"
    echo "started $(date -u +%Y-%m-%dT%H:%M:%SZ) on $(uname -nm), $(python3 --version)"
    echo "lz-py/lzdec.py sha256 $(sha256sum lz-py/lzdec.py | cut -d" " -f1)"
    "$@"
    echo "exit status $?"
    echo "finished $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  } > "runlogs/$name.log" 2>&1
}
run check python3 -B -I tools/lz_fuzz.py check corpus --decoder "$DEC"
run probes python3 -B -I tools/lz_fuzz.py probes corpus bin/lzref-linux-x86_64 --decoder "$DEC" --save fuzz-out-probes
run fuzz python3 -B -I tools/lz_fuzz.py fuzz corpus bin/lzref-linux-x86_64 --decoder "$DEC" --iterations 200000 --seed 1 --save fuzz-out-fuzz
