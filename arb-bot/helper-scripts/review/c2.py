import pandas as pd, numpy as np, sys, os
from concurrent.futures import ProcessPoolExecutor
D=sys.argv[1]
def lastv(t,p,at): return p[np.maximum(np.searchsorted(t,at,"right")-1,0)]
def work(a):
    name, rows = a
    H=np.load(f"{D}/hl/{name}.npy"); R=np.load(f"{D}/ref/{name}.npy"); d0=pd.Timestamp(name[:10],tz="UTC").timestamp()
    ht,hp,hq,hs=H.T; rt,rp=R.T; sec=np.arange(d0,d0+86400); lh,lr=lastv(ht,hp,sec),lastv(rt,rp,sec)
    ratio=pd.Series(np.where((sec>=ht[0])&(sec>=rt[0]),lh/lr,np.nan)).rolling(600,min_periods=300).median().shift(1).values
    out=[]
    for r in rows:
        d=int(r["side"]); t0=r["t"]; usd=r["usd"]; rr=ratio[int(t0-d0)]
        s1=np.searchsorted(ht,t0+1.0); own=np.flatnonzero(hs[s1:]==-d)+s1
        near=np.flatnonzero(np.abs(hp[own]/(lastv(rt,rp,ht[own])*rr)-1)<=.005)
        if not len(near): out.append(dict(**r, flow1=np.nan, span=np.nan, firstpx=np.nan, worst5=np.nan, remainder=np.nan)); continue
        go=ht[own[near[0]]]+1.0; z=own[(ht[own]>=go)&(ht[own]<=go+600)]
        c=np.cumsum(hp[z]*hq[z]); n=np.searchsorted(c,usd)+1; zz=z[:n]
        flow1=float((hp[z]*hq[z])[ht[z]<go+1].sum()); span=float(ht[zz[-1]]-go) if len(zz) else np.nan
        firstpx=hp[z[0]] if len(z) else np.nan
        w5=z[ht[z]<go+5]; worst5=(hp[w5].min() if d>0 else hp[w5].max()) if len(w5) else np.nan
        # remainder of the order: trades through the order price after the 1-s sizing window until the position is out
        thr=np.flatnonzero((hs==-d)&(d*(r["price"]-hp)>0)&(ht>=t0+1)&(ht<=r["out"]))
        rem=float((hp[thr]*hq[thr]).sum())
        out.append(dict(**r, flow1=flow1, span=span, firstpx=firstpx, worst5=worst5, remainder=rem))
    return out
if __name__=="__main__":
    for fn in sys.argv[2:]:
        f=pd.read_parquet(f"{D}/{fn}"); f["name"]=f.day+"_"+f.coin
        todo=[(n,g.drop(columns=["name"]).to_dict("records")) for n,g in f.groupby("name")]
        with ProcessPoolExecutor(8) as ex: res=[y for z in ex.map(work,todo) for y in z]
        q=pd.DataFrame(res); q["u"]=q.pnl*q.usd
        print(fn, "fills",len(q))
        print("  exit: own-side flow in the first second after 'go' < usd:", int((q.flow1<q.usd).sum()), "of", int(q.flow1.notna().sum()), "| P&L of those $", round(q.u[q.flow1<q.usd].sum()), "| median flow1/usd", round((q.flow1/q.usd).median(),2))
        print("  exit spread over >10 s of others' prints:", int((q.span>10).sum()), "P&L $", round(q.u[q.span>10].sum()), "| >60 s:", int((q.span>60).sum()), "P&L $", round(q.u[q.span>60].sum()))
        sd=q.side.values; px=q.price.values
        alt=sd*(q.worst5*(1-sd*0.001)/px-1)-6e-4
        print("  if exit at the worst own-side print within 5 s of 'go' (proxy for walking the book): $", round((alt*q.usd).sum()), "vs model $", round(q.u.sum()))
        print("  remainder of partly filled orders traded through after the first second (fills with usd<size):", int(((q.usd<1999)&(q.remainder>0)).sum()), "fills, $", round(q.remainder[q.usd<1999].sum()), "notional; P&L/$ of those fills:", round(q.u[(q.usd<1999)&(q.remainder>0)].sum()/max(1,q.usd[(q.usd<1999)&(q.remainder>0)].sum()),4))
        q.drop(columns=[]).to_parquet(f"c2_{fn}")
