"""Does the bot gain or lose when the market is wild? Every tested day's result beside how far prices moved that day (Bybit daily candles, public: high over low of BTC, and
the median of eight big alts), and the same split for the candle count of the last weeks.
usage: wide2_wild_days.py <data folder with v2/engine_all_<year>_<speed>.parquet (tests/test_bot.py ... all= save=), tardis/wt/meta_<year>.parquet and recent15m/ (wide_recent.py pull)>"""
import glob, json, os, sys, time, urllib.request
import numpy as np, pandas as pd
S = sys.argv[1]


def candles(sym):
    out = {}
    for a, b in (("2024-12-25", "2026-01-05"), ("2026-01-01", "2026-12-31")):
        u = f"https://api.bybit.com/v5/market/kline?category=linear&symbol={sym}USDT&interval=D&start={int(pd.Timestamp(a, tz='UTC').timestamp() * 1000)}&end={int(pd.Timestamp(b, tz='UTC').timestamp() * 1000)}&limit=1000"
        for x in json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read())["result"]["list"]:
            o, h, l, c = map(float, x[1:5]); out[pd.Timestamp(int(x[0]), unit="ms").strftime("%Y-%m-%d")] = (h / l - 1, c / o - 1)
        time.sleep(.3)
    return out


K = {s: candles(s) for s in ("BTC", "ETH", "SOL", "DOGE", "XRP", "SUI", "AVAX", "LINK", "ADA")}
rng = pd.DataFrame({s: {d: v[0] for d, v in K[s].items()} for s in K})
vol = pd.DataFrame(dict(btc=rng.BTC, btc_chg=pd.Series({d: v[1] for d, v in K["BTC"].items()}), alts=rng.drop(columns="BTC").median(axis=1)))
print(f"every day since January 2025 ({len(vol)} days): BTC high over low, median {vol.btc.median():.1%}, the wildest fifth from {vol.btc.quantile(.8):.1%} | eight big alts: median {vol.alts.median():.1%}, the wildest fifth from {vol.alts.quantile(.8):.1%}")
print(f"10 October 2025: BTC {vol.btc['2025-10-10']:.1%}, alts {vol.alts['2025-10-10']:.1%} (high over low; the same as a fall of {1 - 1 / (1 + vol.alts['2025-10-10']):.0%} from the high)")

rows = []
for y in ("2025", "2026"):
    f = {k: pd.read_parquet(f"{S}/v2/engine_all_{y}_{sp}.parquet") for k, sp in (("p", "planned"), ("m", "1s"), ("s", "slow"))}
    for d in sorted(set(pd.read_parquet(f"{S}/tardis/wt/meta_{y}.parquet").day)):
        r = dict(day=d, btc=vol.btc[d], chg=vol.btc_chg[d], alts=vol.alts[d], wilder=(vol.alts < vol.alts[d]).mean())
        for k, q in f.items():
            q = q[(q.day == d) & q.book]; r[k], r[k + "n"], r[k + "w"] = q.dollars.sum(), len(q), (q.dollars.min() if len(q) else 0.0)
        rows.append(r)
t = pd.DataFrame(rows).sort_values("alts", ascending=False).reset_index(drop=True)
print("\nTHE 24 TEST DAYS: engine against the recorded order book, dollars before requests and server on $10,000, wildest day first")
print("day          BTC range  BTC that day  alts range  wilder than   fills (planned)   planned     1 s    slow   worst trade (slow)")
for r in t.itertuples():
    print(f"{r.day}   {r.btc:8.1%}   {r.chg:+10.1%}   {r.alts:9.1%}   {r.wilder:10.0%}   {r.pn:15d}  {r.p:8.0f} {r.m:7.0f} {r.s:7.0f}   {r.sw:8.0f}")
for name, q in (("wildest third", t[:8]), ("middle third", t[8:16]), ("calmest third", t[16:])):
    print(f"{name:14s} {len(q)} days, alts range {q.alts.mean():.1%} | a day: planned ${q.p.mean():4.0f}, 1 s ${q.m.mean():4.0f}, slow ${q.s.mean():4.0f} | fills a day {q.pn.mean():.1f} | days down when slow: {(q.s < 0).sum()} of {len(q)}, worst ${q.s.min():.0f}")
print("share of the whole result made on the wildest third: planned %.0f%%, 1 s %.0f%%, slow %.0f%%" % tuple(100 * t[:8][c].sum() / t[c].sum() for c in "pms"),
      "| rank correlation of the alts' range with the day's result: planned %.2f, slow %.2f; of BTC's range: %.2f, %.2f" % (t.alts.corr(t.p, method="spearman"), t.alts.corr(t.s, method="spearman"), t.btc.corr(t.p, method="spearman"), t.btc.corr(t.s, method="spearman")))

src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "wide2_everyday.py"), encoding="utf-8").read(); exec(src[:src.index('print("EVERY DAY')])      # its trades() and account()
Z = [(os.path.basename(f)[:-4], np.load(f)) for f in sorted(glob.glob(f"{S}/recent15m/*.npz"))]; first = min(z["h"][0, 0] for _, z in Z); end = max(z["h"][-1, 0] for _, z in Z)
q = account(pd.DataFrame([dict(coin=n, **x) for n, z in Z for X in (.03, .05) for x in trades(z["h"], z["b"], 2, X, 15)])); q["pnl"] = q.res * q.usd; q["day"] = pd.to_datetime(q.t, unit="ms").dt.strftime("%Y-%m-%d")
days = pd.date_range(pd.Timestamp(first, unit="ms").normalize(), pd.Timestamp(end, unit="ms").normalize()).strftime("%Y-%m-%d")
t = pd.DataFrame(dict(usd=q.groupby("day").pnl.sum(), n=q.groupby("day").size())).reindex(days).fillna(0)
for c in ("btc", "btc_chg", "alts"): t[c] = vol[c].reindex(days).to_numpy()
t = t.sort_values("alts", ascending=False); k = len(t) // 3
print(f"\nTHE LAST {len(t)} DAYS ({days[0]} to {days[-1]}): candle count, certain fills only ({int(t.n.sum())} fills, ${t.usd.sum():,.0f}). It sees only spikes on Hyperliquid alone, so it cannot show a losing fill ({(q.pnl < 0).sum()} of {len(q)}) and has no brake.")
print("the ten wildest days:"); print("\n".join(f"  {d}  BTC range {r.btc:5.1%} ({r.btc_chg:+.1%} that day)  alts range {r.alts:5.1%}  fills {int(r.n)}  ${r.usd:4.0f}" for d, r in t[:10].iterrows()))
for name, x in (("wildest third", t[:k]), ("middle third", t[k:2 * k]), ("calmest third", t[2 * k:])):
    print(f"{name:14s} {len(x)} days, alts range {x.alts.mean():.1%}: {int(x.n.sum())} fills, ${x.usd.sum():5.0f} = ${x.usd.mean():4.1f} a day, {x.usd.sum() / t.usd.sum():.0%} of all")
