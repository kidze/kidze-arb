"""Round trips of one public account: from flat to flat per coin. How long, how big, how much per trade?"""
import sys, numpy as np, pandas as pd
f = pd.read_parquet(sys.argv[1]).sort_values(["time", "tid"]); f["px"] = f.px.astype(float); f["sz"] = f.sz.astype(float); f["s"] = np.where(f.side == "B", 1, -1); f["start"] = f.startPosition.astype(float); trips = []
for c, g in f.groupby("coin"):
    cur = None
    for r in g.itertuples():
        end = r.start + r.s * r.sz
        if cur is None and abs(r.start) * r.px < 1: cur = dict(coin=c, t0=r.time, side=r.s, inq=0.0, inu=0.0, outq=0.0, outu=0.0, fee=0.0, pnl=0.0, maker_in=0.0, maker_out=0.0, n=0)
        if cur is None: continue
        if r.s == cur["side"]: cur["inq"] += r.sz; cur["inu"] += r.sz * r.px; cur["maker_in"] += 0 if r.crossed else r.sz * r.px
        else: cur["outq"] += r.sz; cur["outu"] += r.sz * r.px; cur["maker_out"] += 0 if r.crossed else r.sz * r.px
        cur["fee"] += r.fee; cur["pnl"] += r.pnl; cur["n"] += 1
        if abs(end) * r.px < 1: cur["t1"] = r.time; trips.append(cur); cur = None
t = pd.DataFrame(trips); t["secs"] = (t.t1 - t.t0) / 1000; t["net"] = t.pnl - t.fee; t["pct"] = t.net / t.inu; t["gross"] = t.pnl / t.inu; days = (f.time.max() - f.time.min()) / 86400000
print(f"round trips {len(t)} in {days:.1f} days = {len(t) / days:.0f} a day | net ${t.net.sum():,.0f} | won {np.mean(t.net > 0):.0%} | entries as waiting order {t.maker_in.sum() / t.inu.sum():.0%}, exits as waiting order {t.maker_out.sum() / t.outu.sum():.0%}"); print("seconds held:", {q: round(t.secs.quantile(q), 1) for q in (.1, .25, .5, .75, .9, .99)}); print("dollars per trip:", {q: round(t.inu.quantile(q)) for q in (.1, .25, .5, .75, .9, .99)}, "| result per trip:", {q: f"{t.pct.quantile(q):+.2%}" for q in (.01, .1, .25, .5, .75, .9, .99)}, f"| dollar-weighted {t.net.sum() / t.inu.sum():+.2%} net, {t.pnl.sum() / t.inu.sum():+.2%} before fees")
for nm, k, cut in (("dollars", t.inu, [0, 50, 300, 1000, 1e9]), ("seconds", t.secs, [-1, 2, 5, 30, 300, 1e9]), ("gross result", t.gross, [-1, -.03, -.01, 0, .005, .01, .02, .03, 1])): print(nm, t.groupby(pd.cut(k, cut), observed=True).agg(n=("net", "size"), net=("net", lambda x: round(x.sum()))).T.to_string())
z = t.assign(when=pd.to_datetime(t.t0, unit="ms").dt.strftime("%m-%d %H:%M:%S")); print(z.sort_values("net")[["when", "coin", "side", "inu", "secs", "pct", "net"]].round(4).pipe(lambda q: pd.concat([q.head(8), q.tail(12)])).to_string(index=False)); t.to_parquet(sys.argv[1].replace("acct_", "trips_"))
