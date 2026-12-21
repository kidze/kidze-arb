"""The figure that counts after the review: at each speed the LOWER of the simulator's result and the engine's result against the recorded order book, after requests and server.
Requests: the per-second count of every coin day times what the engine really sent on the replayed ones (research/wide2_requests.py); every day pays $0.0005 for each request beyond
one per dollar traded that day (stricter than the exchange, which counts all dollars ever traded), plus $1 for a server. The engine's fills on coin days without a recorded book are
priced through the last trade prices, which is too kind: they are counted only where they lose.
usage: wide2_final_table.py <data folder> <folder with engine_all_YEAR_SPEED.parquet> <the replay's log>"""
import os, re, sys
import numpy as np, pandas as pd
SIM = {"2025": {"planned": 3738, "1s": 3241, "slow": 3242}, "2026": {"planned": 1627, "1s": 1282, "slow": 772}}       # the simulator's net results as read (results/far_orders_v2_2025_choosing.log, far_orders_v2_2026_unseen.log)

if __name__ == "__main__":
    w, e, log = sys.argv[1], sys.argv[2], open(sys.argv[3], encoding="utf-8").read(); mb = pd.read_parquet(f"{w}/moves_bands.parquet"); mb["n"] = mb.m_100_50 + mb.m_100_200
    for y in ("2025", "2026"):
        m = pd.read_parquet(f"{w}/meta_{y}.parquet"); u = m[(m.past >= 2e5) & ~m.sym.str.contains(":")]; days = sorted(u.day.unique()); c = mb.merge(u[["day", "sym", "far"]], on=["day", "sym"]); per = c.groupby("day").n.sum()
        k = re.search(rf"== {y}, speed planned.*?placed or moved orders ([\d,]+) times \(refused [\d,]+\) and took ([\d,]+) away", log, re.S); eng = int(k.group(1).replace(",", "")) + int(k.group(2).replace(",", ""))
        f = pd.read_parquet(f"{w}/v2_final_{y}_{1 if y == '2025' else 2}.parquet"); fd = sorted(f.day.unique())
        a = c[c.day.isin(fd).values & np.array([fr >= .015 and os.path.exists(f"{w}/ref/{d}_{s}.npy") and os.path.exists(f"{w}/hl/{d}_{s}.npy") for d, s, fr in zip(c.day, c.sym, c.far)])].n.sum(); ratio = eng / a
        simcost = sum(5e-4 * max(0.0, per.get(d, 0) - 2 * f.usd[f.day == d].sum()) for d in days); more = sum(5e-4 * max(0.0, ratio * per.get(d, 0) - 2 * f.usd[f.day == d].sum()) for d in days) - simcost
        print(f"\n{y}: {len(days)} days, $10,000 | requests a day: per-second count {per.sum() / len(days):,.0f}, with the engine's ratio x{ratio:.2f}: {ratio * per.sum() / len(days):,.0f} | that costs the simulator's result ${more:.0f} more than it had booked (${simcost:.0f})")
        print(f"{'speed':8s} {'simulator, net':>15s} {'engine: fills':>14s} {'with a book':>12s} {'without (kind)':>15s} {'requests':>9s} {'server':>7s} {'engine, net':>12s} {'COUNTS':>8s} {'a day':>7s} {'won':>5s} {'worst day':>10s} {'without best day':>17s}")
        for sp in ("planned", "1s", "slow"):
            r = pd.read_parquet(f"{e}/engine_all_{y}_{sp}.parquet"); good, kind = r[r.book], r[~r.book]; gross = good.dollars.sum() + min(0.0, kind.dollars.sum())
            cost = sum(5e-4 * max(0.0, ratio * per.get(d, 0) - 2 * r.usd[r.day == d].sum()) for d in days); net = gross - cost - len(days); sim = SIM[y][sp] - more; counts = min(sim, net); byday = good.groupby("day").dollars.sum().reindex(days).fillna(0)
            print(f"{sp:8s} {sim:15,.0f} {len(r):14d} {good.dollars.sum():12,.0f} {kind.dollars.sum():+15,.0f} {-cost:9,.0f} {-len(days):7d} {net:12,.0f} {counts:8,.0f} {counts / len(days):7.0f} {np.mean(good.dollars > 0):5.0%} {byday.min():10,.0f} {byday.sum() - byday.max():17,.0f}")
