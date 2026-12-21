"""Measure what it really costs to buy or sell a given dollar size, from live order books (public, no keys).
usage: depth.py <out.parquet> [HL LT AS BY]   appends one round over every market in universe.parquet"""
import asyncio, json, os, pathlib, sys, time
import aiohttp, numpy as np, pandas as pd, websockets
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pull import AS, BY, DATA, HL, LIM, Limiter, req

LIM["HL"] = Limiter(160, 2)      # leaves room for the history download on the same address
SIZES = (1000, 2500, 5000, 10000, 25000)


def walk(side, usd):
    """Average price paid for `usd` of notional. None when the visible book is too thin."""
    left = usd; qty = 0.0
    for p, q in side:
        take = min(left, p * q); qty += take / p; left -= take
        if left <= 1e-9:
            return usd / qty
    return None


def cost(bids, asks):
    if not bids or not asks or bids[0][0] >= asks[0][0]:
        return None
    mid = (bids[0][0] + asks[0][0]) / 2
    r = {"mid": mid, "half_spread": (asks[0][0] / mid - 1) * 1e4}
    for s in SIZES:
        a, b = walk(asks, s), walk(bids, s)
        r[f"s{s}"] = np.nan if a is None or b is None else ((a / mid - 1) + (1 - b / mid)) / 2 * 1e4   # bps from mid, per fill
    return r


async def rest(s, x):
    f = lambda L: [(float(p), float(q)) for p, q in L if float(q) > 0]
    if x.venue == "HL":
        j = await req(s, "HL", 2, HL, {"type": "l2Book", "coin": x.sym})
        b, a = ([(float(y["px"]), float(y["sz"])) for y in L] for L in j["levels"])
    elif x.venue == "AS":
        j = await req(s, "AS", 5, AS + "depth", params=dict(symbol=x.sym, limit=100)); b, a = f(j["bids"]), f(j["asks"])
    else:
        j = (await req(s, "BY", 1, BY + "orderbook", params=dict(category="linear", symbol=x.sym, limit=200)))["result"]; b, a = f(j["b"]), f(j["a"])
    return cost(b, a)


async def lighter(rows):
    """Lighter sends the whole book as the first message after a subscription."""
    out = {}
    for k in range(0, len(rows), 40):
        part = {int(r.mid): r for r in rows[k:k + 40]}
        async with websockets.connect("wss://mainnet.zklighter.elliot.ai/stream", open_timeout=20, max_size=2**26) as ws:
            for i in part:
                await ws.send(json.dumps({"type": "subscribe", "channel": f"order_book/{i}"}))
            t = time.time(); got = set()
            while len(got) < len(part) and time.time() - t < 20:
                try:
                    d = json.loads(await asyncio.wait_for(ws.recv(), 8))
                except asyncio.TimeoutError:
                    break
                if d.get("type") == "subscribed/order_book":
                    i = int(d["channel"].split(":")[1]); got.add(i)
                    b = sorted(((float(y["price"]), float(y["size"])) for y in d["order_book"]["bids"] if float(y["size"]) > 0), reverse=True)
                    a = sorted((float(y["price"]), float(y["size"])) for y in d["order_book"]["asks"] if float(y["size"]) > 0)
                    out[i] = cost(b, a)
    return out


async def main(out, venues):
    u = pd.read_parquet(DATA / "universe.parquet").query("live")
    u = u[u.venue.isin(venues)]
    res, t = [], int(time.time())
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30), headers={"User-Agent": "Mozilla/5.0"}) as s:
        async def one(x):
            try:
                c = await rest(s, x)
            except Exception as e:
                print(x.venue, x.sym, repr(e)[:120]); return
            if c: res.append(dict(t=t, venue=x.venue, sym=x.sym, coin=x.coin, **c))
        L = list(u[u.venue == "LT"].itertuples())
        lt, *_ = await asyncio.gather(lighter(L) if L else asyncio.sleep(0, {}), *(one(x) for x in u[u.venue != "LT"].itertuples()))
        res += [dict(t=t, venue="LT", sym=x.sym, coin=x.coin, **lt[int(x.mid)]) for x in L if lt.get(int(x.mid))]
    d = pd.DataFrame(res); out = pathlib.Path(out)
    if out.exists(): d = pd.concat([pd.read_parquet(out), d])
    d.to_parquet(out)
    print(time.strftime("%H:%M:%S"), "round", d.t.nunique(), d[d.t == t].groupby("venue").size().to_dict(), flush=True)

if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2:] or ["HL", "LT", "AS", "BY"]))
