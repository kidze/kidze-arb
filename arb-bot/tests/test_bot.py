"""The bot's engine against the simulator (research/wide2.py) on recorded days: the same fills must come out, for both orders.
PASS from 80% the same fills and at most 15% more fills in the engine and, with recorded order books, at least 85% of the simulator's dollars (judged at the planned speed). The two are not identical by design: the engine learns that an order was refused
only when the answer is back (half a second later) and then tries again, the simulator knows it at once; the engine moves an order at its own clock tick, the simulator at a fixed tenth
of a second.
The way out: with books=<folder> (research/wide2_books.py get) the engine sells into the RECORDED order book, as the live bot does: it waits until the book holds the whole size within
0.5% of the fair price and then takes what the next picture of the book shows, 0.74 s later. Without it, the last sale stands for the bid and the last purchase for the ask (too kind).
usage: test_bot.py <folder with hl/ and ref/> <fills of 'wide2.py final', frozen setting, as planned> [books=<folder>] [speed=planned|1s|slow] [save=<parquet>] [all=<meta parquet>] [day ...]
       all=<meta_YEAR.parquet>: replay every coin day that has data, not only those with a fill in the simulator (counts the engine's order moves and fills elsewhere)"""
import os, sys
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", k) for k in ("bot", "research")]
import numpy as np, pandas as pd, engine as E, wide2_books as WB
from concurrent.futures import ProcessPoolExecutor

SPEED = {"planned": (0.5, 1.0, 0.74), "1s": (1.0, 1.0, 0.74), "slow": (2.0, 3.0, 1.5)}      # seconds: an order counts; the size is known and the way out is looked for; a market order is done
LEVELS = int(os.environ.get("ARB_LEVELS", 20))                                               # how many levels of the recorded book the engine sees (the live "fast" feed has 5)
BOOK_LATE = 0.35                                                                             # a picture of the book reaches the bot this long after its time (measured: 0.31 to 0.35 s)


def low():
    if os.name == "nt":
        import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)     # below normal: other programs on this computer come first


def replay(a):
    """One day, all its coins in ONE engine, so that the cash and the emergency brake work across coins as in the live bot."""
    w, day, coins, books, speed = a; d0 = pd.Timestamp(day, tz="UTC").timestamp(); rows, brakes, cs, B, ev = [], [], [], [], []; E.T_ORDER, E.T_WAIT, E.T_EXIT = SPEED[speed]; big = 1e12
    for j, coin in enumerate(coins):
        H = np.load(f"{w}/hl/{day}_{coin}.npy"); R = np.load(f"{w}/ref/{day}_{coin}.npy"); cs.append(E.Coin(coin, coin, 10 ** round(np.log10(np.median(H[:, 1]) / np.median(R[:, 1]))))); b = WB.load(books, day, coin) if books else None
        B.append(None if b is None else (b[0] + BOOK_LATE, b[1], b[2], [-1])); n = len(R)
        ev += [np.column_stack([R[:, 0] + 0.1, np.zeros(n), np.full(n, j), R[:, 1], np.zeros(n), np.zeros(n)]), np.column_stack([H[:, 0], np.ones(len(H)), np.full(len(H), j), H[:, 1], H[:, 2], H[:, 3]])]     # Bybit trades are seen 0.1 s late
    tick = np.arange(d0, d0 + 86400, 0.1); ev = np.vstack(ev + [np.column_stack([tick, np.full(len(tick), 2.0), *[np.zeros(len(tick))] * 4])]); ev = ev[np.lexsort((ev[:, 1], ev[:, 0]))]     # the clock ticks ten times a second
    e = E.Engine(cs, lambda row, c: rows.append(dict(row, book=B[cs.index(c)] is not None))); e.on_brake = lambda until, lost: brakes.append((until, lost)); last = [[None, None] for _ in cs]
    for t, k, j, p, q, s in ev.tolist():
        if k == 0: e.ref_trade(cs[int(j)], t, p)
        elif k == 1: j = int(j); e.hl_trade(cs[j], t, p, q, int(s)); last[j][0 if s < 0 else 1] = p
        else:
            for c in {o["c"] for o in e.open}:
                j = cs.index(c); b = B[j]
                if b is None:
                    if last[j][0] and last[j][1]: c.book = (t, [(last[j][0], big)], [(last[j][1], big)])        # no recorded book: the last sale stands for the bid, the last purchase for the ask
                else:
                    i = int(np.searchsorted(b[0], t, "right")) - 1
                    if i >= 0 and i != b[3][0]: b[3][0] = i; c.book = (float(b[0][i]), WB.levels(b[1], i)[:LEVELS], WB.levels(b[2], i)[:LEVELS])
            e.tick(t)
    left = [dict(day=day, coin=o["c"].name, order=o["s"].x, usd=o["usd"], filled=o["t"], dollars=v) for o, v in e.marks()]
    return [dict(day=day, **r) for r in rows], e.moves, e.refusals, e.cancels, left, sum(b is None for b in B), e.no_cash, len(brakes)


if __name__ == "__main__":
    arg = [x for x in sys.argv[1:] if "=" not in x]; opt = dict(x.split("=", 1) for x in sys.argv[1:] if "=" in x); w, f = arg[0], pd.read_parquet(arg[1]); days = arg[2:] or sorted(f.day.unique()); f = f[f.day.isin(days)]
    books, speed = opt.get("books"), opt.get("speed", "planned"); todo = sorted(set(zip(f.day, f.coin)))
    if "all" in opt:
        m = pd.read_parquet(opt["all"]); m = m[(m.far >= .015) & (m.past >= 2e5) & ~m.sym.str.contains(":") & m.day.isin(days)]; todo = sorted(k for k in set(zip(m.day, m.sym)) if os.path.exists(f"{w}/ref/{k[0]}_{k[1]}.npy") and os.path.exists(f"{w}/hl/{k[0]}_{k[1]}.npy"))
    with ProcessPoolExecutor(int(os.environ.get("ARB_WORKERS", 6)), initializer=low) as ex: out = list(ex.map(replay, [(w, d, [c for x, c in todo if x == d], books, speed) for d in sorted({x for x, _ in todo})]))
    r = pd.DataFrame([y for z in out for y in z[0]]); left = pd.DataFrame([y for z in out for y in z[4]]); r["side"] = r.side.map({"buy": 1, "sell": -1}); used, same, rows = set(), 0, []
    for x in f.itertuples():
        z = r[(r.day == x.day) & (r.coin == x.coin) & (r.side == x.side) & (abs(r.order - x.X) < 1e-9) & (abs(r.filled - x.t) < 1.5) & ~r.index.isin(used)]
        if len(z): y = z.iloc[0]; used.add(z.index[0]); same += 1; rows.append((abs(y.price / x.price - 1), y.usd - x.usd, y.percent / 100 - x.pnl, x.X))
    a = np.array(rows); moves, refused, cancels = (sum(z[k] for z in out) for k in (1, 2, 3))
    print(f"{len(days)} days, {len(todo)} coin days, speed {speed}: simulator {len(f)} fills, engine {len(r)}, the same {same} | the engine placed or moved orders {moves:,} times (refused {refused:,}) and took {cancels:,} away")
    for X in sorted(f.X.unique()): print(f"  order at {X:.0%}: simulator {int((f.X == X).sum())}, engine {int((abs(r.order - X) < 1e-9).sum())}, the same {int((a[:, 3] == X).sum())}")
    print(f"order price differs by at most {a[:, 0].max():.4%} (middle {np.median(a[:, 0]):.4%}), dollars by at most {abs(a[:, 1]).max():.0f} | result per fill: simulator {f.pnl.mean():+.2%}, engine {r.percent.mean() / 100:+.2%}, middle difference {np.median(a[:, 2]):+.2%}")
    how = "the RECORDED order book" if books else "the last trade prices (no order book, too kind)"; nob = sum(z[5] for z in out) if books else 0; kind = r[~r.book] if books else r[:0]
    print(f"dollars: simulator {(f.pnl * f.usd).sum():,.0f} | engine, out through {how}: {r.dollars.sum():,.0f}" + (f" + {len(left)} still open at the end of the day, worth {left.dollars.sum():+,.0f} at the last price = {r.dollars.sum() + left.dollars.sum():,.0f}" if len(left) else "")
          + (f" | coin days without a recorded book: {nob}, the engine's fills there (out through the last trade prices, too kind): {len(kind)}, ${kind.dollars.sum():+,.0f}, so with a recorded book ${r.dollars.sum() - kind.dollars.sum():,.0f}" if nob else "") + f" | no cash for {sum(z[6] for z in out)} fills, emergency brake {sum(z[7] for z in out)} times")
    if books:
        r["away"] = r.side * (r.out / r.fair - 1); q = lambda v, k: float(np.quantile(v, k)); day = r.groupby("day").dollars.sum()
        print(f"the way out: {len(r)} closed | seconds from the hit until out: middle {q(r.seconds, .5):.1f}, three quarters within {q(r.seconds, .75):.0f}, nine tenths within {q(r.seconds, .9):.0f}, longest {r.seconds.max():,.0f} | won {np.mean(r.dollars > 0):.0%}, worst ${r.dollars.min():,.0f}, best ${r.dollars.max():,.0f}")
        print(f"by order: " + ", ".join(f"{X:.0%}: {int((abs(r.order - X) < 1e-9).sum())} fills ${r.dollars[abs(r.order - X) < 1e-9].sum():,.0f}" for X in sorted(r.order.unique())) + f" | days up {int((day > 0).sum())} of {len(days)}, worst day ${day.min():,.0f}, without the best day ${day.sum() - day.max():,.0f}, without the best coin ${r.dollars.sum() - r.groupby('coin').dollars.sum().max():,.0f}")
    if "save" in opt: r.assign(speed=speed).to_parquet(opt["save"])
    ok = same >= 0.8 * len(f) and len(r) <= 1.15 * len(f) + 1 and (not books or r.dollars[r.book].sum() >= 0.85 * (f.pnl * f.usd).sum())
    if speed == "planned" and "all" not in opt: print("PASS" if ok else "FAIL"); sys.exit(not ok)
