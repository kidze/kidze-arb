from lib import *
D=sim.DATA
END=int(pd.Timestamp("2026-01-01").timestamp()*1000)
import collections
for v in ("LT","HL","AS","BY","BN"):
    off=collections.Counter(); n=0; miss=0; tot=0; k=0; iv=collections.Counter(); zero=0; holes=0
    fs=sorted((D/"fund").glob(v+"__*.parquet"))
    for f in fs[::3]:
        d=pd.read_parquet(f); d=d[d.t<END]; 
        if not len(d): continue
        o=d.t.values%3600000; o=np.where(o>1800000,o-3600000,o); n+=len(o); off.update(np.digitize(o,[-30000,-1000,0,1,1000,30000,60000]).tolist())
        gaps=np.diff(np.sort(d.t.values))/3.6e6; iv.update(np.round(gaps).astype(int).tolist())
        c=D/"c4h"/f.name
        if c.exists():
            c=pd.read_parquet(c); c=c[c.t<END]; g=np.diff(c.t.values)/1.44e7; holes+=int((g>1).sum()); zero+=int((c.usd<=0).sum()); tot+=len(c); assert (c.t%1.44e7==0).all()
    print(v,"files",len(fs),"fund rows",n,"offset buckets(<-30s,-30..-1s,-1..0,0,0..1s,1..30s,30..60s,>60s)",dict(sorted(off.items())),"| intervals h",iv.most_common(6),"| candle rows",tot,"holes",holes,"zero vol",zero)
d=pd.read_parquet(D/"depth.parquet"); print(d.groupby("venue").agg(n=("sym","size"),r=("t","nunique"),hs=("half_spread","median"),s1=("s1000","median")))
print(pd.to_datetime(d.t.unique(),unit="s"))
