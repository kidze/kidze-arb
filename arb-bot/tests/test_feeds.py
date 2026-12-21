"""Forty seconds of live messages from both exchanges (public feeds, no account): do they say what the bot assumes?
1. Hyperliquid trades: side "B" means the buyer was the aggressor (it trades at the selling side of the book), "A" the seller.
2. The order book with "fast": how many pictures a second, how many levels, how late; and how many come without "fast".
3. Bybit: when one message holds several trades, the last one is the newest.
usage: test_feeds.py [seconds]"""
import asyncio, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bot"))
import aiohttp, websockets, bot as B
COINS = ["BTC", "ETH", "SOL", "HYPE"]


async def hl(fast, secs, off, got):
    async with websockets.connect(B.HL_WS, open_timeout=20, max_size=2**24) as ws:
        for c in COINS:
            sub = {"type": "l2Book", "coin": c}
            if fast:
                sub["fast"] = True
                await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "trades", "coin": c}}))
            await ws.send(json.dumps({"method": "subscribe", "subscription": sub}))
        end, since, best = time.time() + secs, time.time() + off - 1, {}
        while time.time() < end:
            try: d = json.loads(await asyncio.wait_for(ws.recv(), 5))
            except asyncio.TimeoutError: continue
            ch, x = d.get("channel"), d.get("data")
            if ch == "l2Book":
                got["book", fast].append((x["coin"], time.time() + off - x["time"] / 1000, len(x["levels"][0]), len(x["levels"][1]), set(x["levels"][0][0]) if x["levels"][0] else set()))
                if x["levels"][0] and x["levels"][1]: best[x["coin"]] = (float(x["levels"][0][0]["px"]), float(x["levels"][1][0]["px"]))
            elif ch == "trades" and fast:
                for z in x:
                    if z["time"] / 1000 >= since and z["coin"] in best:
                        bid, ask = best[z["coin"]]; p = float(z["px"]); got["trade"].append((z["side"], "ask" if abs(p - ask) < abs(p - bid) else "bid", time.time() + off - z["time"] / 1000, set(z)))
            elif ch == "error": got["error"].append(str(x)[:200])


async def bybit(secs, got):
    async with websockets.connect(B.BY_WS, open_timeout=20) as ws:
        await ws.send(json.dumps({"op": "subscribe", "args": [f"publicTrade.{c}USDT" for c in COINS]})); end = time.time() + secs
        while time.time() < end:
            try: d = json.loads(await asyncio.wait_for(ws.recv(), 5))
            except asyncio.TimeoutError: continue
            if d.get("topic", "").startswith("publicTrade."): x = d["data"]; got["bybit"].append((len(x), all(a["T"] <= b["T"] for a, b in zip(x, x[1:])), "p" in x[-1]))


async def main(secs):
    b = B.Bot(); got = {("book", True): [], ("book", False): [], "trade": [], "bybit": [], "error": []}
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as http: await b.clock(http)
    await asyncio.gather(hl(True, secs, b.offset, got), hl(False, secs, b.offset, got), bybit(secs, got)); ok = True; mid = lambda v: sorted(v)[len(v) // 2] if v else float("nan")
    tr = got["trade"]; right = sum((s == "B") == (w == "ask") for s, w, _, _ in tr); sides = {s for s, _, _, _ in tr}
    good = len(tr) >= 20 and right >= 0.9 * len(tr) and sides <= {"A", "B"} and all({"coin", "px", "sz", "time", "side"} <= k for _, _, _, k in tr); ok &= good
    print(f"{'OK ' if good else 'NOT OK'} Hyperliquid trades: {len(tr)} seen, sides {sorted(sides)}; \"B\" traded at the selling side of the book and \"A\" at the buying side in {right} of {len(tr)}; they arrive {mid([l for _, _, l, _ in tr]) * 1000:.0f} ms late")
    for fast in (True, False):
        bk = got["book", fast]; per = len(bk) / secs / len(COINS); lv = mid([min(a, c) for _, _, a, c, _ in bk]); late = mid([l for _, l, _, _, _ in bk])
        good = (per >= 1 and lv >= 5 and all({"px", "sz"} <= k for *_, k in bk)) if fast else True; ok &= good
        print(f"{'OK ' if good else 'NOT OK'} order book {'with' if fast else 'without'} \"fast\": {per:.2f} pictures a second per coin, {lv} levels a side in the middle case, {late * 1000:.0f} ms late")
    by = got["bybit"]; many = [x for x in by if x[0] > 1]; good = len(by) >= 20 and all(x[1] and x[2] for x in by); ok &= good
    print(f"{'OK ' if good else 'NOT OK'} Bybit: {len(by)} messages, {len(many)} with several trades; the last trade is the newest in {sum(x[1] for x in many)} of {len(many)}")
    if got["error"]: print("Hyperliquid answered with errors:", got["error"][:3])
    print("all as the bot assumes" if ok else "SOMETHING IS NOT AS THE BOT ASSUMES"); return ok


if __name__ == "__main__":
    sys.exit(not asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 40)))
