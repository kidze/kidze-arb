"""Cross-exchange funding arbitrage, simulated as one account spread over several venues.

A position is the same number of coins long on venue a and short on venue b. It earns the funding difference
and the change in the price gap, and pays fees and slippage on all four fills. Every venue holds its own cash:
profits on one venue do not protect a losing leg on another until money has been moved (one bar later).

Decisions at t use only data up to t. Fills are at Close[t] plus measured costs. The first funding received
is the one settled after t."""
import dataclasses, os, pathlib
import numpy as np, pandas as pd

DATA = pathlib.Path(os.environ.get("ARB_DATA") or os.path.join(os.environ["TEMP"], "claude-scratch", "arb", "data"))
VEN = ["LT", "HL", "AS", "BY", "BN"]
FEE = np.array([0.0, 4.5, 4.0, 5.5, 5.0]) / 1e4              # taker fee per fill, entry tier of each venue
YR = 6 * 365.0                                           # 4h bars per year


@dataclasses.dataclass
class Cfg:
    venues: tuple = (0, 1, 2, 3, 4)
    look: int = 18            # bars of past funding used to judge a spread (18 = 3 days)
    fast: int = 6             # shorter window that must agree (6 = 1 day)
    enter: float = 0.40       # smallest yearly funding spread worth opening
    exit: float = 0.08        # close when the fast window falls under this
    hold: float = 7.0         # days a spread is assumed to last when comparing it with its cost
    mult: float = 1.5         # expected funding over `hold` must beat the round-trip cost by this factor
    k: int = 8                # most positions at once
    lev: float = 1.0          # notional of ONE side of the whole book / total equity when all k slots are full
    floor: float = 2e6        # dollars of daily volume needed on both venues
    maxfrac: float = 0.002    # one leg may not exceed this share of daily volume
    delta: float = 0.6        # cap on |net exposure| per venue / total equity
    maxgap: float = 0.03      # do not open when the two prices differ by more than this
    pastgap: float = 0.05     # ... or when they differed by more than this at any close of the past `gapbars`
    gapbars: int = 90         # 15 days
    maxspread: float = 10.0   # ignore spreads above this yearly rate (squeezes: no size, no borrow, caps)
    stop: float = 9e9         # stop order resting on each exchange: a leg that moved this far against us is closed inside the bar, then the other leg
    stopslip: float = 0.01    # extra loss per leg on such an exit (fast market), on top of normal costs
    cool: int = 6             # bars before that coin may be traded again
    trim: float = 9e9         # when a leg has grown to this multiple of its opening dollars, cut both legs back to the opening dollars
    cost: float = 1.0         # multiplier on slippage
    feemult: float = 1.0
    plan: float = 1.0         # multiplier on slippage the bot EXPECTS when it decides. The doubled-cost test raises `cost` only: same decisions, dearer fills
    late: int = 0             # every order (open, close, cut-back) is decided on data this many bars old and filled now
    mm: float = 0.05          # maintenance margin as a share of notional, deliberately high
    liqfee: float = 0.015     # extra loss on a liquidated leg
    im: float = 0.25          # own rule: a venue must hold this share of the notional it would carry, or no new trade there
    start: float = 10000.0


def slip_bps(usd, liq, coef):
    """Cost per fill from mid in bps, fitted on live order books by fit_cost.py: log s = a + b log(size) + c log(volume)."""
    a, b, c = coef
    return np.exp(a + b * np.log(np.maximum(usd, 1000.0)) + c * np.log(np.maximum(liq, 1e5)))


def past_gaps(C, bars):
    """Largest price disagreement seen over the past `bars` closes, per venue pair. Uses closes up to and including t."""
    out = {}
    for a in range(C.shape[2]):
        for b in range(a + 1, C.shape[2]):
            g = pd.DataFrame(np.abs(C[:, :, b] / C[:, :, a] - 1)).rolling(bars, min_periods=1).max().values
            out[a, b] = np.where(np.isfinite(g), g, 0.0)
    return out


def run(p, cfg, coef, t0=None, t1=None, log=None):
    MG = p["MG"][cfg.gapbars] if cfg.gapbars in p.get("MG", {}) else past_gaps(p["C"], cfg.gapbars)
    C, H, L, F, LIQ, T = (p[k] for k in ("C", "H", "L", "F", "LIQ", "T"))
    nt, nc, nv = C.shape
    lo = 0 if t0 is None else int(np.searchsorted(T, t0)); hi = nt if t1 is None else int(np.searchsorted(T, t1, "right"))
    F0 = np.nan_to_num(F); ok = np.isfinite(F) & np.isfinite(C)
    cs = np.vstack([np.zeros((1, nc, nv)), np.cumsum(F0, 0)]); cn = np.vstack([np.zeros((1, nc, nv)), np.cumsum(ok, 0)])
    def mean(w, t):                                        # yearly funding over the last w bars ending at t, full window only
        if t + 1 < w: return np.full((nc, nv), np.nan)
        m = (cs[t + 1] - cs[t + 1 - w]) / w * YR
        return np.where(cn[t + 1] - cn[t + 1 - w] >= w, m, np.nan)
    V = list(cfg.venues); pairs = [(a, b) for a in V for b in V if a != b]
    cash = np.zeros(nv); cash[V] = cfg.start / len(V)
    pos, eq, trades, pend, parts = [], np.full(nt, np.nan), [], [], np.zeros(4)       # parts: funding, gap, fees, slippage
    banned = {}; trims = 0; liqs = 0; lost = 0.0; held = np.zeros(nt); gross = np.zeros(nt)

    def fill_cost(i, j, usd, t):
        s = slip_bps(usd, LIQ[t, i, j] if LIQ[t, i, j] > 0 else 2e5, coef[j]) * cfg.cost / 1e4 * usd
        f = FEE[j] * cfg.feemult * usd
        parts[2] -= f; parts[3] -= s
        return f + s

    def cover(j):
        """A wiped-out exchange account stops at zero, which would leave us the other leg's gain for free. That luck is never booked:
        the whole shortfall is taken from the cash on the other exchanges, then from cash in transit."""
        nonlocal lost, pend
        d = -cash[j]; cash[j] = 0.0; lost += d; o = np.maximum(cash, 0.0); z = min(d, o.sum())
        if z > 0: cash[:] -= o * z / o.sum()
        d -= z; way = sum(x for _, x in pend)
        if d > 0 and way > 0: pend = [(k, x * max(0.0, 1 - d / way)) for k, x in pend]

    def close(q, t, why, pa=None, pb=None):
        i, a, b = q["i"], q["a"], q["b"]
        pa = C[t, i, a] if pa is None else pa; pb = C[t, i, b] if pb is None else pb
        pa = q["ma"] if not np.isfinite(pa) else pa; pb = q["mb"] if not np.isfinite(pb) else pb
        g1, g2 = q["n"] * (pa - q["ma"]), -q["n"] * (pb - q["mb"])
        cash[a] += g1; cash[b] += g2; parts[1] += g1 + g2
        ca, cb = fill_cost(i, a, q["n"] * pa, t), fill_cost(i, b, q["n"] * pb, t)
        cash[a] -= ca; cash[b] -= cb
        q["pnl"] += g1 + g2 - ca - cb; q["gap"] += g1 + g2
        trades.append(dict(coin=p["coins"][i], long=VEN[a], short=VEN[b], t_in=T[q["t"]], t_out=T[t], usd=q["usd"], funding=q["fund"], gap=q["gap"], pnl=q["pnl"], why=why, spread_in=q["s"]))

    for t in range(lo, hi):
        # 1. marks and funding for the bar that just ended, on positions opened earlier
        if cfg.stop < 9:
            keep = []
            for q in pos:
                i, a, b = q["i"], q["a"], q["b"]; up, dn = 1 + cfg.stop, 1 - cfg.stop
                ha, hb, la, lb, ca, cb = H[t, i, a], H[t, i, b], L[t, i, a], L[t, i, b], C[t, i, a], C[t, i, b]; px = None
                if hb >= q["p1"] * up:                     # the short leg is hurt. If the long venue did not get there too, the hedge is worth less
                    px = (q["p0"] * up if ha >= q["p0"] * up else np.nanmean([ha, ca, q["ma"]][:2] if np.isfinite(ha) else [q["ma"]]), q["p1"] * up)
                elif la <= q["p0"] * dn:                   # the long leg is hurt
                    px = (q["p0"] * dn, q["p1"] * dn if lb <= q["p1"] * dn else np.nanmean([lb, cb] if np.isfinite(lb) else [q["mb"]]))
                if px is None: keep.append(q); continue
                fu = min(0.0, -q["n"] * px[0] * F0[t, i, a] + q["n"] * px[1] * F0[t, i, b])      # funding of that bar counts only if we pay
                cash[a] += fu; parts[0] += fu; q["fund"] += fu; q["pnl"] += fu
                for j, x in ((a, px[0]), (b, px[1])): z = cfg.stopslip * q["n"] * x; cash[j] -= z; parts[3] -= z; q["pnl"] -= z
                close(q, t, "stop", pa=px[0], pb=px[1]); banned[i] = t + cfg.cool
            pos = keep
            for j in V:
                if cash[j] < 0: cover(j); liqs += 1                                            # stops were too far away for the cash there
        for q in pos:
            i, a, b = q["i"], q["a"], q["b"]
            pa, pb = C[t, i, a], C[t, i, b]
            pa = q["ma"] if not np.isfinite(pa) else pa; pb = q["mb"] if not np.isfinite(pb) else pb
            g1, g2 = q["n"] * (pa - q["ma"]), -q["n"] * (pb - q["mb"])
            f1, f2 = -q["n"] * pa * F0[t, i, a], q["n"] * pb * F0[t, i, b]
            # worst point inside the bar for each venue, before today's marks are booked
            la = L[t, i, a] if np.isfinite(L[t, i, a]) else pa; hb = H[t, i, b] if np.isfinite(H[t, i, b]) else pb
            q["worst_a"], q["worst_b"] = q["n"] * (la - q["ma"]) + min(0.0, f1), -q["n"] * (hb - q["mb"]) + min(0.0, f2); q["hb"] = max(hb, q["mb"])
            q["best_a"], q["best_b"] = q["n"] * (H[t, i, a] - q["ma"] if np.isfinite(H[t, i, a]) else 0), -q["n"] * ((L[t, i, b] if np.isfinite(L[t, i, b]) else pb) - q["mb"])
            q["_m"] = (g1 + f1, g2 + f2, pa, pb, f1 + f2, g1 + g2)
        # 2. liquidation test: crash and squeeze paths taken separately, each venue on its own cash. A gain on another leg of the
        #    same venue counts only as far as it is still there at the bar's close. A short needs margin on its highest price
        hit = {}
        for path in ("down", "up"):
            w = cash.copy(); need = np.zeros(nv)
            for q in pos:
                a, b = q["a"], q["b"]
                w[a] += q["worst_a"] if path == "down" else min(q["best_a"], q["_m"][0]); w[b] += min(q["best_b"], q["_m"][1]) if path == "down" else q["worst_b"]
                need[a] += cfg.mm * q["n"] * q["ma"]; need[b] += cfg.mm * q["n"] * (q["mb"] if path == "down" else q["hb"])
            for j in V:
                if need[j] > 0 and w[j] < need[j]: hit.setdefault(j, set()).add(path)
        for q in pos:
            m1, m2, pa, pb, fu, ga = q["_m"]; a, b = q["a"], q["b"]
            cash[a] += m1; cash[b] += m2; q["ma"], q["mb"] = pa, pb
            q["pnl"] += fu + ga; q["fund"] += fu; q["gap"] += ga; parts[0] += fu; parts[1] += ga
        if hit:                                            # the venue closes its legs at a penalty, we close the rest
            keep = []
            for q in pos:
                a, b = q["a"], q["b"]
                if a in hit or b in hit:
                    for j, m in ((a, q["ma"]), (b, q["mb"])):
                        if j in hit: pen = cfg.liqfee * q["n"] * m; cash[j] -= pen; q["pnl"] -= pen
                    liqs += 1
                    # the leg that was hurt goes at the worst price of the bar, every other leg only at the bar's close
                    close(q, t, "liquidated", pa=L[t, q["i"], a] if "down" in hit.get(a, ()) else None, pb=H[t, q["i"], b] if "up" in hit.get(b, ()) else None)
                else: keep.append(q)
            pos = keep
            for j in hit:
                if cash[j] < 0: cover(j)
        E = cash.sum() + sum(x for _, x in pend)           # money in transit is still ours
        if E <= 0: eq[t:hi] = 0; break
        # 3. signals known at t
        src = t - cfg.late
        slow, fast = mean(cfg.look, src), mean(cfg.fast, src)
        keep = []
        for q in pos:
            i, a, b = q["i"], q["a"], q["b"]
            s = fast[i, b] - fast[i, a]
            gone = not (np.isfinite(C[t, i, a]) and np.isfinite(C[t, i, b]))
            if gone or not np.isfinite(s) or s < cfg.exit: close(q, t, "delisted" if gone else "spread gone")
            else:
                seen = max(q["ma"], q["mb"]) if src == t else np.nanmax([C[src, i, a], C[src, i, b], 0.0]) if src >= q["t"] else 0.0
                z = q["n"] - q["usd"] / max(q["ma"], q["mb"])
                if q["n"] * seen > cfg.trim * q["usd"] and z > 0:
                    ca, cb = fill_cost(i, a, z * q["ma"], t), fill_cost(i, b, z * q["mb"], t)
                    cash[a] -= ca; cash[b] -= cb; q["pnl"] -= ca + cb; q["n"] -= z; trims += 1
                keep.append(q)
        pos = keep
        # 4. new positions, best expected net first
        size = cfg.lev * E / cfg.k; free = cfg.k - len(pos)
        if free > 0 and t > lo + 1 and src >= lo:
            cand = []; have = {q["i"] for q in pos}
            for a, b in pairs:
                tracked = MG[min(a, b), max(a, b)][src] <= cfg.pastgap
                s = slow[:, b] - slow[:, a]; s1 = fast[:, b] - fast[:, a]
                liq = np.minimum(LIQ[src, :, a], LIQ[src, :, b]); gap = C[src, :, b] / C[src, :, a] - 1
                usd = np.minimum(size, cfg.maxfrac * liq)
                rt = 2 * (cfg.feemult * (FEE[a] + FEE[b]) + cfg.plan / 1e4 * (slip_bps(usd, LIQ[src, :, a], coef[a]) + slip_bps(usd, LIQ[src, :, b], coef[b])))
                e = np.minimum(s, s1)
                good = tracked & (e >= cfg.enter) & (s < cfg.maxspread) & (s1 < cfg.maxspread) & (liq >= cfg.floor) & (np.abs(gap) < cfg.maxgap) & (e * cfg.hold / 365 >= cfg.mult * rt) & (usd >= 0.25 * size) & np.isfinite(C[t, :, a]) & np.isfinite(C[t, :, b])
                for i in np.flatnonzero(good):
                    if i not in have and banned.get(i, -1) <= t: cand.append((e[i] * cfg.hold / 365 - rt[i], i, a, b, usd[i], e[i]))
            cand.sort(key=lambda x: -x[0]); net = np.zeros(nv); gv = np.zeros(nv)
            for q in pos:
                x, y = q["n"] * q["ma"], q["n"] * q["mb"]; net[q["a"]] += x; net[q["b"]] -= y; gv[q["a"]] += x; gv[q["b"]] += y
            for _, i, a, b, usd, s in cand:
                if free == 0: break
                if i in have or abs(net[a] + usd) > max(cfg.delta * E, abs(net[a])) or abs(net[b] - usd) > max(cfg.delta * E, abs(net[b])): continue
                if cash[a] < cfg.im * (gv[a] + usd) or cash[b] < cfg.im * (gv[b] + usd): continue
                n = usd / C[t, i, a]; ca, cb = fill_cost(i, a, usd, t), fill_cost(i, b, n * C[t, i, b], t)
                cash[a] -= ca; cash[b] -= cb; net[a] += usd; net[b] -= usd; gv[a] += usd; gv[b] += usd; have.add(i); free -= 1
                pos.append(dict(i=i, a=a, b=b, n=n, p0=C[t, i, a], p1=C[t, i, b], ma=C[t, i, a], mb=C[t, i, b], t=t, usd=usd, fund=0.0, gap=0.0, pnl=-ca - cb, s=s))
        # 5. move cash so that each venue holds a share matching its positions. Arrives one bar later.
        for j, x in pend: cash[j] += x
        pend = []
        g = np.zeros(nv)
        for q in pos: g[q["a"]] += q["n"] * q["ma"]; g[q["b"]] += q["n"] * q["mb"]
        E = cash.sum(); want = np.zeros(nv); want[V] = E * (0.15 / len(V) + 0.85 * (g[V] / g.sum() if g.sum() > 0 else 1 / len(V)))
        mv = want - cash
        if np.abs(mv).max() > 0.08 * E:
            out = np.where(mv < 0, mv, 0.0); cash += out
            for j in V:
                if mv[j] > 0: pend.append((j, mv[j] * (-out.sum() - 1.0 * (out < 0).sum()) / mv[mv > 0].sum()))      # $1 per withdrawal
        eq[t] = cash.sum() + sum(x for _, x in pend); held[t] = len(pos); gross[t] = g.sum() / 2 / max(eq[t], 1e-9)
    t = hi - 1
    for q in pos: close(q, t, "end")
    if E > 0: eq[t] = cash.sum() + sum(x for _, x in pend)
    return dict(T=T[lo:hi], eq=eq[lo:hi], trades=pd.DataFrame(trades), parts=parts, liqs=liqs, held=held[lo:hi], gross=gross[lo:hi], open=len(pos), cash=cash, covered=lost, trims=trims)


def stats(r, start=10000.0):
    e = pd.Series(np.r_[start, r["eq"]]); yrs = len(r["eq"]) / YR
    ret = e.pct_change().dropna(); dd = (e / e.cummax() - 1).min()
    cagr = (max(e.iloc[-1], 1e-9) / start) ** (1 / yrs) - 1; tr = r["trades"]
    return dict(cagr=cagr * 100, dd=dd * 100, calmar=cagr / -dd if dd < 0 else np.nan, sharpe=ret.mean() / ret.std() * np.sqrt(YR) if ret.std() > 0 else np.nan,
                trades=len(tr), win=(tr.pnl > 0).mean() * 100 if len(tr) else np.nan, days=((tr.t_out - tr.t_in) / 8.64e7).mean() if len(tr) else np.nan,
                fund=r["parts"][0] / start * 100 / yrs, gap=r["parts"][1] / start * 100 / yrs, fees=r["parts"][2] / start * 100 / yrs, slip=r["parts"][3] / start * 100 / yrs,
                liq=r["liqs"], trims=r["trims"], slots=np.nanmean(r["held"]), gross=np.nanmean(r["gross"]))
