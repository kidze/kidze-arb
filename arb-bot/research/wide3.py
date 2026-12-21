"""Version 3 on the recorded days (the first day of each month): the same far orders under the exchange's real margin rule.
The exchange holds margin for waiting orders as for positions (checked against real accounts, SPEC-wide-orders.md "Version 3"), so a $10,000 account cannot keep $2,000 orders on a
hundred coins. Here: ONE order a side, 3% from the fair price, on every coin over $200,000 a day, and the orders of one side together are worth X times the account
(X = 1: even if every order is hit at once the positions are not worth more than the account). Each order is therefore $10,000 * X / (coins that day).
The bot's own engine (bot/engine.py) is replayed, all coins of a day in one account. Only the coin days with a 1.5% move are replayed (the others cannot be hit); their order moves
are taken from the per-second count (moves_bands.parquet), because every order on every coin costs requests.
usage: wide3.py <data folder with hl/, ref/, meta_YEAR.parquet, moves_bands.parquet> <books folder> <year> [x=1] [bands=100_300,100_200,100_100] [speeds=planned,1s,slow] [save=<prefix>] [days=...]"""
import os, sys
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", k) for k in ("bot", "research")]
import numpy as np, pandas as pd, engine as E, wide2_books as WB
from concurrent.futures import ProcessPoolExecutor

SPEED = {"planned": (0.5, 1.0, 0.74), "1s": (1.0, 1.0, 0.74), "slow": (2.0, 3.0, 1.5)}      # seconds: an order counts; the size is known and the way out is looked for; a market order is done
LEVELS, BOOK_LATE = 5, 0.35                                                                  # the live "fast" feed shows 5 levels; a picture of the book reaches the bot 0.35 s after its time
TIMER = 576                                                                                  # requests a day for the exchange's cancel-all timer (renewed every 150 seconds)
REQUEST = 0.0005                                                                             # dollars per request beyond one per dollar traded


def low():
    if os.name == "nt":
        import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)     # below normal: other programs on this computer come first


def replay(a):
    """One day, all its coins in ONE engine, so that the account, the margin rule and the emergency brake work across coins as in the live bot."""
    w, day, coins, books, speed, band, size = a; d0 = pd.Timestamp(day, tz="UTC").timestamp(); rows, brakes, cs, B, ev = [], [], [], [], []; big = 1e12
    E.T_ORDER, E.T_WAIT, E.T_EXIT = SPEED[speed]; E.ORDERS, E.SIZE, E.CASH = ((0.03, band[0], band[1]),), None, None
    for j, coin in enumerate(coins):
        H = np.load(f"{w}/hl/{day}_{coin}.npy"); R = np.load(f"{w}/ref/{day}_{coin}.npy"); cs.append(E.Coin(coin, coin, 10 ** round(np.log10(np.median(H[:, 1]) / np.median(R[:, 1]))))); b = WB.load(books, day, coin) if books else None
        B.append(None if b is None else (b[0] + BOOK_LATE, b[1], b[2], [-1])); n = len(R)
        ev += [np.column_stack([R[:, 0] + 0.1, np.zeros(n), np.full(n, j), R[:, 1], np.zeros(n), np.zeros(n)]), np.column_stack([H[:, 0], np.ones(len(H)), np.full(len(H), j), H[:, 1], H[:, 2], H[:, 3]])]     # Bybit trades are seen 0.1 s late
    tick = np.arange(d0, d0 + 86400, 0.1); ev = np.vstack(ev + [np.column_stack([tick, np.full(len(tick), 2.0), *[np.zeros(len(tick))] * 4])]); ev = ev[np.lexsort((ev[:, 1], ev[:, 0]))]     # the clock ticks ten times a second
    e = E.Engine(cs, lambda row, c: rows.append(dict(row, book=B[cs.index(c)] is not None))); e.on_brake = lambda until, lost: brakes.append((until, lost)); last = [[None, None] for _ in cs]; e.size = size
    low_eq = E.ACCOUNT
    for t, k, j, p, q, s in ev.tolist():
        if k == 0: e.ref_trade(cs[int(j)], t, p)
        elif k == 1: j = int(j); e.hl_trade(cs[j], t, p, q, int(s)); last[j][0 if s < 0 else 1] = p
        else:
            for c in {o["c"] for o in e.open}:
                j = cs.index(c); b = B[j]
                if b is None:
                    if last[j][0] and last[j][1]: c.book = (t, [(last[j][0], big)], [(last[j][1], big)])        # no recorded book: the last sale stands for the bid, the last purchase for the ask (kind, but the orders are small)
                else:
                    i = int(np.searchsorted(b[0], t, "right")) - 1
                    if i >= 0 and i != b[3][0]: b[3][0] = i; c.book = (float(b[0][i]), WB.levels(b[1], i)[:LEVELS], WB.levels(b[2], i)[:LEVELS])
            e.tick(t)
            if e.open: low_eq = min(low_eq, e.equity())
    left = [dict(day=day, coin=o["c"].name, usd=o["usd"], filled=o["t"], dollars=v or 0.0) for o, v in e.marks()]
    most = max((sum(o["usd"] for o in e.open if "usd" in o), 0.0))
    return dict(rows=[dict(day=day, **r) for r in rows], moves=e.moves, refused=e.refusals, cancels=e.cancels, left=left, no_cash=e.no_cash, brakes=len(brakes), margin_no=e.margin_no, too_small=e.too_small, low=low_eq, day=day, traded=e.traded)


if __name__ == "__main__":
    arg = [x for x in sys.argv[1:] if "=" not in x]; opt = dict(x.split("=", 1) for x in sys.argv[1:] if "=" in x); w, books, year = arg[0], arg[1], arg[2]
    m = pd.read_parquet(f"{w}/meta_{year}.parquet"); u = m[(m.past >= 2e5) & ~m.sym.str.contains(":")]; days = opt["days"].split(",") if "days" in opt else sorted(u.day.unique()); u = u[u.day.isin(days)]
    n_day = u.groupby("day").size(); mb = pd.read_parquet(f"{w}/moves_bands.parquet").merge(u[["day", "sym", "far"]], on=["day", "sym"])
    mb["data"] = [fr >= .015 and os.path.exists(f"{w}/ref/{d}_{s}.npy") and os.path.exists(f"{w}/hl/{d}_{s}.npy") for d, s, fr in zip(mb.day, mb.sym, mb.far)]
    todo = {d: sorted(mb.sym[(mb.day == d) & mb.data]) for d in days}; X = float(opt.get("x", 1)); E.EXPOSURE = X
    bands = [tuple(int(k) / 1e4 for k in b.split("_")) for b in opt.get("bands", "100_300").split(",")]; speeds = opt.get("speeds", "planned,1s,slow").split(",")
    print(f"{year}: {len(days)} days | coins over $200,000 a day: {int(n_day.min())} to {int(n_day.max())} | each order ${E.ACCOUNT * X / n_day.max():.0f} to ${E.ACCOUNT * X / n_day.min():.0f} (the orders of one side = {X:g} x the ${E.ACCOUNT:,.0f} account)"
          f" | coin days replayed (a 1.5% move): {sum(map(len, todo.values()))} of {len(u)}", flush=True)
    jobs = [(w, d, todo[d], books, sp, b, E.ACCOUNT * X / n_day[d]) for b in bands for sp in speeds for d in days if todo[d]]
    with ProcessPoolExecutor(int(os.environ.get("ARB_WORKERS", 8)), initializer=low) as ex: out = list(ex.map(replay, jobs))
    k = 0
    for b in bands:
        col = f"m_{b[0] * 1e4:.0f}_{b[1] * 1e4:.0f}"; calm = mb[~mb.data].groupby("day")[col].sum().reindex(days, fill_value=0); count = mb[mb.data].groupby("day")[col].sum().reindex(days, fill_value=0)
        print(f"\norder at 3%, moved when it has come {b[0]:.1%} closer or drifted {b[1]:.1%} farther")
        for sp in speeds:
            res = out[k:k + sum(bool(todo[d]) for d in days)]; k += len(res); r = pd.DataFrame([y for z in res for y in z["rows"]]); left = sum(y["dollars"] for z in res for y in z["left"])
            sent = pd.Series({z["day"]: z["moves"] + z["cancels"] for z in res}).reindex(days, fill_value=0); traded = pd.Series({z["day"]: z["traded"] for z in res}).reindex(days, fill_value=0.0)
            req = sent + calm + TIMER; cost = (req - traded).clip(lower=0) * REQUEST; gross = (r.groupby("day").dollars.sum() if len(r) else pd.Series(dtype=float)).reindex(days, fill_value=0.0); net = gross - cost
            print(f"  {sp:8s} fills {len(r):3d}, won {np.mean(r.dollars > 0) if len(r) else 0:4.0%}, per fill {r.percent.mean() if len(r) else 0:+.2f}% of ${r.usd.mean() if len(r) else 0:5.0f} | gross ${gross.sum():7.2f}"
                  + (f" (+ {sum(len(z['left']) for z in res)} still open at the end of a day: ${left:+.2f})" if left else "")
                  + f" - requests ${cost.sum():6.2f} ({req.mean():6,.0f} a day: the engine {sent.mean():,.0f} on the replayed coins (per-second count there {count.mean():,.0f}), {calm.mean():,.0f} on the calm ones, {TIMER:,} for the timer; free {traded.mean():,.0f})"
                  f" = net ${net.sum():7.2f} = ${net.mean():6.2f} a day | days up {int((net > 0).sum())} of {len(days)}, worst day ${net.min():.2f}, lowest account ${min(z['low'] for z in res):,.0f}"
                  f" | brake {sum(z['brakes'] for z in res)}, refused for margin {sum(z['margin_no'] for z in res)}, cancelled for margin when hit {sum(z['no_cash'] for z in res)}, under $10: {sum(z['too_small'] for z in res)}"
                  f" | fills without a recorded book: {int((~r.book).sum()) if len(r) else 0}", flush=True)
            if "save" in opt and len(r): r.assign(speed=sp, band=col, x=X).to_parquet(f"{opt['save']}_{year}_{col}_{sp}.parquet")
