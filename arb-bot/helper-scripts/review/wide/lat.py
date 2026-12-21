"""how late does a listener see Hyperliquid's trades (local_timestamp - timestamp), in general and at the moment of the fills; do saved trades equal the raw file"""
import sys,numpy as np,pandas as pd
from concurrent.futures import ProcessPoolExecutor
def day(a):
    L,W,d=a; x=pd.read_csv(f'{L}/{d}.csv.gz',usecols=['symbol','timestamp','local_timestamp','id','side','price','amount']); x=x[~x.symbol.astype(str).str.contains(':')]; x['lag']=(x.local_timestamp-x.timestamp)/1e6
    b=x.drop_duplicates('timestamp').lag; f=pd.read_parquet(f'{W}/fills_2026.parquet'); f=f[f.day==d]; r=[]; same=[]
    for q in f.itertuples():
        y=x[x.symbol==q.coin]; z=y[np.abs(y.timestamp/1e6-q.t)<.0005]; r.append(dict(day=d,coin=q.coin,t=q.t,lag=z.lag.max(),dupe_ids=int(y.id.duplicated().sum()))); H=np.load(f'{W}/hl/{d}_{q.coin}.npy'); same.append(len(H)==len(y) and np.isclose((H[:,1]*H[:,2]).sum(),(y.price*y.amount).sum()))
    return d,b.quantile([.01,.5,.9,.99,.999]).round(3).tolist(),r,all(same)
if __name__=='__main__':
    L,W=sys.argv[1:3]; D=[f'2026-{m:02d}-01' for m in range(1,13)]
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(day,[(L,W,d) for d in D]))
    for d,q,r,s in R: print(d,'lag 1/50/90/99/99.9%',q,'saved = raw',s)
    f=pd.DataFrame([y for x in R for y in x[2]]); print('lag at fills',f.lag.describe(percentiles=[.5,.75,.9,.95]).round(3).to_dict()); print(f.sort_values('lag').tail(8)); print('duplicate trade ids',f.dupe_ids.sum())
