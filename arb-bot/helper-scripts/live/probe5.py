"""Public data only. One account with many ETH orders: are the orders far from the market counted in the margin the exchange holds?"""
import asyncio, json
import aiohttp
HL = "https://api.hyperliquid.xyz/info"
async def main():
    makers = [m for m, v in json.load(open("makers.json"))]
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as http:
        async def ask(body):
            async with http.post(HL, json=body) as r:
                return await r.json()
        for pre, coin in (("0x7684", "ETH"), ("0xc191", "ETH"), ("0x33ad", "ZEC")):
            addr = next(m for m in makers if m.startswith(pre))
            oo, a, st = await asyncio.gather(ask({"type": "frontendOpenOrders", "user": addr}), ask({"type": "activeAssetData", "user": addr, "coin": coin}), ask({"type": "clearinghouseState", "user": addr}))
            mark, lev = float(a["markPx"]), a["leverage"]["value"]
            o = [(float(x["limitPx"]), float(x["sz"]), x["side"]) for x in oo if x["coin"] == coin and not x.get("reduceOnly") and not x.get("isTrigger")]
            pos = next((float(p["position"]["szi"]) for p in st["assetPositions"] if p["position"]["coin"] == coin), 0.0)
            buys, sells = [(p, s) for p, s, d in o if d == "B"], [(p, s) for p, s, d in o if d == "A"]
            diff = float(a["availableToTrade"][1]) - float(a["availableToTrade"][0])
            print(f"\n{pre} {coin}: mark {mark}, leverage {lev}, position {pos:+.4f} coins | {len(buys)} buy orders, {len(sells)} sell orders | the exchange says: free to sell minus free to buy = {diff:,.0f}")
            for far in (0.0, 0.01, 0.03, 0.05):
                b = sum(p * s for p, s in buys if 1 - p / mark >= far); s_ = sum(p * s for p, s in sells if p / mark - 1 >= far)
                print(f"   orders at least {far:.0%} from the market: buys ${b:12,.0f} ({sum(1 - p / mark >= far for p, s in buys)}), sells ${s_:12,.0f} ({sum(p / mark - 1 >= far for p, s in sells)})")
            for name, f in (("order price", lambda p: p), ("mark price", lambda p: mark)):
                B, S_ = sum(f(p) * s for p, s in buys), sum(f(p) * s for p, s in sells)
                worst_buy, worst_sell = abs(pos * mark + B), abs(pos * mark - S_)
                print(f"   if ALL orders count, valued at the {name}: buy side {worst_buy:,.0f}, sell side {worst_sell:,.0f} -> predicted difference {(worst_buy - worst_sell) / lev:,.0f}")
            near = lambda lim: (sum(p * s for p, s in buys if 1 - p / mark < lim), sum(p * s for p, s in sells if p / mark - 1 < lim))
            for lim in (0.01, 0.03):
                B, S_ = near(lim)
                print(f"   if only orders nearer than {lim:.0%} counted: predicted difference {(abs(pos * mark + B) - abs(pos * mark - S_)) / lev:,.0f}")
            await asyncio.sleep(3)
asyncio.run(main())
