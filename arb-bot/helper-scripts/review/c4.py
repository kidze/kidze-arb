import pandas as pd, numpy as np, sys
D=sys.argv[1]; m=pd.read_parquet(f"{D}/moves_bands.parquet")
print(m.columns.tolist()[:20], len(m))
for fn in ["v2_final_2025_1.parquet","v2_final_2026_2.parquet"]:
    f=pd.read_parquet(f"{D}/{fn}"); k=f[["day","coin"]].drop_duplicates().rename(columns={"coin":"sym"})
    j=k.merge(m,on=["day","sym"],how="left"); print(fn, "coin days", len(k), "found", int(j.m_100_50.notna().sum()), "count_moves 3%band+5%band:", int((j.m_100_50+j.m_100_200).sum()), "| old band m_50_50:", int(j.m_50_50.sum()))
    y=m[m.day.str[:4]==fn[9:13]]; print("   all coins, per day avg (new two bands):", round((y.m_100_50+y.m_100_200).groupby(y.day).sum().mean()), "coins/day", round(y.groupby("day").sym.nunique().mean()))
for y in ("2025","2026"):
    M=pd.read_parquet(f"{D}/meta_{y}.parquet"); print(y, "meta cols", M.columns.tolist(), "coins/day with past>=2e5", round(M[M.past>=2e5].groupby("day").sym.nunique().mean()), "jump coin-days", int(((M.far>=.015)&(M.past>=2e5)&~M.sym.str.contains(":")).sum()))
