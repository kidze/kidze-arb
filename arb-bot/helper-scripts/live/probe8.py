"""Public data only. The fills of one real far-order account (0x6f36..5739: about $25 an order on 134 coins) over the last weeks, day by day."""
import asyncio, json, sys, collections, time
import aiohttp
HL = "https://api.hyperliquid.xyz/info"
async def main():
    case = json.load(open(sys.argv[1]))
    addr = next(x[4] for x in case["hyperliquid"] if len(x) >= 6 and x[4].startswith(sys.argv[2]))
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as http:
        async def ask(body):
            async with http.post(HL, json=body) as r:
                return await r.json()
        pf = dict(await ask({"type": "portfolio", "user": addr}))
        for k in ("perpWeek", "perpMonth", "perpAllTime"):
            p = pf[k]; av, pn = p["accountValueHistory"], p["pnlHistory"]
            vals = [float(v) for _, v in av]
            print(f"{k:12s} {time.strftime('%Y-%m-%d', time.gmtime(av[0][0] / 1000))} to {time.strftime('%Y-%m-%d', time.gmtime(av[-1][0] / 1000))}: profit ${float(pn[-1][1]) - float(pn[0][1]):+,.2f} | perp account from ${vals[0]:,.0f} to ${vals[-1]:,.0f}, lowest ${min(vals):,.0f}, highest ${max(vals):,.0f} | volume ${float(p['vlm']):,.0f}")
        p = pf["perpMonth"]
        print("perp account value and profit through the month:", [(time.strftime('%m-%d', time.gmtime(t / 1000)), round(float(v)), round(float(q))) for (t, v), (_, q) in list(zip(p["accountValueHistory"], p["pnlHistory"]))[::max(1, len(p["pnlHistory"]) // 16)]])
        end, fills = int(time.time() * 1000), []
        start = end - 40 * 86400000
        while True:
            await asyncio.sleep(7)
            part = await ask({"type": "userFillsByTime", "user": addr, "startTime": start, "endTime": end, "aggregateByTime": True})
            if not part:
                break
            fills += part
            if len(part) < 2000:
                break
            start = max(f["time"] for f in part) + 1
        json.dump(fills, open(f"fills_{sys.argv[2]}.json", "w"))
        print(len(fills), "fills in 40 days")
asyncio.run(main())
