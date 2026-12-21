import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import sim2 as S,numpy as np,pandas as pd
from concurrent.futures import ProcessPoolExecutor
V={'base':{},'realistic: move .7, 1/3 of exit trades, slip .15%, >=$10':dict(move=.7,share=1/3,slip=.0015,minusd=10.),'same, move 1.0':dict(move=1.,share=1/3,slip=.0015,minusd=10.),'same, move .5':dict(move=.5,share=1/3,slip=.0015,minusd=10.),'only >=$200 fills':dict(minusd=200.)}
def now(a):
    """leave with ONE market order 1 s after the price is back: pays the impact that the first dollars of the original sweep paid (average price of the first usd vs its first price)"""
    wt,q=a; H=np.load(f"{wt}/hl/{q['day']}_{q['coin']}.npy");R=np.load(f"{wt}/ref/{q['day']}_{q['coin']}.npy");ht,hp,hq,hs=H.T;rt,rp=R.T;d=q['side'];t0=q['t'];e=np.abs(ht-t0)<.0005
    p,v=hp[e],hp[e]*hq[e]; c=np.minimum(np.cumsum(v),q['usd']); w=np.diff(np.append(0,c)); imp=abs((p*w).sum()/w.sum()/p[0]-1); deepusd=v.sum()
    d0=pd.Timestamp(q['day'],tz='UTC').timestamp(); sec=d0+np.arange(86400); b=np.where((sec>=ht[0])&(sec>=rt[0]),S.last(ht,hp,sec)/S.last(rt,rp,sec),np.nan); rr=np.median(b[max(int(t0-d0)-600,0):int(t0-d0)])
    own=np.flatnonzero((hs==-d)&(ht>=t0+1)); near=own[np.abs(hp[own]/(S.last(rt,rp,ht[own])*rr)-1)<=.005]
    if not len(near): return imp,deepusd,q['pnl']
    te=ht[near[0]]+1; x=S.last(ht[own],hp[own],te)*(1-d*imp); r=S.last(rt,rp,te); h1=rp[min(np.searchsorted(rt,t0+1),len(rp)-1)]; s=.001; p0=q['p0']
    return imp,deepusd,d*(x/p0-1)-d*(r*(1+d*s)/(h1*(1-d*s))-1)-S.FEE
if __name__=='__main__':
    wt=sys.argv[1]
    with ProcessPoolExecutor(6,initializer=S.low) as ex:
        N=S.names(wt,'2026')
        for k,v in V.items():
            f=S.cap(pd.DataFrame([x for z in ex.map(S.run,[(wt,n,v) for n in N],chunksize=16) for x in z[0]])); f['u']=f.pnl*f.usd; g=f.groupby('day').u.sum(); print(f'{k:60s} fills {len(f)} won {(f.pnl>0).mean():.0%} net ${f.u.sum()-67:.0f} worst ${f.u.min():.0f} w/o MEGA+XPL ${f.u[~f.coin.isin(["MEGA","XPL"])].sum()-67:.0f}',flush=True)
        for y,n in (('2026','fills_2026'),('2025','fills_2025_hard')):
            f=pd.read_parquet(f'{wt}/{n}.parquet'); f['p0']=f.price; z=list(ex.map(now,[(wt,q) for q in f.to_dict('records')])); f[['imp','instant','pnl2']]=z; f['u']=f.pnl*f.usd; f['u2']=f.pnl2*f.usd
            print(y,n,'fills',len(f),'sim gross',f.u.sum().round(),'| one market order out, impact as in the sweep:',f.u2.sum().round(),'won',(f.u2>0).mean().round(2),'median impact bp',(f.imp.median()*1e4).round(1)); print(f.groupby('coin').agg(n=('u','size'),u=('u','sum'),u2=('u2','sum'),imp=('imp','median')).sort_values('u',ascending=False).head(8).round(4).to_string())
