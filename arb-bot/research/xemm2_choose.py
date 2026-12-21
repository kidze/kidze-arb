"""Choose one setting for "limit order here, hedge there" by the rule in SPEC-limit-hedge.md.
usage: xemm2_choose.py <recording 1>                      work through recording 1 and keep the result
       xemm2_choose.py <recording 1> <recording 2> <seconds of recording 2 that may be used for choosing>"""
import itertools, json, os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xemm2_run as R
NOREF, BYREF = [None], [None, 6e-4, 12e-4]
# Limit-order exchange, hedge exchange, fees, delays, may Bybit warn. Best case for a private person: a rented server next to the exchanges.
# Delays in seconds on the clock of the recording, so each includes how much later that exchange's data arrives than Bybit's (LT 0.02, AS 0.11, HL 0.29).
# HL: 0.38 for a post-only order until its result is seen, 0.2 for a market order. LT free account: market orders wait 0.3, paid 0.14 (exchange documents, 2026-12-20).
DIRS = {"HL > LT free": ("HL", "LT", dict(mfee=1.5e-4, hfee=0.0, qlat=0.38, hlat=0.34), BYREF), "HL > LT paid": ("HL", "LT", dict(mfee=1.5e-4, hfee=2.8e-4, qlat=0.38, hlat=0.18), BYREF),
        "AS > LT free": ("AS", "LT", dict(mfee=0.0, hfee=0.0, qlat=0.13, hlat=0.34), BYREF), "AS > LT paid": ("AS", "LT", dict(mfee=0.0, hfee=2.8e-4, qlat=0.13, hlat=0.18), BYREF),
        "BY > LT free": ("BY", "LT", dict(mfee=2e-4, hfee=0.0, qlat=0.03, hlat=0.34), NOREF),
        "LT paid > BY": ("LT", "BY", dict(mfee=0.4e-4, mtake=2.8e-4, hfee=5.5e-4, qlat=0.04, hlat=0.03), NOREF), "LT paid > AS": ("LT", "AS", dict(mfee=0.4e-4, mtake=2.8e-4, hfee=4e-4, qlat=0.04, hlat=0.13), BYREF),
        "LT paid > HL": ("LT", "HL", dict(mfee=0.4e-4, mtake=2.8e-4, hfee=4.5e-4, qlat=0.04, hlat=0.20), BYREF),
        "HL > BY": ("HL", "BY", dict(mfee=1.5e-4, hfee=5.5e-4, qlat=0.38, hlat=0.03), NOREF), "AS > BY": ("AS", "BY", dict(mfee=0.0, hfee=5.5e-4, qlat=0.13, hlat=0.03), NOREF)}
EDGE, TOL = [2e-4, 4e-4, 8e-4, 16e-4, 24e-4], [2e-4, 5e-4, 10e-4]
PAY = {"HL", "LT"}                                                             # these two allow about 1 order move per dollar traded, more cost $0.0005 each


def net(r, v):
    """Sum over coins. net = closed at market at the end and after paying for order moves (the allowance is shared by all coins)."""
    k = ["part", "edge", "tol", "warn"]; m = [c for c in r if c.startswith("mark")]; g = r.groupby(k, dropna=False)[["pnl", "mid", "fills", "usd", "moves", "left"] + m].sum().reset_index()
    g["extra"] = 0.0005 * (g.moves - g.usd).clip(lower=0) if v in PAY else 0.0; g["net"] = g.pnl - g.extra; return g


def many(d, names, lo=None, hi=None, parts=1, edges=EDGE, tols=TOL, workers=12, extra=None, win=600.0, warns=None, marks=None):
    """Every pair, setting and coin in one go (the recording is loaded once per worker)."""
    s = pd.read_parquet(os.path.join(d, "symbols.parquet")); todo, tag = [], []
    for name in names:
        v, h, fix, refs = DIRS[name]
        for w in (refs if warns is None else warns):
            ax = dict(gap=[0.2], fit=[0.5], edge=edges, tol=tols, **{k: [x + (extra or {}).get(k, 0.0)] for k, x in fix.items()}, **(dict(ref=[True], refedge=[w]) if w else {})); grid = [dict(zip(ax, x)) for x in itertools.product(*ax.values())]
            for coin, g in s.groupby("coin"):
                a, b, f = (g.index[g.venue == q] for q in (v, h, "BY"))
                if len(a) and len(b): todo.append((coin, a[0], b[0], f[0] if len(f) else None, grid, parts, v, h, win)); tag.append((name, w or 0.0))
    with R.ProcessPoolExecutor(workers, initializer=R.init, initargs=(d, lo, hi, marks)) as ex: res = list(ex.map(R.job, todo, chunksize=2))
    return pd.DataFrame([dict(dir=t[0], warn=t[1], **r) for t, z in zip(tag, res) for r in z])


if __name__ == "__main__":
    W8 = int(os.environ.get("ARB_WORKERS", 12)); keep = os.path.join(sys.argv[1], "choose1.parquet")
    if len(sys.argv) == 2:
        g = many(sys.argv[1], [n for n, q in DIRS.items() if q[0] != "LT"], workers=W8); pd.concat([net(x, DIRS[n][0]).assign(dir=n) for n, x in g.groupby("dir")]).to_parquet(keep); print("recording 1 done", time.strftime("%H:%M:%S")); sys.exit()
    d1, d2, secs = sys.argv[1], sys.argv[2], float(sys.argv[3]); import glob
    t0 = np.load(sorted(glob.glob(os.path.join(d2, "e*.npy")))[0])[0, 0]; rows = []; K1 = pd.read_parquet(keep); A = many(d2, list(DIRS), lo=t0, hi=t0 + secs, workers=W8)
    H = {1: 1800 / 3600, 2: (secs - 300) / 3600}; out = []
    for name, (v, h, fix, refs) in DIRS.items():
        a = [net(A[A["dir"] == name], v).assign(rec=2)] + ([K1[K1["dir"] == name].assign(rec=1)] if v != "LT" else [])          # recording 1 has no Lighter trades
        g = pd.concat(a); g["dir"] = name; g["ok"] = (g.net > 0) & (g.mark0 - g.extra / 2 > 0) & (g.mid - g.mark0 - g.extra / 2 > 0); rows.append(g)      # every half has to make money too
    g = pd.concat(rows); g.to_parquet(os.path.join(d2, "choose.parquet")); k = ["dir", "edge", "tol", "warn"]; N = g.groupby(k).agg(net=("net", "sum"), mid=("mid", "sum"), extra=("extra", "sum"), fills=("fills", "sum"), usd=("usd", "sum"), left=("left", "mean"), ok=("ok", "all"), n=("rec", "size"))
    N["hours"] = [H[2] + (H[1] if DIRS[q[0]][0] != "LT" else 0.0) for q in N.index]; N["day"] = N.net / N.hours * 24
    for name in DIRS:
        q = N.loc[name]; b = q.net.idxmax(); print(f"{name:13s} settings {len(q)} | make money {int((q.net > 0).sum()):2d}, in every part {int(q.ok.sum()):2d} | median $ {q.net.median():8.2f} | best $ {q.net.max():6.2f} with edge/move/warning {tuple(round(x * 1e4) for x in b)} bp, {q.fills[b]:.0f} fills, $ {q.usd[b]:,.0f} traded, $ {q.mid[b]:.2f} at middle prices")
    W = {n: [x or 0.0 for x in DIRS[n][3]] for n in DIRS}; best = []
    for (n, e, t, w), q in N.iterrows():
        step = lambda L, x: [L[j] for j in (L.index(x) - 1, L.index(x) + 1) if 0 <= j < len(L)]
        near = [(n, a, t, w) for a in step(EDGE, e)] + [(n, e, a, w) for a in step(TOL, t)] + [(n, e, t, a) for a in step(W[n], w)]
        if q.ok and q.fills >= 10: best.append(dict(dir=n, edge=e * 1e4, tol=t * 1e4, warn=w * 1e4, day=q.day, fills=q.fills, traded=round(q.usd), near=np.mean([q.day] + [N.loc[x].day for x in near])))
    b = pd.DataFrame(best); print("\nqualify (money in every part after closing at market and paying for order moves, at least 10 fills):", len(b), "of", len(N))
    if len(b): print(b.sort_values("near", ascending=False).head(12).round(2).to_string(index=False))
