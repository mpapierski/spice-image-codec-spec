import random, statistics, sys
n=256
def stats(p):
    m=(n-1)/2
    c=sum((i-m)*(p[i]-m) for i in range(n))/sum((i-m)**2 for i in range(n))
    pos=sum(1 for i in range(n) if 1<=p[i]-i<=3)
    neg=sum(1 for i in range(n) if -3<=p[i]-i<=-1)
    up=sum(p[i]>i for i in range(n))
    return c,pos,neg,up
def walk(r, probe, start=0):
    used=[False]*n; used[start]=True; nxt=[None]*n; cur=start
    for k in range(n-1):
        x=r.randrange(n)
        if probe=="up":
            while used[x]: x=(x+1)%n
        elif probe=="down":
            while used[x]: x=(x-1)%n
        elif probe=="reject":
            while used[x]: x=r.randrange(n)
        nxt[cur]=x; used[x]=True; cur=x
    nxt[cur]=start
    return nxt
def sattolo(r):
    a=list(range(n))
    for i in range(n-1,0,-1):
        j=r.randrange(i); a[i],a[j]=a[j],a[i]
    return a
obs=(0.20587,12,1,133)
N=int(sys.argv[1])
r=random.Random(2024)
print("observed: corr %.3f, d in 1..3: %d, d in -3..-1: %d, #next>i: %d"%obs)
for name,f in [("sattolo",lambda: sattolo(r)),("walk reject",lambda: walk(r,"reject")),("walk probe up",lambda: walk(r,"up")),("walk probe down",lambda: walk(r,"down"))]:
    S=[f() for _ in range(N)]; st=[stats(p) for p in S]
    cs=[s[0] for s in st]; ps=[s[1] for s in st]; ns=[s[2] for s in st]; us=[s[3] for s in st]
    pc=sum(c>=obs[0] for c in cs)/N; pp=sum(x>=obs[1] for x in ps)/N; pn=sum(x<=obs[2] for x in ns)/N
    print(f"{name:16s} corr {statistics.mean(cs):.3f}±{statistics.pstdev(cs):.3f} P(>=obs)={pc:.4f} | d1..3 {statistics.mean(ps):.2f} P(>=12)={pp:.4f} | d-3..-1 {statistics.mean(ns):.2f} P(<=1)={pn:.3f} | #next>i {statistics.mean(us):.1f}")
