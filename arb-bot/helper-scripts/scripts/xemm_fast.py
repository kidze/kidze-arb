# The same limit-order-plus-hedge test with a much faster bot. Delay 0 = impossible in practice, the best anyone could do.
import sys, os, glob
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import numpy as np, pandas as pd, xemm
from concurrent.futures import ProcessPoolExecutor
d = sys.argv[1]; xemm.STEP = 0.05; WIN = 10.0
def job(a):
    coin, j, li, v = a; s = job.s; x = job.x; L = x[li][:, [0, 3, 4, 5, 6]]; z = x[j]; Q = z[z[:, 2] == 0][:, [0, 3, 4, 5, 6]]; T = z[z[:, 2] == 1]; T = T[np.abs(T[:, 0] * 1000 - T[:, 6]) < 3000][:, [0, 3, 4, 5]]
    if len(L) < 50 or len(Q) < 50: return []
    t0, t1 = job.t; mid = (t0 + t1) / 2 + WIN * 30; r = []
    for lat in (0.0, 0.05, 0.1):
        for edge in (0.0, 1e-4, 2e-4, 4e-4, 8e-4):
            for half, (p, q) in (("1st", (t0, mid)), ("2nd", (mid - WIN * 60, t1))):
                c, f = xemm.run_pair(L, Q, T, xemm.MAKER[v], xemm.TAKER[v], edge, lat, WIN, p, q); r.append(dict(coin=coin, v=v, lat=lat, edge=edge * 1e4, half=half, pnl=c, fills=len(f), usd=sum(y[2] for y in f), w=sum(y[2] * y[3] for y in f)))
    return r
def init(d):
    s = pd.read_parquet(os.path.join(d, "symbols.parquet")); x = np.concatenate([np.load(f) for f in sorted(glob.glob(os.path.join(d, "e*.npy")))]); x = x[np.argsort(x[:, 0], kind="stable")]
    job.s = s; job.x = {i: x[x[:, 1] == i] for i in range(len(s))}; job.t = (x[0, 0], x[-1, 0]); xemm.STEP = 0.05
if __name__ == "__main__":
    s = pd.read_parquet(os.path.join(d, "symbols.parquet")); todo = [(c, j, g.index[g.venue == "LT"][0], s.venue[j]) for c, g in s.groupby("coin") for j in g.index[g.venue != "LT"]]
    with ProcessPoolExecutor(5, initializer=init, initargs=(d,)) as ex: r = pd.DataFrame([y for z in ex.map(job, todo) for y in z])
    p = r.groupby(["v", "lat", "edge", "half"])[["pnl", "fills", "usd", "w"]].sum(); p["bps"] = p.w / p.usd; p["day"] = p.pnl / 0.29159 * 24
    print("pairs", r.groupby(["coin", "v"]).ngroups); print(p[["day", "fills", "bps"]].unstack("half").round(1).to_string()); r.to_parquet(os.path.join(d, "xemm_fast.parquet"))
    b = r.groupby(["v", "lat", "edge", "half"]).pnl.sum().unstack("half"); print("settings positive in both halves:", b[(b > 0).all(axis=1)].round(2).to_dict("index"))
