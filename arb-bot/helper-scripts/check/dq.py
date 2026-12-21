import numpy as np, pandas as pd, os
from multiprocessing import Pool
import sim
Dir=r"<data folder>\tardis\wt"
def chk(a):
    day,sym=a; t0=sim.day_epoch(day)
    hl=np.load(f"{Dir}/hl/{day}_{sym}.npy"); ref=np.load(f"{Dir}/ref/{day}_{sym}.npy")
    ht,hp,hs,hd=hl.T; rt,rp=ref.T
    o=dict(day=day,coin=sym,nhl=len(ht),nref=len(rt))
    o['hl_unsorted']=int((np.diff(ht)<0).sum()); o['ref_unsorted']=int((np.diff(rt)<0).sum())
    o['hl_out_day']=int(((ht<t0)|(ht>=t0+86400)).sum()); o['ref_out_day']=int(((rt<t0)|(rt>=t0+86400)).sum())
    o['hl_first']=ht[0]-t0; o['hl_last']=t0+86400-ht[-1]; o['ref_first']=rt[0]-t0; o['ref_last']=t0+86400-rt[-1]
    o['bad_vals']=int((~np.isfinite(hl)).sum()+(~np.isfinite(ref)).sum()+(hp<=0).sum()+(hs<=0).sum()+(rp<=0).sum())
    o['bad_side']=int((~np.isin(hd,(-1,1))).sum())
    o['hl_dup']=int(((np.diff(ht)==0)&(np.diff(hp)==0)&(np.diff(hs)==0)).sum())
    r=np.abs(np.diff(np.log(hp))); o['hl_jump10']=int((r>0.10).sum()); o['hl_jump3']=int((r>0.03).sum())
    r2=np.abs(np.diff(np.log(rp))); o['ref_jump10']=int((r2>0.10).sum()); o['ref_jump3']=int((r2>0.03).sum())
    o['hl_maxgap']=float(np.diff(ht).max()) if len(ht)>1 else np.nan
    o['ref_maxgap']=float(np.diff(rt).max()) if len(rt)>1 else np.nan
    R=sim.compute_R(np.sort(ht),hp,rt,rp,t0)
    v=R[~np.isnan(R)]
    o['R_nan_share']=float(np.isnan(R[600:86395]).mean())
    if len(v):
        o['R_med']=float(np.median(v)); o['R_minmax']=float(v.max()/v.min())
        # R jump: max |log change| over 60s
        k=np.flatnonzero(~np.isnan(R)); 
        if len(k)>60:
            Rr=R.copy(); d60=np.abs(np.log(Rr[660:]/Rr[600:-60])); o['R_jump60']=float(np.nanmax(d60)) if np.isfinite(d60).any() else np.nan
    # tick-level: HL print deviating >5% from REF*Rmed at the same time
    ir=np.searchsorted(rt,ht,'right')-1; ok=ir>=0
    dev=np.abs(np.log(hp[ok]/(rp[ir[ok]]*o.get('R_med',1.0)))); o['hl_dev5']=int((dev>0.05).sum())
    return o
if __name__=="__main__":
    st=pd.read_parquet(r"<data folder>\check\detail_stats.parquet")
    tasks=list(zip(st.day,st.coin))
    with Pool(6) as p: res=p.map(chk,tasks,chunksize=8)
    df=pd.DataFrame(res); df.to_parquet(r"<data folder>\check\dq.parquet")
    pd.set_option('display.width',250)
    print(df.describe().T[['count','mean','min','50%','max']].to_string())
    for c in ['hl_unsorted','ref_unsorted','hl_out_day','ref_out_day','bad_vals','bad_side','hl_dup','hl_jump10','ref_jump10','hl_dev5']:
        print(c,'files>0:',int((df[c]>0).sum()),'sum',int(df[c].sum()))
    print((df.R_nan_share>0.2).sum(),'files R nan >20% of day;', (df.R_jump60>0.05).sum(),'files R jumps>5%/60s')
    print(df.sort_values('hl_jump10',ascending=False).head(8)[['day','coin','nhl','hl_jump10','ref_jump10','hl_maxgap','R_nan_share']])
