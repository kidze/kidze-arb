"""xemm2.run with the two clocks of an archive, and fast enough for whole days. Same rules, same result when both clocks are equal (tests/test_clocks.py).

H   quotes on the hedge exchange: arrival time, bid, ask, bid size, ask size, the exchange's own time
Qa  quotes on the limit-order exchange: arrival time, bid, ask, bid size, ask size          what the bot knows (None: taken from Qx)
Qx  the same quotes on the exchange's own clock, with the arrival time as last column       what really happens to our order
prio: extra fee on every hedge (Hyperliquid sells priority), not paid when closing at the end.
T   trades there: the exchange's own time, price, size, side of the taker, arrival time"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xemm2 as X


def resting(want, g, tol, gap, qlat):
    """As X.resting, on plain lists (about ten times faster)."""
    t, p = [], []; cur = None; nxt = -1e18; lo = hi = 0.0
    for x, u in zip(want.tolist(), g.tolist()):
        if x != x:
            if cur is not None and u >= nxt: t.append(u + qlat); p.append(np.nan); cur = None; nxt = u + gap
        elif u >= nxt and (cur is None or x > hi or x < lo) and (cur is None or abs(x / cur - 1) > tol):
            t.append(u + qlat); p.append(x); cur = x; nxt = u + gap; lo, hi = x * (1 - tol * .999), x * (1 + tol * .999)
    return np.array(t), np.array(p)


def spread(t, p, at):
    """Our price at each moment of a sorted list of moments (nan when there is no order)."""
    n = np.searchsorted(at, t, "left") if len(t) else np.zeros(0, int); return np.repeat(np.concatenate([[np.nan], p]), np.diff(np.concatenate([[0], n, [len(at)]])))


class Day:
    """One coin on one day; everything that does not depend on the setting is worked out once per start moment."""
    def __init__(s, H, Qa, Qx, T, t0, t1, win=600.0, step=0.1):
        s.H, s.Qx, s.t0, s.t1 = H, Qx, t0, t1; s.g = np.arange(t0, t1, step); s.h, s.m = X.last(H[:, 0], H[:, 1:5], s.g), X.last(Qx[:, 5], Qx[:, 1:5], s.g) if Qa is None else X.last(Qa[:, 0], Qa[:, 1:5], s.g); w = int(win / step)
        s.ratio = pd.Series((s.m[:, 0] + s.m[:, 1]) / (s.h[:, 0] + s.h[:, 1])).rolling(w, min_periods=w // 2).median().shift(1).values
        s.T = T[(T[:, 0] >= t0)]; s.before = X.top(Qx, s.T[:, 0]); s.tick = X.step_of(Qx[::max(1, len(Qx) // 300000), :5]); s.lag = float(np.median(H[:, 0] - H[:, 5])) if len(H) else 0.0
        s.q = Qx[np.searchsorted(Qx[:, 0], t0, "left"):]

    def run(s, mfee, hfee, edge, qlat, hlat, tol, gap=0.2, cap=1000.0, deep=5e-4, fit=0.5, mtake=0.0, hown=None, known=None, prio=0.0):
        H, Qx, T, q, g, h, m, tick = s.H, s.Qx, s.T, s.q, s.g, s.h, s.m, s.tick; c = mfee + hfee + prio + edge; end = s.t1 - hlat - 1
        with np.errstate(invalid="ignore"):
            buy, sell = h[:, 0] * s.ratio * (1 - c), h[:, 1] * s.ratio * (1 + c)
            buy, sell = np.floor(np.minimum(buy, m[:, 1] - tick) / tick + 1e-6) * tick, np.ceil(np.maximum(sell, m[:, 0] + tick) / tick - 1e-6) * tick
        bt, bp = resting(buy, g, tol, gap, qlat); st, sp = resting(sell, g, tol, gap, qlat)
        if len(bt): bp = np.where(bp >= X.last(Qx[:, 0], Qx[:, 1:3], bt)[:, 1], np.nan, bp)
        if len(st): sp = np.where(sp <= X.last(Qx[:, 0], Qx[:, 1:3], st)[:, 0], np.nan, sp)
        eps = tick * 1e-3; hits = []
        with np.errstate(invalid="ignore"):
            for d, t, p, col, own in ((1, bt, bp, 2, 0), (-1, st, sp, 1, 1)):
                u = spread(t, p, T[:, 0]); z = d * (u - T[:, 1]); ok = (T[:, 3] == -d) & ((z > eps) | ((z >= -eps) & (d * (u - s.before[:, own]) > eps))); i = np.flatnonzero(ok & (T[:, 0] < end)); hits.append(np.column_stack([T[i, 0], np.zeros(len(i)), i, u[i], T[i, 2], np.full(len(i), d), T[i, 4]]))
                u = spread(t, p, q[:, 0]); i = np.flatnonzero((d * (u - q[:, col]) > eps) & (q[:, 0] < end)); hits.append(np.column_stack([q[i, 0], np.full(len(i), 1 if d > 0 else 2), i, u[i], q[i, col + 2], np.full(len(i), d), q[i, 5]]))
        e = np.concatenate(hits); e = e[np.lexsort((e[:, 2], e[:, 1], e[:, 0]))]; ref = {}
        if len(e):
            if known is not None: e[:, 6] = e[:, 0] + known                     # best case: our own fills are reported at once
            # the hedge: prices visible hlat after we learned of the fill, but never older (on the hedge exchange's own clock) than our order
            k = np.maximum(np.searchsorted(H[:, 0], e[:, 6] + hlat, "right"), np.searchsorted(H[:, 5], e[:, 6] + (hlat - s.lag if hown is None else hown), "right")) - 1
            for d, t, col in ((1, bt, 3), (-1, st, 4)): ref[d] = (np.searchsorted(t, e[:, 0], "right") - 1, X.last(H[:, 0], H[:, 1:5], t - qlat)[:, col - 1] if len(t) else np.zeros(0))
        pos = cash = 0.0; used = {}; out = []; busy = [-9.0, 0, 0.0]
        for i in range(len(e)):
            d, p, a = int(e[i, 5]), e[i, 3], e[i, 0]
            if k[i] < 0: continue
            hp, hs = (H[k[i], 1], H[k[i], 3]) if d > 0 else (H[k[i], 2], H[k[i], 4])
            if not np.isfinite(hp): continue
            o = ref[d][0][i]; key = (d, o); n = min(e[i, 4], cap / p - d * pos, (min(cap / p, fit * ref[d][1][o]) if fit else cap / p) - used.get(key, 0.0))
            if not n * p >= 10: continue
            used[key] = used.get(key, 0.0) + n; pos += d * n; busy = [a, d, (busy[2] if a - busy[0] < 0.5 and busy[1] == d else 0.0) + n]; over = min(n, max(0.0, busy[2] - hs)); hv = n * hp - d * over * hp * deep
            cash += -d * n * p - mfee * n * p + d * hv - (hfee + prio) * hv; out.append((a, d, n * p, cash, pos, p))
        z = np.flatnonzero(np.isfinite(m[:, 0] * h[:, 0])); z = z[-1] if len(z) else 0; mid = cash + (pos * ((m[z, 0] + m[z, 1]) - (h[z, 0] + h[z, 1])) / 2 if pos else 0.0)
        shut = abs(pos) * ((m[z, 1] - m[z, 0]) / 2 + (h[z, 1] - h[z, 0]) / 2 + mtake * (m[z, 0] + m[z, 1]) / 2 + hfee * (h[z, 0] + h[z, 1]) / 2) if pos else 0.0
        return dict(pnl=mid - shut, mid=mid, left=abs(pos) * (m[z, 0] if pos else 0.0), fills=len(out), usd=sum(o[2] for o in out), moves=len(bt) + len(st), log=out, busiest=np.concatenate([bt, st]))
