"""Who sits far away from the price on Hyperliquid, and do they earn money? The exchange publishes the two accounts of every trade.
Records all trades of the coins with at least $0.2M a day and keeps every big market order that ran at least 0.7% through the book in one instant.
usage: who_catches.py <minutes> <out.jsonl>"""
import asyncio, json, sys, time, urllib.request
from collections import defaultdict
import websockets


def ask(body):
    return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=30))


async def main(minutes, out):
    meta, ctx = ask(dict(type="metaAndAssetCtxs")); coins = [u["name"] for u, c in zip(meta["universe"], ctx) if not u.get("isDelisted") and float(c["dayNtlVlm"]) >= 2e5]; end = time.time() + minutes * 60; n = k = 0; last = {}
    print(len(coins), "coins", flush=True)
    while time.time() < end:
        try:
            async with websockets.connect("wss://api.hyperliquid.xyz/ws", open_timeout=20, max_size=2**24) as ws:
                since = time.time() * 1000 - 1000
                for c in coins: await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "trades", "coin": c}})); await asyncio.sleep(0.02)
                beat = time.time()
                while time.time() < end:
                    d = json.loads(await asyncio.wait_for(ws.recv(), 30))
                    if time.time() - beat > 20: await ws.send('{"method":"ping"}'); beat = time.time()
                    if d.get("channel") != "trades": continue
                    g = defaultdict(list)
                    for z in d["data"]:
                        if z["time"] >= since: g[(z["coin"], z["time"], z["side"])].append(z); n += 1
                    for (c, t, s), q in g.items():
                        p = [float(z["px"]) for z in q]; before = last.get(c); last[c] = p[-1]; far = (max(p) / min(p) - 1)
                        if far >= 0.007:
                            k += 1; by = 1 if s == "A" else 0                                    # users = [buyer, seller]; side A: the seller was the aggressor
                            with open(out, "a") as f: f.write(json.dumps(dict(coin=c, t=t, side=s, before=before, usd=round(sum(float(z["px"]) * float(z["sz"]) for z in q)), far=round(far, 5), taker=sorted({z["users"][by] for z in q}), makers=[(z["users"][1 - by], float(z["px"]), round(float(z["px"]) * float(z["sz"]), 2)) for z in q])) + "\n")
        except Exception as e: print(time.strftime("%H:%M:%S"), repr(e)[:120], flush=True); await asyncio.sleep(2)
    print(time.strftime("%H:%M:%S"), "trades", n, "big market orders", k)

asyncio.run(main(float(sys.argv[1]), sys.argv[2]))
