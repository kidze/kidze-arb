import numpy as np, pandas as pd, bisect, sim, sys
Dir=r"<data folder>\tardis\wt"
def lastat(times,prices,t):
    i=bisect.bisect_right(times,t)-1
    return prices[i] if i>=0 else None
def naive(day,sym):
    t0=sim.day_epoch(day)
    hl=np.load(f"{Dir}/hl/{day}_{sym}.npy"); ref=np.load(f"{Dir}/ref/{day}_{sym}.npy")
    ht=hl[:,0].tolist(); hp=hl[:,1].tolist(); hs=hl[:,2].tolist(); hd=hl[:,3].tolist()
    rt=ref[:,0].tolist(); rp=ref[:,1].tolist()
    R=sim.compute_R(hl[:,0],hl[:,1],ref[:,0],ref[:,1],t0).tolist()
    out=[]
    E=t0+86395; cut=t0+86370
    for d in (1,-1):
        orders=[]  # (start,price)
        last=None
        for i in range(6000,863950):
            g=t0+i/10
            rr=lastat(rt,rp,t0+(i-1)/10)
            Rv=R[i//10]
            if rr is None or Rv!=Rv: continue
            w=rr*Rv*(1-0.03*d)
            if last is None or abs(w/last-1)>0.005:
                last=w; orders.append((g+0.5,w))
        starts=[o[0] for o in orders]
        def inforce(t):
            k=bisect.bisect_right(starts,t)-1
            return orders[k][1] if k>=0 else None
        def cond(j):
            P=inforce(ht[j])
            if P is None or ht[j]>=cut or hd[j]!=-d: return None
            return P if d*(P-hp[j])>0 else None
        block=-1e18; j=0; n=len(ht)
        while j<n:
            if ht[j]<block or cond(j) is None: j+=1; continue
            tf=ht[j]; PF=cond(j)
            s=0; jj=j
            while jj<n and ht[jj]<tf+1:
                if cond(jj) is not None: s+=hp[jj]*hs[jj]
                jj+=1
            usd=min(2000,s)
            hi=bisect.bisect_left(rt,tf+1); hedge=rp[hi]
            Rf=R[int(tf-t0)]
            tn=None
            for q in range(n):
                if ht[q]>=tf+1 and ht[q]<=E and hd[q]==-d:
                    if abs(hp[q]/(lastat(rt,rp,ht[q])*Rf)-1)<=0.005: tn=ht[q]; break
            if tn is None or tn+1>E:
                hx=lastat(ht,hp,E); rx=lastat(rt,rp,E); exit_t=E
            else:
                T1=tn+1; need=usd; pcs=[]
                for q in range(n):
                    if ht[q]>=T1 and ht[q]<=min(T1+600,E) and hd[q]==-d and need>1e-12:
                        dol=hp[q]*hs[q]; take=min(dol,need); need-=take; pcs.append((ht[q],hp[q],take))
                if need>1e-9:
                    We=min(T1+600,E); pcs.append((We,lastat(ht,hp,We),need))
                hx=sum(p*w for _,p,w in pcs)/usd
                rx=sum(lastat(rt,rp,t)*w for t,_,w in pcs)/usd; exit_t=pcs[-1][0]
            res=d*(hx*(1-d*.001)/PF-1)-d*(rx*(1+d*.001)/(hedge*(1-d*.001))-1)-0.0017
            out.append((d,tf,PF,usd,exit_t,res))
            block=exit_t+1; j+=1
    return out
if __name__=="__main__":
    a=pd.read_parquet(r"<data folder>\check\detail_raw_all.parquet")
    for day,sym in [("2025-05-01","MOVE"),("2025-04-01","COMP"),("2026-11-01","XPL")]:
        o=naive(day,sym)
        v=a[(a.day==day)&(a.coin==sym)].sort_values(['side','t'],ascending=[False,True])
        print(day,sym,len(o),len(v))
        for x,(_,y) in zip(o,v.iterrows()):
            print([round(z,6) for z in x],[round(z,6) for z in (y.side,y.t,y.price,y.usd,y.exit_time,y.result)])
