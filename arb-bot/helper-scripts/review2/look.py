import numpy as np,pandas as pd,glob,os
D=os.path.join(os.environ["TEMP"],"claude-scratch","arb","data","tr1")
s=pd.read_parquet(D+"/symbols.parquet"); print(s.groupby("venue").size()); 
x=np.concatenate([np.load(f) for f in sorted(glob.glob(D+"/e*.npy"))]); print(x.shape, (np.diff(x[:,0])<0).sum(), (x[-1,0]-x[0,0])/60)
v=s.venue.values[x[:,1].astype(int)]
for q in ("HL","LT","AS","BY"):
    r=x[v==q]; t=r[r[:,2]==1]; l=t[:,0]*1e3-t[:,6]; l=l[t[:,0]>x[0,0]+5]
    print(q,"rows",len(r),"trades",len(t),"nanq",np.isnan(r[:,3]).sum(), "lag pct 1,5,20,50,80,95,99,99.9", np.percentile(l,[1,5,20,50,80,95,99,99.9]).round(0) if len(l) else None)
    g=np.diff(r[:,0]); print("   biggest silences",np.sort(g)[-5:].round(2))
n=x[(v=="LT")&np.isnan(x[:,3])]; print(len(n))
# order of a trade and the quote change it causes on HL
h=x[v=="HL"]; 
for i in np.flatnonzero(s.venue=="HL")[:6]:
    r=h[h[:,1]==i]; print(s.sym[i],len(r)); k=np.flatnonzero(r[:,2]==1)[200:203]
    for j in k: print(r[j-3:j+4][:,[0,2,3,4,5,6]]-np.array([x[0,0],0,0,0,0,0]))
    break
