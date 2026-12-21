from lib import *
import panel
p=grid.load(); b=panel.build(end=grid.DEV1); b["MG"]={90:sim.past_gaps(b["C"],90)}
A={c:i for i,c in enumerate(p["coins"])}; B={c:i for i,c in enumerate(b["coins"])}
n=0
for j in (2,3,4):
    sa={c for c,i in A.items() if np.isfinite(p["C"][:,i,j]).any()}; sb={c for c,i in B.items() if np.isfinite(b["C"][:,i,j]).any()}
    print(sim.VEN[j],"only in panel.npz",sorted(sa-sb),"| only when built from 2025 data",sorted(sb-sa))
    for c in sa&sb:
        for k in ("F","LIQ"):
            x,y=p[k][:,A[c],j],b[k][:,B[c],j]
            if not np.allclose(x,y,rtol=1e-9,atol=1e-12,equal_nan=True): n+=1; print("changed",k,c,sim.VEN[j]) if n<12 else 0
        z=p["C"][:,A[c],j]/b["C"][:,B[c],j]; z=z[np.isfinite(z)]
        if z.max()/z.min()-1>1e-9: print("price ratio changes",c)
c=dict(venues=(2,3,4),look=6,enter=.4,exit=0.,hold=3.,k=8,lev=.6,trim=1.25)
for nm,q in (("panel.npz",p),("2025-only build",b)): print(nm,{k:round(float(v),2) for k,v in sim.stats(sim.run(q,sim.Cfg(**c),coef)).items()})
# names the universe step left out because of a large divergence, judged on 2025 prices only
D=sim.DATA; from names import canon
m=pd.read_parquet(D/"markets.parquet"); d=pd.read_parquet(D/"daily.parquet"); d=d[d.t<grid.DEV1]; m["coin"]=[canon(v,s) for v,s in zip(m.venue,m.sym)]; d=d.merge(m.dropna(subset=["coin"])[["venue","sym","coin"]],on=["venue","sym"]); d=d[(d.usd>0)&d.venue.isin(["AS","BY"])]
u=pd.read_parquet(D/"universe.parquet"); inu=set(zip(u.venue,u.sym)); px=d.pivot_table(index="t",columns=["coin","venue","sym"],values="c"); v=d.pivot_table(index="t",columns=["coin","venue","sym"],values="usd").rolling(7,min_periods=3).median()
for coin in sorted({c[0] for c in px.columns}):
    cs=[c for c in px.columns if c[0]==coin]
    for a in cs:
        for o in cs:
            if a[1]<o[1]:
                r=(px[a]/px[o]).dropna()
                if len(r)<5: continue
                k=10.**np.round(np.log10(r.median())); e=(r/k-1).abs(); L=pd.concat([v[a],v[o]],axis=1).min(axis=1).max()
                if ((a[1],a[2]) not in inu or (o[1],o[2]) not in inu) and L>=2e6: print("liquid in 2025 but not in universe:",a,o,"days",len(r),"median err",round(e.median(),4),"share>50%",round((e>.5).mean(),3),"vol M",round(L/1e6,1))
