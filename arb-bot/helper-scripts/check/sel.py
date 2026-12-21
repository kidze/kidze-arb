import pandas as pd, os, sys
D=sys.argv[1]
tot=0
for y in (2025,2026):
    m=pd.read_parquet(f"{D}/meta_{y}.parquet")
    q=m[(m.far>=0.015)&(m.past>=200000)&(~m.sym.str.contains(":"))]
    has=[os.path.exists(f"{D}/hl/{d}_{s}.npy") and os.path.exists(f"{D}/ref/{d}_{s}.npy") for d,s in zip(q.day,q.sym)]
    q=q[has]
    print(y,len(m),len(q),sorted(m.day.unique()),q.groupby('day').size().to_dict())
    print(sum(os.path.getsize(f"{D}/hl/{d}_{s}.npy") for d,s in zip(q.day,q.sym))/1e6,'MB hl')
