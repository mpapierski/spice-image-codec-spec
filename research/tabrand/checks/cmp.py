"""Compare the first outputs of seedextra.c (its dump mode) with ref_gens.py, for several seeds of each generator.

Usage: python3 -I cmp.py <folder of ref_gens.py> <seedextra binary> <T.txt>
"""
import subprocess, sys
sys.path.insert(0, sys.argv[1]); import ref_gens as R
exe, T = sys.argv[2], sys.argv[3]
bad = 0
for g in ["drand48", "ran1", "ran2", "ran3"]:
    for seed in [1, 2, 12345, 54321, 1000000, 2**31 - 1, 0x7FFF0000] + ([2**32 - 1, 2**31] if g == "drand48" else []):
        out = subprocess.run([exe, T, g, "dump", str(seed)], capture_output=True, text=True).stdout.split("\n")
        ref = getattr(R, g)(seed, 6)
        for i, line in enumerate(out[:6]):
            f = dict(kv.split("=") for kv in line.split())
            hi8 = int(ref[i] * 256); h24 = int(ref[i] * 2**24)
            got_h24 = int(f["m.H"] if g == "drand48" else f["H"])
            if int(f["high8"]) != hi8 or got_h24 != h24 or int(f["x255"]) != int(255 * ref[i]):
                bad += 1; print("MISMATCH", g, seed, i, line, hi8, h24)
print("mismatches:", bad)
