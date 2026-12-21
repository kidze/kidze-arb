from lib import *
D=sim.DATA; d=pd.read_parquet(D/"depth.parquet"); v=pd.read_parquet(D/"daily.parquet",columns=["venue","sym","t","usd"]); v=v[v.t<v.t.max()].sort_values("t").groupby(["venue","sym"]).usd.apply(lambda x:x.tail(7).mean()).rename("vol").reset_index()
m=d.groupby(["venue","sym"])[["half_spread","s1000","s2500","s5000"]].median().reset_index().merge(v,on=["venue","sym"]); m=m[m.vol>=2e6]
for x in ("LT","HL","AS","BY"):
    j=sim.VEN.index(x); g=m[m.venue==x].dropna()
    f=lambda u:sim.slip_bps(u,g.vol.values,coef[j])
    print(x,len(g),"mean half spread %.2f"%g.half_spread.mean(),"| real/fit mean bps: $1000 %.2f/%.2f, $2500 %.2f/%.2f, $5000 %.2f/%.2f"%(g.s1000.mean(),f(1000).mean(),g.s2500.mean(),f(2500).mean(),g.s5000.mean(),f(5000).mean()),"| fit at $750 %.2f, at $375 %.2f, at $250 %.2f"%(f(750).mean(),f(375).mean(),f(250).mean()),"| markets where fit($375)<half spread: %.0f%%"%(100*(f(375)<g.half_spread).mean()))
