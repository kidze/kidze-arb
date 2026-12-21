"""Run xemm2 over a recording. usage: xemm2_run.py <recording dir> <limit-order exchange> <hedge exchange> "<dict of lists>" [parts]
Each part of the recording starts flat. Prints dollars (open rest valued at the middle prices) per part."""
import itertools, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xemm2 as X


def init(d, lo, hi, marks=None):
    global S, M, TT, MARKS; S, M, TT = X.load(d, lo, hi); MARKS = marks
    if os.name == "nt":
        import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)


def job(a):
    coin, i, j, f, grid, parts, v, h, win = a; (Q, T), (H, _) = M[i], M[j]; t0, t1 = TT; F = M[f][0] if f is not None else None; r = []
    if len(Q) < 50 or len(H) < 50: return r
    cut = np.linspace(t0 + win / 2, t1, parts + 1); tick = X.step_of(Q)
    for c in grid:
        k = dict(c); use = k.pop("ref", False); re = k.pop("refedge", None)
        if use and (F is None or len(F) < 50): continue
        hf = k.pop("hfee", X.TAKER[h]); mf = k.pop("mfee", X.MAKER[v]); mt = k.pop("mtake", X.TAKER[v])
        for p in range(parts):
            # the bot could have looked at the clock at any moment, so every result is the average over several start moments
            z = [X.run(H, Q, T, mf, hf, t0=cut[p] - win / 2 + o, t1=cut[p + 1], win=win, ref=F if use else None, refedge=re if use else None, tick=tick, mtake=mt, marks=MARKS or [(cut[p] + cut[p + 1]) / 2], **k) for o in PHASES]
            r.append(dict(coin=coin, part=p, **c, **{q: float(np.mean([y[q] for y in z])) for q in ("pnl", "mid", "left", "fills", "usd", "moves")}, **{f"mark{n}": float(np.mean([y["marks"][n] for y in z])) for n in range(len(z[0]["marks"]))}))
    return r


PHASES, MARKS = (0.0, 0.033, 0.067), None


def sweep(d, v, h, axes, parts=2, win=600.0, lo=None, hi=None, coins=None, workers=8, ref="BY"):
    s = pd.read_parquet(os.path.join(d, "symbols.parquet")); grid = [dict(zip(axes, x)) for x in itertools.product(*axes.values())]; todo = []
    for coin, g in s.groupby("coin"):
        a, b, f = (g.index[g.venue == q] for q in (v, h, ref))
        if len(a) and len(b) and (coins is None or coin in coins): todo.append((coin, a[0], b[0], f[0] if len(f) else None, grid, parts, v, h, win))
    with ProcessPoolExecutor(workers, initializer=init, initargs=(d, lo, hi)) as ex: return pd.DataFrame([y for z in ex.map(job, todo) for y in z])


def table(r, axes):
    k = [a for a in axes if r[a].nunique() > 1] or [next(iter(axes))]; p = r.groupby(k + ["part"], dropna=False)[["pnl", "left", "fills", "usd", "moves"]].sum().unstack("part"); t = p.pnl.round(2).add_prefix("$ part "); t["$ all"] = p.pnl.sum(1).round(2); t["fills"] = p.fills.sum(1); t["$ traded"] = p.usd.sum(1).round(0); t["bps"] = (t["$ all"] / t["$ traded"] * 1e4).round(2); t["$ open"] = p.left.mean(1).round(0); t["order moves"] = p.moves.sum(1); return t


if __name__ == "__main__":
    d, v, h = sys.argv[1:4]; axes = eval(sys.argv[4]); parts = int(sys.argv[5]) if len(sys.argv) > 5 else 2
    r = sweep(d, v, h, axes, parts); print(f"limit orders on {v}, hedge on {h}, coins {r.coin.nunique()}"); print(table(r, axes).to_string())
