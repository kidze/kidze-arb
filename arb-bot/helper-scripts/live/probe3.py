"""Public data only. If waiting orders were added up against the account like positions, no account could hold more than: sum over coins of (larger side of its waiting orders + position) / highest leverage the coin allows.
An account holding more than that proves waiting orders are NOT added up."""
import asyncio, json, collections
import aiohttp
HL = "https://api.hyperliquid.xyz/info"

async def main():
    acc = json.load(open("accounts.json"))
    makers = json.load(open("makers.json"))
    seen = {a["addr"] for a in acc}
    todo = [a["addr"] for a in sorted(acc, key=lambda r: -(r["ntl"] / r["value"] if r["value"] > 0 else 0))[:14]] + [m for m, v in makers[45:95] if m not in seen]
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as http:
        async def ask(body):
            async with http.post(HL, json=body) as r:
                return await r.json()
        (meta, ctx) = await ask({"type": "metaAndAssetCtxs"})
        maxlev = {u["name"]: u["maxLeverage"] for u in meta["universe"]}
        mark = {u["name"]: float(c["markPx"]) for u, c in zip(meta["universe"], ctx) if c.get("markPx")}
        rows = []
        for addr in todo:
            st = await ask({"type": "clearinghouseState", "user": addr})
            await asyncio.sleep(0.3)
            oo = await ask({"type": "frontendOpenOrders", "user": addr})
            await asyncio.sleep(1.2)
            value = float(st.get("marginSummary", {}).get("accountValue", 0))
            if value <= 0:
                continue
            pos = {p["position"]["coin"]: float(p["position"]["szi"]) for p in st.get("assetPositions", ())}
            buy, sell = collections.Counter(), collections.Counter()
            for o in oo:
                if o.get("reduceOnly") or o.get("isTrigger") or o["coin"] not in maxlev:
                    continue
                (buy if o["side"] == "B" else sell)[o["coin"]] += float(o["limitPx"]) * float(o["sz"])
            need = least = 0.0
            for c in set(buy) | set(sell) | set(pos):
                if c not in maxlev or c not in mark:
                    continue
                p = pos.get(c, 0.0) * mark[c]
                need += max(abs(p + buy[c]), abs(p - sell[c])) / maxlev[c]           # worst side: the position plus every waiting order on that side filled
                least += abs(p) / maxlev[c]
            rows.append((need / value, addr, value, sum(buy.values()) + sum(sell.values()), len(oo), need, least, float(st.get("withdrawable", 0))))
    rows.sort(reverse=True)
    print(f"{'account':12s} {'value $':>12s} {'orders':>6s} {'waiting $':>14s} {'least margin if added up $':>26s} {'x value':>8s} {'positions alone $':>18s} {'free to withdraw $':>19s}")
    for r, addr, value, ntl, n, need, least, wd in rows[:22]:
        print(f"{addr[:6]}..{addr[-4:]} {value:12,.0f} {n:6d} {ntl:14,.0f} {need:26,.0f} {r:8.2f} {least:18,.0f} {wd:19,.0f}")
    json.dump(rows, open("accounts2.json", "w"))

asyncio.run(main())
