from lib import *
D=sim.DATA; g=pd.read_parquet("v1.parquet"); print({k:sorted(g[k].unique()) for k in ("look","enter","exit","hold","k","lev","trim")}, len(g))
for n in ("universe","universe_v1","universe_hl","universe_bn"):
    u=pd.read_parquet(D/f"{n}.parquet"); print(n,u.groupby("venue").size().to_dict(),"min days",u.days.min(),"has files",{v:int(sum((D/"c4h"/f"{v}__{s.replace(':','~')}.parquet").exists() and (D/"fund"/f"{v}__{s.replace(':','~')}.parquet").exists() for s in h.sym)) for v,h in u.groupby("venue")})
u=pd.read_parquet(D/"universe.parquet"); v1=pd.read_parquet(D/"universe_v1.parquet"); d=pd.read_parquet(D/"daily.parquet"); d=d[(d.t<grid.DEV1)&(d.usd>0)].sort_values("t"); d["v7"]=d.groupby(["venue","sym"]).usd.transform(lambda x:x.rolling(7,min_periods=3).median())
for a,b in (("ETCUSDT","ETC"),("INJUSDT","INJ"),("MOODENGUSDT","MOODENG"),("ZORAUSDT","ZORA")):
    x=d[(d.venue=="AS")&(d.sym==a)].set_index("t").v7; y=d[(d.venue=="BY")&(d.sym==a)].set_index("t").v7; z=pd.concat([x,y],axis=1).min(axis=1,skipna=False).dropna()
    print(b,"days both >=1M",int((z>=1e6).sum()),">=2M",int((z>=2e6).sum()),"AS alone >=2M",int((x>=2e6).sum()),"| universe rows",u[u.coin==b].venue.tolist(),"| v1 rows",v1[v1.coin==b].venue.tolist())
