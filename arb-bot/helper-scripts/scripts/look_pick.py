# where the choosing-period profit of the frozen setting comes from. Only the first 45 minutes of recording 2 are loaded.
import sys, os, glob, time
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import numpy as np, pandas as pd, xemm2 as X, xemm2_run as R, xemm2_choose as C
d = sys.argv[1]
def one(a):
    coin, i, j, kw = a; Q, T = R.M[i]; H = R.M[j][0]; t0, t1 = R.TT
    if len(Q) < 50 or len(H) < 50: return []
    z = X.run(H, Q, T, 0.4e-4, 4.5e-4, 24e-4, t0=t0, t1=t1, tol=5e-4, gap=0.2, fit=0.5, tick=X.step_of(Q), mtake=0.0, **kw); out = []
    for k, (t, s, usd, cash, pos) in enumerate(z["log"]):
        out.append(dict(coin=coin, t=t, side=s, usd=usd, dcash=cash - (z["log"][k - 1][3] if k else 0.0), pos=pos))
    return [dict(coin=coin, pnl=z["pnl"], mid=z["mid"], fills=z["fills"], usd=z["usd"], log=out)]
if __name__ == "__main__":
    s = pd.read_parquet(d + "/symbols.parquet"); t0 = np.load(sorted(glob.glob(d + "/e*.npy"))[0])[0, 0]
    todo = [(c, g.index[g.venue == "LT"][0], g.index[g.venue == "HL"][0]) for c, g in s.groupby("coin") if {"LT", "HL"} <= set(g.venue)]
    with R.ProcessPoolExecutor(12, initializer=R.init, initargs=(d, t0, t0 + 2700)) as ex:
        base = [y for z in ex.map(one, [(*a, dict(qlat=.04, hlat=.20)) for a in todo]) for y in z]
        r = pd.DataFrame([{k: v for k, v in y.items() if k != "log"} for y in base]); r = r[r.fills > 0].sort_values("pnl"); print(r.round(2).to_string(index=False)); print("total", r[["pnl", "mid", "fills", "usd"]].sum().round(2).to_dict())
        f = pd.DataFrame([q for y in base for q in y["log"]]).sort_values("t"); f["time"] = [time.strftime("%H:%M:%S", time.localtime(x)) for x in f.t]; print(f[["time", "coin", "side", "usd", "pos"]].round(2).to_string(index=False))
        print("\nthe same setting with a slower or dearer hedge on Hyperliquid (one start moment):")
        for nm, kw in (("hedge 0.2 s", dict(hlat=.2)), ("hedge 0.38 s", dict(hlat=.38)), ("hedge 0.5 s", dict(hlat=.5)), ("hedge 0.7 s", dict(hlat=.7)), ("hedge 1.0 s", dict(hlat=1.0)), ("0.38 s and 20 bp worse beyond the shown size", dict(hlat=.38, deep=20e-4)), ("0.38 s, own order 0.15 s", dict(hlat=.38, qlat=.15))):
            z = [y for q in ex.map(one, [(*a, dict(dict(qlat=.04), **kw)) for a in todo]) for y in q]; print(f"  {nm:45s} closed at market ${sum(y['pnl'] for y in z):7.2f} | middle prices ${sum(y['mid'] for y in z):7.2f} | fills {sum(y['fills'] for y in z)}")
