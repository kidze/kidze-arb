"""How often does Hyperliquid send the order book? Public feed, 40 seconds, several ways of asking, each on its own connection."""
import asyncio, json, time, statistics as st, websockets, sys
COINS = ["FARTCOIN", "INIT", "FET", "ZK"]
async def one(name, subs, secs=40):
    got = {}
    async with websockets.connect("wss://api.hyperliquid.xyz/ws", open_timeout=20, max_size=2**24) as ws:
        for s in subs: await ws.send(json.dumps({"method": "subscribe", "subscription": s}))
        t0 = time.time()
        while time.time() - t0 < secs:
            try: d = json.loads(await asyncio.wait_for(ws.recv(), 5))
            except asyncio.TimeoutError: continue
            ch, x = d.get("channel"), d.get("data")
            if ch == "error": print(name, "ERROR", str(x)[:200])
            if ch in ("l2Book", "bbo"): got.setdefault((ch, x["coin"]), []).append((time.time(), x["time"] / 1000))
    for k, v in got.items(): g = [b[0] - a[0] for a, b in zip(v, v[1:])] or [0]; print(f"{name:34s} {k[0]:7s} {k[1]:9s} {len(v):4d} messages in {secs} s | gap median {st.median(g):5.2f} s, largest {max(g):5.1f} s | late {st.median(a - b for a, b in v):.2f} s")
async def main():
    await asyncio.gather(one("plain", [{"type": "l2Book", "coin": c} for c in COINS]), one("fast", [{"type": "l2Book", "coin": c, "fast": True} for c in COINS]), one("five digits", [{"type": "l2Book", "coin": c, "nSigFigs": 5} for c in COINS]), one("best prices only", [{"type": "bbo", "coin": c} for c in COINS]))
asyncio.run(main())
