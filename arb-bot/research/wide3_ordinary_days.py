"""Version 3 on ordinary days: what its hits bring and what its order moves cost, from the candles of the last weeks (wide_recent.py pull). Certain hits only: the Hyperliquid candle went
through the order 3% from the fair price while Bybit's did not, so the real number of hits is somewhat higher. One order a side on every coin over $200,000 a day; the orders of one side are
together worth X times the $10,000 account; the order is moved when the fair price has come 1% closer or drifted 2% away. Refused and repeated orders are not counted.
usage: wide3_ordinary_days.py <folder with recent1m/, recent5m/, recent15m/>"""
import glob, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "wide2_everyday.py"), encoding="utf-8").read().split('print("EVERY DAY')[0].replace("S = sys.argv[1]; ", ""))      # only its hit finder trades(); the rest of that script runs on import
AWAY, NEAR, FAR, ACCOUNT, TIMER, REQUEST = .03, .01, .02, 10000, 576, 5e-4


def moves(b):
    """How often the buy and the sell order of a coin are placed or moved in each candle; the price goes to the low, then the high, then the close."""
    p, out = np.column_stack([b[:, 2], b[:, 1], b[:, 3]]).ravel().tolist(), np.zeros(len(b))
    for lo_k, hi_k in (((1 - AWAY) / (1 - AWAY + NEAR), (1 - AWAY) / (1 - AWAY - FAR)), ((1 + AWAY) / (1 + AWAY + FAR), (1 + AWAY) / (1 + AWAY - NEAR))):
        lo, hi, out[0] = p[0] * lo_k, p[0] * hi_k, out[0] + 1
        for i, x in enumerate(p):
            if not lo <= x <= hi: lo, hi, out[i // 3] = x * lo_k, x * hi_k, out[i // 3] + 1
    return pd.Series(out, index=b[:, 0].astype("i8"))


def study(a):
    folder, bar, w = a; Z = [(os.path.basename(f)[:-4], np.load(f)) for f in sorted(glob.glob(os.path.join(folder, "*.npz")))]; Z = [(n, dict(h=z["h"], b=z["b"])) for n, z in Z if len(z["h"]) > 50 and len(z["b"]) > 50]
    q = pd.DataFrame([dict(coin=n, **x) for n, z in Z for x in trades(z["h"], z["b"], w, AWAY, bar)]); q = q[abs(q.ratio / 10 ** np.round(np.log10(q.ratio)) - 1) <= .02]
    vol = pd.DataFrame({n: pd.Series(z["h"][:, 4], index=z["h"][:, 0].astype("i8")) for n, z in Z}).sort_index().fillna(0); on = vol.rolling(1440 // bar, min_periods=720 // bar).sum().shift(1) >= 2e5; n_on = on.sum(axis=1)
    seen = n_on > 0; days = seen.sum() * bar / 1440; req = sum((moves(z["b"]).reindex(vol.index).fillna(0) * on[n]).sum() for n, z in Z) / days; size = ACCOUNT / q.t.map(n_on); out = []
    out.append(f"\n{bar}-minute candles, {days:.0f} days, {int(n_on[seen].median())} coins on the list: {len(q)} certain hits on {q.coin.nunique()} coins, {q.res.mean() * 100:+.2f}% each | order moves {req:,.0f} a day + {TIMER} timer renewals")
    for X in (1, 2, 3):
        gross, free = (q.res * size).sum() * X / days, (2 * size).sum() * X / days; cost = max(0.0, req + TIMER - free) * REQUEST
        out.append(f"  orders of one side = {X} x the account (${ACCOUNT * X / n_on[seen].median():,.0f} each): hits ${gross:.2f} a day - requests ${cost:.2f} = ${gross - cost:+.2f} a day = {(gross - cost) * 365 / ACCOUNT * 100:+.0f}% a year")
    return "\n".join(out)


if __name__ == "__main__":
    S = sys.argv[1]; todo = [(os.path.join(S, f), bar, w) for f, bar, w in (("recent15m", 15, 2), ("recent5m", 5, 3)) if os.path.isdir(os.path.join(S, f))]
    with ProcessPoolExecutor(len(todo)) as ex: print("\n".join(ex.map(study, todo)).strip())
