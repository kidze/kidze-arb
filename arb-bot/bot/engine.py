"""The trading logic of the far-order bot, version 2. It knows nothing about networks: everything comes in as events with a time, so the same code runs live and on recorded trades.

On Hyperliquid two buy orders wait below and two sell orders above the fair price of every coin: one 3% away and one 5% away. Fair price = last Bybit trade times the usual ratio of
the two prices. Now and then one big market order runs through the thin book and hits a waiting order. The bot waits until the price is back and sells into the book, usually seconds later.
One wallet on Hyperliquid; Bybit is only read, nothing is traded there. Rules and tests: SPEC-wide-orders.md, "Version 2"; the same rules trade by trade: research/wide2.py."""
import collections
import statistics

ORDERS = ((0.03, 0.01, 0.005), (0.05, 0.01, 0.02))  # per order: distance from the fair price; it is moved when it has come this much closer, or has drifted this much farther away
SIZE, CASH = 2000.0, 10000.0            # dollars per order; fake money in the account. Leverage 1: the account carries positions of at most CASH at the same time (five full orders)
T_ORDER, T_WAIT, T_EXIT = 0.5, 1.0, 0.74  # seconds until a new or moved order counts; from the first hit until the size is known and the way out is looked for; until a market order is done
BACK, GIVE_UP = 0.005, 86400.0          # "the price is back" = within 0.5% of the fair price; close in any case after a day
STALE, NO_BOOK = 5.0, 0.01              # a picture of the order book older than this many seconds is not used; given up after a day and still no picture: booked 1% worse than the last trade
FEE_MAKER, FEE_TAKER, MOVE_COST = 1.5e-4, 4.5e-4, 0.0005
SAMPLES, MIN_SAMPLES = 600, 300         # seconds used for the usual ratio
APART = 0.02                            # no orders for a coin whose usual ratio is more than this away from normal: its two prices have come apart (ZETA, 8-9 December 2026: 20 to 35% for 18 hours)
BRAKE_HOUR, BRAKE_DAY = 200.0, 500.0    # emergency brake: lost this much within an hour = no orders for an hour; within a day = none until midnight UTC (2% and 5% of the account)


class Side:
    """One waiting order: buy (d = 1) or sell (d = -1), x away from the fair price."""

    def __init__(self, d, x, near, far):
        self.d, self.x, self.near, self.far = d, x, near, far
        self.want, self.refused, self.pos, self.last = None, None, None, None       # price the bot believes its order has; fair price at which the exchange refused it; open position; (time, dollars) of the last fill
        self.sent, self.live = collections.deque(), []                              # on their way to the exchange: (arrives, price or None, fair price then); at the exchange: (in force from, price or None)

    def price_at(self, t):
        """The order price in force at time t (None: no order)."""
        while len(self.live) > 1 and self.live[1][0] <= t:
            self.live.pop(0)
        return self.live[0][1] if self.live and self.live[0][0] <= t else None


class Coin:
    def __init__(self, name, ref, par=1.0):
        self.name, self.ref, self.par = name, ref, par                      # par: the normal ratio (not 1 if one exchange quotes 1,000 coins and the other one coin)
        self.ph = self.pr = self.ratio = self.book = None                   # last trade on each exchange; usual ratio; (time, bids, asks)
        self.off = False                                                    # True: the coin has left the list (too little volume, delisted): no orders, open positions are still closed
        self.samples = collections.deque(maxlen=SAMPLES)
        self.sides = [Side(d, *o) for o in sorted(ORDERS) for d in (1, -1)]  # the nearer orders first
        self.ref_tape = collections.deque(maxlen=600)

    def side(self, d, k=0):
        """The k-th nearest order on the buy (d = 1) or sell (d = -1) side."""
        return [s for s in self.sides if s.d == d][k]


def walk(levels, coins, skip=0.0):
    """Average price and number of coins when a market order takes these [(price, size), ...], after another order of the bot has taken the first `skip` coins of them."""
    left, paid = coins, 0.0
    for p, q in levels:
        if skip >= q:
            skip -= q
            continue
        q, skip = q - skip, 0.0
        n = min(left, q)
        paid += n * p
        left -= n
        if left <= 1e-12 * coins:
            return paid / coins, coins
    got = coins - left
    return (paid / got if got else None), got


class Engine:
    def __init__(self, coins, on_close=lambda row, coin: None, on_open=lambda coin: None, on_done=lambda coin: None):
        self.coins = {c.name: c for c in coins}
        self.on_close, self.on_open, self.on_done = on_close, on_open, on_done
        self.open, self.waiting, self.again, self.paused, self.last_second, self.count = [], set(), set(), False, None, 0     # waiting: coins with something on its way; again: coins with a refused order
        self.moves, self.refusals, self.traded, self.no_cash = 0, 0, 0.0, 0     # orders placed or moved; of these refused by the exchange; dollars traded; fills the cash could not carry
        self.cancels = 0                                                        # orders taken away: every one is a request to the exchange too, and counts for the cost like a move
        self.results, self.stop_until, self.on_brake = {}, 0.0, lambda until, lost: None     # results: number of the fill -> (time it was closed, dollars)
        self.on_change = lambda: None                                           # called when the open positions have changed (the bot writes them to disk)
        self.used = {}                                                          # (coin, direction) -> (time of the book picture, coins the bot has already taken out of it)

    # ---- prices
    def ref_trade(self, c, t, p):
        c.pr = p
        c.ref_tape.append((t, p))
        self.follow(c, t)

    def follow(self, c, t):
        """Place or move the orders of a coin where the fair price has moved away."""
        if self.paused or t < self.stop_until or c.ratio is None or c.pr is None:
            return
        if c.off or self.apart(c):
            return self.cancel(c, t)
        fair = c.pr * c.ratio
        for s in c.sides:
            if s.pos is not None:
                continue                                                    # that order was hit: no new one before the position is closed
            if s.want is not None:
                if s.x - s.near <= s.d * (1 - s.want / fair) <= s.x + s.far:
                    continue
            elif s.refused == fair:
                continue                                                    # refused at this fair price: try again when it changes
            s.want = fair * (1 - s.d * s.x)
            s.sent.append((t + T_ORDER, s.want, fair))
            self.waiting.add(c)
            self.moves += 1

    def arrive(self, c, t, before=False):
        """What was sent has reached the exchange by t (before=True: strictly before t). Orders are post-only: one that would trade at once is refused, and the order it replaces is cancelled."""
        for s in c.sides:
            while s.sent and (s.sent[0][0] < t or (not before and s.sent[0][0] == t)):
                at, price, fair = s.sent.popleft()
                if price is not None and c.ph is not None and s.d * (price - c.ph) >= 0:
                    self.refusals += 1
                    if s.live and s.live[-1][1] is not None:
                        self.cancels += 1                                   # the order it was to replace is taken away with a request of its own
                    if s.want == price:                                     # nothing newer is on its way
                        s.want, s.refused = None, fair
                        self.again.add(c)
                    price = None
                s.live.append((at, price))

    def pull(self, t):
        """The price feed is gone: take all orders away."""
        self.paused = True
        self.cancel_all(t)

    def apart(self, c):
        return c.ratio is not None and abs(c.ratio / c.par - 1) > APART

    def cancel(self, c, t):
        for s in c.sides:
            s.refused = None
            if s.want is not None:
                s.want = None
                s.sent.append((t + T_ORDER, None, None))
                self.waiting.add(c)
                self.cancels += 1

    def cancel_all(self, t):
        for c in self.coins.values():
            self.cancel(c, t)

    def resume(self):
        self.paused = False

    def brake(self, t):
        """Called whenever a position is closed: too much lost means no orders for a while. The hour counts what was closed since the last stop ended;
        the day counts everything since midnight UTC, also what is closed while an hour's stop is on."""
        midnight = t // 86400 * 86400
        hour = sum(v for a, v in self.results.values() if a > t - 3600 and a >= self.stop_until)
        day = sum(v for a, v in self.results.values() if a >= midnight)
        until = midnight + 86400 if day < -BRAKE_DAY else t + 3600 if hour < -BRAKE_HOUR and t >= self.stop_until else 0.0
        if until > self.stop_until:
            self.stop_until = until
            self.cancel_all(t)
            self.on_brake(until, day if day < -BRAKE_DAY else hour)

    # ---- fills
    def hl_trade(self, c, t, p, q, side):
        """side: +1 the buyer was the aggressor, -1 the seller."""
        self.arrive(c, t, before=True)                                      # what reached the exchange before this trade is judged by the last price before it
        c.ph = p
        self.arrive(c, t)
        d = -side
        for s in c.sides:
            if s.d != d:
                continue
            if s.pos:
                if s.pos["stage"] == "filling" and t < s.pos["t"] + 1:      # the rest of the order is still there, unless a move that was already on its way has taken it elsewhere
                    mine = s.price_at(t)
                    if mine is not None and d * (mine - p) > 0:
                        s.pos["swept"] += p * q
                continue
            mine = s.price_at(t)
            if mine is None or d * (mine - p) <= 0:
                continue
            self.count += 1
            s.pos = dict(id=self.count, c=c, s=s, d=d, t=t, price=mine, swept=p * q, fair=c.pr * c.ratio, ratio=c.ratio, stage="filling", parts=[])
            self.open.append(s.pos)
            self.on_open(c)

    # ---- the rest happens by the clock
    def tick(self, t):
        sec = int(t)
        if sec != self.last_second:
            self.last_second = sec
            for c in self.coins.values():
                if len(c.samples) >= MIN_SAMPLES:
                    c.ratio = statistics.median(c.samples)
                if c.ph and c.pr:
                    c.samples.append(c.ph / c.pr)
                self.follow(c, t)
        for c in list(self.waiting):
            self.arrive(c, t)
            if not any(s.sent for s in c.sides):
                self.waiting.discard(c)
        while self.again:
            self.follow(self.again.pop(), t)                                # refused: the next try, if the fair price has moved meanwhile
        for pos in list(self.open):
            self.step(pos, t)

    def taken(self, c, d):
        """Coins another position of this coin has already taken out of the current picture of the book."""
        u = self.used.get((c.name, d))
        return u[1] if u and c.book and u[0] == c.book[0] else 0.0

    def free(self, pos):
        """The order is gone without a position (nothing left of the sweep, or no cash for it)."""
        s = pos["s"]
        self.open.remove(pos)
        s.pos, s.want, s.refused, s.live = None, None, None, []
        s.sent.clear()
        self.on_done(pos["c"])

    def step(self, pos, t):
        c, d, s = pos["c"], pos["d"], pos["s"]
        if pos["stage"] == "filling" and t >= pos["t"] + T_WAIT:
            # a nearer order on the same side that was hit by the same sweep took its part first
            taken = sum(o.last[1] for o in c.sides if o.d == d and o.x < s.x and o.last and o.last[0] <= pos["t"] < o.last[0] + 1)
            usd = min(SIZE, max(0.0, pos["swept"] - taken))
            if usd <= 1.0:
                return self.free(pos)
            if sum(o["usd"] for o in self.open if "usd" in o) + usd > CASH + 1e-6:       # at leverage 1 the exchange cancels an order the cash does not cover
                self.no_cash += 1
                return self.free(pos)
            pos["usd"], s.last = usd, (pos["t"], usd)
            pos["coins"] = pos["left"] = usd / pos["price"]
            pos["held"] = t
            pos["stage"] = "holding"
            if usd < SIZE - 1.0:
                self.cancels += 1                                   # the part of the order that was not hit is taken away (that is why the sweep counts for one second only)
            self.on_change()
        elif pos["stage"] == "holding":
            if t > pos["t"] + GIVE_UP:
                pos["stage"], pos["exit_from"], pos["gave_up"] = "leaving", t + T_EXIT, True
            elif c.book and pos["held"] <= c.book[0] and t - c.book[0] <= STALE and c.pr:
                first = self.taken(c, d) + sum(o["left"] for o in self.open if o is not pos and o["c"] is c and o["d"] == d and o["stage"] == "leaving")     # two positions of one coin do not get the same depth twice
                p, got = walk(c.book[1 if d > 0 else 2], pos["left"], first)
                if got >= pos["left"] * 0.999 and abs(p / (c.pr * pos["ratio"]) - 1) <= BACK:
                    pos["stage"], pos["exit_from"] = "leaving", t + T_EXIT
        elif pos["stage"] == "leaving":
            if c.book and c.book[0] >= pos["exit_from"]:
                first = self.taken(c, d)
                p, got = walk(c.book[1 if d > 0 else 2], pos["left"], first)
                if got:
                    pos["parts"].append((got, p))
                    pos["left"] -= got
                    self.used[(c.name, d)] = (c.book[0], first + got)
                pos["exit_from"] = c.book[0] + 1e-6                 # the rest needs the next picture of the book
            elif pos.get("gave_up") and t > pos["exit_from"] + 60 and c.ph:
                pos["parts"].append((pos["left"], c.ph * (1 - d * NO_BOOK)))     # a day old and no picture of the book for a minute: booked at the last trade, 1% worse
                pos["left"], pos["no_book"] = 0.0, True
            if pos["left"] <= 1e-9 * pos["coins"]:
                self.close(pos, t)

    def close(self, pos, t):
        c, d, s, n = pos["c"], pos["d"], pos["s"], pos["coins"]
        out = sum(k * p for k, p in pos["parts"]) / n
        dollars = d * n * (out - pos["price"]) - n * (pos["price"] * FEE_MAKER + out * FEE_TAKER)
        self.traded += n * (pos["price"] + out)
        self.open.remove(pos)
        s.pos, s.want, s.refused, s.live = None, None, None, []
        s.sent.clear()
        self.results[pos["id"]] = (t, dollars)
        self.results = {k: v for k, v in self.results.items() if v[0] > t - 2 * 86400}
        self.brake(t)
        self.on_change()
        self.on_close(dict(filled=pos["t"], closed=t, coin=c.name, side="buy" if d > 0 else "sell", order=s.x, usd=pos["usd"], swept=pos["swept"], price=pos["price"], fair=pos["fair"],
                           out=out, seconds=t - pos["t"], dollars=dollars, percent=dollars / pos["usd"] * 100), c)
        self.on_done(c)

    # ---- a restart: positions, the results the brake counts, and the brake itself are kept
    def snapshot(self):
        """Everything a restarted bot must know, as plain data. A position whose size is not known yet (the first second after a hit) is left out."""
        return dict(count=self.count, stop_until=self.stop_until, results=[[k, a, v] for k, (a, v) in self.results.items()],
                    open=[dict(id=o["id"], coin=o["c"].name, ref=o["c"].ref, par=o["c"].par, d=o["d"], x=o["s"].x, t=o["t"], price=o["price"], swept=o["swept"], fair=o["fair"], ratio=o["ratio"],
                               usd=o["usd"], coins=o["coins"], left=o["left"], parts=o["parts"]) for o in self.open if "usd" in o])

    def restore(self, saved, t):
        """Take over what snapshot() saved. Every position waits again for the price to be back, like a bot that finds its positions on the exchange after a restart."""
        self.count, self.stop_until = max(self.count, saved.get("count", 0)), max(self.stop_until, saved.get("stop_until", 0.0))
        self.results.update({int(k): (a, v) for k, a, v in saved.get("results", ())})
        for o in saved.get("open", ()):
            c = self.coins[o["coin"]]
            s = next(x for x in c.sides if x.d == o["d"] and abs(x.x - o["x"]) < 1e-9)
            s.pos = dict(id=o["id"], c=c, s=s, d=o["d"], t=o["t"], price=o["price"], swept=o["swept"], fair=o["fair"], ratio=o["ratio"], usd=o["usd"], coins=o["coins"], left=o["left"],
                         parts=[tuple(x) for x in o["parts"]], held=t, stage="holding")
            self.open.append(s.pos)
            self.on_open(c)

    def marks(self):
        """Dollars the open positions would bring at the last trade prices, after the fee for getting out (None for a coin without a price yet)."""
        out = []
        for o in self.open:
            if "usd" in o:
                c, d, n = o["c"], o["d"], o["coins"]
                done = sum(k * p for k, p in o["parts"])
                last = (done + o["left"] * c.ph) / n if c.ph else None
                out.append((o, None if last is None else d * n * (last - o["price"]) - n * (o["price"] * FEE_MAKER + last * FEE_TAKER)))
        return out
