"""Independent Python versions of the seedextra.c generators (plain modular arithmetic, no Schrage)."""
import struct
def f32(x): return struct.unpack('f', struct.pack('f', x))[0]
RNMX = 1.0 - 1.2e-7
def drand48(seed, n):
    x = (seed << 16) | 0x330E; out = []
    for _ in range(n):
        x = (0x5DEECE66D * x + 0xB) % 2**48
        out.append(x / 2**48)
    return out
def ran1(seed, n):
    IA, IM, NTAB = 16807, 2147483647, 32; NDIV = 1 + (IM - 1) // NTAB
    idum = max(seed, 1); iv = [0] * NTAB
    for j in range(NTAB + 7, -1, -1):
        idum = IA * idum % IM
        if j < NTAB: iv[j] = idum
    iy = iv[0]; out = []
    for _ in range(n):
        idum = IA * idum % IM
        j = iy // NDIV; iy = iv[j]; iv[j] = idum
        t = f32(iy * (1.0 / IM)); out.append(f32(RNMX) if t > RNMX else t)
    return out
def ran2(seed, n):
    IM1, IM2 = 2147483563, 2147483399; IMM1 = IM1 - 1; NTAB = 32; NDIV = 1 + IMM1 // NTAB
    idum = max(seed, 1); idum2 = idum; iv = [0] * NTAB
    for j in range(NTAB + 7, -1, -1):
        idum = 40014 * idum % IM1
        if j < NTAB: iv[j] = idum
    iy = iv[0]; out = []
    for _ in range(n):
        idum = 40014 * idum % IM1
        idum2 = 40692 * idum2 % IM2
        j = iy // NDIV; iy = iv[j] - idum2; iv[j] = idum
        if iy < 1: iy += IMM1
        t = f32(iy * (1.0 / IM1)); out.append(f32(RNMX) if t > RNMX else t)
    return out
def ran3(seed, n):
    MBIG, MSEED = 1000000000, 161803398
    ma = [0] * 56; mj = abs(MSEED - abs(seed)) % MBIG; ma[55] = mj; mk = 1
    for i in range(1, 55):
        ii = (21 * i) % 55; ma[ii] = mk; mk = (mj - mk) % MBIG; mj = ma[ii]
    for _ in range(4):
        for i in range(1, 56):
            ma[i] = (ma[i] - ma[1 + (i + 30) % 55]) % MBIG
    inext, inextp, out = 0, 31, []
    for _ in range(n):
        inext = inext % 55 + 1; inextp = inextp % 55 + 1
        mj = (ma[inext] - ma[inextp]) % MBIG; ma[inext] = mj
        out.append(f32(mj * (1.0 / MBIG)))
    return out
