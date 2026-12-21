"""Download funding rates and candles from public exchange endpoints. No keys, read-only.

  pull.py daily   daily candles for every perp on every venue (used to choose the universe)
  pull.py deep    funding + 4h candles for the chosen universe (needs universe.parquet)

Binance's futures API is deliberately not used: other programs on this PC share its limit.
"""
import asyncio, collections, json, os, pathlib, sys, time
import aiohttp, pandas as pd

DATA = pathlib.Path(os.environ.get("ARB_DATA") or os.path.join(os.environ["TEMP"], "claude-scratch", "arb", "data"))
T0 = int(pd.Timestamp("2025-01-01", tz="UTC").timestamp() * 1000)
NOW = int(time.time() * 1000)
HL, LT = "https://api.hyperliquid.xyz/info", "https://mainnet.zklighter.elliot.ai/api/v1/"
AS, BY = "https://fapi.asterdex.com/fapi/v1/", "https://api.bybit.com/v5/market/"


class Limiter:
    """Weight budget per rolling minute, well under each venue's published limit."""
    def __init__(self, per_min, conc, gap=0.0):
        self.per_min, self.sem, self.q, self.lock = per_min, asyncio.Semaphore(conc), collections.deque(), asyncio.Lock()
        self.gap, self.last = gap, 0.0

    async def take(self, w):
        async with self.lock:
            while True:
                now = time.monotonic()
                while self.q and now - self.q[0][0] > 60:
                    self.q.popleft()
                if sum(x[1] for x in self.q) + w <= self.per_min:
                    await asyncio.sleep(max(0.0, self.last + self.gap - now))
                    self.last = time.monotonic()
                    self.q.append((self.last, w))
                    return
                await asyncio.sleep(max(0.05, 60.05 - (now - self.q[0][0])))


LIM = {"HL": Limiter(920, 4), "LT": Limiter(55, 2), "AS": Limiter(1400, 6), "BY": Limiter(1500, 6, 0.04)}
FAIL = []


async def req(s, venue, w, url, body=None, params=None):
    lim = LIM[venue]
    for k in range(9):
        async with lim.sem:
            await lim.take(w)
            try:
                async with s.request("POST" if body else "GET", url, json=body, params=params) as r:
                    if r.status == 200:
                        j = await r.json(content_type=None)
                        if not (venue == "BY" and (j.get("retCode") == 10006 or "svc error" in str(j.get("retMsg")))):
                            return j
                        txt, st = f"in-body error {j.get('retMsg')}", 10006       # rate limit or a server hiccup: wait, retry
                    else:
                        txt, st = (await r.text())[:160], r.status
            except (aiohttp.ClientError, asyncio.TimeoutError, json.JSONDecodeError) as e:
                txt, st = repr(e)[:160], -1
        if st in (400, 404):
            raise RuntimeError(f"{venue} {st} {txt} {params or body}")
        await asyncio.sleep(65 if st in (403, 405, 418, 429) else 6 if st == 10006 else 2 * (k + 1))
    raise RuntimeError(f"{venue} gave up {st} {txt} {params or body}")


# ---- candles: list of (t_ms, o, h, l, c, usd_volume) -------------------------------------------------
async def candles(s, v, sym, mid, tf, t0, t1):
    step = {"1d": 86400000, "4h": 14400000, "1h": 3600000}[tf]
    out = []
    if v == "HL":
        r = await req(s, v, 20 + min(5000, (t1 - t0) // step) // 60 + 1, HL,
                      {"type": "candleSnapshot", "req": {"coin": sym, "interval": tf, "startTime": t0, "endTime": t1}})
        out = [(x["t"], *(float(x[k]) for k in "ohlc"), float(x["v"]) * (float(x["o"]) + float(x["c"])) / 2) for x in r or []]
    elif v == "LT":
        a = t0
        while a < t1:
            b = min(t1, a + 499 * step)
            r = await req(s, v, 1, LT + "candles", params=dict(market_id=mid, resolution=tf, start_timestamp=a, end_timestamp=b, count_back=500))
            out += [(x["t"], x["o"], x["h"], x["l"], x["c"], x.get("V", 0)) for x in r.get("c") or []]
            a = b + step
    elif v == "AS":
        a = t0
        while a < t1:
            r = await req(s, v, 5, AS + "klines", params=dict(symbol=sym, interval=tf, startTime=a, endTime=t1, limit=1000))
            out += [(x[0], *(float(y) for y in x[1:5]), float(x[7])) for x in r]
            if len(r) < 1000:
                break
            a = r[-1][0] + step
    elif v == "BY":
        a, iv = t0, {"1d": "D", "4h": "240", "1h": "60"}[tf]
        while a < t1:
            b = min(t1, a + 999 * step)
            r = await req(s, v, 1, BY + "kline", params=dict(category="linear", symbol=sym, interval=iv, start=a, end=b, limit=1000))
            if r.get("retCode") != 0:
                raise RuntimeError(f"BY {sym} {r.get('retMsg')}")
            out += [(int(x[0]), *(float(y) for y in x[1:5]), float(x[6])) for x in r["result"]["list"]]
            a = b + step
    return sorted({x[0]: x for x in out}.values())


# ---- funding: list of (t_ms settlement, rate paid by longs as a fraction, or USD per unit on Lighter) -
async def funding(s, v, sym, mid, t0, t1):
    out = []
    if v == "HL":
        a = t0
        while a < t1:
            b = min(t1, a + 500 * 3600000 - 1)
            r = await req(s, v, 45, HL, {"type": "fundingHistory", "coin": sym, "startTime": a, "endTime": b})
            out += [(x["time"], float(x["fundingRate"]), float(x["premium"])) for x in r or []]
            a = b + 1
    elif v == "LT":
        a = t0 // 1000
        while a < t1 // 1000:
            b = min(t1 // 1000, a + 749 * 3600)
            r = await req(s, v, 1, LT + "fundings", params=dict(market_id=mid, resolution="1h", start_timestamp=a, end_timestamp=b, count_back=750))
            out += [(x["timestamp"] * 1000, float(x["value"]) * (1 if x["direction"] == "long" else -1),
                     float(x["rate"]) * (1 if x["direction"] == "long" else -1)) for x in r.get("fundings") or []]
            a = b + 3600
    elif v == "AS":
        a = t0
        while a < t1:
            r = await req(s, v, 5, AS + "fundingRate", params=dict(symbol=sym, startTime=a, endTime=t1, limit=1000))
            out += [(x["fundingTime"], float(x["fundingRate"]), 0.0) for x in r]
            if len(r) < 1000:
                break
            a = r[-1]["fundingTime"] + 1
    elif v == "BY":
        b = t1
        while b > t0:
            r = await req(s, v, 1, BY + "funding/history", params=dict(category="linear", symbol=sym, startTime=t0, endTime=b, limit=200))
            if r.get("retCode") != 0:
                raise RuntimeError(f"BY {sym} {r.get('retMsg')}")
            x = r["result"]["list"]
            out += [(int(y["fundingRateTimestamp"]), float(y["fundingRate"]), 0.0) for y in x]
            if len(x) < 200:
                break
            b = int(x[-1]["fundingRateTimestamp"]) - 1
    return sorted({x[0]: x for x in out}.values())


async def markets(s):
    m = []
    for dex in ("", "xyz"):
        r = await req(s, "HL", 20, HL, {"type": "meta", "dex": dex})
        m += [dict(venue="HL", sym=x["name"], mid=0, dex=dex, live=not x.get("isDelisted", False), maxlev=x.get("maxLeverage")) for x in r["universe"]]
    r = await req(s, "LT", 1, LT + "orderBooks")
    m += [dict(venue="LT", sym=x["symbol"], mid=x["market_id"], dex="", live=x["status"] == "active", maxlev=None) for x in r["order_books"] if x["market_type"] == "perp"]
    r = await req(s, "AS", 5, AS + "exchangeInfo")
    m += [dict(venue="AS", sym=x["symbol"], mid=0, dex="", live=x["status"] == "TRADING", maxlev=None) for x in r["symbols"] if x.get("contractType") == "PERPETUAL"]
    for st in ("Trading", "Closed"):
        cur = ""
        while True:
            r = await req(s, "BY", 1, BY + "instruments-info", params=dict(category="linear", status=st, limit=1000, cursor=cur))
            m += [dict(venue="BY", sym=x["symbol"], mid=0, dex="", live=st == "Trading", maxlev=float(x["leverageFilter"]["maxLeverage"]))
                  for x in r["result"]["list"] if x["contractType"] == "LinearPerpetual" and x["quoteCoin"] == "USDT"]
            cur = r["result"].get("nextPageCursor") or ""
            if not cur:
                break
    return pd.DataFrame(m).drop_duplicates(["venue", "sym"], keep="first")


async def guarded(name, coro, done):
    try:
        r = await coro
    except Exception as e:
        FAIL.append(f"{name}: {e!r}"[:300])
        r = None
    done[0] += 1
    if done[0] % 50 == 0:
        print(time.strftime("%H:%M:%S"), done[0], "of", done[1], "failures", len(FAIL), flush=True)
    return r


async def main(stage, only=()):
    DATA.mkdir(parents=True, exist_ok=True)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60), headers={"User-Agent": "Mozilla/5.0"}) as s:
        if stage == "daily":
            f = DATA / "daily.parquet"
            old = pd.read_parquet(f) if f.exists() else pd.DataFrame(columns=["venue", "sym"])
            if f.exists():
                mk = pd.read_parquet(DATA / "markets.parquet")
            else:
                mk = await markets(s)
                mk.to_parquet(DATA / "markets.parquet")
            have = set(zip(old.venue, old.sym))
            mk = mk[[(v, y) not in have for v, y in zip(mk.venue, mk.sym)]]
            print("to fetch", len(mk), mk.groupby("venue").size().to_dict(), flush=True)
            done = [0, len(mk)]
            res = await asyncio.gather(*(guarded(f"{x.venue} {x.sym} 1d", candles(s, x.venue, x.sym, x.mid, "1d", T0, NOW), done) for x in mk.itertuples()))
            rows = [(x.venue, x.sym, *c) for x, r in zip(mk.itertuples(), res) if r for c in r]
            new = pd.DataFrame(rows, columns=["venue", "sym", "t", "o", "h", "l", "c", "usd"]).astype({k: float for k in "ohlc"} | {"usd": float})
            (pd.concat([old, new]) if len(old) else new).to_parquet(f)
            print("markets with candles", pd.read_parquet(f, columns=["venue", "sym"]).drop_duplicates().groupby("venue").size().to_dict())
        else:
            u = pd.read_parquet(DATA / ("universe_hl.parquet" if only == ("HL",) else "universe.parquet"))
            u = u[u.venue.isin(only)] if only else u
            (DATA / "fund").mkdir(exist_ok=True), (DATA / "c4h").mkdir(exist_ok=True)

            slots = asyncio.Semaphore(4 if only == ("HL",) else 400)      # finish coin by coin on the slow venue

            async def one(x):
              async with slots:
                tag = f"{x.venue}__{x.sym.replace(':', '~')}.parquet"
                f, c = DATA / "fund" / tag, DATA / "c4h" / tag
                if not c.exists():
                    r = await candles(s, x.venue, x.sym, x.mid, "4h", int(x.t0), NOW)
                    pd.DataFrame(r, columns=["t", "o", "h", "l", "c", "usd"]).astype(float).astype({"t": "int64"}).to_parquet(c)
                if not f.exists():
                    spans = json.loads(x.spans) if getattr(x, "spans", "") else [[int(x.t0), NOW]]
                    r = [y for a, b in spans for y in await funding(s, x.venue, x.sym, x.mid, a, min(b, NOW))]
                    pd.DataFrame(r, columns=["t", "rate", "aux"]).astype({"t": "int64"}).to_parquet(f)
            done = [0, len(u)]
            await asyncio.gather(*(guarded(f"{x.venue} {x.sym} deep", one(x), done) for x in u.itertuples()))
    (DATA / f"failures_{stage}_{''.join(only)}.txt").write_text("\n".join(FAIL), encoding="utf-8")
    print("DONE", stage, "failures", len(FAIL), *FAIL[:12], sep="\n  ", flush=True)
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], tuple(sys.argv[2:])))
