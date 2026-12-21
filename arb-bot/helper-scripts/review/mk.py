from lib import *
g=pd.read_parquet("n_base.parquet"); ks=list(AX_NEW)
s=g[g.liq==0].sort_values("cagr",ascending=False); ref=g[(g.look==18)&(g.enter==.4)&(g.hold==5)&(g.k==8)&(g.lev==1)&(g.trim==1.5)&(g.im==.25)]
a=pd.concat([ref,s,g.iloc[::32]])[ks].drop_duplicates(); json.dump([{k:(int(v) if k in("look","k") else float(v)) for k,v in c.items()} for c in a.to_dict("records")],open("subset.json","w")); print(len(a))
# independent version of the SPEC rule on both grids
for f,ax in (("n_base.parquet",AX_NEW),("v1.parquet",AX_OLD)):
    h=pd.read_parquet(f); h=h[h.variant=="base"].reset_index(drop=True); best=None; n=0
    I=np.column_stack([h[k].map({v:i for i,v in enumerate(ax[k])}).values for k in ax])
    for r in range(len(h)):
        q=h[np.abs(I-I[r]).sum(1)<=1]
        if (q.liq==0).all(): n+=1; m=q.cagr.median(); best=(m,h.iloc[r][list(ax)].to_dict(),h.cagr[r]) if best is None or m>best[0] else best
    h["venues"]=[tuple(v) for v in h.venues]; c=grid.choose(h,ax); print(f,"mine:",n,best,"| choose():",len(c),c.iloc[0][["near_median","cagr"]].to_dict() if len(c) else None)
