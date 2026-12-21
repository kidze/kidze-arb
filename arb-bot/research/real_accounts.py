"""Do real accounts that do the same thing earn money? Uses the big market orders recorded by who_catches.py and Hyperliquid's public account data (read only).
Every account that was hit at least 0.7% away from the price is looked at; "same style" = waiting orders on at least 20 coins, on both sides, half of them at least 0.7% away from the price.
Nobody is left out because it loses. Still a kind sample: whoever gave up earlier is not there any more.
usage: real_accounts.py <who.jsonl> <out folder>"""
import json, os, sys, time, urllib.request
from collections import defaultdict
import numpy as np, pandas as pd


def ask(b):
    for k in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=30))
        except Exception as e: err = e; time.sleep(4 + 5 * k)
    raise err


def fills(a, days=60):
    """Newest 10,000 fills at most, that is what Hyperliquid gives."""
    f, start, end = [], int((time.time() - days * 86400) * 1000), int(time.time() * 1000)
    while True:
        r = ask(dict(type="userFillsByTime", user=a, startTime=start, endTime=end)); time.sleep(2.5)
        if not r: break
        f += r; start = max(x["time"] for x in r) + 1
        if len(r) < 2000: break
    f = pd.DataFrame(f).drop_duplicates("tid"); f["px"], f["sz"], f["pnl"], f["fee"] = (f[k].astype(float) for k in ("px", "sz", "closedPnl", "fee")); return f.sort_values(["time", "tid"])


def trips(f):
    """From flat to flat, coin by coin."""
    out = []
    for c, g in f.groupby("coin"):
        cur = None
        for r in g.itertuples():
            s = 1 if r.side == "B" else -1; st = float(r.startPosition)
            if cur is None and abs(st) * r.px < 1: cur = dict(coin=c, t=r.time, side=s, usd=0.0, net=0.0, crossed=0.0)
            if cur is None: continue
            if s == cur["side"]: cur["usd"] += r.sz * r.px; cur["crossed"] += r.sz * r.px * r.crossed
            cur["net"] += r.pnl - r.fee
            if abs(st + s * r.sz) * r.px < 1: out.append({**cur, "secs": (r.time - cur["t"]) / 1000}); cur = None
    return pd.DataFrame(out)


ev = [json.loads(x) for x in open(sys.argv[1])]; A = defaultdict(float)
for e in ev:
    p0 = e["before"] or e["makers"][0][1]
    for a, p, u in e["makers"]:
        if abs(p / p0 - 1) >= .007: A[a] += u
mids = {k: float(v) for k, v in ask(dict(type="allMids")).items()}; rows = []; os.makedirs(sys.argv[2], exist_ok=True); print(len(ev), "big market orders,", len(A), "accounts hit at least 0.7% away", flush=True)
for a in sorted(A, key=A.get, reverse=True):
    o = pd.DataFrame(ask(dict(type="openOrders", user=a)) or []); time.sleep(1.5)
    if len(o) < 20 or o.coin.nunique() < 20: continue
    m = o.coin.map(mids); away = np.where(o.side == "B", 1 - o.limitPx.astype(float) / m, o.limitPx.astype(float) / m - 1); med = float(np.nanmedian(away)); both = min((o.side == "B").mean(), (o.side == "A").mean())
    if med < .007 or both < .2: print(a[:8], f"other style: {o.coin.nunique()} coins, half of the orders within {med:.2%}", flush=True); continue
    c = ask(dict(type="clearinghouseState", user=a)); pf = dict(ask(dict(type="portfolio", user=a))); old = os.path.join(sys.argv[2], a[:8] + ".parquet"); f = pd.read_parquet(old) if os.path.exists(old) else fills(a); t = trips(f); t = t if len(t) else pd.DataFrame(dict(net=[np.nan], secs=[np.nan])); d = (f.time.max() - f.time.min()) / 86400000; h = pf["perpAllTime"]["pnlHistory"]; mo = pf["perpMonth"]; g = lambda k: float(pf[k]["pnlHistory"][-1][1]) - float(pf[k]["pnlHistory"][0][1]); acc = np.median([float(x[1]) for x in pf["month"]["accountValueHistory"]]); net = f.pnl.sum() - f.fee.sum(); day = (f.pnl - f.fee).groupby(pd.to_datetime(f.time, unit="ms").dt.date).sum(); coin = (f.pnl - f.fee).groupby(f.coin).sum()
    rows.append(dict(account=a[:8], coins=o.coin.nunique(), away=f"{med:.1%}", money=round(acc), month=round(g("perpMonth")), all_time=round(g("perpAllTime")), since=time.strftime("%Y-%m-%d", time.gmtime(h[0][0] / 1000)), days=round(d, 1), net=round(net), per_day=round(net / d), days_up=f"{(day > 0).mean():.0%}", worst_day=round(day.min()), without_best_day=round(net - day.max()), without_best_coin=round(net - coin.max()), trips_a_day=round(len(t) / d), won=f"{(t.net > 0).mean():.0%}", secs=round(t.secs.median(), 1), yr=f"{net / d * 365 / acc:.0%}")); f.to_parquet(os.path.join(sys.argv[2], a[:8] + ".parquet")); print(rows[-1], flush=True)
print(pd.DataFrame(rows).to_string(index=False))
