import pandas as pd, numpy as np
for fn in ["c2_v2_final_2025_1.parquet","c2_v2_final_2026_2.parquet"]:
    q=pd.read_parquet(fn); sd=q.side.values
    first=sd*(q.firstpx*(1-sd*0.001)/q.price-1)-6e-4
    ok=q.firstpx.notna()
    print(fn, "model $",round(q.u.sum()), "| exit whole size at the FIRST own-side print after go: $", round((first[ok]*q.usd[ok]).sum()+q.u[~ok].sum()))
    extra=np.minimum(2000-q.usd, q.remainder).clip(lower=0)
    print("   remainder that would have filled (order not cancelled): extra notional $", round(extra.sum()), "extra P&L at the same exit $", round((extra*q.pnl).sum()))
    print(q[(q.usd<1999)&(q.remainder>0)][["day","coin","side","X","usd","remainder","pnl","secs","away"]].round(4).to_string(index=False))
