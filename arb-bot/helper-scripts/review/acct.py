from lib import *
p=grid.load(); V=(2,3,4)
PEN='cash[q["a"] if q["a"] in bad else q["b"]] -= pen; q["pnl"] -= pen; liqs += 1'
BASEP=[(PEN,PEN+"; XP[0] += pen"),
 ("                if mv[j] > 0: pend.append(","                if mv[j] > 0: XP[1] += mv[j] / mv[mv > 0].sum() * (out < 0).sum(); pend.append("),
 ("cash[:] -= o * min(1.0, d / o.sum()) if o.sum() > 0 else 0.0","XP[2] += max(0.0, d - o.sum()); cash[:] -= o * min(1.0, d / o.sum()) if o.sum() > 0 else 0.0"),
 ("        E = cash.sum()\n        if E <= 0: eq[t:hi] = 0; break","        E = cash.sum(); XP[3] = min(XP[3], cash.min())\n        if E <= 0: XP[4] = 1; eq[t:hi] = 0; break"),
 ("YR = 6 * 365.0 ","XP = [0.0] * 5\nYR = 6 * 365.0 ")]
m=variant(*BASEP); ax={**grid.AXES,"lev":[.6,1.,2.,4.]}; ks=list(ax); out=[]
extra=[dict(zip(ks,x)) for x in itertools.product(*ax.values())][::7]+[dict(look=6,enter=.4,exit=0.,hold=3.,k=8,lev=l,trim=tr,stop=st) for l in (1.,3.) for tr in (1.5,9e9) for st in (.1,.3)]
for c in extra:
    m.XP[:]=[0.]*5; r=m.run(p,m.Cfg(venues=V,**c),coef); tr=r["trades"]
    res=r["eq"][-1]-(10000+r["parts"].sum()-m.XP[0]-m.XP[1]+m.XP[2]); t2=tr.pnl.sum()-(r["parts"].sum()-m.XP[0])
    out.append((abs(res),abs(t2),r["liqs"],(tr.why=="stop").sum(),(tr.why=="delisted").sum(),r["trims"],m.XP[2],m.XP[3],m.XP[4],m.XP[1],r["covered"]))
d=pd.DataFrame(out,columns="resid trades_resid liqs stops delisted trims forgiven mincash broke transfers covered".split())
print("runs",len(d),"with liquidations",(d.liqs>0).sum(),"total liqs",d.liqs.sum(),"| max residual $, account alive:",d[d.broke==0].resid.max(),"broke runs",int(d.broke.sum()),d[d.broke==1].resid.max()); print("trade pnl vs parts max",d.trades_resid.max()); print(d.describe().loc[["mean","min","max"]].round(2).to_string()); print(d.sort_values("resid").tail(3).to_string())
# truncation
c=m.Cfg(venues=V,look=6,enter=.4,exit=0.,hold=3.,k=8,lev=.6,trim=1.25); full=sim.run(p,c,coef)["eq"]
for n in (500,1200,1700,2000):
    q={k:(v[:n].copy() if k in ("T","C","H","L","F","LIQ") else v) for k,v in p.items() if k!="MG"}; e=sim.run(q,c,coef)["eq"]; print("truncated at",n,"max diff before last bar",np.abs(e[:-1]-full[:n-1]).max())
