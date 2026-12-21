"""Wide orders on Hyperliquid, trade by trade. Rules: SPEC-wide-orders.md, "Second test".
usage: wide_ticks.py scan <folder with the daily files of all trades> <out folder> <year>      coins whose price jumped at least 1.5% away from its last minute, and their trades
       wide_ticks.py get  <out folder> <year>                                                  trades of those coins on Bybit or Binance
       wide_ticks.py run  <out folder> <year> [X M]                                            all settings, or one"""
import glob, json, os, sys, time, urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import numpy as np, pandas as pd
MS, SIZE, MAXPOS, CASH = [.005, .01, .02], 2000.0, 7, 10000.0
GRID = [(.02, .005), (.03, .005), (.03, .01), (.04, .005), (.04, .01), (.04, .02), (.05, .01), (.05, .02), (.07, .01), (.07, .02)]
BASE = dict(hedge=1.0, slip=10e-4, move=0.5, see=0.1, back=0.005, fm=1.5e-4, ft=4.5e-4, fh=5.5e-4, patience=600.0)
STRESS = {"hedge after 3 s, slippage doubled": dict(hedge=3.0, slip=20e-4), "everything slow: orders move after 2 s, hedge after 3 s, slippage doubled": dict(move=2.0, hedge=3.0, slip=20e-4)}
INFO = {"info: hedge after 10 s": dict(hedge=10.0), "info: hedge after 0.3 s": dict(hedge=0.3)}
# added 2026-12-21 after the reads, information only: "apart" = no orders on a coin whose usual ratio is more than 2% from normal; "free" = no hedge, in and out on Hyperliquid alone
A = dict(apart=0.02); REAL = dict(move=0.7, slip=15e-4); SLOW = dict(move=2.0, hedge=3.0, slip=20e-4)
INFO |= {"SAFETY rule": A, "SAFETY, orders 0.7 s, slippage 0.15%": {**A, **REAL}, "SAFETY, orders 1 s, slippage 0.15%": {**A, **REAL, "move": 1.0}, "SAFETY, everything slow": {**A, **SLOW}}
INFO |= {"NO HEDGE, safety rule": {**A, "free": 1}, "NO HEDGE, orders 0.7 s, slippage 0.15%": {**A, **REAL, "free": 1}, "NO HEDGE, orders 1 s, slippage 0.15%": {**A, **REAL, "move": 1.0, "free": 1}, "NO HEDGE, everything slow": {**A, **SLOW, "free": 1}}


DAILY = os.path.join(os.environ.get("ARB_DATA") or os.path.join(os.environ["TEMP"], "claude-scratch", "arb", "dataL"), "daily.parquet")


def past(m):
    """Average daily dollars over the seven days BEFORE each day (the first day of the data has none: its own volume is used)."""
    d = pd.read_parquet(DAILY, columns=["venue", "sym", "t", "usd"]); d = d[d.venue == "HL"]; out = []
    for day, g in m.groupby("day"):
        t = int(pd.Timestamp(day, tz="UTC").timestamp() * 1000); w = d[(d.t >= t - 7 * 86400000) & (d.t < t)].groupby("sym").usd.sum() / 7; out.append(g.assign(past=g.sym.map(w).fillna(0.0) if len(w) else g.usd))
    return pd.concat(out)


def low():
    if os.name == "nt":
        import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)


def scan(a):
    f, out = a; day = os.path.basename(f)[:10]; x = pd.read_csv(f, usecols=["symbol", "timestamp", "side", "price", "amount"]); rows = []; d0 = pd.Timestamp(day, tz="UTC").timestamp()
    for s, g in x.groupby("symbol", sort=False):
        t, p, q = g.timestamp.values / 1e6, g.price.values, g.amount.values
        if len(t) < 200: continue
        o = np.argsort(t, kind="stable"); t, p, q = t[o], p[o], q[o]; sec = np.arange(d0, d0 + 86400); k = np.searchsorted(t, sec, "right") - 1; lastp = pd.Series(np.where(k >= 0, p[np.maximum(k, 0)], np.nan)); med = lastp.rolling(60, min_periods=20).median().values
        i = np.clip((t - d0).astype(int), 0, 86399); dev = np.abs(p / med[i] - 1); far = np.nanmax(dev) if np.isfinite(dev).any() else 0.0
        mv = [int(sum(1 for _ in moves(lastp.values, m))) for m in MS]; usd = float((p * q).sum()); rows.append(dict(day=day, sym=str(s), trades=len(t), usd=usd, far=float(far), moves5=mv[0], moves10=mv[1], moves20=mv[2]))
        if far >= 0.015 and usd >= 2e4: np.save(os.path.join(out, "hl", f"{day}_{str(s).replace(':', '~')}.npy"), np.column_stack([t, p, q, np.where((g.side.values == "buy")[o], 1.0, -1.0)]))
    return rows


def moves(p, m):
    cur = np.nan
    for x in p.tolist():
        if x == x and not abs(x / cur - 1) <= m: cur = x; yield x


def get(a):
    out, day, sym = a; base = sym[1:] if sym[:1] == "k" and sym[1:].isupper() else sym; f = os.path.join(out, "ref", f"{day}_{sym}.npy")
    if os.path.exists(f) or ":" in sym: return None
    for ex, s in (("bybit", base + "USDT"), ("bybit", "1000" + base + "USDT"), ("binance-futures", base + "USDT"), ("binance-futures", "1000" + base + "USDT"), ("bybit", "10000" + base + "USDT")):
        try:
            z = os.path.join(out, "ref", f"{day}_{sym}.csv.gz")
            with urllib.request.urlopen(urllib.request.Request(f"https://datasets.tardis.dev/v1/{ex}/trades/{day.replace('-', '/')}/{s}.csv.gz", headers={"User-Agent": "Mozilla/5.0"}), timeout=90) as r: b = r.read()
            if len(b) < 2000: continue
            open(z, "wb").write(b); x = pd.read_csv(z, usecols=["timestamp", "price"]); os.remove(z); t, p = x.timestamp.values / 1e6, x.price.values
            if len(t) < 2000: continue
            o = np.argsort(t, kind="stable"); t, p = t[o], p[o]; keep = np.append(True, np.diff(p) != 0) | np.append(np.diff(np.floor(t)) > 0, True); np.save(f, np.column_stack([t, p])[keep]); return f"{day} {sym} <- {ex} {s}"
        except urllib.error.HTTPError: continue
        except Exception as e: return f"{day} {sym} FAILED {e!r}"[:120]
    return f"{day} {sym} has no reference"


def one(a):
    """All fills of one coin on one day for one setting, without the limit on the number of positions."""
    out, name, X, M, o = a; H = np.load(os.path.join(out, "hl", name + ".npy")); R = np.load(os.path.join(out, "ref", name + ".npy")); day = name[:10]; d0 = pd.Timestamp(day, tz="UTC").timestamp(); g = np.arange(d0 + 600, d0 + 86400 - 5, 0.1); ht, hp, hq, hs = H.T; rt, rp = R.T; lastv = lambda t, p, at: p[np.maximum(np.searchsorted(t, at, "right") - 1, 0)]
    sec = np.arange(d0, d0 + 86400); lh, lr = lastv(ht, hp, sec), lastv(rt, rp, sec); ratio = pd.Series(np.where((sec >= ht[0]) & (sec >= rt[0]), lh / lr, np.nan)).rolling(600, min_periods=300).median().shift(1).values
    fair = lastv(rt, rp, g - o["see"]) * ratio[(g - d0).astype(int)]; res = []
    if o.get("apart"): usual = ratio[(g - d0).astype(int)]; fair = np.where(np.abs(usual / 10 ** np.round(np.log10(usual)) - 1) > o["apart"], np.nan, fair)
    for d in (1, -1):
        want = fair * (1 - d * X); cur, ot, op = np.nan, [], []; w = want.tolist()
        fin = np.isfinite(want); idx = np.flatnonzero((np.append(True, want[1:] != want[:-1]) & fin) | np.append(False, ~fin[1:] & fin[:-1]))   # the order only has to be looked at when the fair price changes or is gone
        for i in idx.tolist():
            if w[i] != w[i]: cur = np.nan; ot.append(g[i] + o["move"]); op.append(np.nan); continue
            if not abs(w[i] / cur - 1) <= M: cur = w[i]; ot.append(g[i] + o["move"]); op.append(cur)
        if not ot: continue
        ot, op = np.array(ot), np.array(op); k = np.searchsorted(ot, ht, "right") - 1; mine = np.where(k >= 0, op[np.maximum(k, 0)], np.nan)
        hit = np.flatnonzero((hs == -d) & (d * (mine - hp) > 0) & (ht < d0 + 86400 - 30)); free = 0.0; i = 0
        while i < len(hit):
            j = hit[i]
            if ht[j] < free: i += 1; continue
            t0, p0 = ht[j], mine[j]; same = hit[(ht[hit] >= t0) & (ht[hit] < t0 + 1.0)]; swept = float((hp[same] * hq[same]).sum()); usd = min(SIZE, swept); rr = ratio[int(t0 - d0)]; f0 = lastv(rt, rp, t0) * rr
            t1 = t0 + o["hedge"]; h1 = rp[min(np.searchsorted(rt, t1), len(rp) - 1)]                                          # the first trade there AFTER the hedge was sent
            # the way out uses only trades in our own direction (somebody else really sold there when we want to sell): back near the fair price, one second later start, and as many
            # of those trades as it takes to reach our size; the hedge is closed piece by piece at the same moments
            own = np.flatnonzero(hs[np.searchsorted(ht, t1):] == -d) + np.searchsorted(ht, t1); near = np.flatnonzero(np.abs(hp[own] / (lastv(rt, rp, ht[own]) * rr) - 1) <= o["back"]); stuck = not len(near)
            if stuck: x2, r2, t2 = lastv(ht, hp, d0 + 86395), lastv(rt, rp, d0 + 86395), d0 + 86395
            else:
                z = own[ht[own] >= ht[own[near[0]]] + 1.0]; z = z[ht[z] <= ht[own[near[0]]] + 1.0 + o["patience"]]; c = np.cumsum(hp[z] * hq[z]); n = np.searchsorted(c, usd) + 1; z, v = z[:n], np.diff(np.append(0.0, np.minimum(c[:n], usd)))
                tl = ht[z[-1]] if len(z) else ht[own[near[0]]] + 1.0; rest = usd - v.sum(); tl = tl if rest < 1e-6 else min(ht[own[near[0]]] + 1.0 + o["patience"], d0 + 86395); w = np.append(v, max(rest, 0.0)) / usd
                x2 = float((np.append(hp[z], lastv(ht, hp, tl)) * w).sum()); r2 = float((np.append(lastv(rt, rp, ht[z]), lastv(rt, rp, tl)) * w).sum()); t2 = tl
            pnl = d * (x2 * (1 - d * o["slip"]) / p0 - 1) - d * (r2 * (1 + d * o["slip"]) / (h1 * (1 - d * o["slip"])) - 1) - o["fm"] - o["ft"] - 2 * o["fh"]
            if o.get("free"): pnl = d * (x2 * (1 - d * o["slip"]) / p0 - 1) - o["fm"] - o["ft"]
            res.append(dict(day=day, coin=name[11:], side=d, t=t0, usd=usd, swept=swept, price=p0, deep=d * (1 - hp[same].min() / f0) if d > 0 else hp[same].max() / f0 - 1, hedge_move=d * (h1 * rr / f0 - 1), secs=t2 - t0, stuck=stuck, pnl=pnl, out=t2)); free = t2 + 1; i = np.searchsorted(ht[hit], free)
    return res


def book(f, year, M, extra=0.0):
    """Respect the limit on positions, add the cost of order moves and the server. f: fills of one setting."""
    meta = META[META.day.str[:4] == str(year)]; meta = meta[(meta.past >= 2e5) & ~meta.sym.str.contains(":")]; mv = meta.groupby("day")[f"moves{M * 1000:.0f}"].sum() * 2; days = sorted(META[META.day.str[:4] == str(year)].day.unique()); f = f.sort_values("t") if len(f) else f; openp, keep = [], []
    for r in f.itertuples() if len(f) else []:
        openp = [x for x in openp if x > r.t]; keep.append(len(openp) < MAXPOS); openp += [r.out] if keep[-1] else []
    f = f[keep] if len(f) else f; d = (f.assign(usdpnl=f.pnl * f.usd).groupby("day").usdpnl.sum() if len(f) else pd.Series(dtype=float)).reindex(days, fill_value=0.0); vol = (f.groupby("day").usd.sum() * 2 if len(f) else pd.Series(dtype=float)).reindex(days, fill_value=0.0)
    cost = (0.0005 * (mv.reindex(days, fill_value=0) - vol).clip(lower=0)); net = d - cost - 1.0; return f, d, cost, net


if __name__ == "__main__":
    what = sys.argv[1]; W8 = int(os.environ.get("ARB_WORKERS", 6))
    if what == "scan":
        src, out, year = sys.argv[2:5]; [os.makedirs(os.path.join(out, k), exist_ok=True) for k in ("hl", "ref")]; fs = sorted(glob.glob(os.path.join(src, f"{year}-*.csv.gz")))
        with ProcessPoolExecutor(min(W8, 4), initializer=low) as ex: m = past(pd.DataFrame([y for z in ex.map(scan, [(f, out) for f in fs]) for y in z]))
        m.to_parquet(os.path.join(out, f"meta_{year}.parquet")); c = m[(m.far >= .015) & (m.past >= 2e5) & ~m.sym.str.contains(":")]; print("days", m.day.nunique(), "| coins a day", round(m[m.past >= 2e5].groupby("day").sym.nunique().mean()), "| coin days with a jump of 1.5%", len(c), "| of 3%", int((c.far >= .03).sum()), "| order moves a day, all coins, both orders, at 0.5%, 1% and 2%:", *(int(m[m.past >= 2e5].groupby("day")[k].sum().mean() * 2) for k in ("moves5", "moves10", "moves20")))
        sys.exit()
    out, year = sys.argv[2], sys.argv[3]; META = pd.read_parquet(os.path.join(out, f"meta_{year}.parquet")); c = META[(META.far >= .015) & (META.past >= 2e5) & ~META.sym.str.contains(":")]
    if what == "get":
        with ThreadPoolExecutor(5) as ex: r = [x for x in ex.map(get, [(out, d, s) for d, s in zip(c.day, c.sym)][::-1 if os.environ.get("ARB_REVERSE") else 1]) if x]
        print("got", sum("<-" in x for x in r), "| Binance", sum("binance" in x for x in r), "| none", sum("no ref" in x for x in r), "| failed", [x for x in r if "FAILED" in x][:4]); sys.exit()
    good = set(c.day + "_" + c.sym); names = [n for n in (os.path.basename(f)[:-4] for f in glob.glob(os.path.join(out, "ref", f"{year}-*.npy"))) if n in good]
    if len(sys.argv) > 4: grid = [(float(sys.argv[4]), float(sys.argv[5]))]; var = {"rules": {}, **STRESS, **INFO}
    else: grid = GRID; var = {"rules": {}, **STRESS}
    if year == "2026":
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "holdout_reads.txt"), "a") as h: h.write(time.strftime("%Y-%m-%d %H:%M:%S") + " WIDE-TICKS " + json.dumps(grid) + "\n")
    todo = [(out, n, x, m, {**BASE, **v}) for v in var.values() for x, m in grid for n in names]
    with ProcessPoolExecutor(W8, initializer=low) as ex: r = list(ex.map(one, todo, chunksize=8))
    F = {}
    for a, z in zip(todo, r): F.setdefault((json.dumps(a[4], sort_keys=True), a[2], a[3]), []).extend(z)
    print(f"{year}: {META.day.nunique()} days, {len(names)} coin days with jumps, ${CASH:,.0f}, ${SIZE:,.0f} an order")
    for v, e in var.items():
        for x, m in grid:
            f, d, cost, net = book(pd.DataFrame(F.get((json.dumps({**BASE, **e}, sort_keys=True), x, m), [])), year, m); n = len(f); yr = net.mean() * 365 / CASH * 100
            if not n: print(f"{v} X {x:.0%} M {m:.1%}: no fills"); continue
            b = f.assign(u=f.pnl * f.usd).groupby("coin").u.sum(); print(f"{v[:52]:52s} X {x:.0%} M {m:.1%} | fills {n:3d}, won {np.mean(f.pnl > 0):.0%}, mean {f.pnl.mean():+.2%}, worst {f.pnl.min():+.1%}, stuck {int(f.stuck.sum())} | ${d.sum():7.0f} before order moves ${cost.sum():5.0f} and server ${len(d)} | net ${net.sum():7.0f} in {len(d)} days = {yr:6.1f}%/yr | days up {int((net > 0).sum())} | without best coin ${net.sum() - b.max():.0f}, without best day ${net.sum() - net.max():.0f}")
            if len(grid) == 1 and v == "rules": f.to_parquet(os.path.join(out, f"fills_{year}.parquet")); print(net.round(1).to_dict()); print(f.sort_values("pnl")[["day", "coin", "side", "usd", "deep", "hedge_move", "secs", "pnl"]].round(4).pipe(lambda q: pd.concat([q.head(8), q.tail(6)])).to_string(index=False))
