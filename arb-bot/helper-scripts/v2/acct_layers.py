"""What did the real ladder accounts earn per spike, and how deep were the spikes? One 'event' = all opening fills of one coin and side within 2 seconds.
usage: acct_layers.py <folder with the account parquets> <short address> [...]"""
import sys
import numpy as np, pandas as pd
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
for s in sys.argv[2:]:
    f = pd.read_parquet(f"{sys.argv[1]}/{s}.parquet").sort_values(["coin", "time", "tid"]); f["usd"] = f.px * f.sz; days = (f.time.max() - f.time.min()) / 86400000
    out = []
    for c, g in f.groupby("coin"):
        cur = None
        for r in g.itertuples():
            d = 1 if r.side == "B" else -1; st = float(r.startPosition)
            if cur is None and abs(st) * r.px < 1: cur = dict(coin=c, t=r.time, side=d, px=[], usd=[], when=[], net=0.0, maker_in=0.0, taker_out=0.0, out_usd=0.0)
            if cur is None: continue
            if d == cur["side"]: cur["px"].append(r.px); cur["usd"].append(r.usd); cur["when"].append(r.time); cur["maker_in"] += r.usd * (not r.crossed)
            else: cur["out_usd"] += r.usd; cur["taker_out"] += r.usd * r.crossed
            cur["net"] += r.pnl - r.fee
            if abs(st + d * r.sz) * r.px < 1:
                px, usd, when = map(np.array, (cur["px"], cur["usd"], cur["when"])); first = when <= when[0] + 2000
                deep = float(abs(px[first].min() / px[first].max() - 1)) if cur["side"] > 0 else float(abs(px[first].max() / px[first].min() - 1))
                out.append(dict(coin=c, t=cur["t"], side=cur["side"], usd=float(usd.sum()), usd_first=float(usd[first].sum()), span=deep, later=int((~first).sum()), secs=(r.time - cur["t"]) / 1000, net=cur["net"], maker_in=cur["maker_in"] / max(usd.sum(), 1e-9), taker_out=cur["taker_out"] / max(cur["out_usd"], 1e-9)))
                cur = None
    t = pd.DataFrame(out); t["day"] = pd.to_datetime(t.t, unit="ms").dt.strftime("%m-%d"); t["ret"] = t.net / t.usd
    big = t[t.usd >= 200]
    print("=" * 30, s, f"| {days:.0f} days | round trips {len(t)} ({len(t) / days:.1f} a day) | net ${t.net.sum():,.0f} | trips of at least $200: {len(big)} ({len(big) / days:.1f} a day), net ${big.net.sum():,.0f}")
    print("  small trips (under $200):", len(t) - len(big), f"net ${t[t.usd < 200].net.sum():,.0f}")
    print("  entry by limit order (share of dollars):", round(float((t.maker_in * t.usd).sum() / t.usd.sum()), 2), "| exit by market order:", round(float((t.taker_out * t.usd).sum() / t.usd.sum()), 2))
    for name, m in (("first fills span under 1%", big.span < .01), ("1 to 2.5%", (big.span >= .01) & (big.span < .025)), ("2.5 to 5%", (big.span >= .025) & (big.span < .05)), ("5% and more", big.span >= .05)):
        b = big[m]
        if len(b): print(f"  {name:26s} trips {len(b):4d} ({len(b) / days:.2f} a day) | dollars in ${b.usd.median():,.0f} (half) | won {np.mean(b.net > 0):.0%} | mean {b.ret.mean():+.2%} | net ${b.net.sum():,.0f} | half out within {b.secs.median():.0f} s | worst ${b.net.min():,.0f}")
    for name, m in (("out within 10 s", big.secs < 10), ("10 s to 5 min", (big.secs >= 10) & (big.secs < 300)), ("5 min to 1 h", (big.secs >= 300) & (big.secs < 3600)), ("over 1 h", big.secs >= 3600)):
        b = big[m]
        if len(b): print(f"  {name:26s} trips {len(b):4d} | won {np.mean(b.net > 0):.0%} | mean {b.ret.mean():+.2%} | net ${b.net.sum():,.0f} | worst ${b.net.min():,.0f}")
    w = big.sort_values("net"); print("  worst five:", w.head(5)[["day", "coin", "side", "usd", "secs", "net"]].round(0).to_dict("records")); print("  best five:", w.tail(5)[["day", "coin", "side", "usd", "secs", "net"]].round(0).to_dict("records"))
    t.to_parquet(f"{sys.argv[1]}/{s}_trips.parquet")
