# Limit orders on M hedged on Lighter with the delays the exchanges themselves publish (read 2026-12-20 20:00):
#   Lighter free account: market orders wait 300 ms, no fee. Lighter "Advanced": 140 ms and 0.028%. Hyperliquid: 0.2 s median even from a server next to it.
import sys, os, glob
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research"))
import numpy as np, pandas as pd, xemm
from concurrent.futures import ProcessPoolExecutor
d = sys.argv[1]; WIN = 10.0; EDGES = (0.0, 1e-4, 2e-4, 4e-4, 8e-4, 16e-4)
CASES = {"1 best possible, free Lighter": (dict(BY=0.0, AS=0.0, HL=0.0), 0.30, 0.0), "2 best possible, paid Lighter": (dict(BY=0.0, AS=0.0, HL=0.0), 0.14, 2.8e-4),
         "3 rented server, free Lighter": (dict(BY=0.02, AS=0.02, HL=0.20), 0.32, 0.0), "4 rented server, paid Lighter": (dict(BY=0.02, AS=0.02, HL=0.20), 0.16, 2.8e-4), "5 home PC, free Lighter": (dict(BY=0.10, AS=0.15, HL=0.35), 0.45, 0.0)}
def job(a):
    coin, j, li, v = a; x = job.x; L = x[li][:, [0, 3, 4, 5, 6]]; z = x[j]; Q = z[z[:, 2] == 0][:, [0, 3, 4, 5, 6]]; T = z[z[:, 2] == 1]; T = T[np.abs(T[:, 0] * 1000 - T[:, 6]) < 3000][:, [0, 3, 4, 5]]
    if len(L) < 50 or len(Q) < 50: return []
    t0, t1 = job.t; mid = (t0 + t1) / 2 + WIN * 30; r = []
    for nm, (q, h, fee) in CASES.items():
        for edge in EDGES:
            for half, (p, e) in (("1st", (t0, mid)), ("2nd", (mid - WIN * 60, t1))):
                c, f = xemm.run_pair(L, Q, T, xemm.MAKER[v], xemm.TAKER[v], edge, q[v], WIN, p, e, hlat=h, hfee=fee); r.append(dict(case=nm, coin=coin, v=v, edge=edge * 1e4, half=half, pnl=c, fills=len(f), usd=sum(y[2] for y in f), w=sum(y[2] * y[3] for y in f)))
    return r
def init(d):
    s = pd.read_parquet(os.path.join(d, "symbols.parquet")); x = np.concatenate([np.load(f) for f in sorted(glob.glob(os.path.join(d, "e*.npy")))]); x = x[np.argsort(x[:, 0], kind="stable")]
    job.x = {i: x[x[:, 1] == i] for i in range(len(s))}; job.t = (x[0, 0], x[-1, 0]); xemm.STEP = 0.05
if __name__ == "__main__":
    s = pd.read_parquet(os.path.join(d, "symbols.parquet")); todo = [(c, j, g.index[g.venue == "LT"][0], s.venue[j]) for c, g in s.groupby("coin") for j in g.index[g.venue != "LT"]]
    with ProcessPoolExecutor(6, initializer=init, initargs=(d,)) as ex: r = pd.DataFrame([y for z in ex.map(job, todo) for y in z])
    r.to_parquet(os.path.join(d, "xemm_real.parquet")); p = r.groupby(["case", "v", "edge", "half"])[["pnl", "fills", "usd", "w"]].sum(); p["bps"] = p.w / p.usd; p["$"] = p.pnl
    print("pairs", r.groupby(["coin", "v"]).ngroups, "| dollars made in each half (17.5 minutes), fills, average result per fill in bps"); print(p[["$", "fills", "bps"]].unstack("half").round(2).to_string())
    b = r.groupby(["case", "v", "edge", "half"]).pnl.sum().unstack("half"); print("positive in both halves:", b[(b > 0).all(axis=1)].round(2).to_dict("index") or "none")
