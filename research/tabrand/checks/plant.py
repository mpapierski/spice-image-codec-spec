"""Planted tables for seedextra.c: high 24 bits from the generator, then a walk (notes §1.6) whose bytes come
from the same generator. Writes T_plant_<gen>.txt."""
import sys
sys.path.insert(0, sys.argv[1]); import ref_gens as R
def walk(bytes_):
    n = 256; used = [False] * n; used[0] = True; nxt = [0] * n; cur = 0; it = iter(bytes_)
    for _ in range(n - 1):
        r = next(it)
        while used[r]: r = (r + 1) % n
        nxt[cur] = r; used[r] = True; cur = r
    nxt[cur] = 0
    return nxt
plans = {"drand48": 4321, "ran1": 777, "ran2": 31337, "ran3": 2024}
for g, seed in plans.items():
    out = getattr(R, g)(seed, 1024)
    hi = [int(f * 2**24) for f in out[:256]]                 # 256 words first
    if g == "drand48":                                        # walk from lrand48() % 256
        x = (seed << 16) | 0x330E; xs = []
        for _ in range(1024):
            x = (0x5DEECE66D * x + 0xB) % 2**48; xs.append(x)
        nxt = walk([(v >> 17) & 255 for v in xs[256:]])
    else:                                                     # walk from (int)(256 f), stride 2
        nxt = walk([int(256 * f) for f in out[256:][::2]])
    open(f"T_plant_{g}.txt", "w").write("\n".join(str((hi[i] << 8) | nxt[i]) for i in range(256)) + "\n")
    print(g, seed)
