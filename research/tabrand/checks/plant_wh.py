"""Planted table for whscan.c: Python 2.2's random.seed(a) and random(), 256 words of int(random() * 2**32),
then a walk whose bytes are int(random() * 256). Prints the state before the first word and before the walk."""
def seed(a):
    a, x = divmod(a, 30268); a, y = divmod(a, 30306); a, z = divmod(a, 30322)
    return [x + 1, y + 1, z + 1]
S = seed(123456789)
def rnd():
    x, y, z = S
    x = (171 * x) % 30269; y = (172 * y) % 30307; z = (170 * z) % 30323
    S[:] = [x, y, z]
    return (x / 30269.0 + y / 30307.0 + z / 30323.0) % 1.0
print("state before words:", *S)
hi = [int(rnd() * 2**32) >> 8 for _ in range(256)]
print("state before walk:", *S)
n = 256; used = [False] * n; used[0] = True; nxt = [0] * n; cur = 0
for _ in range(n - 1):
    r = int(rnd() * 256)
    while used[r]: r = (r + 1) % n
    nxt[cur] = r; used[r] = True; cur = r
nxt[cur] = 0
open("T_plant_wh.txt", "w").write("\n".join(str((hi[i] << 8) | nxt[i]) for i in range(256)) + "\n")
