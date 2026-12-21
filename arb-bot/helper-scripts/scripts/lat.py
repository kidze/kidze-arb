"""How far away are the exchanges from this PC, and how wrong is its clock? Public time requests only."""
import asyncio, time, aiohttp, statistics as st
async def main():
    async with aiohttp.ClientSession() as s:
        off, rtt = [], []
        for _ in range(12):
            a = time.time(); r = await (await s.get("https://api.bybit.com/v5/market/time")).json(); b = time.time(); off.append(int(r["result"]["timeNano"]) / 1e9 - (a + b) / 2); rtt.append(b - a)
        print(f"Bybit: round trip {st.median(rtt[2:]) * 1000:.0f} ms | this PC's clock is {-st.median(off[2:]) * 1000:+.0f} ms against Bybit's")
        rtt = []
        for _ in range(8):
            a = time.time(); await (await s.post("https://api.hyperliquid.xyz/info", json={"type": "exchangeStatus"})).read(); rtt.append(time.time() - a)
        print(f"Hyperliquid: round trip {st.median(rtt[2:]) * 1000:.0f} ms")
asyncio.run(main())
