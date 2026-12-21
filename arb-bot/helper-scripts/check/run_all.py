import pandas as pd, numpy as np, os, sys, time
from multiprocessing import Pool
import sim
Dir=r"<data folder>\tardis\wt"
SUF="_dedup" if os.environ.get("DEDUP")=="1" else ""
OUT=r"<data folder>\check"
def work(a):
    day,sym=a
    try:
        f,s=sim.simulate(day,sym,Dir); return day,sym,f,s,None
    except Exception as e:
        import traceback; return day,sym,[],{},traceback.format_exc()
if __name__=="__main__":
    tasks=[]
    for y in (2025,2026):
        m=pd.read_parquet(f"{Dir}/meta_{y}.parquet")
        q=m[(m.far>=0.015)&(m.past>=200000)&(~m.sym.str.contains(":"))]
        for d,s in zip(q.day,q.sym):
            if os.path.exists(f"{Dir}/hl/{d}_{s}.npy") and os.path.exists(f"{Dir}/ref/{d}_{s}.npy"): tasks.append((d,s))
    tasks.sort(key=lambda a:-os.path.getsize(f"{Dir}/hl/{a[0]}_{a[1]}.npy"))
    print(len(tasks),flush=True)
    t=time.time(); allf=[]; st=[]; errs=[]
    with Pool(6) as p:
        for n,(day,sym,f,s,e) in enumerate(p.imap_unordered(work,tasks)):
            allf+=f; st.append(dict(day=day,coin=sym,nfill=len(f),**s))
            if e: errs.append((day,sym,e)); print("ERR",day,sym,e,flush=True)
            if n%100==0: print(n,time.time()-t,len(allf),flush=True)
    pd.DataFrame(allf).to_parquet(f"{OUT}/detail_raw_all{SUF}.parquet")
    pd.DataFrame(st).to_parquet(f"{OUT}/detail_stats{SUF}.parquet")
    print("done",time.time()-t,len(allf),len(errs))
