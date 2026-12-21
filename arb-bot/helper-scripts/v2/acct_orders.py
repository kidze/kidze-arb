"""How do the real far-order accounts place their orders right now? Public data, read only.
usage: acct_orders.py <who.jsonl> <short address> [...]"""
import json, sys, time, urllib.request
import numpy as np, pandas as pd


def ask(b):
    for k in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=30))
        except Exception as e: err = e; time.sleep(4 + 5 * k)
    raise err


full = {}
for line in open(sys.argv[1]):
    for a, p, u in json.loads(line)["makers"]: full[a[:8]] = a
meta, ctx = ask(dict(type="metaAndAssetCtxs")); mid = {u["name"]: float(c["midPx"]) for u, c in zip(meta["universe"], ctx) if c.get("midPx")}; vol = {u["name"]: float(c["dayNtlVlm"]) for u, c in zip(meta["universe"], ctx)}; lev = {u["name"]: u["maxLeverage"] for u in meta["universe"]}
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
for s in sys.argv[2:]:
    a = full[s]; o = pd.DataFrame(ask(dict(type="frontendOpenOrders", user=a))); time.sleep(1.2); c = ask(dict(type="clearinghouseState", user=a)); time.sleep(1.2)
    o = o[o.coin.isin(mid)]; o["px"], o["sz"] = o.limitPx.astype(float), o.sz.astype(float); o["usd"] = o.px * o.sz; o["away"] = np.where(o.side == "B", 1 - o.px / o.coin.map(mid), o.px / o.coin.map(mid) - 1)
    val = float(c["marginSummary"]["accountValue"]); pos = [(p["position"]["coin"], float(p["position"]["positionValue"]), p["position"]["leverage"]) for p in c["assetPositions"]]
    print("=" * 30, s, f"| account ${val:,.0f} | positions {len(pos)} (${sum(x[1] for x in pos):,.0f}) | orders {len(o)} on {o.coin.nunique()} coins | all orders together ${o.usd.sum():,.0f} = {o.usd.sum() / val:.1f} times the account")
    print("order types", o.orderType.value_counts().to_dict(), "| reduce only", int(o.reduceOnly.sum()), "| tif", o.tif.value_counts().to_dict() if "tif" in o else "")
    n = o.groupby(["coin", "side"]).size(); print("orders per coin and side: ", n.value_counts().sort_index().to_dict())
    print("distance from the price, share of orders:", {k: round(float(((o.away >= a_) & (o.away < b_)).mean()), 2) for k, a_, b_ in (("<0.5%", -1, .005), ("0.5-1%", .005, .01), ("1-2%", .01, .02), ("2-3%", .02, .03), ("3-5%", .03, .05), ("5-10%", .05, .10), (">10%", .10, 9))})
    print("dollars per order: 10%, half, 90%:", o.usd.quantile([.1, .5, .9]).round(0).tolist(), "| leverage used on positions:", sorted({(x[2]["type"], x[2]["value"]) for x in pos})[:6])
    g = o.groupby("coin").agg(n=("usd", "size"), usd=("usd", "sum"), nearest=("away", "min"), farthest=("away", "max")); g["day_volume_m"] = g.index.map(vol) / 1e6; g["max_lev"] = g.index.map(lev)
    print("coins by day volume: biggest", g.sort_values("day_volume_m").tail(4).round(3).to_dict("index")); print("smallest", g.sort_values("day_volume_m").head(4).round(3).to_dict("index"))
    print("distance of the nearest order by coin volume (thin, middle, thick third):", [round(float(x), 4) for x in g.sort_values("day_volume_m").nearest.groupby(np.arange(len(g)) * 3 // len(g)).median()])
    # one example coin in full
    ex = g.sort_values("n").index[-1]; print("example", ex, o[o.coin == ex].sort_values("px")[["side", "px", "usd", "away"]].round(4).to_dict("records")[:14])
