"""own re-implementation with more options. usage: sim2.py WT scenario..."""
import os,sys,numpy as np,pandas as pd
from concurrent.futures import ProcessPoolExecutor
B=dict(X=.03,M=.005,see=.1,move=.5,hedge=1.,slip=.001,back=.005,pat=600.,exwait=1.,share=1.,worst=False,shift=0.,minusd=0.,ratio=600)
FEE=.00015+.00045+2*.00055
def last(t,p,at): return p[np.maximum(np.searchsorted(t,at,'right')-1,0)]
def run(a):
    wt,name,o=a; o={**B,**o}; H=np.load(f'{wt}/hl/{name}.npy'); R=np.load(f'{wt}/ref/{name}.npy'); d0=pd.Timestamp(name[:10],tz='UTC').timestamp()
    ht,hp,hq,hs=H.T; rt,rp=R[:,0]+o['shift'],R[:,1]; S=np.arange(86400); sec=d0+S
    b=np.where((sec>=ht[0])&(sec>=rt[0]),last(ht,hp,sec)/last(rt,rp,sec),np.nan); ratio=pd.Series(b).rolling(o['ratio'],min_periods=300).median().shift(1).values
    med=pd.Series(np.where(sec>=ht[0],last(ht,hp,sec),np.nan)).rolling(60,min_periods=20).median().values
    g=d0+600+.1*np.arange(int((86400-605)*10)); fair=last(rt,rp,g-o['see'])*ratio[np.minimum((g-d0+1e-6).astype(int),86399)]; ok=np.isfinite(fair); chg=np.flatnonzero(ok&np.append(True,fair[1:]!=fair[:-1])); gl,fl=g[chg].tolist(),fair[chg].tolist()
    cur=None; T=[];P=[]
    for t,f in zip(gl,fl):                          # same relative tolerance for both orders
        if cur is None or abs(f/cur-1)>o['M']: cur=f; T.append(t+o['move']); P.append(f)
    out=[]; nm=len(T)
    if not nm: return out,nm,name
    T,P=np.array(T),np.array(P); k=np.searchsorted(T,ht,'right')-1
    for d in (1,-1):
        my=np.where(k>=0,P[np.maximum(k,0)]*(1-d*o['X']),np.nan); cand=np.flatnonzero((hs==-d)&(d*(my-hp)>0)&(ht<d0+86370)); free=0
        for j in cand:
            if ht[j]<free: continue
            t0,p0=ht[j],my[j]; w=cand[(ht[cand]>=t0)&(ht[cand]<t0+1)]; swept=(hp[w]*hq[w]).sum(); usd=min(2000.,swept)
            if usd<o['minusd']: continue
            rr=ratio[int(t0-d0)]; f0=last(rt,rp,t0)*rr; th=t0+o['hedge']; h1=rp[min(np.searchsorted(rt,th),len(rp)-1)]
            s=np.searchsorted(ht,th); own=s+np.flatnonzero(hs[s:]==-d); near=own[np.abs(hp[own]/(last(rt,rp,ht[own])*rr)-1)<=o['back']]
            if len(near)==0: x=last(ht,hp,d0+86395);r=last(rt,rp,d0+86395);te=d0+86395;st=True
            else:
                st=False; ts=ht[near[0]]+o['exwait']; z=own[(ht[own]>=ts)&(ht[own]<=ts+o['pat'])]; v=hp[z]*hq[z]*o['share']; c=np.minimum(np.cumsum(v),usd); v=np.diff(np.append(0,c)); u=v>0; z,v=z[u],v[u]; rest=usd-v.sum()
                te=ht[z[-1]] if rest<1e-6 else min(ts+o['pat'],d0+86395); ww=np.append(v,max(rest,0))/usd; px=np.append(hp[z],last(ht,hp,te)); x=(px*ww).sum(); r=(np.append(last(rt,rp,ht[z]),last(rt,rp,te))*ww).sum()
                if o['worst']: x=px[ww>0].min() if d>0 else px[ww>0].max()
            pnl=d*(x*(1-d*o['slip'])/p0-1)-d*(r*(1+d*o['slip'])/(h1*(1-d*o['slip']))-1)-FEE
            i=w[0]; local=d*(1-hp[w].min()/med[int(t0-d0)]) if d>0 else hp[w].max()/med[int(t0-d0)]-1
            xex=d*(x/f0-1); out.append(dict(day=name[:10],coin=name[11:],side=d,t=t0,usd=usd,swept=swept,pnl=pnl,out=te,stuck=st,local=local,dist=d*(1-p0/f0),hm=d*(h1*rr/f0-1),basis=d*(x/(r*rr)-1),nt=len(w),slow=te-t0)); free=te+1
    return out,nm,name
def names(wt,y):
    m=pd.read_parquet(f'{wt}/meta_{y}.parquet'); c=m[(m.far>=.015)&(m.past>=2e5)&~m.sym.str.contains(':')]; return [n for n in c.day+'_'+c.sym if os.path.exists(f'{wt}/ref/{n}.npy')]
def cap(f,n=7):
    f=f.sort_values('t'); op=[];k=[]
    for t,o in zip(f.t,f.out): op=[x for x in op if x>t]; k.append(len(op)<n); op+= [o] if k[-1] else []
    return f[k]
V={'base':{},'third of exit trades':dict(share=1/3),'tenth of exit trades':dict(share=.1),'worst exit price':dict(worst=True),'third+worst':dict(share=1/3,worst=True),'patience 60s':dict(pat=60.),'ex wait 3s':dict(exwait=3.),'ref 0.3s later':dict(shift=.3),'ref 0.3s earlier':dict(shift=-.3),'ref .6 later':dict(shift=.6),'fills>=10':dict(minusd=10.),'slip0':dict(slip=0.)}
def low():
    import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
if __name__=='__main__':
    wt=sys.argv[1]; O=[]
    with ProcessPoolExecutor(6,initializer=low) as ex:
        for y in ('2026','2025'):
            N=names(wt,y); r=list(ex.map(run,[(wt,n,v) for v in V.values() for n in N],chunksize=16))
            for i,k in enumerate(V):
                q=r[i*len(N):(i+1)*len(N)]; f=cap(pd.DataFrame([x for z in q for x in z[0]])); f['u']=f.pnl*f.usd; f['var']=k; O.append(f); print(y,f'{k:22s} fills {len(f):3d} won {(f.pnl>0).mean():.0%} gross ${f.u.sum():6.0f} worst ${f.u.min():5.0f} moves {2*sum(z[1] for z in q)} median s {f.slow.median():.0f}',flush=True)
    pd.concat(O).to_parquet(os.path.join(os.path.dirname(os.path.abspath(__file__)),'sim2.parquet'))
