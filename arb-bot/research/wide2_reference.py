"""The live bot reads its fair price from Bybit only. The test took Binance where Bybit had no trades for a coin (research/wide_ticks.py get), and did not write down where.
For every fill of the test: does Bybit list the coin today, and was it launched before the day of the fill? (Bybit's public list of instruments; a coin Bybit has delisted since is not in it.)
usage: wide2_reference.py <fills parquet of 'wide2.py final'> [...]"""
import json, sys, urllib.request
import pandas as pd

if __name__ == "__main__":
    inst, cur = {}, ""
    while True:
        with urllib.request.urlopen(urllib.request.Request("https://api.bybit.com/v5/market/instruments-info?category=linear&limit=1000" + (f"&cursor={cur}" if cur else ""), headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r: d = json.load(r)["result"]
        for x in d["list"]: inst[x["symbol"]] = pd.Timestamp(int(x["launchTime"]), unit="ms")
        cur = d.get("nextPageCursor") or ""
        if not cur: break
    print("Bybit lists", len(inst), "perpetual contracts today")
    for fn in sys.argv[1:]:
        f = pd.read_parquet(fn); f["u"] = f.pnl * f.usd; rows = []
        for x in f.itertuples():
            base = x.coin[1:] if x.coin[:1] == "k" and x.coin[1:].isupper() else x.coin; names = [k + "USDT" for k in (base, "1000" + base, base + "1000", "10000" + base, "1000000" + base, {"PUMP": "PUMPFUN"}.get(base, base))]
            rows.append("on Bybit that day" if any(s in inst and inst[s] <= pd.Timestamp(x.day) for s in names) else "on Bybit only later" if any(s in inst for s in names) else "not on Bybit today (delisted since, or never there)")
        f["ref"] = rows; g = f.groupby("ref").agg(fills=("u", "size"), dollars=("u", "sum")); print("\n" + fn.replace("\\", "/").split("/")[-1]); print(g.round(0).to_string()); o = f[f.ref != "on Bybit that day"]
        if len(o): print(o.groupby(["day", "coin"]).agg(fills=("u", "size"), dollars=("u", "sum")).round(1).to_string())
