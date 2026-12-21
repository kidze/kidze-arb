"""Worst case for the far orders: the crash of 10 October 2025, as if Hyperliquid had moved at exactly the same moment as Bybit and no order was ever hit by a harmless spike.
Every fill is then a bad one: the real price ran more than 3% before the order could be moved. Uses Bybit's public trades for both exchanges.
Also tests an emergency brake, which is applied to the ordinary days too, to see what it costs there.
usage: wide_crash.py <folder with <day>_<coin>.npy: time, price, size, side of the aggressor> [folder with fills_2025_hard.parquet and fills_2026.parquet]"""
import glob, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wide_ticks as W


def one(a):
    """Fills of one coin: order price from the trade SEE + MOVE seconds ago (kept within M), hedge at the first trade HEDGE seconds after the fill; the way out costs nothing extra because both prices are the same."""
    f, X, M, see, move, hedge, slip, alone = a; t, p, q, s = np.load(f).T; name = os.path.basename(f)[:-4]; res = []; d0 = np.floor(t[0] / 86400) * 86400; g = np.arange(d0 + 600, d0 + 86395, 0.1); fair = p[np.maximum(np.searchsorted(t, g - see, "right") - 1, 0)]
    # alone: no hedge, sold on Hyperliquid itself 0.74 s after the decision
    for d in (1, -1):
        w = (fair * (1 - d * X)).tolist(); cur, ot, op = np.nan, [], []
        for i in np.flatnonzero(np.append(True, fair[1:] != fair[:-1])).tolist():
            if not abs(w[i] / cur - 1) <= M: cur = w[i]; ot.append(g[i] + move); op.append(cur)
        ot, op = np.array(ot), np.array(op); k = np.searchsorted(ot, t, "right") - 1; mine = np.where(k >= 0, op[np.maximum(k, 0)], np.nan); hit = np.flatnonzero((s == -d) & (d * (mine - p) > 0)); free = 0.0
        for j in hit.tolist():
            if t[j] < free: continue
            h = p[min(np.searchsorted(t, t[j] + hedge + .74 * alone), len(p) - 1)]; pnl = d * (h * (1 - d * slip) / mine[j] - 1) - (W.BASE["fm"] + W.BASE["ft"] if alone else 2 * slip + W.BASE["fm"] + W.BASE["ft"] + 2 * W.BASE["fh"]); res.append(dict(coin=name[11:], t=t[j], side=d, pnl=pnl, out=t[j] + hedge + 5)); free = t[j] + hedge + 6
    return res


def brake(f, hour=None, day=None, known=5.0):
    """Fills that really happen with at most seven positions and the brake: all orders away for an hour when the last hour lost more than `hour` dollars, until midnight UTC when the day lost
    more than `day` dollars. A result counts as known `known` seconds after the fill."""
    openp, keep, done, stop = [], [], [], 0.0
    for r in f.sort_values("t").itertuples():
        t = r.t; openp = [x for x in openp if x > t]; seen = [(a, u) for a, u in done if a <= t]; midnight = np.floor(t / 86400) * 86400
        if hour and t >= stop and sum(u for a, u in seen if a > max(t - 3600, stop)) < -hour: stop = max(a for a, u in seen) + 3600
        if day and sum(u for a, u in seen if a >= midnight) < -day: stop = midnight + 86400
        ok = len(openp) < W.MAXPOS and t >= stop; keep.append(ok)
        if ok: openp.append(r.out); done.append((t + known, r.dollars)); done = done[-4000:]
    return f.sort_values("t")[keep]


if __name__ == "__main__":
    fs = sorted(glob.glob(os.path.join(sys.argv[1], "*.npy"))); print(len(fs), "coins, 10 October 2025, $2,000 an order, at most 7 at a time")
    with ProcessPoolExecutor(6, initializer=W.low) as ex:
        for alone in (0, 1):
          print("\nWITHOUT A HEDGE, in and out on Hyperliquid alone" if alone else "\nWITH THE HEDGE ON BYBIT")
          for nm, o in (("as planned: orders follow after 0.5 s, hedge after 1 s", (.1, .5, 1.0, 1e-3)), ("slow: 1 s and 3 s, slippage 0.3%", (.1, 1.0, 3.0, 3e-3)), ("very slow: 2 s and 5 s, slippage 0.5%", (.1, 2.0, 5.0, 5e-3)), ("exchanges nearly down: 5 s and 10 s, slippage 1%", (.1, 5.0, 10.0, 1e-2))):
              f = pd.DataFrame([y for z in ex.map(one, [(x, .03, .005, *o, alone) for x in fs]) for y in z])
              if not len(f): print(f"{nm:55s} no bad fill"); continue
              f["dollars"] = f.pnl * W.SIZE; print(f"{nm}: {len(f)} bad fills, median {f.pnl.median():+.1%}, worst single ${f.dollars.min():.0f}")
              for bn, (h, dy) in (("no brake", (None, None)), ("$200 in an hour", (200, None)), ("$200 in an hour, $500 in a day", (200, 500)), ("$100 in an hour, $300 in a day", (100, 300))):
                  z = brake(f, h, dy, o[2] + 4); c = z.dollars.cumsum(); print(f"     {bn:32s} fills {len(z):4d}, result ${z.dollars.sum():8.0f}, lowest point ${min(0, c.min()):8.0f}")
    if len(sys.argv) > 2:
        for y, n in (("2025", "fills_2025_hard"), ("2026", "fills_2026")):
            f = pd.read_parquet(os.path.join(sys.argv[2], n + ".parquet")); f["dollars"] = f.pnl * f.usd; print(f"ordinary days {y}:", " | ".join(f"{bn} ${brake(f, h, dy).dollars.sum():.0f} ({len(brake(f, h, dy))} fills)" for bn, (h, dy) in (("no brake", (None, None)), ("$200/$500", (200, 500)), ("$100/$300", (100, 300)))), "| most fills within a minute:", max(int(((f.t >= t) & (f.t < t + 60)).sum()) for t in f.t))
