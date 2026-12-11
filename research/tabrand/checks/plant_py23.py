"""Checks for py23scan.c. Python 3's random.seed(int) uses the same init_by_array split as Python 2.3,
getrandbits(32) returns the raw outputs, and random() uses the 2.3 formula (a >> 5, b >> 6).
Usage: plant_py23.py check <a> <dumpfile> | plant_py23.py plant <a> <out>"""
import random, sys
def walk(bytes_):
    n = 256; used = [False] * n; used[0] = True; nxt = [0] * n; cur = 0; it = iter(bytes_)
    for _ in range(n - 1):
        r = next(it)
        while used[r]: r = (r + 1) % n
        nxt[cur] = r; used[r] = True; cur = r
    nxt[cur] = 0
    return nxt
mode, a = sys.argv[1], int(sys.argv[2])
if mode == "check":
    r = random.Random(a); ys = [r.getrandbits(32) for _ in range(1248)]
    got = [int(x) for x in open(sys.argv[3])]
    assert got == ys[:8] + [ys[-1]], (got, ys[:8], ys[-1])
    r = random.Random(a)
    assert [int(r.random() * 256) for _ in range(300)] == [y >> 24 for y in ys[0:600:2]]
    r = random.Random(a)
    assert [int(r.random() * 2**32) >> 8 for _ in range(300)] == [y >> 8 for y in ys[0:600:2]]
    print("ok", a)
else:                                   # 2.3-style script: 256 words, then the walk with randint
    r = random.Random(a)
    hi = [int(r.random() * 2**32) >> 8 for _ in range(256)]
    nxt = walk(int(r.random() * 256) for _ in range(10**4))
    open(sys.argv[3], "w").write("\n".join(str((hi[i] << 8) | nxt[i]) for i in range(256)) + "\n")
    print("planted", a)
