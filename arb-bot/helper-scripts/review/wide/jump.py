"""real jumps of the reference price: largest move within 0.6 s and 1.1 s per coin day, and calm-day hole check"""
import sys,os,glob,numpy as np,pandas as pd
WT=sys.argv[1]; o=[]
for f in glob.glob(f'{WT}/ref/*.npy'):
    R=np.load(f); t,p=R.T; n=os.path.basename(f)[:-4]; r=dict(n=n)
    for w in (.6,1.1,2.1,60):
        i=np.searchsorted(t,t-w,'right')-1; i=np.maximum(i,0); m=np.abs(p/p[i]-1); k=m.argmax(); r[f'm{w}']=m[k]; r[f't{w}']=t[k]
    o.append(r)
d=pd.DataFrame(o); print(len(d)); 
for y in ('2025','2026'):
    q=d[d.n.str[:4]==y]; print(y,{f'{w}s>={x}':int((q[f'm{w}']>=x).sum()) for w in (.6,1.1,2.1) for x in (.03,.05,.1)})
print(d.sort_values('m1.1').tail(15)[['n','m0.6','m1.1','m2.1','t1.1']].to_string()); d.to_parquet(os.path.join(os.path.dirname(os.path.abspath(__file__)),'jump.parquet'))
