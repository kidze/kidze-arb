from mine3 import *
RT=dict(rnd=1,queue=1,share=1)
def summ(r,tag):
    for (n,c),z in r.assign(n=r.name.str.split("|").str[0]).groupby(["n","cfg"],sort=False):
        v=[]; cl=[]; f=[]; l=[]; pos2=0
        for _,y in z.groupby("name"):
            g=y.groupby("part")[["pnl","fills","usd","moves","close","left"]].sum(); net=g.pnl-.0005*(g.moves-g.usd).clip(lower=0); v.append(net.sum()); pos2+=(net>0).all(); cl.append(g.close.sum()); f.append(g.fills.sum()); l.append(g.left.sum())
        print(f"{tag:8s}{n:24s}{c:8s} phases {len(v)} net mean {np.mean(v):7.2f} min {min(v):7.2f} max {max(v):7.2f} | all parts >0 in {pos2} | fills {np.mean(f):5.1f} left {np.mean(l):6.0f} closecost {np.mean(cl):5.2f} after {np.mean(v)-np.mean(cl):7.2f}",flush=True)
if __name__=="__main__":
    PH=[round(.02*k,2) for k in range(10)]
    def J(L): return [(f"{n}|{p}",c,ov,dict(o,ph=p)) for n,c,ov,o in L for p in PH]
    two=[(n,c,{},o) for c in ("ex+by","tight") for n,o in (("as written",{}),("ticks+line",RT))]
    ex=[(f"qlat {q}","ex+by",dict(qlat=q),{}) for q in (.3,.45,.6)]+[("qlat .45 ticks+line","ex+by",dict(qlat=.45),RT),("trades only","ex+by",{},dict(noq=1)),("one part","ex+by",{},dict(parts=1)),("one part ticks+line","ex+by",{},dict(parts=1,**RT)),("qlat 0.45","tight",dict(qlat=.45),{})]
    r=sweep(J(two+ex)); summ(r,"same"); pickle.dump(r,open(W+"/last.pkl","wb"))
    for f in ("none","thr","causal"): summ(sweep(J(two),fix=f),f)
    b=pickle.load(open(W+"/mine2_base.pkl","rb"))
    for c,z in b.groupby("cfg"):
        L=[dict(coin=a.coin,part=a.part,**q) for a in z.itertuples() for q in a.log]; ov=sum(q["over"]*q["hp"] for q in L); print(c,"dollars hedged beyond shown size",round(ov),"of",round(sum(q["usd"] for q in L)),"charged",round(ov*5e-4,2),"| pnl by coin",z.groupby("coin").pnl.sum().loc[lambda s:s!=0].sort_values().round(2).to_dict())
        # cash flows to the cent, straight from the listed fills
        for a in z.itertuples():
            cash=0.
            for q in a.log: cash+=-q["d"]*q["q"]*q["p"]-1.5e-4*q["q"]*q["p"]+q["d"]*q["q"]*q["hp"]-q["over"]*q["hp"]*5e-4
            assert not a.log or abs(cash-a.log[-1]["cash"])<1e-9
