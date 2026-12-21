"""How many dollars traded around a wide order's fill on Lighter, Aster or Bybit? 1-minute candles of the 4 hours of each fill found by wide.py.
usage: wide_size.py <events.parquet> <X> <out.parquet>"""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aiohttp, numpy as np, pandas as pd, pull
pull.LIM["LT"] = pull.Limiter(40, 2); DATA = os.environ["ARB_DATA"]; X = float(sys.argv[2]); z = np.load(DATA + "/panel.npz", allow_pickle=True); T, coins, C, Hi, Lo, sym = (z[k] for k in ("T", "coins", "C", "H", "L", "sym")); VEN = ["LT", "HL", "AS", "BY", "BN"]; ci = {c: i for i, c in enumerate(coins)}
ev = pd.read_parquet(sys.argv[1]); ev = ev[(ev.X == X) & ev.on.isin(["LT", "AS", "BY"])].reset_index(drop=True); mk = pd.read_parquet(DATA + "/markets.parquet"); mid = {r.sym: r.mid for r in mk[mk.venue == "LT"].itertuples()}


async def bars(s, v, name, a, b):
    if v == "LT": r = await pull.req(s, v, 1, pull.LT + "candles", params=dict(market_id=int(mid[name]), resolution="1m", start_timestamp=a, end_timestamp=b - 1, count_back=300)); x = [(q["t"], q["h"], q["l"], q.get("V", 0)) for q in r.get("c") or []]
    elif v == "AS": r = await pull.req(s, v, 2, pull.AS + "klines", params=dict(symbol=name, interval="1m", startTime=a, endTime=b - 1, limit=300)); x = [(q[0], float(q[2]), float(q[3]), float(q[7])) for q in r]
    else: r = await pull.req(s, v, 1, pull.BY + "kline", params=dict(category="linear", symbol=name, interval="1", start=a, end=b - 1, limit=300)); x = [(int(q[0]), float(q[2]), float(q[3]), float(q[6])) for q in r["result"]["list"]]
    return np.array(x, "f8").reshape(-1, 4)


async def main():
    res = []
    async with aiohttp.ClientSession(headers={"User-Agent": "Mozilla/5.0"}) as s:
        async def one(r):
            i, v, k = ci[r.coin], VEN.index(r.on), int((r.t - T[0]) // 14400000); oth = [j for j in range(5) if j != v]
            try: m = await bars(s, r.on, str(sym[i, v]), int(r.t) - 14400000, int(r.t))
            except Exception as e: res.append(dict(r._asdict(), err=repr(e)[:60])); return
            if not len(m): res.append(dict(r._asdict(), err="no candles")); return
            # unit of the 1-minute candles against the panel (powers of ten)
            ratio = C[k - 1, i, v] / C[k - 1, i, oth]; p = (1 - X) * np.nanmin(Lo[k, i, oth] * ratio) if r.side > 0 else (1 + X) * np.nanmax(Hi[k, i, oth] * ratio); u = 10.0 ** np.round(np.log10(np.nanmedian(m[:, 1]) / C[k, i, v])); h, l = m[:, 1] / u, m[:, 2] / u
            bad = l < p if r.side > 0 else h > p; part = np.clip((p - l) / np.maximum(h - l, 1e-12), 0, 1) if r.side > 0 else np.clip((h - p) / np.maximum(h - l, 1e-12), 0, 1); res.append(dict(r._asdict(), err="", minutes=int(bad.sum()), usd_minutes=float(m[bad, 3].sum()), usd_beyond=float((m[:, 3] * part)[bad].sum()), first_minute=float((m[:, 3] * part)[bad][0]) if bad.any() else 0.0))
        await asyncio.gather(*(one(r) for r in ev.itertuples(index=False)))
    d = pd.DataFrame(res); d.to_parquet(sys.argv[3]); print("not found", d[d.err != ""].groupby(["on", "err"]).size().to_dict()); d = d[d.err == ""]; d["got"] = np.minimum(d.first_minute, 1000.0)
    for v, g in d.groupby("on"): print(v, "fills", len(g), "| dollars beyond the order in its first minute: 10%, 25%, half, 75%, 90% of cases", g.first_minute.quantile([.1, .25, .5, .75, .9]).round(0).astype(int).tolist(), f"| at least $1,000 in {np.mean(g.first_minute >= 1000):.0%} | result with what was there, at most $1,000: ${(g.res * g.got).sum():,.0f} instead of ${(g.res * 1000).sum():,.0f}")

asyncio.run(main())
