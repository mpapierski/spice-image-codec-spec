import random, statistics, sys
n=256
def fy_down(r):
    a=list(range(n))
    for i in range(n-1,0,-1):
        j=r.randint(0,i); a[i],a[j]=a[j],a[i]
    return a
def sattolo_down(r):
    a=list(range(n))
    for i in range(n-1,0,-1):
        j=r.randint(0,i-1); a[i],a[j]=a[j],a[i]
    return a
def fy_up(r):
    a=list(range(n))
    for i in range(n-1):
        j=r.randint(i,n-1); a[i],a[j]=a[j],a[i]
    return a
def naive(r):
    a=list(range(n))
    for i in range(n):
        j=r.randint(0,n-1); a[i],a[j]=a[j],a[i]
    return a
def naive_down(r):
    a=list(range(n))
    for i in range(n-1,-1,-1):
        j=r.randint(0,n-1); a[i],a[j]=a[j],a[i]
    return a
def transp(m):
    def f(r):
        a=list(range(n))
        for _ in range(m):
            i=r.randint(0,n-1); j=r.randint(0,n-1); a[i],a[j]=a[j],a[i]
        return a
    return f
def linked(order_fn):
    def f(r):
        o=order_fn(r); nxt=[0]*n
        for k in range(n): nxt[o[k]]=o[(k+1)%n]
        return nxt
    return f
def is_cycle(p):
    seen=0;x=0
    for _ in range(n):
        x=p[x]; seen+=1
        if x==0: break
    return seen==n
def corr(p):
    m=(n-1)/2
    num=sum((i-m)*(p[i]-m) for i in range(n)); den=sum((i-m)**2 for i in range(n))
    return num/den
algs={"fy_down":fy_down,"sattolo_down":sattolo_down,"fy_up":fy_up,"naive":naive,"naive_down":naive_down,
      "transp_n":transp(n),"transp_2n":transp(2*n),"transp_4n":transp(4*n),
      "linked(fy)":linked(fy_down),"linked(naive)":linked(naive),"linked(naive_down)":linked(naive_down),
      "linked(transp_2n)":linked(transp(2*n)),"linked(transp_4n)":linked(transp(4*n))}
N=int(sys.argv[1]) if len(sys.argv)>1 else 4000
r=random.Random(12345)
print(f"{'algorithm':22s} {'P(1-cycle)':>10s} {'mean corr':>9s} {'sd corr':>8s} {'P(corr>=.206)':>13s} {'P(both)':>8s}")
for name,f in algs.items():
    cs=[];cyc=0;both=0
    for _ in range(N):
        p=f(r); c=corr(p); cs.append(c); cy=is_cycle(p); cyc+=cy
        both+= (cy and c>=0.20587)
    ge=sum(c>=0.20587 for c in cs)
    print(f"{name:22s} {cyc/N:10.4f} {statistics.mean(cs):9.4f} {statistics.pstdev(cs):8.4f} {ge/N:13.4f} {both/N:8.4f}")
