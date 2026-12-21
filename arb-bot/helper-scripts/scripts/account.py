"""One public account in detail: how far from the price its orders wait, what it traded and what it earned."""
import json, sys, time, urllib.request, collections
import numpy as np, pandas as pd
sys.path.insert(0, sys.argv[2])
def ask(b):
    for k in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=30))
        except Exception as e: err = e; time.sleep(4 + 5 * k)
    raise err
a = next(m[0] for x in open(sys.argv[1]) for m in json.loads(x)["makers"] if m[0].startswith(sys.argv[3])); mids = {k: float(v) for k, v in ask(dict(type="allMids")).items()}
o = pd.DataFrame(ask(dict(type="frontendOpenOrders", user=a))); o["px"] = o.limitPx.astype(float); o["usd"] = o.px * o.sz.astype(float); o["mid"] = o.coin.map(mids); o["away"] = np.where(o.side == "B", 1 - o.px / o.mid, o.px / o.mid - 1)
print("account", a[:10], "| orders", len(o), "on", o.coin.nunique(), "coins | buy", int((o.side == "B").sum()), "sell", int((o.side == "A").sum()), "| reduce only", int(o.reduceOnly.sum()), "| types", o.orderType.value_counts().to_dict()); print("distance from the middle price:", {q: f"{o.away.quantile(q):.2%}" for q in (.05, .25, .5, .75, .95)}, "| dollars per order:", {q: round(o.usd.quantile(q)) for q in (.1, .5, .9)}, "| all orders $", round(o.usd.sum()))
age = time.time() - o.timestamp / 1000; print("age of the orders, seconds:", {q: round(age.quantile(q)) for q in (.1, .5, .9)})
c = ask(dict(type="clearinghouseState", user=a)); print("account value", round(float(c["marginSummary"]["accountValue"])), "| open positions", len(c["assetPositions"]), "worth $", round(float(c["marginSummary"]["totalNtlPos"])), "| margin used", round(float(c["marginSummary"]["totalMarginUsed"])))
pf = dict(ask(dict(type="portfolio", user=a)))
for k in ("perpDay", "perpWeek", "perpMonth", "perpAllTime"):
    h, v = pf[k]["pnlHistory"], pf[k]["accountValueHistory"]; print(f"{k:12s} from {time.strftime('%Y-%m-%d', time.gmtime(h[0][0] / 1000))}: result ${float(h[-1][1]) - float(h[0][1]):+,.0f}, account {float(v[0][1]):,.0f} -> {float(v[-1][1]):,.0f}, traded ${float(pf[k]['vlm']):,.0f}")
h = pf["perpAllTime"]; s = pd.DataFrame(dict(t=[x[0] for x in h["pnlHistory"]], pnl=[float(x[1]) for x in h["pnlHistory"]], acc=[float(x[1]) for x in h["accountValueHistory"]])); s["m"] = pd.to_datetime(s.t, unit="ms").dt.strftime("%Y-%m"); g = s.groupby("m").agg(pnl=("pnl", "last"), account=("acc", "median")); g["month"] = g.pnl.diff(); print(g.round().to_string())
# fills: newest 10,000 at most
f, end, start = [], int(time.time() * 1000), int(time.time() * 1000) - 60 * 86400000
while True:
    r = ask(dict(type="userFillsByTime", user=a, startTime=start, endTime=end, aggregateByTime=False)); time.sleep(1.5)
    if not r: break
    f += r; start = max(x["time"] for x in r) + 1
    if len(r) < 2000: break
f = pd.DataFrame(f).drop_duplicates("tid"); f["usd"] = f.px.astype(float) * f.sz.astype(float); f["pnl"] = f.closedPnl.astype(float); f["fee"] = f.fee.astype(float); d = (f.time.max() - f.time.min()) / 86400000
print(f"\nfills {len(f)} in {d:.1f} days, ${f.usd.sum():,.0f} traded | as waiting order {1 - f.crossed.mean():.0%} of fills, {f.usd[~f.crossed].sum() / f.usd.sum():.0%} of dollars | closed result ${f.pnl.sum():,.0f}, fees ${f.fee.sum():,.0f}, net ${f.pnl.sum() - f.fee.sum():,.0f} = ${(f.pnl.sum() - f.fee.sum()) / d:,.0f} a day"); f["day"] = pd.to_datetime(f.time, unit="ms").dt.strftime("%m-%d"); q = f.groupby("day").apply(lambda x: x.pnl.sum() - x.fee.sum()); print("net per day:", q.round().astype(int).to_dict()); print("coins", f.coin.nunique(), f.groupby("coin").usd.sum().sort_values(ascending=False).head(8).round().to_dict())
f.to_parquet(sys.argv[2] + "/acct_" + a[:10] + ".parquet")
