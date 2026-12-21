import numpy as np, pandas as pd, sys, os
D=sys.argv[1]
for y in (2025,2026):
    m=pd.read_parquet(f"{D}/meta_{y}.parquet")
    print(y,m.shape,list(m.columns)); print(m.head(3).to_string()); print(m.dtypes.to_string())
    print(m.day.min(),m.day.max(), m.day.nunique())
h=np.load(f"{D}/hl/2025-01-01_AI16Z.npy"); r=np.load(f"{D}/ref/2025-01-01_AI16Z.npy") if os.path.exists(f"{D}/ref/2025-01-01_AI16Z.npy") else None
print(h.shape,h.dtype,h[:3],h[-2:]); print(None if r is None else (r.shape,r.dtype,r[:3]))
