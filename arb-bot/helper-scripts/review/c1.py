import pandas as pd, numpy as np, sys
D=sys.argv[1]
for fn in ["v2_final_2025_1.parquet","v2_final_2026_2.parquet"]:
    f=pd.read_parquet(f"{D}/{fn}"); f["u"]=f.pnl*f.usd
    print(fn, len(f), "sum", round(f.u.sum()), "cols", list(f.columns))
    print("  top5 fills $", f.u.nlargest(5).round(0).tolist(), "share of total", round(f.u.nlargest(5).sum()/f.u.sum(),2))
    print("  by coin top3", f.groupby("coin").u.sum().nlargest(3).round(0).to_dict())
    f["sb"]=pd.cut(f.secs,[0,10,60,600,1e9])
    print("  by hold secs:", f.groupby("sb",observed=True).u.agg(["size","sum"]).round(0).to_dict("index"))
    f["ab"]=pd.cut(f.away*np.sign(1),[-1,0,0.02,0.04,1])
    print("  by away at hit:", f.groupby("ab",observed=True).u.agg(["size","sum"]).round(0).to_dict("index"))
    print("  partial usd<1999:", int((f.usd<1999).sum()), "usd sum", round(f.usd.sum()))
    # extra exit cost sensitivity
    for c in (0.0025,0.005,0.01): print(f"  extra exit cost {c:.2%}: ${(f.u - c*f.usd).sum():.0f}")
