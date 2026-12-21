"""Download the files listed by archive_list.py from tardis.dev's free sample days. Slow on purpose: other programs on this PC need the line.
usage: archive_get.py <files.parquet> <out folder> [MB per second, default 6]"""
import os, pathlib, sys, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
f = pd.read_parquet(sys.argv[1]); out = pathlib.Path(sys.argv[2]); rate = float(sys.argv[3] if len(sys.argv) > 3 else 6) * 1e6
lock, t0, done = threading.Lock(), time.time(), [0]


def wait(n):
    with lock: done[0] += n; due = t0 + done[0] / rate
    time.sleep(max(0.0, due - time.time()))


def get(a):
    p = out / a.day / f"{a.coin}_{a.venue}_{a.kind}.csv.gz"; p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.stat().st_size == a.bytes: return 0
    for k in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request("https://datasets.tardis.dev/v1/" + a.path + ".csv.gz", headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r, open(str(p) + ".part", "wb") as o:
                while x := r.read(1 << 16): o.write(x); wait(len(x))
            if os.path.getsize(str(p) + ".part") == a.bytes: os.replace(str(p) + ".part", p); return 0
            err = "wrong size"
        except Exception as e: err = repr(e)[:120]
        time.sleep(2 + 3 * k)
    print("FAILED", a.path, err, flush=True); return 1


bad = 0
for day, g in f.sort_values(["day", "bytes"]).groupby("day"):                          # a day is finished before the next one starts
    with ThreadPoolExecutor(4) as ex: bad += sum(ex.map(get, g.itertuples()))
    print(time.strftime("%H:%M:%S"), day, "files", len(g), f"{g.bytes.sum() / 1e9:.2f} GB", "failed so far", bad, flush=True)
print("DONE failed", bad, flush=True)
