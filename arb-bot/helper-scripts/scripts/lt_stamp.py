# does Lighter stamp a funding record with the moment it is settled? compare the live feed's last settled rate with the history endpoint
import asyncio, json, time, urllib.request, datetime as d, websockets
async def main():
    async with websockets.connect("wss://mainnet.zklighter.elliot.ai/stream", max_size=2**24) as ws:
        for m in (0, 1, 2): await ws.send(json.dumps({"type": "subscribe", "channel": f"market_stats/{m}"}))
        got = {}; t = time.time()
        while len(got) < 3 and time.time() - t < 20:
            x = json.loads(await ws.recv()); s = x.get("market_stats")
            if s and "funding_rate" in s: got[s["market_id"]] = s
    f = lambda ms: d.datetime.fromtimestamp(ms / 1000, d.timezone.utc).strftime("%H:%M:%S")
    print("now", d.datetime.now(d.timezone.utc).strftime("%H:%M:%S"))
    for m, s in sorted(got.items()):
        n = int(time.time()); u = f"https://mainnet.zklighter.elliot.ai/api/v1/fundings?market_id={m}&resolution=1h&start_timestamp={n-3*3600}&end_timestamp={n+3600}&count_back=4"
        h = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "curl/8"}), timeout=30))["fundings"]
        print(m, "feed: last settled", s["funding_rate"], "at", f(s["funding_timestamp"]), "| running hour", s["current_funding_rate"], "| history:", [(f(x["timestamp"] * 1000), x["direction"], x["rate"]) for x in h])
asyncio.run(main())
