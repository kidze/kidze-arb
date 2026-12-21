"""Limit orders on one exchange, every fill hedged at once with a market order on another. Closer to a real bot than xemm.py:

- Our order moves only when the price we want has moved by more than TOL, and at most every GAP seconds (exchanges limit how often orders may change).
- A new or moved order counts only QLAT seconds after the decision. Until then the old one is still there and can be hit.
- The hedge is sent when we see the fill and trades HLAT seconds later at the real price then. What does not fit in the size shown there pays DEEP more.
- Post only: an order that would cross the book when it arrives is refused and is missing until the next move.
- Orders sit on the exchange's real price steps. Fills need a real trade through our price, or at our price when nobody else was there during the last
  second, or a quote that crosses us.
- Fees on both sides. Result in real dollars: cash in and out on both exchanges. What is open at the end is closed at market (pnl), or valued at the
  middle prices (mid), which flatters.
- Up to CAP dollars a coin in either direction."""
import glob, os
import numpy as np, pandas as pd
MAKER = {"HL": 1.5e-4, "AS": 0.0, "BY": 2.0e-4, "LT": 0.0}; TAKER = {"HL": 4.5e-4, "AS": 4.0e-4, "BY": 5.5e-4, "LT": 0.0}


def last(t, x, at):
    """Newest value of x known at each moment."""
    k = np.searchsorted(t, at, "right") - 1; return np.where((k >= 0)[:, None], x[np.maximum(k, 0)], np.nan)


def resting(want, g, tol, gap, qlat):
    """Turn the price we want on a time grid into the orders that are really there: (time it starts to count, price)."""
    out_t, out_p = [], []; cur = np.nan; nxt = -1e18; w = want; n = len(w); i = 0
    while i < n:
        x = w[i]
        if g[i] >= nxt and ((np.isfinite(x) != np.isfinite(cur)) or (np.isfinite(x) and abs(x / cur - 1) > tol)):
            out_t.append(g[i] + qlat); out_p.append(x); cur = x; nxt = g[i] + gap
        i += 1
    return np.array(out_t), np.array(out_p)


CACHE = {}


def prices(H, Q, t0, t1, step, win):
    """Both books on the time grid and the usual ratio of their middle prices. Kept for the next setting, because it is slow."""
    key = (H.ctypes.data, len(H), Q.ctypes.data, len(Q), t0, t1, step, win)
    if key not in CACHE:
        if len(CACHE) > 12: CACHE.clear()
        g = np.arange(t0, t1, step); h, m = last(H[:, 0], H[:, 1:], g), last(Q[:, 0], Q[:, 1:], g); w = int(win / step)
        CACHE[key] = g, h, m, pd.Series((m[:, 0] + m[:, 1]) / (h[:, 0] + h[:, 1])).rolling(w, min_periods=w // 2).median().shift(1).values, H, Q
    return CACHE[key][:4]


def run(H, Q, T, mfee, hfee, edge, qlat, hlat, t0, t1, win=600.0, step=0.1, tol=0.5e-4, gap=0.2, cap=1000.0, deep=5e-4, ref=None, refedge=None, fit=0.0, tick=0.0, mtake=0.0, marks=None):
    """H: quotes on the hedge exchange, Q: quotes and T: trades on the exchange with our limit orders.
    fit: if above 0, our order is never bigger than this many times the size shown on the hedge exchange when we placed it.
    tick: price step of the limit-order exchange. mtake: its fee for market orders (closing at the end). marks: moments at which the result so far is wanted.
    ref: optional quotes (time, bid, ask) of a third, faster exchange; our order also keeps `refedge` from its fair price."""
    g, h, m, ratio = prices(H, Q, t0, t1, step, win)
    c = mfee + hfee + edge; buy, sell = h[:, 0] * ratio * (1 - c), h[:, 1] * ratio * (1 + c)
    if ref is not None:
        _, f, _, rr = prices(ref, Q, t0, t1, step, win); fair = (f[:, 0] + f[:, 1]) / 2 * rr
        buy, sell = np.fmin(buy, fair * (1 - refedge)), np.fmax(sell, fair * (1 + refedge)); buy[~np.isfinite(fair)] = np.nan; sell[~np.isfinite(fair)] = np.nan
    if tick:
        with np.errstate(invalid="ignore"): buy, sell = np.floor(np.minimum(buy, m[:, 1] - tick) / tick + 1e-6) * tick, np.ceil(np.maximum(sell, m[:, 0] + tick) / tick - 1e-6) * tick
    else: buy, sell = np.minimum(buy, m[:, 1] * (1 - 1e-5)), np.maximum(sell, m[:, 0] * (1 + 1e-5))
    bt, bp = resting(buy, g, tol, gap, qlat); st, sp = resting(sell, g, tol, gap, qlat)
    if len(bt): bp = np.where(bp >= last(Q[:, 0], Q[:, 1:3], bt)[:, 1], np.nan, bp)
    if len(st): sp = np.where(sp <= last(Q[:, 0], Q[:, 1:3], st)[:, 0], np.nan, sp)
    ev = np.concatenate([np.column_stack([T, np.zeros(len(T))]), np.column_stack([Q[:, 0], Q[:, 2], Q[:, 4], -np.ones(len(Q)), np.ones(len(Q))]), np.column_stack([Q[:, 0], Q[:, 1], Q[:, 3], np.ones(len(Q)), np.ones(len(Q))])])
    ev = ev[(ev[:, 0] >= t0) & (ev[:, 0] < t1 - hlat - 1)]; ev = ev[np.argsort(ev[:, 0], kind="stable")]
    kb, ks = np.searchsorted(bt, ev[:, 0], "right") - 1, np.searchsorted(st, ev[:, 0], "right") - 1
    b = np.where(kb >= 0, bp[np.maximum(kb, 0)], np.nan) if len(bp) else np.full(len(ev), np.nan); s = np.where(ks >= 0, sp[np.maximum(ks, 0)], np.nan) if len(sp) else np.full(len(ev), np.nan)
    before = top(Q, ev[:, 0]); eps = tick * 1e-3; hq = last(H[:, 0], H[:, 1:], ev[:, 0] + hlat); isq = ev[:, 4] == 1
    hb = (ev[:, 3] < 0) & np.isfinite(b) & ((ev[:, 1] < b - eps) | (~isq & (ev[:, 1] <= b + eps) & (b > before[:, 0] + eps))); hs = (ev[:, 3] > 0) & np.isfinite(s) & ((ev[:, 1] > s + eps) | (~isq & (ev[:, 1] >= s - eps) & (s < before[:, 1] - eps)))
    if fit:
        hb0, hs0 = last(H[:, 0], H[:, 1:], bt - qlat) if len(bt) else None, last(H[:, 0], H[:, 1:], st - qlat) if len(st) else None
    pos = cash = 0.0; used = {}; out = []; busy = [-9.0, 0, 0.0]
    for i in np.flatnonzero(hb | hs):
        d = 1 if hb[i] else -1; p = b[i] if d > 0 else s[i]; hp, hs_ = (hq[i, 0], hq[i, 2]) if d > 0 else (hq[i, 1], hq[i, 3])
        if not np.isfinite(hp): continue
        key = (d, kb[i] if d > 0 else ks[i]); n = min(ev[i, 2], cap / p - d * pos, (min(cap / p, fit * (hb0[kb[i], 2] if d > 0 else hs0[ks[i], 3])) if fit else cap / p) - used.get(key, 0.0))
        if n * p < 10: continue
        used[key] = used.get(key, 0.0) + n; pos += d * n; busy = [ev[i, 0], d, (busy[2] if ev[i, 0] - busy[0] < 0.5 and busy[1] == d else 0.0) + n]; over = min(n, max(0.0, busy[2] - hs_)); hv = n * hp - d * over * hp * deep
        cash += -d * n * p - mfee * n * p + d * hv - hfee * hv; out.append((ev[i, 0], d, n * p, cash, pos))
    z = np.flatnonzero(np.isfinite(m[:, 0] * h[:, 0])); z = z[-1] if len(z) else 0; val = lambda q, k: q * ((m[k, 0] + m[k, 1]) - (h[k, 0] + h[k, 1])) / 2 if q else 0.0
    mid = cash + val(pos, z); shut = 0.0
    if pos: shut = abs(pos) * ((m[z, 1] - m[z, 0]) / 2 + (h[z, 1] - h[z, 0]) / 2 + mtake * (m[z, 0] + m[z, 1]) / 2 + hfee * (h[z, 0] + h[z, 1]) / 2)
    r = dict(pnl=mid - shut, mid=mid, left=abs(pos) * (m[z, 0] if pos else 0.0), fills=len(out), usd=sum(o[2] for o in out), moves=len(bt) + len(st), log=out)
    if marks is not None:                                                  # middle-price value of the account at given moments
        tt = np.array([o[0] for o in out]); ok = np.flatnonzero(np.isfinite(m[:, 0] * h[:, 0])); r["marks"] = []
        for x in marks:
            k, u = np.searchsorted(tt, x, "right") - 1, np.searchsorted(g[ok], x, "right") - 1; r["marks"].append(0.0 if k < 0 or u < 0 else out[k][3] + val(out[k][4], ok[u]))
    return r


def top(Q, at, back=1.0):
    """Highest bid and lowest ask on the limit-order exchange during the last second. The quote change caused by a trade can be reported just before the trade."""
    k1 = np.searchsorted(Q[:, 0], at - 1e-6, "right"); k0 = np.maximum(np.searchsorted(Q[:, 0], at - back, "right") - 1, 0); hi, lo = np.full(len(at), np.nan), np.full(len(at), np.nan)
    ok = k1 > k0; n = len(Q); b, a = np.append(np.where(np.isfinite(Q[:, 1]), Q[:, 1], -np.inf), -np.inf), np.append(np.where(np.isfinite(Q[:, 2]), Q[:, 2], np.inf), np.inf)
    if ok.any():
        ix = np.column_stack([k0[ok], np.minimum(k1[ok], n)]).ravel(); hi[ok], lo[ok] = np.maximum.reduceat(b, ix)[::2], np.minimum.reduceat(a, ix)[::2]
    return np.column_stack([np.where(np.isfinite(hi), hi, np.nan), np.where(np.isfinite(lo), lo, np.nan)])


def step_of(Q):
    """The price step of a market: the smallest difference between two prices seen."""
    u = np.unique(np.round(Q[:, 1:3][np.isfinite(Q[:, 1:3])], 10)); d = np.diff(u); d = d[d > u[-1] * 1e-9] if len(u) > 1 else d; return float(d.min()) if len(d) else 0.0


def unqueue(x, s):
    """When the market explodes, messages wait in line here and get too late a time. Trades carry the exchange's own time, so the extra wait is known on
    each connection at every moment. Take it off again. What stays is the normal delay of each exchange. Gives the normal delay per market (ms)."""
    per = {"HL": 10 ** 6, "AS": 60, "BY": 80, "LT": 40}; base = np.full(len(s), np.nan); n = {v: 0 for v in per}; conn = np.empty(len(s), int); names = {}
    for i, v in enumerate(s.venue): conn[i] = names.setdefault((v, n[v] // per[v]), len(names)); n[v] += 1
    c = conn[x[:, 1].astype(int)]
    for (v, _), k in names.items():
        r = np.flatnonzero(c == k); z = x[r]; tr = np.flatnonzero((z[:, 2] == 1) & (z[:, 0] > x[0, 0] + 5)); lag = z[tr, 0] * 1000 - z[tr, 6]
        if len(lag) < 50: continue
        ok = np.abs(lag - np.median(lag)) < 15000; tr, lag = tr[ok], lag[ok]; base[conn == k] = np.percentile(lag, 20)
        # only the past is used: the normal delay is the lowest of the 10-second levels of the last 10 minutes, the wait now is that of the last trade
        ten = np.floor(z[tr, 0] / 10).astype("i8"); lv = pd.Series(lag).groupby(ten).quantile(.2); lv = lv.reindex(range(lv.index[0], lv.index[-1] + 1)); b = lv.rolling(60, min_periods=1).min().shift(1).reindex(ten).values
        sm = lag - b; sm = np.where(np.isfinite(sm) & (sm >= 30), sm, 0.0)
        at = np.searchsorted(tr, np.arange(len(z)), "right") - 1; extra = np.where(at >= 0, sm[np.maximum(at, 0)], 0.0)
        x[r, 0] = np.maximum.accumulate(z[:, 0] - extra / 1000)
    return base


def load(d, lo=None, hi=None):
    """Quotes and trades per market, between lo and hi (seconds of local time)."""
    s = pd.read_parquet(os.path.join(d, "symbols.parquet")); x = []
    for f in sorted(glob.glob(os.path.join(d, "e*.npy"))):
        z = np.load(f)
        if len(z) and (lo is None or (z[-1, 0] >= lo and z[0, 0] < hi)): x.append(z if lo is None else z[(z[:, 0] >= lo) & (z[:, 0] < hi)])
    x = np.concatenate(x); x = x[np.argsort(x[:, 0], kind="stable")]; base = unqueue(x, s); T0, T1 = x[:, 0].min(), x[:, 0].max()
    x = x[np.argsort(x[:, 0], kind="stable")]; x = x[np.argsort(x[:, 1], kind="stable")]; cut = np.searchsorted(x[:, 1], np.arange(len(s) + 1)); M = {}
    for i in range(len(s)):
        z = x[cut[i]:cut[i + 1]]; T = z[z[:, 2] == 1]; b = base[i] if np.isfinite(base[i]) else -1000.0; T = T[np.abs(T[:, 0] * 1000 - T[:, 6] - b) < 2000]          # old trades sent on connecting are dropped
        M[i] = (z[z[:, 2] == 0][:, [0, 3, 4, 5, 6]], T[:, [0, 3, 4, 5]])
    return s, M, (T0, T1)
