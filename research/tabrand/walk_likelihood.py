import math, random, sys
n=256
def loglik(nxt, start, model):
    """log P(cycle | walk from start) under a model; the closing step back to start is forced."""
    used=[False]*n; used[start]=True; cur=start; ll=0.0
    for k in range(n-1):
        v=nxt[cur]
        if used[v]: return float('-inf')
        nunused=n-1-k
        if model=="uniform":
            ll+=-math.log(nunused)
        else:
            # probe up: P(v) = (1 + run of used nodes just below v) / n ; probe down: just above v
            g=0; step=-1 if model=="up" else 1; x=(v+step)%n
            while used[x]: g+=1; x=(x+step)%n
            ll+=math.log((g+1)/n)
        used[v]=True; cur=v
    return ll if nxt[cur]==start else float('-inf')
def analyse(nxt, label):
    res=[]
    for s in range(n):
        lu=loglik(nxt,s,"uniform"); lup=loglik(nxt,s,"up"); ldn=loglik(nxt,s,"down")
        res.append((lup-lu, ldn-lu, s))
    best=max(res); bestd=max(res,key=lambda t:t[1])
    srt=sorted((r[0] for r in res), reverse=True)
    print(f"{label}: max log-LR(probe up vs uniform) = {best[0]:.2f} at start {best[2]}; next best {srt[1]:.2f}; "
          f"median {srt[128]:.2f}; max log-LR(probe down) = {bestd[1]:.2f} at start {bestd[2]}")
    return res
T=[int(x) for x in open("T.txt")]
lo=[t&0xff for t in T]
res=analyse(lo,"table")
top=sorted(res,reverse=True)[:8]
print("top starts (log-LR up, start):", [(round(a,2),s) for a,_,s in top])
# calibration with simulated walks
def walk(r, probe, start):
    used=[False]*n; used[start]=True; nxt=[None]*n; cur=start
    for k in range(n-1):
        x=r.randrange(n)
        if probe=="up":
            while used[x]: x=(x+1)%n
        else:
            while used[x]: x=r.randrange(n)
        nxt[cur]=x; used[x]=True; cur=x
    nxt[cur]=start
    return nxt
r=random.Random(77)
for i in range(3):
    s=r.randrange(n); p=walk(r,"up",s); res=analyse(p,f"sim probe-up start {s}")
for i in range(3):
    s=r.randrange(n); p=walk(r,"reject",s); analyse(p,f"sim uniform start {s}")
