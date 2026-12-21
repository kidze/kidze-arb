# How much could the frozen setting earn in the one big jump with more money? Choosing period only (first 45 minutes of recording 2).
import sys, os, glob
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import numpy as np, pandas as pd, xemm2 as X, xemm2_run as R
d = sys.argv[1]
def one(a):
    coin, i, j, kw = a; Q, T = R.M[i]; H = R.M[j][0]; t0, t1 = R.TT
    if len(Q) < 50 or len(H) < 50: return None
    z = [X.run(H, Q, T, 0.4e-4, 4.5e-4, 24e-4, t0=t0 + o, t1=t1, tol=5e-4, gap=0.2, tick=X.step_of(Q), mtake=0.0, qlat=.04, **kw) for o in (0.0, .033, .067)]; return np.mean([[y["pnl"], y["fills"], y["usd"], max([abs(q[4]) for q in y["log"]], default=0.0) * (np.nanmedian(Q[:, 1]) if len(Q) else 0)] for y in z], axis=0)
if __name__ == "__main__":
    s = pd.read_parquet(d + "/symbols.parquet"); t0 = np.load(sorted(glob.glob(d + "/e*.npy"))[0])[0, 0]
    todo = [(c, g.index[g.venue == "LT"][0], g.index[g.venue == "HL"][0]) for c, g in s.groupby("coin") if {"LT", "HL"} <= set(g.venue)]
    with R.ProcessPoolExecutor(14, initializer=R.init, initargs=(d, t0, t0 + 2700)) as ex:
        print("hedge after 0.38 s, 10 bp worse beyond the size shown on Hyperliquid, closed at market:")
        for cap in (1000.0, 3000.0, 10000.0):
            for fit in (0.5, 1.0, 3.0, 10.0):
                z = np.array([y for y in ex.map(one, [(*a, dict(hlat=.38, deep=10e-4, cap=cap, fit=fit)) for a in todo]) if y is not None]).sum(0); print(f"  up to ${cap:6,.0f} a coin, order up to {fit:4.1f}x the size shown: ${z[0]:7.2f} | fills {z[1]:5.1f} | traded ${z[2]:8,.0f} | largest positions together ${z[3]:8,.0f}", flush=True)
