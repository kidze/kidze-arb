"""Rebuild every trade of one real run from the raw files only (own code), then compare with the simulator. 2025 only."""
from lib import *
D=sim.DATA; BAR=14400000; END=int(pd.Timestamp("2026-01-01").timestamp()*1000)
p=grid.load(); ci={c:i for i,c in enumerate(p["coins"])}; cfg=dict(venues=(2,3,4),look=6,enter=.4,exit=0.,hold=3.,k=8,lev=.6,trim=1.25)
r=sim.run(p,sim.Cfg(**cfg),coef); tr=r["trades"]; cache={}
def raw(v,s):
    if (v,s) not in cache:
        tag=f"{v}__{s.replace(':','~')}.parquet"; c=pd.read_parquet(D/"c4h"/tag); c=c[(c.t+BAR<=END)&(c.usd>0)]; f=pd.read_parquet(D/"fund"/tag); f=f[f.t<=END+1000]
        cl=dict(zip(c.t+BAR,c.c)); us=dict(zip(c.t+BAR,c.usd)); op=dict(zip(c.t,c.o)); cache[v,s]=(cl,us,op,f.t.values,f.rate.values)
    return cache[v,s]
def liq(us,t):
    x=[us.get(t-k*BAR,0.) for k in range(42) if t-k*BAR>=END-2190*BAR+BAR]; return min(sum(x)/7,6*float(np.median(x))) if len(x)>=18 else 0
def slipc(usd,L,j): a,b,c=coef[j]; return usd*np.exp(a+b*np.log(max(usd,250))+c*np.log(max(L if L>0 else 2e5,1e5)))/1e4
FE={"AS":4e-4,"BY":5.5e-4,"BN":5e-4}; err=[]; oc=[]; show=None
for k,q in enumerate(tr.itertuples()):
    i=ci[q.coin]; A,B=(raw(v,p["sym"][i,sim.VEN.index(v)]) for v in (q.long,q.short)); ja,jb=sim.VEN.index(q.long),sim.VEN.index(q.short)
    t=q.t_in; pa,pb=A[0][t],B[0][t]; ua=p["C"][np.searchsorted(p["T"],t),i,ja]/pa; ub=p["C"][np.searchsorted(p["T"],t),i,jb]/pb
    n=q.usd/(pa*ua)      # coins in panel units
    def fees(nn,t,xa,xb): return nn*xa*FE[q.long]+slipc(nn*xa,liq(A[1],t),ja), nn*xb*FE[q.short]+slipc(nn*xb,liq(B[1],t),jb)
    cost=sum(fees(n,t,pa*ua,pb*ub)); fund=gap=0.; la,lb=pa*ua,pb*ub; log=[]; ntr=0
    while t<q.t_out:
        t+=BAR; xa,xb=(A[0].get(t,np.nan)*ua,B[0].get(t,np.nan)*ub); xa=la if np.isnan(xa) else xa; xb=lb if np.isnan(xb) else xb
        # settlements in (t-4h, t], one minute of tolerance for late stamps
        ra=A[4][(A[3]>t-BAR+30000)&(A[3]<=t+30000)]; rb=B[4][(B[3]>t-BAR+30000)&(B[3]<=t+30000)]
        fu=-n*xa*ra.sum()+n*xb*rb.sum(); g=n*(xa-la)-n*(xb-lb); fund+=fu; gap+=g; la,lb=xa,xb; log.append((t,xa,xb,ra.sum(),rb.sum(),n,fu,g))
        if t<q.t_out and n*max(xa,xb)>cfg["trim"]*q.usd: z=n-q.usd/max(xa,xb); cost+=sum(fees(z,t,xa,xb)); n-=z; ntr+=1
    cost+=sum(fees(n,t,la,lb)); pnl=fund+gap-cost; err.append((abs(pnl-q.pnl),abs(fund-q.funding),abs(gap-q.gap),q.coin,q.why,q.t_out,ntr))
    # first trade after the decision instead of the last one before it
    s=0.
    for T_,sg in ((q.t_in,1),(q.t_out,-1)):
        oa,ob=A[2].get(T_),B[2].get(T_)
        if oa and ob and T_<END: s+=sg*((oa/A[0].get(T_,oa)-1)-(ob/B[0].get(T_,ob)-1))*q.usd     # paying more on the long leg, getting less on the short = positive cost
    oc.append(s)
    if show is None and ntr==1 and 6<=len(log)<=12: show=(q,log,cost,fund,gap,pnl,pa*ua,pb*ub)
e=pd.DataFrame(err,columns=["pnl","fund","gap","coin","why","t_out","ntr"]); print("trades",len(e),"max |diff| $ pnl/fund/gap",e[["pnl","fund","gap"]].max().round(6).tolist(),"trims rebuilt",e.ntr.sum(),"sim",r["trims"]); print(e[e.pnl>.01].to_string())
q,log,cost,fund,gap,pnl,pa,pb=show; print(q); print("entry",pd.to_datetime(q.t_in,unit="ms"),pa,pb)
for x in log: print(pd.to_datetime(x[0],unit="ms"),*(f"{y:.6g}" for y in x[1:]))
print("by hand: fund",round(fund,4),"gap",round(gap,4),"cost",round(cost,4),"pnl",round(pnl,4),"| sim",round(q.funding,4),round(q.gap,4),round(q.pnl,4))
print("fills at next open instead of last close: extra cost $",round(sum(oc),2),"over",len(oc),"trades, $ turnover one side",round(tr.usd.sum()),"worst",sorted(np.round(oc,2))[-3:],"best",sorted(np.round(oc,2))[:3])
