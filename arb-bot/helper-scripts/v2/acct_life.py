"""Whole-life record of the accounts found by real_accounts.py: profit history and account value from Hyperliquid's public 'portfolio' data.
usage: acct_life.py <folder with one parquet per account (file name = start of the address)> <who.jsonl ...>"""
import json, os, sys, time, glob, urllib.request
import numpy as np, pandas as pd


def ask(b):
    for k in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=30))
        except Exception as e: err = e; time.sleep(4 + 5 * k)
    raise err


full = {}
for w in sys.argv[2:]:
    for line in open(w):
        e = json.loads(line)
        for a, p, u in e["makers"]: full[a[:8]] = a
rows = []
for f in sorted(glob.glob(sys.argv[1] + "/*.parquet")):
    s = os.path.basename(f)[:8]; a = full.get(s)
    if not a: print(s, "address not found"); continue
    pf = dict(ask(dict(type="portfolio", user=a))); time.sleep(1.2)
    h = pd.DataFrame(pf["perpAllTime"]["pnlHistory"], columns=["t", "pnl"]).astype(float); v = pd.DataFrame(pf["allTime"]["accountValueHistory"], columns=["t", "val"]).astype(float)
    h["d"] = pd.to_datetime(h.t, unit="ms"); v["d"] = pd.to_datetime(v.t, unit="ms")
    low = (h.pnl - h.pnl.cummax()).min(); when = h.d[(h.pnl - h.pnl.cummax()).idxmin()]
    oct10 = h[(h.d >= "2025-10-09") & (h.d <= "2025-10-13")]
    def chg(a_, b_):
        x = h[(h.d >= a_) & (h.d <= b_)]
        return round(x.pnl.iloc[-1] - x.pnl.iloc[0]) if len(x) > 1 else None
    rows.append(dict(account=s, first=h.d.iloc[0].strftime("%Y-%m-%d"), points=len(h), all_time=round(h.pnl.iloc[-1]), value_now=round(v.val.iloc[-1]), value_median=round(v.val.median()), value_max=round(v.val.max()),
                     deepest_fall=round(low), fall_ended=when.strftime("%Y-%m-%d"), around_10_oct_2025=chg("2025-10-08", "2025-10-14"), y2025=chg("2025-01-01", "2025-12-31"), y2026=chg("2026-01-01", "2026-12-31"),
                     last90=chg(h.d.iloc[-1] - pd.Timedelta(days=90), h.d.iloc[-1]), last30=chg(h.d.iloc[-1] - pd.Timedelta(days=30), h.d.iloc[-1])))
    json.dump(dict(pnl=pf["perpAllTime"]["pnlHistory"], val=pf["allTime"]["accountValueHistory"]), open(os.path.join(sys.argv[1], s + "_life.json"), "w"))
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(pd.DataFrame(rows).to_string(index=False))
