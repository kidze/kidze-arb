from lib import *
p=grid.load(); g=pd.read_parquet("n_base.parquet"); ks=list(AX_NEW)
for k in ("lev","k","trim","im","look"): print(g.groupby(k).agg(safe=("liq",lambda x:(x==0).sum()),n=("liq","size"),med=("cagr","median")).round(1).T.to_string())
safe=g[g.liq==0]; print("safe settings cagr:",safe.cagr.describe().round(1).to_dict()); print(safe.sort_values("cagr")[ks+["cagr","dd","gross"]].tail(4).to_string())
# liquidation events: log venue state at each hit
H1='        if hit:                                            # the venue closes its legs at a penalty, we close the rest'
LOG='''        for (j, path) in hit:
            det = [(p["coins"][q["i"]], "L" if q["a"] == j else "S", round(q["n"] * (q["ma"] if q["a"] == j else q["mb"]), 0), round(q["worst_a"] if q["a"] == j and path == "down" else q["best_a"] if q["a"] == j else q["worst_b"] if path == "up" else q["best_b"], 0), round(q["_w0"][0] if q["a"] == j else q["_w0"][1], 0), q["i"]) for q in pos if j in (q["a"], q["b"])]
            EV.append((t, j, path, round(CB[j], 0), round(sum(x for x in CB), 0), round(sum(x for jj, x in pend if jj == j), 0), det))
'''
m=variant((H1,LOG+H1),('        hit = set()\n','        hit = set(); CB = cash.copy()\n        for q in pos: q["_w0"] = q["_m"][:2]\n'),("YR = 6 * 365.0 ","EV = []\nYR = 6 * 365.0 "))
S=[dict(look=6,enter=.4,exit=0.,hold=3.,k=8,lev=1.,trim=1.25,im=.25),dict(look=6,enter=.4,exit=0.,hold=3.,k=8,lev=1.,trim=1.5,im=.5),dict(look=12,enter=.2,exit=0.,hold=5.,k=6,lev=1.,trim=9e9,im=.4),dict(look=18,enter=.4,exit=0.,hold=3.,k=8,lev=2.,trim=1.25,im=.5)]
ev=[]
for c in S:
    m.EV.clip if 0 else None; del m.EV[:]; r=m.run(p,m.Cfg(venues=(2,3,4),**c),coef); print("\n",c,{k:round(float(v),1) for k,v in m.stats(r).items() if k in("cagr","dd","liq","trades")})
    for t,j,path,c0,tot,pe,det in m.EV[:7]:
        det=sorted(det,key=lambda x:x[3]); i=det[0][5]
        o={sim.VEN[v]:[float(f"{x:.5g}") for x in (p["C"][t-1,i,v],p["H"][t,i,v],p["L"][t,i,v],p["C"][t,i,v])] for v in (2,3,4) if np.isfinite(p["C"][t,i,v])}
        print(pd.to_datetime(p["T"][t],unit="ms"),sim.VEN[j],path,"cash there",c0,"all",tot,"in transit to it",pe,"| worst sum",sum(x[3] for x in det),"close sum",sum(x[4] for x in det),"| biggest",det[0][:5],"prev/high/low/close",o)
