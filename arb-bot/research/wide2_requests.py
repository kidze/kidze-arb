"""How many requests (orders placed, moved or taken away) the bot sends a day: the per-second count the simulator's cost uses against what the engine really sent in the replay
(results/far_orders_v2_order_book_exits.log), on the same coin days. The replay covers the coin days with a 1.5% move; for the calm rest only the per-second count exists.
usage: wide2_requests.py <data folder with meta_YEAR.parquet, moves_bands.parquet, hl/, ref/> <the replay's log>"""
import os, re, sys
import pandas as pd

if __name__ == "__main__":
    w, log = sys.argv[1], open(sys.argv[2], encoding="utf-8").read(); mb = pd.read_parquet(f"{w}/moves_bands.parquet")
    for y in ("2025", "2026"):
        k = re.search(rf"== {y}, speed planned.*?\n(\d+) days.*?placed or moved orders ([\d,]+) times \(refused [\d,]+\) and took ([\d,]+) away", log, re.S); nd, eng = int(k.group(1)), int(k.group(2).replace(",", "")) + int(k.group(3).replace(",", ""))
        m = pd.read_parquet(f"{w}/meta_{y}.parquet"); u = m[(m.past >= 2e5) & ~m.sym.str.contains(":")]; days = sorted(u.day.unique()); f = pd.read_parquet(f"{w}/v2_final_{y}_{1 if y == '2025' else 2}.parquet"); ud = u[u.day.isin(f.day.unique())]
        c = mb.merge(ud[["day", "sym", "far"]], on=["day", "sym"]); c["n"] = c.m_100_50 + c.m_100_200; c["data"] = [fr >= .015 and os.path.exists(f"{w}/ref/{d}_{s}.npy") and os.path.exists(f"{w}/hl/{d}_{s}.npy") for d, s, fr in zip(c.day, c.sym, c.far)]; a, b = c.n[c.data].sum(), c.n[~c.data].sum()
        print(f"{y}, {nd} days with a fill: {int(c.data.sum())} replayed coin days: per-second count {a:,}, the engine sent {eng:,} = x{eng / a:.2f} | {int((~c.data).sum())} calm coin days: per-second count {b:,}")
        print(f"   requests a day: per-second count {(a + b) / nd:,.0f} | engine on the replayed coin days + per-second count on the calm ones {(eng + b) / nd:,.0f} | the engine's ratio on all {(a + b) * eng / a / nd:,.0f}"
              f" | at $0.0005 each, before the free ones (one per dollar traded): ${(eng + b) / nd * 5e-4:.1f} to ${(a + b) * eng / a / nd * 5e-4:.1f} a day")
