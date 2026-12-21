"""Far orders on Hyperliquid, version 2: one wallet, no hedge. Trade by trade on the recorded first-of-month days. Rules: SPEC-wide-orders.md, "Version 2".
New against wide_ticks.py: the order may sit closer or farther than X by different amounts before it is moved (near, far); a moved order that would cross the market is refused, as on the
real exchange; no hedge at all; the account carries only what its cash covers at 1 times leverage; a position that does not come back is closed after a set time; optional pause after a fast
move on Bybit; optional second order deeper down.
usage: wide2.py counts <daily trade files> <data folder>            order moves of every coin and day for every band (once, slow)
       wide2.py check  <data folder> 2025                           must reproduce wide_ticks.py's "NO HEDGE" numbers
       wide2.py grid   <data folder> 2025 <name> '<json list of settings>'      any settings, three speeds each; never writes to the test log
       wide2.py rebook <data folder> 2025 <name>                    the account rules applied again to the fills an earlier grid saved (no new simulation)
       wide2.py final  <data folder> 2026 '<json list of frozen settings>'       the one read of the unseen year (is written to holdout_reads.txt)"""
import glob, heapq, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd

CASH = 10000.0
BASE = dict(X=.03, near=.005, far=.005, size=2000.0, cash=CASH, lev=1.0, move=0.5, see=0.1, wait=1.0, react=1.0, slip=10e-4, back=.005, fm=1.5e-4, ft=4.5e-4, patience=600.0, giveup=86400.0,
            apart=.02, cross=1, share=1.0, guard=None, v1band=0, layers=None, brake=(200.0, 500.0))
SPEEDS = {"as planned (orders follow after 0.5 s)": {}, "1 s, slippage 0.15%": dict(move=1.0, slip=15e-4), "everything slow (2 s, slippage 0.2%)": dict(move=2.0, wait=3.0, slip=20e-4)}
BANDS = [(a, b) for a in (.0025, .005, .01) for b in (.005, .01, .02, .03)]
HERE = os.path.dirname(os.path.abspath(__file__))


def low():
    if os.name == "nt":
        import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)


# ---------------------------------------------------------------- order moves of every coin, for the cost
def count_moves(p, X, a, b):
    """p: last price of every second (no gaps after the first trade). How often the buy order and the sell order are placed or moved in that day."""
    ok = np.flatnonzero(np.isfinite(p))
    if not len(ok): return 0
    n, N = 0, len(p)
    for d in (1, -1):
        i = int(ok[0]); n += 1
        while True:
            A = p[i]
            lo, hi = (A * (1 - X) / (1 - X + a), A * (1 - X) / (1 - X - b)) if d > 0 else (A * (1 + X) / (1 + X + b), A * (1 + X) / (1 + X - a))
            j, W, found = i + 1, 256, -1
            while j < N:
                k = np.flatnonzero((p[j:j + W] < lo) | (p[j:j + W] > hi))
                if len(k): found = j + int(k[0]); break
                j += W; W = min(W * 4, 16384)
            if found < 0: break
            i = found; n += 1
    return n


def counts_day(f):
    day = os.path.basename(f)[:10]; x = pd.read_csv(f, usecols=["symbol", "timestamp", "price"]); d0 = pd.Timestamp(day, tz="UTC").timestamp(); rows = []
    for s, g in x.groupby("symbol", sort=False):
        t, p = g.timestamp.values / 1e6, g.price.values
        if len(t) < 200: continue
        o = np.argsort(t, kind="stable"); t, p = t[o], p[o]; k = np.searchsorted(t, np.arange(d0, d0 + 86400), "right") - 1; last = np.where(k >= 0, p[np.maximum(k, 0)], np.nan)
        rows.append(dict(day=day, sym=str(s), **{f"m_{a * 1e4:.0f}_{b * 1e4:.0f}": count_moves(last, .03, a, b) for a, b in BANDS}))
    return rows


# ---------------------------------------------------------------- the fills of one coin on one day
def one(a):
    out, name, o = a; H = np.load(os.path.join(out, "hl", name + ".npy")); R = np.load(os.path.join(out, "ref", name + ".npy")); day = name[:10]; d0 = pd.Timestamp(day, tz="UTC").timestamp()
    g = np.arange(d0 + 600, d0 + 86400 - 5, 0.1); ht, hp, hq, hs = H.T; rt, rp = R.T; lastv = lambda t, p, at: p[np.maximum(np.searchsorted(t, at, "right") - 1, 0)]
    sec = np.arange(d0, d0 + 86400); lh, lr = lastv(ht, hp, sec), lastv(rt, rp, sec); gi = (g - d0).astype(int)
    ratio = pd.Series(np.where((sec >= ht[0]) & (sec >= rt[0]), lh / lr, np.nan)).rolling(600, min_periods=300).median().shift(1).values
    ref = lastv(rt, rp, g - o["see"]); fair = ref * ratio[gi]
    if o["apart"]: usual = ratio[gi]; fair = np.where(np.abs(usual / 10 ** np.round(np.log10(usual)) - 1) > o["apart"], np.nan, fair)        # the two prices have come apart: no orders
    if o["guard"]:                                                                  # Bybit moved fast: no orders for a while
        thr, T, hold = o["guard"]; fast = np.abs(ref / lastv(rt, rp, g - o["see"] - T) - 1) >= thr; last_fast = np.maximum.accumulate(np.where(fast, g, -np.inf)); fair = np.where(g - last_fast < hold, np.nan, fair)
    X, near, far, size, res, moved = o["X"], o["near"], o["far"], o["size"], [], 0
    fin = np.isfinite(fair); idx = np.flatnonzero((np.append(True, fair[1:] != fair[:-1]) & fin) | np.append(False, ~fin[1:] & fin[:-1])); f = fair[idx].tolist(); at = (g[idx] + o["move"]).tolist()
    hl_then = lastv(ht, hp, g[idx] + o["move"]).tolist()                            # Hyperliquid's last trade when the moved order arrives
    for d in (1, -1):
        cur, ot, op = np.nan, [], []
        for k in range(len(idx)):
            fi = f[k]
            if fi != fi:
                if cur == cur: cur = np.nan; ot.append(at[k]); op.append(np.nan)
                continue
            if cur == cur:
                if o["v1band"]:
                    if abs(fi * (1 - d * X) / cur - 1) <= near: continue
                elif X - near <= d * (1 - cur / fi) <= X + far: continue
            new = fi * (1 - d * X)
            if o["cross"] and d * (new - hl_then[k]) >= 0:                           # would trade at once: a post-only order is refused; try again at the next price change
                if cur == cur: ot.append(at[k]); op.append(np.nan)
                cur = np.nan; continue
            cur = new; ot.append(at[k]); op.append(new); moved += 1
        if not ot: continue
        ot, op = np.array(ot), np.array(op); k = np.searchsorted(ot, ht, "right") - 1; mine = np.where(k >= 0, op[np.maximum(k, 0)], np.nan)
        hit = np.flatnonzero((hs == -d) & (d * (mine - hp) > 0) & (ht < d0 + 86400 - 30)); free, i = 0.0, 0
        while i < len(hit):
            j = hit[i]
            if ht[j] < free: i += 1; continue
            t0, p0 = ht[j], mine[j]; same = hit[(ht[hit] >= t0) & (ht[hit] < t0 + 1.0)]; swept = float((hp[same] * hq[same]).sum()); usd = min(size, swept); rr = ratio[int(t0 - d0)]; f0 = lastv(rt, rp, t0) * rr
            t1 = t0 + o["wait"]; s1 = np.searchsorted(ht, t1); own = np.flatnonzero(hs[s1:] == -d) + s1; end = min(t0 + o["giveup"], d0 + 86395)
            near_ = np.flatnonzero((np.abs(hp[own] / (lastv(rt, rp, ht[own]) * rr) - 1) <= o["back"]) & (ht[own] <= end)); stuck = not len(near_)
            if stuck: x2, t2 = float(lastv(ht, hp, end)), end                       # not back in time: out at the market
            else:
                go = ht[own[near_[0]]] + o["react"]; z = own[ht[own] >= go]; z = z[ht[z] <= go + o["patience"]]; c = np.cumsum(hp[z] * hq[z] * o["share"]); n = np.searchsorted(c, usd) + 1; z, v = z[:n], np.diff(np.append(0.0, np.minimum(c[:n], usd)))
                tl = ht[z[-1]] if len(z) else go; rest = usd - v.sum(); tl = tl if rest < 1e-6 else min(go + o["patience"], d0 + 86395); w = np.append(v, max(rest, 0.0)) / usd
                x2 = float((np.append(hp[z], lastv(ht, hp, tl)) * w).sum()); t2 = tl
            pnl = d * (x2 * (1 - d * o["slip"]) / p0 - 1) - o["fm"] - o["ft"]
            res.append(dict(day=day, coin=name[11:], side=d, t=t0, out=t2, usd=usd, swept=swept, price=p0, away=d * (1 - p0 / f0), deep=d * (1 - hp[same].min() / f0) if d > 0 else hp[same].max() / f0 - 1, secs=t2 - t0, stuck=stuck, pnl=pnl, X=X))
            free = t2 + 1; i = np.searchsorted(ht[hit], free)
    return res, moved


def run(out, year, settings, workers):
    """settings: {label: options}. Returns {label: (fills, order moves counted on the coin days with jumps)}."""
    META = pd.read_parquet(os.path.join(out, f"meta_{year}.parquet")); c = META[(META.far >= .015) & (META.past >= 2e5) & ~META.sym.str.contains(":")]; good = set(c.day + "_" + c.sym)
    names = sorted(n for n in (os.path.basename(f)[:-4] for f in glob.glob(os.path.join(out, "ref", f"{year}-*.npy"))) if n in good); todo, key = [], []
    for lab, o in settings.items():
        for layer in (o.get("layers") or [None]):
            oo = {**BASE, **o, **(layer or {})}; oo["layers"] = None; todo += [(out, n, oo) for n in names]; key += [lab] * len(names)
    with ProcessPoolExecutor(workers, initializer=low) as ex: r = list(ex.map(one, todo, chunksize=6))
    F = {}
    for lab, (fills, moved) in zip(key, r): F.setdefault(lab, [[], 0]); F[lab][0] += fills; F[lab][1] += moved
    return {lab: (pd.DataFrame(v[0]), v[1]) for lab, v in F.items()}, META, len(names)


def absorb(f):
    """Two orders on the same side of one coin: what the nearer order took out of a sweep cannot fill the deeper order as well."""
    if not len(f) or f.X.nunique() < 2: return f
    f = f.sort_values("t").reset_index(drop=True); usd = f.usd.values.copy(); X, t, swept = f.X.values, f.t.values, f.swept.values
    for _, g in f.groupby(["day", "coin", "side"]):
        if g.X.nunique() < 2: continue
        for i in sorted(g.index, key=lambda i: X[i]):                                # nearer orders first
            j = [k for k in g.index if X[k] < X[i] and t[i] - 1.0 < t[k] <= t[i]]
            if j: usd[i] = min(usd[i], max(0.0, swept[i] - usd[j].sum()))
    f["usd"] = usd; return f[f.usd > 1.0]


def book(f, META, year, o, counts):
    """The account: a deeper order gets only what the nearer one left; no fills while the emergency brake is on; fills that the cash cannot carry are dropped; order moves and the server are paid.
    The brake as in the bot (bot/engine.py, brake): results count when the position is closed; more than brake[0] dollars lost within an hour = no orders for an hour, more than brake[1] within the day = none until midnight UTC."""
    o = {**BASE, **o}; days = sorted(META[META.day.str[:4] == str(year)].day.unique()); room = o["cash"] * o["lev"]; bands = ["m_%.0f_%.0f" % (l.get("near", o["near"]) * 1e4, l.get("far", o["far"]) * 1e4) for l in (o.get("layers") or [{}])]
    uni = META[(META.day.str[:4] == str(year)) & (META.past >= 2e5) & ~META.sym.str.contains(":")].merge(counts, on=["day", "sym"], how="left"); mv = sum(uni.groupby("day")[b].sum() for b in bands)
    why, openp, pend, res, stop = [], [], [], [], 0.0
    f = absorb(f.sort_values("t")) if len(f) else f

    def known(a):
        nonlocal stop
        if not o["brake"]: return
        mid = a // 86400 * 86400; hour = sum(u for x, u in res if x > a - 3600 and x >= stop); day = sum(u for x, u in res if x >= mid)           # the day also counts what is closed while an hour's stop is on
        until = mid + 86400 if day < -o["brake"][1] else a + 3600 if hour < -o["brake"][0] and a >= stop else 0.0
        stop = max(stop, until)
    for r in f.itertuples() if len(f) else []:
        while pend and pend[0][0] <= r.t: a, u = heapq.heappop(pend); res.append((a, u)); known(a)
        openp = [x for x in openp if x[0] > r.t]
        if r.t < stop: why.append("brake")
        elif sum(x[1] for x in openp) + r.usd > room + 1e-6: why.append("cash")
        else: why.append(""); openp.append((r.out, r.usd)); heapq.heappush(pend, (r.out, r.pnl * r.usd))
    why = np.array(why, dtype=object); dropped, braked = int((why == "cash").sum()), int((why == "brake").sum()); f = f[why == ""] if len(f) else f
    d = (f.assign(u=f.pnl * f.usd).groupby("day").u.sum() if len(f) else pd.Series(dtype=float)).reindex(days, fill_value=0.0); vol = (f.groupby("day").usd.sum() * 2 if len(f) else pd.Series(dtype=float)).reindex(days, fill_value=0.0)
    cost = 0.0005 * (mv.reindex(days, fill_value=0) - vol).clip(lower=0); net = d - cost - 1.0
    return f, d, cost, net, dropped, float(mv.reindex(days, fill_value=0).mean()), braked


def line(lab, f, d, cost, net, dropped, moves, braked=0):
    if not len(f): return f"{lab[:44]:44s} no fills"
    b = f.assign(u=f.pnl * f.usd).groupby("coin").u.sum()
    return (f"{lab[:44]:44s} fills {len(f):3d} won {np.mean(f.pnl > 0):4.0%} mean {f.pnl.mean():+.2%} worst {f.pnl.min():+.1%} late exits {int(f.stuck.sum())} no cash for {dropped}, brake stopped {braked} | ${d.sum():6.0f} - moves ${cost.sum():4.0f} ({moves:6,.0f} a day) - server ${len(d)}"
            f" = ${net.sum():6.0f} | days up {int((net > 0).sum()):2d} worst day ${net.min():5.0f} | without best coin ${net.sum() - b.max():5.0f}, best day ${net.sum() - net.max():5.0f}")


if __name__ == "__main__":
    what, W = sys.argv[1], int(os.environ.get("ARB_WORKERS", 10))
    if what == "counts":
        fs = sorted(glob.glob(os.path.join(sys.argv[2], "*.csv.gz")))
        with ProcessPoolExecutor(min(W, 6), initializer=low) as ex: rows = [y for z in ex.map(counts_day, fs) for y in z]
        pd.DataFrame(rows).to_parquet(os.path.join(sys.argv[3], "moves_bands.parquet")); print("coin days", len(rows)); sys.exit()
    out, year = sys.argv[2], sys.argv[3]; counts = pd.read_parquet(os.path.join(out, "moves_bands.parquet"))
    if what == "check":
        S = {"v1 band, no refusal of crossing orders, 7 positions": dict(v1band=1, cross=0, lev=1.4, brake=None), "new band, no refusal": dict(cross=0, lev=1.4, brake=None), "new band, with refusal": dict(lev=1.4, brake=None), "new band, with refusal, cash at 1x": dict(brake=None), "the same with the emergency brake": {}}
        for sp, e in SPEEDS.items():
            F, META, n = run(out, year, {k: {**v, **e} for k, v in S.items()}, W); print(f"{year} | {sp} | {n} coin days with jumps")
            for lab, (f, moved) in F.items(): print("  " + line(lab, *book(f, META, year, {**S[lab], **e}, counts)), f"| moves counted on the jump days alone: {moved:,}")
        sys.exit()
    def row(s, sp, e, f, META):
        b = book(f, META, year, {**s, **e}, counts); return dict(setting=json.dumps(s), speed=sp, fills=len(b[0]), won=float(np.mean(b[0].pnl > 0)) if len(b[0]) else 0.0, gross=b[1].sum(), moves=b[2].sum(), moves_day=b[5], net=b[3].sum(), worst_day=b[3].min(), dropped=b[4], braked=b[6], first6=b[3].iloc[:6].sum(), last6=b[3].iloc[6:].sum())

    def table(rows, head):
        r = pd.DataFrame(rows); p = r.pivot(index="setting", columns="speed", values="net")[list(SPEEDS)]; p["worst of the three"] = p.min(axis=1); a = r[r.speed == list(SPEEDS)[0]].set_index("setting"); w = r[r.speed == list(SPEEDS)[-1]].set_index("setting")
        p["fills"], p["won"], p["moves a day"], p["worst day"], p["brake stopped"], p["slow: first 6 days"], p["slow: last 6 days"] = a.fills, a.won.round(2), a.moves_day.round(0), a.worst_day.round(0), a.braked, w.first6.round(0), w.last6.round(0)
        pd.set_option("display.width", 340); pd.set_option("display.max_colwidth", 70); pd.set_option("display.max_rows", 200); print(head); print(p.sort_values("worst of the three", ascending=False).round({c: 0 for c in p.columns if c != "won"}).to_string()); return r

    if what in ("grid", "rebook") and year == "2026": sys.exit("the unseen year is read only by 'final'")
    if what == "grid":
        name, S = sys.argv[4], json.loads(sys.argv[5]); t0 = time.time(); rows = []
        for sp, e in SPEEDS.items():
            F, META, n = run(out, year, {json.dumps(s): {**s, **e} for s in S}, W)
            for s in S:
                f, moved = F[json.dumps(s)]; rows.append(row(s, sp, e, f, META))
                f.assign(setting=json.dumps(s), speed=sp).to_parquet(os.path.join(out, f"v2_{name}_{len(rows)}.parquet")) if len(f) else None
        table(rows, f"{year}, {n} coin days with jumps, net dollars in 12 days on ${CASH:,.0f} ({time.time() - t0:.0f} s)").to_parquet(os.path.join(out, f"v2_grid_{name}_{year}.parquet")); sys.exit()
    if what == "rebook":
        name = sys.argv[4]; META = pd.read_parquet(os.path.join(out, f"meta_{year}.parquet")); rows = []
        for fn in sorted(glob.glob(os.path.join(out, f"v2_{name}_[0-9]*.parquet")), key=lambda x: int(x.rsplit("_", 1)[1][:-8])):
            f = pd.read_parquet(fn); s, sp = json.loads(f.setting.iloc[0]), f.speed.iloc[0]; rows.append(row(s, sp, SPEEDS[sp], f.drop(columns=["setting", "speed"]), META))
        table(rows, f"{year}, fills of the grid '{name}' booked again, net dollars in 12 days on ${CASH:,.0f}"); sys.exit()
    if what == "final":
        S = json.loads(sys.argv[4]); S = S if isinstance(S, list) else [S]
        if year == "2026":
            with open(os.path.join(HERE, "holdout_reads.txt"), "a") as h: h.write(time.strftime("%Y-%m-%d %H:%M:%S") + " WIDE2 " + json.dumps(S) + "\n")
        for k, s in enumerate(S):
            print(f"\n{year} | setting {k + 1}: {json.dumps(s)}")
            for sp, e in SPEEDS.items():
                F, META, n = run(out, year, {"frozen": {**s, **e}}, W); f, moved = F["frozen"]; b = book(f, META, year, {**s, **e}, counts); print("  " + line(sp, *b)); f = b[0]
                if sp == list(SPEEDS)[0] and len(f):
                    print("     by day:", b[3].round(0).astype(int).to_dict()); print("     by distance of the order:", f.assign(u=f.pnl * f.usd).groupby("X").u.agg(["size", "sum"]).round(0).to_dict("index"))
                    print(f.sort_values("pnl")[["day", "coin", "side", "X", "usd", "away", "deep", "secs", "pnl"]].round(4).pipe(lambda q: pd.concat([q.head(6), q.tail(4)])).to_string(index=False)); f.to_parquet(os.path.join(out, f"v2_final_{year}_{k + 1}.parquet"))
