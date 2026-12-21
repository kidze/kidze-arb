"""Bybit's own public trade files of the crash night, for the coins Hyperliquid had then. Four at a time."""
import sys, os, urllib.request, urllib.error, time
from concurrent.futures import ThreadPoolExecutor
import pandas as pd, numpy as np, io, gzip
w, out = sys.argv[1:3]; m = pd.read_parquet(w + "/meta_2025.parquet"); m = m[(m.day == "2025-10-01") & (m.past >= 2e5) & ~m.sym.str.contains(":")]
def get(a):
    day, sym = a; f = f"{out}/{day}_{sym}.npy"
    if os.path.exists(f): return 1
    base = sym[1:] if sym[:1] == "k" and sym[1:].isupper() else sym
    for s in (base, "1000" + base, base + "1000", "10000" + base):
        try:
            b = urllib.request.urlopen(urllib.request.Request(f"https://public.bybit.com/trading/{s}USDT/{s}USDT{day}.csv.gz", headers={"User-Agent": "Mozilla/5.0"}), timeout=180).read()
            x = pd.read_csv(io.BytesIO(gzip.decompress(b)), usecols=["timestamp", "side", "size", "price"]); x = x.sort_values("timestamp", kind="stable"); np.save(f, np.column_stack([x.timestamp.values.astype("f8"), x.price.values, x["size"].values, np.where(x.side == "Buy", 1.0, -1.0)])); return 1
        except urllib.error.HTTPError: continue
        except Exception as e: return f"{day} {sym} {e!r}"[:100]
    return 0
todo = [(d, s) for d in ("2025-10-10",) for s in m.sym]
with ThreadPoolExecutor(4) as ex: r = list(ex.map(get, todo))
print(time.strftime("%H:%M:%S"), "files", sum(x == 1 for x in r), "not on Bybit", sum(x == 0 for x in r), "failed", [x for x in r if isinstance(x, str)][:5])
