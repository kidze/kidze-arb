"""Public data only. What have the real far-order accounts earned? (Hyperliquid publishes every account's value and profit history.)"""
import asyncio, json, sys, collections, time
import aiohttp
HL = "https://api.hyperliquid.xyz/info"
async def main():
    case = json.load(open(sys.argv[1]))
    tr = case["hyperliquid"]; low = min(x[1] for x in tr)
    who = collections.Counter()
    for x in tr:
        if x[1] <= low * 1.012 and x[3] == "A" and len(x) >= 6:
            who[x[4]] += x[1] * x[2]
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as http:
        async def ask(body):
            async with http.post(HL, json=body) as r:
                return await r.json()
        for addr in [a for a, _ in who.most_common(8)]:
            if not any(addr.startswith(p) for p in ("0x6f36", "0x2fae", "0xea0e", "0x65ae")):
                continue
            pf = dict(await ask({"type": "portfolio", "user": addr})); await asyncio.sleep(1.5)
            print(f"\n{addr[:6]}..{addr[-4:]}")
            for k in ("day", "week", "month", "allTime"):
                p = pf.get(k)
                if not p:
                    continue
                av, pn = p["accountValueHistory"], p["pnlHistory"]
                if not av:
                    continue
                t0, t1 = av[0][0] / 1000, av[-1][0] / 1000
                vals = [float(v) for _, v in av]
                print(f"   {k:8s} {time.strftime('%Y-%m-%d', time.gmtime(t0))} to {time.strftime('%Y-%m-%d', time.gmtime(t1))} ({(t1 - t0) / 86400:6.1f} days): profit ${float(pn[-1][1]) - float(pn[0][1]):+10,.2f} | account value from ${vals[0]:,.0f} to ${vals[-1]:,.0f} (middle ${sorted(vals)[len(vals) // 2]:,.0f}, lowest ${min(vals):,.0f}) | volume ${float(p.get('vlm', 0)):,.0f}")
            fills = await ask({"type": "userFills", "user": addr}); await asyncio.sleep(8)
            if fills:
                ts = [f["time"] / 1000 for f in fills]
                span = (max(ts) - min(ts)) / 86400
                pnl = sum(float(f["closedPnl"]) for f in fills); fee = sum(float(f["fee"]) for f in fills)
                maker = sum(not f["crossed"] for f in fills)
                ntl = sum(float(f["px"]) * float(f["sz"]) for f in fills)
                coins = collections.Counter(f["coin"] for f in fills)
                print(f"   last {len(fills)} fills cover {span:.1f} days: traded ${ntl:,.0f}, closed profit ${pnl:+,.2f}, fees ${fee:,.2f}, net ${pnl - fee:+,.2f} | resting fills {maker} of {len(fills)} | coins {len(coins)}, busiest {coins.most_common(5)}")
                rl = await ask({"type": "userRateLimit", "user": addr}); await asyncio.sleep(1.5)
                print(f"   requests: {json.dumps(rl)[:200]}")
asyncio.run(main())
