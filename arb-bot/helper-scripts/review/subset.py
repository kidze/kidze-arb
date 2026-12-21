from lib import *
g=pd.read_parquet("n_base.parquet"); g["venues"]=[tuple(v) for v in g.venues]; ks=list(AX_NEW); ch=grid.choose(g,AX_NEW); pd.set_option("display.width",250)
print(len(g),"settings, never liquidated",(g.liq==0).sum(),"candidates",len(ch),"| %/yr median",round(g.cagr.median(),2),"best safe",round(g[g.liq==0].cagr.max(),2))
print(ch[ks+["cagr","dd","near_median","near_worst","near_n","trades","trims","fund","gap","fees","slip","gross"]].head(5).round(2).to_string())
# independent version of the SPEC rule
best=None
for r in g.itertuples():
    m=np.zeros(len(g),int)
    for k in ks: a=AX_NEW[k]; m+=np.abs(g[k].map(a.index).values-a.index(getattr(r,k)))
    h=g[m<=1]
    if (h.liq==0).all() and (best is None or h.cagr.median()>best[0]+1e-12): best=(h.cagr.median(),{k:getattr(r,k) for k in ks},len(h)-1)
print("independent pick",best)
c0=ch.iloc[0]; sub=[{k:c0[k] for k in ks}]
for k,x in __import__("final").neighbours(sub[0],AX_NEW): sub.append({**sub[0],k:x})
sub+=g.iloc[::16][ks].to_dict("records"); sub=[{k:(int(v) if k in("look","k") else float(v)) for k,v in c.items()} for c in sub]
json.dump(sub,open("subset.json","w")); print("subset",len(sub))
