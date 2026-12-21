"""Do the spikes still happen right now, and on ordinary days? Hyperliquid keeps 5,000 candles: 3.5 days of one-minute ones, 52 days of 15-minute ones.
Counted is only what is certain from candles: the low of a candle on Hyperliquid is more than 3% below the lowest price Bybit saw in that candle and the one before (highs the same way).
The same count on the recorded first-of-month days shows what to compare with.
usage: wide_recent.py pull <out folder> <minutes per candle: 1, 5 or 15>      wide_recent.py count <out folder> <folder with hl/, ref/, meta_*.parquet> <minutes>
       wide_recent.py money <out folder> <minutes>      what the frozen rules would have earned on these days with the certain fills only"""
import glob, json, os, sys, time, urllib.request
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
X = float(os.environ.get("ARB_X", 0.03))        # distance of the order; 0.03 is the frozen first order, ARB_X=0.05 looks at the second one
BAR = int(sys.argv[-1]) if sys.argv[-1].isdigit() else 1


def ask(url, body=None):
    for k in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(url, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}), timeout=30))
        except Exception as e: err = e; time.sleep(3 + 5 * k)
    raise err


def bybit(path):
    """A list from Bybit; an answer without one (too many requests, for example) is asked again."""
    for k in range(6):
        d = ask("https://api.bybit.com/v5/market/" + path)
        if "list" in (d.get("result") or {}): return d["result"]["list"]
        print("Bybit:", d.get("retCode"), d.get("retMsg"), path[:80], flush=True); time.sleep(2 + 4 * k)
    return []


def pull(out):
    os.makedirs(out, exist_ok=True); meta, ctx = ask("https://api.hyperliquid.xyz/info", dict(type="metaAndAssetCtxs")); last = {x["symbol"]: float(x["lastPrice"] or 0) for x in bybit("tickers?category=linear")}; used, t0, n = 0, time.time(), 0
    for u, c in zip(meta["universe"], ctx):
        if u.get("isDelisted") or float(c["dayNtlVlm"]) < 2e5 or not c.get("midPx"): continue
        name = u["name"]; base, unit = (name[1:], 1000) if name[:1] == "k" and name[1:].isupper() else (name, 1); s = next((y + "USDT" for y, f in ((base, 1), ("1000" + base, 1000), (base + "1000", 1000), ("10000" + base, 10000), ({"PUMP": "PUMPFUN"}.get(base, base), 1)) if last.get(y + "USDT") and abs(last[y + "USDT"] / f * unit / float(c["midPx"]) - 1) < .05), None)
        if not s: continue
        while used > 9.5 * (time.time() - t0) + 200: time.sleep(0.3)                          # about half of what Hyperliquid allows
        end = int(time.time() * 1000); h = ask("https://api.hyperliquid.xyz/info", dict(type="candleSnapshot", req=dict(coin=name, interval=f"{BAR}m", startTime=end - 4999 * 60000 * BAR, endTime=end))); used += 104; h = np.array([[x["t"], x["h"], x["l"], x["c"], float(x["v"]) * float(x["c"])] for x in h], "f8"); b = []
        for k in range(5): e = end - k * 1000 * 60000 * BAR; b += bybit(f"kline?category=linear&symbol={s}&interval={BAR}&limit=1000&end={e}"); time.sleep(0.25)
        b = np.array(sorted([[float(x[0]), float(x[2]), float(x[3]), float(x[4]), float(x[6])] for x in b])); b = b[np.unique(b[:, 0], return_index=True)[1]]; np.savez(os.path.join(out, name + ".npz"), h=h, b=b); n += 1
    print(time.strftime("%H:%M:%S"), "coins", n)


def count(h, b):
    """h, b: time (ms), high, low, close[, dollars] per minute. Returns the certain spikes."""
    i = pd.DataFrame(b[:, 1:4], index=b[:, 0].astype("i8"), columns=["bh", "bl", "bc"]); z = pd.DataFrame(h[:, 1:4], index=h[:, 0].astype("i8"), columns=["hh", "hl", "hc"]).reindex(range(int(i.index[0]), int(i.index[-1]) + 1, 60000 * BAR)); i = i.reindex(z.index).ffill(); r = (z.hc.ffill() / i.bc).rolling(10, min_periods=5).median().shift(1)
    lo, hi = np.minimum(i.bl, i.bl.shift(1)) * r, np.maximum(i.bh, i.bh.shift(1)) * r; buy, sell = z.hl < lo * (1 - X), z.hh > hi * (1 + X); out = []
    for side, k, dep in ((1, buy, z.hl / lo - 1), (-1, sell, z.hh / hi - 1)):
        last = 0
        for t in z.index[k.fillna(False)]:
            if t - last > 120000 * BAR: out.append((t, side, float(dep[t])))
            last = t
    return out


def day1(a):
    w, n = a; H, R = np.load(f"{w}/hl/{n}.npy"), np.load(f"{w}/ref/{n}.npy"); mk = lambda t, p: pd.Series(p, index=pd.Index((t // (60 * BAR) * 60000 * BAR).astype("i8"))).groupby(level=0).agg(["max", "min", "last"]).reset_index().to_numpy("f8"); return [(n, *x) for x in count(mk(H[:, 0], H[:, 1]), mk(R[:, 0], R[:, 1]))]


def trades(h, b, w):
    """The frozen rules on candles. w: candles for the usual ratio. Only certain fills; the exit waits for a candle that CLOSES within 0.5% of the fair price (the bot needs a moment, a candle up to 15 minutes), or a day."""
    i = pd.DataFrame(b[:, 1:4], index=b[:, 0].astype("i8"), columns=["bh", "bl", "bc"]); z = pd.DataFrame(h[:, 1:5], index=h[:, 0].astype("i8"), columns=["hh", "hl", "hc", "v"]); z = z.reindex(range(int(max(i.index[0], z.index[0])), int(min(i.index[-1], z.index[-1])) + 1, 60000 * BAR)); i = i.reindex(z.index).ffill()
    T, hc, bc, v = z.index.to_numpy(), z.hc.ffill().to_numpy(), i.bc.to_numpy(), z.v.fillna(0); day = v.rolling(1440 // BAR, min_periods=720 // BAR).sum().shift(1).to_numpy(); r = pd.Series(hc / bc, index=z.index).rolling(w, min_periods=w).median().shift(1).to_numpy(); lo, hi = np.minimum(i.bl, i.bl.shift(1)).to_numpy() * r, np.maximum(i.bh, i.bh.shift(1)).to_numpy() * r; v = v.to_numpy(); out = []
    for d, hit in ((1, z.hl.to_numpy() < lo * (1 - X)), (-1, z.hh.to_numpy() > hi * (1 + X))):
        free = 0
        for k in np.flatnonzero(hit & (day >= 2e5)):
            if T[k] < free: continue
            gap = d * (hc[k:k + 1440 // BAR + 1] / (bc[k:k + 1440 // BAR + 1] * r[k]) - 1); back = np.flatnonzero(abs(gap) <= .005); j = int(back[0]) if len(back) else len(gap) - 1; worst = float(gap[:j + 1].min()); free = T[k] + (j + 1) * 60000 * BAR
            out.append(dict(t=T[k], end=T[k] + j * 60000 * BAR, side=d, back=len(back) > 0, hours=j * BAR / 60, usd=min(2000.0, v[k]), worst=X + worst, res=1 / (1 - X) - 1 + gap[j] - (1.5e-4 + 4.5e-4 + 2 * 5.5e-4 + 2 * 5e-4) if d > 0 else 1 - 1 / (1 + X) + gap[j] - (1.5e-4 + 4.5e-4 + 2 * 5.5e-4 + 2 * 5e-4), ratio=r[k]))
    return out


def money(out):
    A, first, end = [], 1e18, 0
    for w in {1: (10,), 5: (2, 3, 6), 15: (1, 2, 4)}[BAR]:
        q = []
        for f in sorted(glob.glob(out + "/*.npz")): z = np.load(f); first, end = min(first, z["h"][0, 0]), max(end, z["h"][-1, 0]); q += [dict(coin=os.path.basename(f)[:-4], **x) for x in trades(z["h"], z["b"], w)]
        q = pd.DataFrame(q).sort_values("t"); q["pnl"] = q.res * q.usd; days = (end - first) / 86400000; open_, keep = [], []
        for x in q.itertuples(): open_ = [e for e in open_ if e > x.t]; ok = len(open_) < 7; keep.append(ok); open_ += [x.end] if ok else []
        q = q[keep]; c = q.groupby("coin").pnl.sum().sort_values(); dd = q.groupby(pd.to_datetime(q.t, unit="ms").dt.strftime("%m-%d")).pnl.sum(); print(f"usual ratio from {w * BAR} minutes, {days:.1f} days: {len(q)} certain fills ({len(q) / days:.1f} a day), won {(q.pnl > 0).mean():.0%}, ${q.pnl.sum():.0f} = ${q.pnl.sum() / days:.1f} a day | without the best coin ${q.pnl.sum() - c.max():.0f}, without the best day ${q.pnl.sum() - dd.max():.0f} | worst day ${dd.min():.0f} | not back within a day: {int((~q.back).sum())} | deepest paper loss of one position {q.worst.min():.1%}"); A.append(q)
    q = A[1 if len(A) > 1 else 0]; q["when"] = pd.to_datetime(q.t, unit="ms").dt.strftime("%m-%d %H:%M"); print(q.groupby(q.when.str[:2]).pnl.agg(["size", "sum"]).round().T.to_string()); print(q.sort_values("pnl")[["when", "coin", "side", "usd", "hours", "back", "worst", "ratio", "pnl"]].round(3).pipe(lambda x: pd.concat([x.head(10), x.tail(4)])).to_string(index=False)); print("coins", q.groupby("coin").pnl.agg(["size", "sum"]).sort_values("sum").round().T.to_string())


if __name__ == "__main__":
    if sys.argv[1] == "money": money(sys.argv[2]); sys.exit()
    if sys.argv[1] == "pull": pull(sys.argv[2]); sys.exit()
    out, w = sys.argv[2:4]; r, n, first, end = [], 0, 1e18, 0
    for f in sorted(glob.glob(out + "/*.npz")):
        z = np.load(f); n += 1; first, end = min(first, z["h"][0, 0]), max(end, z["h"][-1, 0]); r += [(os.path.basename(f)[:-4], *x) for x in count(z["h"], z["b"])]
    r = pd.DataFrame(r, columns=["coin", "t", "side", "deep"]); d = (end - first) / 86400000; print(f"last {d:.2f} days, {n} coins: {len(r)} certain spikes of 3% = {len(r) / d:.1f} a day"); r["when"] = pd.to_datetime(r.t, unit="ms").dt.strftime("%m-%d %H:%M"); print(r.groupby(r.when.str[:2]).size().to_dict(), "coins:", r.coin.value_counts().head(10).to_dict()); print(r.sort_values("t").tail(12)[["when", "coin", "side", "deep"]].round(3).to_string(index=False)); q = r.groupby(pd.to_datetime(r.t, unit="ms").dt.date).size(); print("most on one day:", q.sort_values().tail(4).to_dict(), "| the last seven days:", int((r.t > end - 7 * 86400000).sum()))
    for y in ("2025", "2026"):
        m = pd.read_parquet(f"{w}/meta_{y}.parquet"); m = m[(m.far >= .015) & (m.past >= 2e5) & ~m.sym.str.contains(":")]; names = [x for x in m.day + "_" + m.sym if os.path.exists(f"{w}/ref/{x}.npy")]
        with ProcessPoolExecutor(6) as ex: q = [x for z in ex.map(day1, [(w, x) for x in names], chunksize=8) for x in z]
        print(f"recorded first days of {y}: {len(q)} certain spikes = {len(q) / 12:.1f} a day", pd.Series([x[0][5:7] for x in q]).value_counts().sort_index().to_dict())
