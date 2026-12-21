"""Leave limit orders on one exchange, hedge every fill at once on Lighter, where taking costs nothing. Real quotes and real trades (recorder_trades.py).

Rules, written 19:00 on 2026-12-20 before the recording was finished:
- Our buy price on exchange M = what Lighter's bid is worth there now (times the usual ratio of the two prices, median of the past 10 minutes), minus the maker
  fee, minus the edge we ask for. Mirror image for our sell price. Prices are refreshed twice a second and take LAT seconds to arrive. Never crosses the book.
- A buy fills only when a real seller trades on M below our price, or at any price while ours is the best bid there. Size = min(ours, the seller's). An ask that
  falls to our price fills us too.
- The hedge is sold on Lighter at its real bid LAT seconds after the fill, whatever it is then.
- At most $1,000 a coin in either direction. What is left at the end is closed at market on both sides, with fees.
First half = look freely, second half = check. Worth more work only if both halves make over $5.50 a day per $10,000 of cash (20% a year).
usage: xemm.py <recording dir> [minutes needed for the ratio, default 10]"""
import glob, os, sys
import numpy as np, pandas as pd
MAKER, TAKER = {"HL": 1.5e-4, "AS": 0.0, "BY": 2.0e-4}, {"HL": 4.5e-4, "AS": 4.0e-4, "BY": 5.5e-4}
CAP, STEP = 1000.0, 0.5


def last(t, x, at):
    """Newest value of x known at each moment."""
    k = np.searchsorted(t, at, "right") - 1; return np.where((k >= 0)[:, None], x[np.maximum(k, 0)], np.nan)


def run_pair(L, Q, T, fee, taker, edge, lat, win, t0, t1, hlat=None, hfee=0.0, full=False):
    """L, Q: quotes (time, bid, ask, bid size, ask size) on Lighter and on M. T: trades on M (time, price, size, side of the taker).
    lat: delay of our own orders on M. hlat: delay of the hedge on Lighter (same as lat if not given). hfee: fee of the hedge.
    full=True also gives the real-money result with what is left valued at the middle prices instead of closed (a bot that keeps running)."""
    hlat = lat if hlat is None else hlat
    g = np.arange(t0, t1, STEP); l, m = last(L[:, 0], L[:, 1:], g), last(Q[:, 0], Q[:, 1:], g)
    ratio = pd.Series((m[:, 0] + m[:, 1]) / (l[:, 0] + l[:, 1])).rolling(int(win * 60 / STEP), min_periods=int(win * 60 / STEP / 2)).median().shift(1).values
    buy, sell = l[:, 0] * ratio * (1 - fee - edge), l[:, 1] * ratio * (1 + fee + edge)
    buy, sell = np.minimum(buy, m[:, 1] * (1 - 1e-5)), np.maximum(sell, m[:, 0] * (1 + 1e-5))                          # post only
    # every moment somebody could fill us: a trade, or a new quote that crosses our price
    ev = np.concatenate([np.column_stack([T, np.zeros(len(T))]), np.column_stack([Q[:, 0], Q[:, 2], Q[:, 4], -np.ones(len(Q)), np.ones(len(Q))]), np.column_stack([Q[:, 0], Q[:, 1], Q[:, 3], np.ones(len(Q)), np.ones(len(Q))])]); ev = ev[(ev[:, 0] >= t0) & (ev[:, 0] < t1 - lat - hlat)]; ev = ev[np.argsort(ev[:, 0], kind="stable")]
    k = np.floor((ev[:, 0] - lat - t0) / STEP).astype(int); ok = k >= 0; ev, k = ev[ok], k[ok]; b, s = buy[k], sell[k]
    before = last(Q[:, 0], Q[:, 1:3], ev[:, 0] - 1e-6); hedge = last(L[:, 0], L[:, 1:3], ev[:, 0] + hlat); isq = ev[:, 4] == 1
    hitb = (ev[:, 3] < 0) & np.isfinite(b) & ((ev[:, 1] < b) | (~isq & (b > before[:, 0]))); hits = (ev[:, 3] > 0) & np.isfinite(s) & ((ev[:, 1] > s) | (~isq & (s < before[:, 1])))
    pos = cash = real = 0.0; used = {}; fills = []
    for i in np.flatnonzero(hitb | hits):
        d = 1 if hitb[i] else -1; p = b[i] if d > 0 else s[i]; h = hedge[i, 0] if d > 0 else hedge[i, 1]
        if not np.isfinite(h): continue
        room = CAP / p - d * pos; key = (d, k[i]); n = min(ev[i, 2], room, CAP / p - used.get(key, 0.0))                    # one order per refresh, not refilled before the next
        if n * p < 10: continue
        used[key] = used.get(key, 0.0) + n; r = ratio[k[i]]; pos += d * n
        cash += -d * n * p - fee * n * p + d * n * h * r - hfee * n * h * r; real += -d * n * p - fee * n * p + d * n * h - hfee * n * h                                                              # Lighter side in M's units at the usual ratio
        fills.append((ev[i, 0], d, n * p, (d * (h * r / p - 1) - fee - hfee) * 1e4))
    if full:
        z = np.flatnonzero(np.isfinite(m[:, 0] * l[:, 0])); real += pos * ((m[z[-1], 0] + m[z[-1], 1]) - (l[z[-1], 0] + l[z[-1], 1])) / 2 if len(z) and pos else 0.0; left = abs(pos) * (m[z[-1], 0] if len(z) else 0.0)
    if pos:                                                                                                              # close what is left at market
        z = len(g) - 1
        while z > 0 and not np.isfinite(m[z, 0] * l[z, 0] * ratio[z]): z -= 1
        pm, pl = (m[z, 0], l[z, 1]) if pos > 0 else (m[z, 1], l[z, 0]); cash += pos * pm - taker * abs(pos) * pm - pos * pl * ratio[z] - hfee * abs(pos) * pl * ratio[z]
    return (cash, fills, real, left) if full else (cash, fills)


if __name__ == "__main__":
    d = sys.argv[1]; win = float(sys.argv[2]) if len(sys.argv) > 2 else 10.0
    s = pd.read_parquet(os.path.join(d, "symbols.parquet")); x = np.concatenate([np.load(f) for f in sorted(glob.glob(os.path.join(d, "e*.npy")))]); x = x[np.argsort(x[:, 0], kind="stable")]
    by = {i: x[x[:, 1] == i] for i in range(len(s))}; t0, t1 = x[0, 0], x[-1, 0]; mid = (t0 + t1) / 2 + win * 30; rows = []
    for coin, g in s.groupby("coin"):
        li = g.index[g.venue == "LT"][0]; L = by[li][:, [0, 3, 4, 5, 6]]
        for j in g.index[g.venue != "LT"]:
            v = s.venue[j]; z = by[j]; Q = z[z[:, 2] == 0][:, [0, 3, 4, 5, 6]]; T = z[z[:, 2] == 1]; T = T[np.abs(T[:, 0] * 1000 - T[:, 6]) < 3000][:, [0, 3, 4, 5]]           # old trades sent on connecting are dropped
            if len(L) < 50 or len(Q) < 50: continue
            for lat in (0.1, 0.3, 1.0):
                for edge in (0.0, 1e-4, 2e-4, 4e-4, 8e-4):
                    for half, (a, b) in (("1st", (t0, mid)), ("2nd", (mid - win * 60, t1))):
                        c, f = run_pair(L, Q, T, MAKER[v], TAKER[v], edge, lat, win, a, b); rows.append(dict(coin=coin, v=v, vol=s.vol[j], lat=lat, edge=edge * 1e4, half=half, pnl=c, fills=len(f), usd=sum(y[2] for y in f), bps=np.average([y[3] for y in f], weights=[y[2] for y in f]) if f else np.nan))
    r = pd.DataFrame(rows); r.to_parquet(os.path.join(d, "xemm.parquet")); hrs = {"1st": (mid - t0 - win * 30) / 3600, "2nd": (t1 - mid + win * 30) / 3600}
    print(f"{(t1 - t0) / 60:.0f} minutes, pairs {r.groupby(['coin', 'v']).ngroups}; hours counted {hrs}"); r["day"] = r.pnl / r.half.map(hrs) * 24
    r["w"] = r.bps * r.usd; p = r.groupby(["v", "lat", "edge", "half"]).agg(day=("day", "sum"), fills=("fills", "sum"), usd=("usd", "sum"), w=("w", "sum")); p["bps"] = p.w / p.usd
    print("dollars a day with up to $1,000 a coin | average result per fill in bps | fills"); print(p.drop(columns=["w", "usd"]).unstack("half").round(1).to_string())
