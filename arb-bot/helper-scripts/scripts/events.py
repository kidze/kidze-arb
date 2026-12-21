# how often does one funding settlement pay a lot? raw settlements, every exchange
import os, pathlib, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.getcwd(), "arb-bot", "research")); import names
D = pathlib.Path(os.environ["ARB_DATA"]); rows = []
for v in ("BY", "BN", "AS", "HL"):
    for f in (D / "fund").glob(f"{v}__*.parquet"):
        x = pd.read_parquet(f, columns=["t", "rate"]); x = x[x.rate.abs() >= 0.003]
        if not len(x): continue
        c = pd.read_parquet(D / "c4h" / f.name, columns=["t", "usd"]).sort_values("t"); c["vol"] = c.usd.rolling(42, min_periods=6).sum() / 7
        x = pd.merge_asof(x.sort_values("t"), c[["t", "vol"]].assign(t=c.t + 14400000), on="t"); rows.append(x.assign(v=v, sym=f.stem.split("__")[1]))
e = pd.concat(rows, ignore_index=True); e["y"] = pd.to_datetime(e.t, unit="ms").dt.year; e.to_parquet(D.parent / "data" / "events.parquet"); L = e[e.vol >= 2e6]
print("settlements of at least X, coins with $2M+ a day"); print(pd.DataFrame({f">={x*100:g}%": L[L.rate.abs() >= x].groupby(["v", "y"]).size() for x in (.003, .005, .01, .015, .02)}).fillna(0).astype(int).to_string())
m = L[(L.rate.abs() >= .01)]; print("coins involved at 1%+:", m.groupby(["v", "y"]).sym.nunique().to_dict()); print("by month 2026, 1%+:", m[m.y == 2026].assign(m=pd.to_datetime(m.t, unit="ms").dt.strftime("%m")).groupby(["v", "m"]).size().unstack().fillna(0).astype(int).to_string())
