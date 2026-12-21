"""Public data only. What this PC sees of Hyperliquid: round trip, coin rules, special lists, and what the live channels send."""
import asyncio, json, statistics, time, collections
import aiohttp, websockets
HL, WS = "https://api.hyperliquid.xyz/info", "wss://api.hyperliquid.xyz/ws"

async def main():
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as http:
        async def ask(body):
            a = time.perf_counter()
            async with http.post(HL, json=body) as r:
                d = await r.json()
            return d, time.perf_counter() - a
        st, _ = await ask({"type": "exchangeStatus"})
        print("exchangeStatus:", json.dumps(st)[:300])
        rt = []
        for i in range(40):
            _, dt = await ask({"type": "exchangeStatus"})
            rt.append(dt)
            await asyncio.sleep(0.25)
        rt.sort()
        print(f"round trip of a small request to Hyperliquid, 40 times: fastest {rt[0]*1000:.0f} ms, middle {rt[20]*1000:.0f} ms, 90% under {rt[36]*1000:.0f} ms, slowest {rt[-1]*1000:.0f} ms")
        (meta, ctx), _ = await ask({"type": "metaAndAssetCtxs"})
        cap, _ = await ask({"type": "perpsAtOpenInterestCap"})
        print("at the open-interest cap now:", cap)
        rows = []
        for u, c in zip(meta["universe"], ctx):
            if u.get("isDelisted") or float(c["dayNtlVlm"]) < 2e5 or not c.get("midPx"):
                continue
            rows.append((u, c))
        print(len(rows), "coins over $200k a day | keys of a coin:", sorted(rows[0][0]), "| keys of its numbers:", sorted(rows[0][1]))
        print("isolated only:", [u["name"] for u, c in rows if u.get("onlyIsolated") or u.get("marginMode")])
        print("highest leverage allowed, count per value:", sorted(collections.Counter(u["maxLeverage"] for u, c in rows).items()))
        fr = sorted(float(c["funding"]) for u, c in rows)
        print(f"funding per hour now: lowest {fr[0]*100:.4f}%, middle {fr[len(fr)//2]*100:.4f}%, highest {fr[-1]*100:.4f}%; coins beyond +-0.01% an hour: {sum(abs(f) > 1e-4 for f in fr)}")
        prem = sorted(abs(float(c["markPx"]) / float(c["oraclePx"]) - 1) for u, c in rows)
        print(f"mark price against oracle price: middle {prem[len(prem)//2]*100:.3f}%, largest {prem[-1]*100:.3f}%")
        json.dump([[u, c] for u, c in rows], open("meta.json", "w"))
        names = [u["name"] for u, c in rows]
    # live channels
    async with websockets.connect(WS, max_size=2**24) as ws:
        quiet = sorted(rows, key=lambda r: float(r[1]["dayNtlVlm"]))[3][0]["name"]
        for coin in ("BTC", quiet):
            await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "trades", "coin": coin}}))
        await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "bbo", "coin": "BTC"}}))
        await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "bbo", "coin": quiet}}))
        t0, first, nb, lat = time.time(), {}, collections.Counter(), []
        while time.time() - t0 < 12:
            try:
                d = json.loads(await asyncio.wait_for(ws.recv(), 3))
            except asyncio.TimeoutError:
                continue
            ch, x = d.get("channel"), d.get("data")
            if ch == "trades" and x:
                coin = x[0]["coin"]
                if coin not in first:
                    ages = [time.time() - z["time"] / 1000 for z in x]
                    first[coin] = (len(x), min(ages), max(ages))
                    print(f"first trades message for {coin}: {len(x)} trades, the newest {min(ages):.1f} s old, the oldest {max(ages):.1f} s old; keys {sorted(x[0])}")
            elif ch == "bbo":
                nb[x["coin"]] += 1
                lat.append(time.time() - x["time"] / 1000)
                if nb[x["coin"]] == 1:
                    print("bbo message:", json.dumps(x)[:260])
        print("bbo messages in 12 s:", dict(nb), f"| arrive {statistics.median(lat)*1000:.0f} ms after the exchange's time stamp (this PC's clock uncorrected)" if lat else "")
    # who are the makers: accounts on the resting side of trades, on all coins, for 75 seconds
    async with websockets.connect(WS, max_size=2**24) as ws:
        for n in names:
            await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "trades", "coin": n}}))
            await asyncio.sleep(0.02)
        t0, makers, since = time.time(), collections.Counter(), time.time()
        while time.time() - t0 < 75:
            try:
                d = json.loads(await asyncio.wait_for(ws.recv(), 3))
            except asyncio.TimeoutError:
                continue
            if d.get("channel") == "trades":
                for z in d["data"]:
                    if z["time"] / 1000 < since - 2 or len(z.get("users", ())) != 2:
                        continue
                    buyer, seller = z["users"]
                    makers[seller if z["side"] == "B" else buyer] += float(z["px"]) * float(z["sz"])
        print(len(makers), "accounts were on the resting side of a trade in 75 s")
        json.dump(makers.most_common(), open("makers.json", "w"))

asyncio.run(main())
