"""Version 2 on the crash night of 10 October 2025, worst case as in wide_crash.py: Hyperliquid moves at exactly the same moment as Bybit, so every fill is a bad one (the real price ran
through the order before it could be moved). No hedge. The account carries five positions of $2,000 (leverage 1 on $10,000) and has the emergency brake.
usage: wide2_crash.py <folder with <day>_<coin>.npy> '<json list of settings: X, near, far, optional layers>'"""
import glob, json, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wide_ticks as W
SIZE, FEES = 2000.0, 1.5e-4 + 4.5e-4


def one(a):
    f, X, near, far, see, move, wait, slip = a; t, p, q, s = np.load(f).T; name = os.path.basename(f)[:-4]; res = []; d0 = np.floor(t[0] / 86400) * 86400; g = np.arange(d0 + 600, d0 + 86395, 0.1); fair = p[np.maximum(np.searchsorted(t, g - see, "right") - 1, 0)]
    idx = np.flatnonzero(np.append(True, fair[1:] != fair[:-1])); fl = fair[idx].tolist(); at = (g[idx] + move).tolist()
    for d in (1, -1):
        cur, ot, op = np.nan, [], []
        for k in range(len(idx)):
            if cur == cur and X - near <= d * (1 - cur / fl[k]) <= X + far: continue
            cur = fl[k] * (1 - d * X); ot.append(at[k]); op.append(cur)
        ot, op = np.array(ot), np.array(op); k = np.searchsorted(ot, t, "right") - 1; mine = np.where(k >= 0, op[np.maximum(k, 0)], np.nan); hit = np.flatnonzero((s == -d) & (d * (mine - p) > 0)); free = 0.0
        for j in hit.tolist():
            if t[j] < free: continue
            h = p[min(np.searchsorted(t, t[j] + wait + .74), len(p) - 1)]; res.append(dict(coin=name[11:], t=t[j], side=d, pnl=d * (h * (1 - d * slip) / mine[j] - 1) - FEES, out=t[j] + wait + 5, X=X)); free = t[j] + wait + 6
    return res


def account(f, hour, day, known, room=5):
    """Fills that really happen: at most `room` positions (the cash at leverage 1), and the brake."""
    openp, keep, done, stop = [], [], [], 0.0
    for r in f.sort_values("t").itertuples():
        t = r.t; openp = [x for x in openp if x > t]; seen = [(a, u) for a, u in done if a <= t]; midnight = np.floor(t / 86400) * 86400
        if hour and t >= stop and sum(u for a, u in seen if a > max(t - 3600, stop)) < -hour: stop = max(a for a, u in seen) + 3600
        if day and sum(u for a, u in seen if a >= midnight) < -day: stop = midnight + 86400
        ok = len(openp) < room and t >= stop; keep.append(ok)
        if ok: openp.append(r.out); done.append((t + known, r.dollars)); done = done[-4000:]
    return f.sort_values("t")[keep]


if __name__ == "__main__":
    fs = sorted(glob.glob(os.path.join(sys.argv[1], "*.npy"))); S = json.loads(sys.argv[2]); print(len(fs), "coins, 10 October 2025, no hedge, $2,000 an order, cash for five positions")
    with ProcessPoolExecutor(8, initializer=W.low) as ex:
        for s in S:
            print("\n" + json.dumps(s))
            for nm, o in (("as planned: orders follow after 0.5 s, out after 1 s", (.1, .5, 1.0, 1e-3)), ("slow: 1 s and 3 s, slippage 0.3%", (.1, 1.0, 3.0, 3e-3)), ("very slow: 2 s and 5 s, slippage 0.5%", (.1, 2.0, 5.0, 5e-3)), ("exchange nearly down: 5 s and 10 s, slippage 1%", (.1, 5.0, 10.0, 1e-2))):
                layers = [{}] + [l for l in s.get("layers", [])[1:]]; f = pd.DataFrame([y for l in layers for z in ex.map(one, [(x, l.get("X", s["X"]), l.get("near", s["near"]), l.get("far", s["far"]), *o) for x in fs]) for y in z])
                if not len(f): print(f"  {nm:52s} no bad fill"); continue
                f["dollars"] = f.pnl * SIZE; out = [f"  {nm:52s} bad fills {len(f):5d}, median {f.pnl.median():+.1%}, worst single ${f.dollars.min():6.0f} |"]
                for bn, (h, dy) in (("no brake", (None, None)), ("brake $200/hour, $500/day", (200, 500))):
                    z = account(f, h, dy, o[2] + 4); c = z.dollars.cumsum(); out.append(f"{bn}: fills {len(z):4d}, result ${z.dollars.sum():8.0f}, lowest ${min(0, c.min()):8.0f} |")
                print(" ".join(out))
