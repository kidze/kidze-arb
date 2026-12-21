# Orders far away from the price, to catch freak wicks: rules (written 21:53 on 2026-12-20, before any count was made)

**Idea.** Thin exchanges sometimes shoot several percent past everybody else for a few seconds. A limit order waiting 1 to 10% away from the fair price would catch that, and is hedged
on another exchange afterwards. Speed hardly matters, because the gain is percents and not hundredths of a percent.

**Data.** 4-hour candles of every coin on Lighter, Hyperliquid, Aster, Bybit and Binance, from January 2025.

**Trade.** On one exchange, for every coin that traded at least $0.2M a day there over the last 7 days (candles before, never the same one) and at least $1M a day on some other exchange: one buy order X below and one sell order X above
the fair price (the other exchange's price times the usual ratio of the two prices, taken from the candle before). Up to $1,000 for each order.
**Counted as filled only if certain:** the low of the candle is more than X below the lowest price that ANY of the other exchanges saw in the same four hours (the same for highs). Then the order was hit
whenever in those hours it happened. At most one fill a side, coin and candle.
**Result of a fill:** X, plus what is left of the price gap at the close of that candle (it can be against us), minus the limit-order fee, three market-order fees and 0.1% slippage on each market order.

**Choosing: 2025.** X = 1, 2, 3, 5 or 10%, each exchange on its own. **Test: 2026, read once**, for the best exchange and X of 2025 (total dollars), if it made money in both halves of 2025.
**Cash needed:** the larger of (a) positions opened in the same candle on both exchanges together, divided by 3, worst candle, and (b) 5% of all waiting orders.
**Pass:** at least 20% a year on that cash, positive without the best three coins, and the wicks must show at least $1,000 traded in 1-minute candles (checked on the biggest ones).

# 2025 (choosing, 21:54)

Most dollars: **Hyperliquid at 3%**: 594 fills on 132 coins, 94% of them made money, $13,408 at $1,000 an order, $6,379 and $7,029 in the two halves. Best of the others: Lighter 5% $2,637,
Aster 5% $1,834, Bybit 5% $2,996, Binance 2% $3,902.
Is there enough size? Ten of the Hyperliquid fills fall on the first of a month, where every trade is free to look at. Seven could be followed: between $13,371 and $146,517 traded beyond the
3% order in the first minute, and the price was back within 0.5% after 1 to 20 seconds. Two were not really 3% away (the usual ratio was off; one of them is in the results as a loss), one has no data.
On the other exchanges, from 1-minute candles: at least $1,000 beyond the order in its first minute in 81% of the cases on Aster, 91% on Bybit, 70% on Lighter.

**Corrected 21:59, before any look at 2026: the cash.** 5% of the waiting orders was too kind. Hyperliquid checks the margin of every order when it is placed, and small coins
allow only 3 to 10 times leverage. New: (a) on the exchange with the waiting orders, $1,000 divided by the largest leverage of the coin, for the buy AND the sell order of every coin, on the day
with most coins (leverage from Hyperliquid's own list; 10 times on the other exchanges); plus (b) on the hedge exchange, a fifth of all positions opened in the worst candle.
**The read of 2026:** Hyperliquid at 3% decides. Read at the same moment and only shown: Lighter 5%, Aster 5%, Bybit 5%, Binance 2%.

# 2026, read once at 21:59

Hyperliquid at 3%: 283 fills, 94% won, **$5,724** in 353 days ($2,859 and $2,865 in the halves, 11 of 12 months positive, $5,019 without the best three coins). On the strict cash of $62,297 that is
**9.5% a year: MISS.** Others: Lighter 5% $737 (4.4%), Aster 5% $2,188 (17.4%), Bybit 5% $1,687 (2.9%), Binance 2% $3,878 (8.4%).

# What was wrong with this first test, found afterwards (22:05)

1. **Too strict on cash.** Waiting orders do not tie up cash on Hyperliquid. Measured on public accounts (research/hl_order_margin.py): one vault has $67,131 in its account and waiting orders that would
   need $359,449 of margin, another $66,608 and $240,155, and the exchange still reports $66,000 as free for the next trade. The margin is checked for each order alone and again when it fills.
2. **Too kind on fills.** A fill was counted only when Hyperliquid went 3% past the lowest price of everybody else in four hours. That leaves out every case where Hyperliquid moved first and the others
   followed. Those fills happen too, and they lose money. It also leaves out harmless wicks inside a wide candle. Only single trades can settle this.

# Second test, trade by trade (rules written 22:05, before any of it was run)

**Data.** Every trade of every coin on Hyperliquid on the first day of each month, January 2025 to December 2026 (24 full days, free at tardis.dev), and every trade of the same coin on Bybit, or on
Binance where Bybit does not have it. **2025 (12 days) = choosing, 2026 (12 days) = test, run once.** I already know the total above for 2026 from 4-hour candles; the choice below does not use it.

**Bot.** $10,000: half on Hyperliquid, half on the hedge exchange. On each coin one buy and one sell order of $2,000, X away from the fair price (last Bybit or Binance trade, 0.1 s old, times the usual
ratio of the last 10 minutes). Coins: at least $0.2M a day on average over the seven days before. An order moves when it is more than M off, and the move counts 0.5 s later. Filled only by real trades at a worse price than ours, with their real size. The hedge
trades 1 second after the fill at the then last price, 0.1% worse. Both sides are closed at market, each 0.1% worse, as soon as Hyperliquid trades within 0.5% of the fair price again, at the latest at
the end of the day. Fees: 0.015% for the limit order, 0.045% market orders on Hyperliquid, 0.055% on the hedge exchange. At most 7 positions at a time (that is what $5,000 carries at 3 times leverage).
Order moves are paid ($0.0005 each beyond one per dollar traded). $1 a day for a server.
**Grid** (changed 22:08, still before any run: 2% with M 1% dropped because the search for jumps starts at 1.5% and would miss part of its fills; M 2% added because order moves cost money): X 2% with M 0.5%; 3% with 0.5 or 1%; 4% with 0.5, 1 or 2%; 5% with 1 or 2%; 7% with 1 or 2%. Chosen: most dollars over the 12 days of 2025 among settings with at least 10 fills.
**Pass on 2026:** at least 20% a year on the $10,000, positive without the best coin, positive without the best day, and still positive when the hedge takes 3 seconds and slippage is doubled.

# Result on 2025, and why I made the rules harder (22:24, 2026 still unopened for this test)

First run: every setting made money, for example 3% with M 1%: 108 fills in 12 days, 95% won, +1.81% each, $3,282 on $10,000. That is too good to believe, so I looked at single cases and at the
weak points of the calculation. The spikes are real: one market order of $50,000 to $260,000 runs 3 to 8% through a thin book in one instant, and a second later the price is back.
The weak points: the way out was priced at the last trade, which may be a purchase while we want to sell, and the hedge at the last Bybit trade, which may be old. **New, harder rules:**
- **Hedge:** at the first trade on the other exchange AFTER the order was sent.
- **Way out:** only trades in our own direction count (somebody else really sold there). Starts 1 second after such a trade is within 0.5% of the fair price, and takes as many of these trades as it needs
  to reach our size (at most 10 minutes). The hedge is closed piece by piece at the same moments. Slippage of 0.1% stays on top of all this.
- **Choice on 2025:** most dollars in the worst of three runs: as above; hedge after 3 seconds with doubled slippage; everything slow (orders move after 2 seconds, hedge after 3, doubled slippage).
- **Pass on 2026:** as before, and positive in both harder runs.

# The choice (22:31, before 2026 was opened)

With the harder rules all ten settings still make money on the twelve 2025 days, and nine of ten do so in the worst of the three runs. Most dollars in the worst run:
**X 3%, M 0.5%**: $2,784 as planned (83 fills, 98% won, +2.04% each), $2,360 with a slow hedge, $1,792 with everything slow. Next: 4% with 0.5% ($1,628), 3% with 1% ($1,603).
One trap shows up: 2% loses money as soon as the orders are slow to move. Full list: results/far_orders_2025_choosing.log.

# 2026, trade by trade, read once at 22:36 (results/far_orders_2026_test.log)

Twelve unseen days, $10,000, $2,000 an order: 77 fills, 84% won, +1.26% each, **$1,532 after all costs** = 15.3% in 12 days. 10 of 12 days up, $1,236 without the best coin, $1,103 without the best day.
Slow hedge and doubled slippage: $920. Everything slow (orders move after 2 seconds): **$12**, so nothing left.
**All pass marks are met, the last one only just.** It is the first idea today that passes. It is about half as good as in 2025, and it dies if the orders cannot follow the price within about a second.
Still open (written 22:44): are first days of a month special; how fast can a real bot move its orders; an independent check of the simulator; a live run on paper.

# Checks after the read (23:05; 2026 was already open, so everything here is information, not a new test)

- **First days of a month look quiet in 4-hour candles** (later, finer counts say the opposite for 2026, see the next section). In the 4-hour candles, which cover every day, first days had 0.67 certain fills a day in 2025 (other days 1.66) and 0.17 in 2026 (other days 0.82).
- **Speed matters.** 2026 net in 12 days with a hedge after 1 second: orders follow after 0.5 s $1,532, 0.7 s $1,365, 1 s $1,062, 2 s $648. From this PC one round trip is 108 ms to Bybit and 125 ms to
  Hyperliquid; Hyperliquid says placing or moving a waiting order takes about 0.38 s in all.
- **Size.** 2026, a day: 1.28% with $2,000 orders on $10,000; 1.08% with $5,000 on $25,000; 0.94% with $10,000 on $50,000; 0.73% with $20,000 on $100,000.
- **Scatter.** 2026: $128 a day on average, 90% range $70 to $192 from only 12 days; worst day -$8.
- **The crash of 10 October 2025** (research/wide_crash.py, results/far_orders_crash_night.log). Worst case: Hyperliquid moves at the same instant as Bybit and no harmless spike ever helps. Then the bot gets
  thousands of bad fills: -$1,095 at normal speed (lowest point -$5,162), -$31,615 when everything is slow, which means the whole account is gone. **So the bot needs an emergency brake:** more than $200 lost within
  an hour = no orders for an hour; more than $500 lost in a day = none until midnight UTC. With it the same night costs $494 to $564 in all four speeds, and on the 24 ordinary days it never triggers.

# Two independent checks (23:13)

**Rebuilt from the written rules by somebody who saw neither the program nor its numbers:** 2025 79 fills, $2,519 net (mine: 83, $2,784); 2026 79 fills, $1,574 net (mine: 77, $1,532). No programming error.
Of its twenty best and worst fills, 18 look like real market moves; two are single stray trades of $10 and $22 in ACE.
**A hostile review** found no use of the future, no impossible price and no hidden group of losers, but calls $1,532 optimistic:
- With several small weaknesses together (orders follow after 0.7 s, only a third of the exit trades for us, 0.15% slippage, no fills under $10): **$1,134 in 12 days = $95 a day**. With 1 s: **$700 = $58 a day**.
- MEGA and XPL bring 36% of the profit; without both $956 are left.
- If the real price jumps 10% or more within a second, one $2,000 order can lose about $400 (REZ, 1 April 2025, with orders following after 0.75 s or slower).
- Hyperliquid gives an address only its share of the previous day's waiting-order volume when the chain is congested, so moving the orders can fail exactly in a crash. Cannot be tested from here.
- In 64 of 77 fills (97% of the profit) the trades of one instant run step by step through at least four price levels: a market order eating the public book. Trades of somebody with himself cannot be excluded.
**My own check:** an order that would cross the market when it is moved is refused in reality. That concerns 7 of the 77 fills of 2026 and $44.

**Expectation at that point: $58 to $128 a day on $10,000 in the test, and less live.** Replaced by the lower numbers below.

# Every day since 30 October, real accounts, a safety rule, and no hedge (2026-12-21, 00:20)

All of this is information after the reads. The rules (orders 3% away, moved at 0.5%) did not change.

**Every day, not only first days of a month** (research/wide_recent.py money, results/far_orders_every_day_since_30_october.log). Hyperliquid keeps 5,000 candles: 52 days of 15 minutes, 17 days of 5 minutes.
Only fills that are certain; the way out waits for a candle that closes within 0.5% of the fair price. $2,000 an order, all costs of a trade included, order moves not.
| | certain fills | won | result | a day |
|---|---|---|---|---|
| 52 days, 15-minute candles, usual ratio from 15, 30 or 60 minutes | 25, 26, 28 | 100% | $1,338, $1,422, $1,497 | $26 to $29 |
| the last 17 days, 5-minute candles, usual ratio from 10, 15 or 30 minutes | 14, 14, 14 | 100% | $675, $731, $740 | $39 to $43 |
| the last 14 days of these | 3 | 100% | $153 to $156 | $11 |
These numbers are with the safety rule below. Without it the 52 days give $1,498, $1,073 and $1,495, the 17 days $251, $402 and $981: ZETA can go either way. 16 or 17 of the 52 days had a fill at all. The money comes in bursts: half of it fell on 3 to 6 December.
The same method finds 1.7 certain spikes a day on the recorded first days of 2026 and 0.9 a day since 30 October. **So my 12 test days were about twice as busy as the last 52 days.**

**ZETA, 8 and 9 December.** Hyperliquid traded 20 to 35% below Bybit for most of 18 hours. In the 24 test days XPL (1 September 2025, 13 to 23% apart) and MEGA (1 February 2026, 4 to 7% apart) were similar but calmer, and earned $259 and $296; ZETA shows the other side. In the candle test one position there loses $693 and is $1,130 under water in between.
**New safety rule: no orders for a coin whose usual ratio is more than 2% away from normal.** It was made after seeing ZETA, so its gain there proves nothing. On the test days it costs money:
2025 $2,784 -> $2,475, 2026 $1,532 -> $1,069.

**Without a hedge.** In and out on Hyperliquid alone: one wallet, no account on a second exchange, no hedge costs. Net on $10,000 in 12 days, with the safety rule (results/far_orders_2025_safety_and_no_hedge.log and ..._2026_...):
| | 2025 hedged | 2025 alone | 2026 hedged | 2026 alone |
|---|---|---|---|---|
| as planned (orders follow after 0.5 s, slippage 0.1%) | $2,475 | $2,472 | $1,069 | $1,146 |
| 0.7 s, slippage 0.15% | $2,050 | $2,311 | $822 | $1,000 |
| 1 s, slippage 0.15% | $1,889 | $2,389 | $451 | $759 |
| everything slow (2 s, hedge after 3 s, slippage 0.2%) | $1,626 | $2,171 | -$260 | $350 |
2025 alone would have chosen "no hedge" (best in the worst run). The crash night of 10 October 2025, worst case, with the brake: hedged -$494 to -$564, alone -$500 to -$722; without the brake both can lose the whole account.
The worst single trade without a hedge lost 17.5% of its order.

**Real accounts** (research/who_catches.py, research/real_accounts.py, results/far_orders_real_accounts.log). Hyperliquid publishes both accounts of every trade. In 50 minutes ten market orders ran at least 0.7% through a book and hit 60 accounts that far
away. 12 of them have waiting orders on at least 20 coins, on both sides, half of them at least 0.7% away. Seven of these are out again within a minute in half of their trades (whether they hedge somewhere else cannot be seen; if they do, their real result is lower):
| account | money | result | days measured | a year | orders, half at least |
|---|---|---|---|---|---|
| 0x9982b8 | $64,921 | $12,634 | 41 | 172% | 1.3% away |
| 0x78e0bc | $7,635 | $1,463 | 60 | 117% | 1.0% |
| 0xf76555 | $43,225 | $5,813 | 60 | 82% | 1.3% |
| 0x045779 | $28,141 | $1,812 | 34 | 70% | 1.0% |
| 0x669c8c | $84,480 | $1,981 | 60 | 14% | 4.0% |
| 0xd3342d | $484,314 | $2,301 | 26 | 7% | 0.9% |
| 0x47a447 | $86,942 | -$2,705 | 40 | -28% | 0.9% |
Six of seven earn money, the middle one 70% a year. It is a kind sample: whoever gave up earlier is not there any more. The account closest to my distance (4.0%) makes 14%.
On 1 December, where I have every trade, 12 fills were simulated. In the three big ones outside RESOLV ($2,000 each, BERA twice and STX) at least one of the 12 accounts was really hit at my price or deeper in the same second,
for $100 to $9,484. Of the others, seven are in RESOLV and two tiny ones in ACE; none of the accounts was hit there, so those stay unconfirmed (about half of that day's $136).

**Expectation for ordinary days:** $27 a day from certain fills; the candle method finds $618 where the trade-by-trade test has $1,164 on the same days, so about $51 a day, less $8 for order moves and a server = $43 a day as planned.
With orders that follow after 0.7 to 1 s: $18 to $33 hedged, $31 to $41 alone. **So about $18 to $43 a day on $10,000 on paper, 66 to 157% a year; real accounts make -28 to +172%.**

# The paper run: how it will be judged (written 00:25 on 2026-12-21, before its first trade)

The bot books every trade twice: hedged on Bybit, and Hyperliquid alone. Look after 7 days, decide after 30 days of running time.
**Pass:** at least $164 net after order moves and server (20% a year on $10,000) for the version that would go live, still positive without its best day, at least 15 trades, emergency brake at most twice.
**Fail:** anything else. Then no money goes in. Nothing in the rules is changed during the run.
What paper cannot show: how fast our own orders move when the chain is busy, and whether others leave less for us once we are there. That needs real orders, small ones, and the owner's own decision.

# Version 2: one wallet, fewer order moves (rules written 03:25 on 2026-12-21, before any version-2 number of 2026 exists)

**Why.** Three things the first version left open. (1) Each order move costs $0.0005 once the free allowance is used (one move per dollar traded); at 0.5% the bot moves 15,000 to 30,000 times a day, $5 to $9 a day,
which a small account cannot carry. (2) The test let a moved order land on the wrong side of the market and then counted fills for it; the real exchange refuses such a post-only order. (3) "At most 7 positions" cannot be
enforced on a real exchange: all 200 orders are in the book, and a crash can hit dozens in one second.
Seen on real accounts (public data, 2026-12-21): the two that keep orders 3 to 8% away move them only every few minutes, because they live on the free allowance; half of their far fills are then plain price moves, and they earn
$16 and $33 a day on $24,000 and $40,000. The ones that earn 70 to 170% a year sit about 1% away with fast systems. So: follow the price quickly on the dangerous side, and save moves on the harmless side.

**Fixed by reasoning, not by score.**
- No hedge: Hyperliquid alone, one wallet. Bybit is only read (public prices, no account).
- Orders are post-only. A moved order that would trade at once is refused; then there is no order on that side until the next price change.
- Leverage 1 on every coin. The exchange checks the margin again when an order is hit and cancels it if the cash does not cover it, so the account can never hold more than its own cash: $10,000 carries five
  positions of $2,000. In the test: a fill is dropped when positions + fill would exceed the cash.
- Safety rule (no orders from 2% apart) and emergency brake ($200 in an hour, $500 in a day) as before.

**Chosen on the 12 days of 2025 only** (research/wide2.py grid). Score = net dollars after order moves and server in the WORST of three speeds: orders follow after 0.5 s (slippage 0.1%); 1 s (0.15%); 2 s and the way out
starts after 3 s (0.2%).
1. Distance X and the band: the order is moved when it is closer than X - near or farther than X + far. Grid: X 2.5, 3, 3.5, 4%; near 0.25, 0.5, 1%; far 0.5, 1, 2, 3%.
   The old setting (3%, 0.5%, 0.5%) is replaced only by a setting that beats it in the worst speed, in at least two of the three speeds, and is not worse in either half of 2025 (first six days, last six days; worst speed).
2. Then, one at a time on that setting, each adopted only if it raises the score by at least 5% and lowers neither half: (a) a position that is not back is closed at the market after 10 minutes or 1 hour instead of at
   the end of the day; (b) no orders for 60 s after Bybit moved 1% within 5 s, or 2% within 10 s; (c) a second order of the same size at 5%, 6% or 8% (band 1% / 2%).
3. The crash night of 10 October 2025 must not get worse than before (about -$720 with the brake).

**The read of 2026 (once, written to holdout_reads.txt):** two frozen settings in the new, stricter test: the old one (3%, 0.5%, 0.5%) and the chosen one. **The new one replaces the old one in the paper bot only if it
earns at least as much on 2026 in the worst of the three speeds.** Otherwise the old setting stays and only the fixed points above change. Everything else read at that moment is information.

# Version 2: what 2025 chose (03:45 on 2026-12-21; 2026 still unread for version 2)

In the stricter test (no hedge, refused orders, cash at leverage 1) the old setting earns $2,275 / $2,009 / $2,003 on the 12 days of 2025 in the three speeds. Refusing orders on the wrong side of the market alone costs about $300:
the first test had counted those fills. Cash for five positions was never short.
- **Band.** 27 settings (results/far_orders_v2_2025_choosing.log). Three are level within noise: 3% moved at 1% closer / 0.5% farther ($2,370 / $2,161 / $2,061), 2.5% with 0.5% / 0.5% ($2,049 in the worst speed) and the old one ($2,003).
  By the written rule the first one replaces the old one: better in all three speeds and in both halves, and it moves its orders 45% less (17,600 instead of 32,200 times on those busy days).
  Letting the order drift farther away (2 or 3%) saves 70 to 80% of the moves but costs 15 to 20% of the result.
- **Give-up time:** no difference (10 minutes $2,042, one hour $2,061). Not adopted.
- **Pause after a fast move on Bybit:** $2,016 and $1,808 in the worst speed. Not adopted (the 2%-in-10-s pause would have avoided the one bad day of -$325; too little to go on).
- **Second order at 5%** (moved at 1% closer / 2% farther): $3,735 / $3,526 / $3,299, +60% in the worst speed, better in both halves; still +56% if it gets only a third of the exit trades. At 6% +49%, at 8% +13%. Adopted.
  What it costs: a coin can now hold two positions ($4,000), so the worst single event doubles.
- **Crash night, worst case, cash for five positions, with the brake:** old setting -$498 to -$584, new band -$485 to -$572, new band with the second order -$457 to -$680. Without the brake -$9,700 to -$29,000 at slow speeds, so the
  brake stays the one thing that must work (results/far_orders_v2_crash_night.log).

**Frozen for the read of 2026:** (1) the old setting 3% / 0.5% / 0.5%; (2) the new one: 3% with 1% / 0.5% plus a second order at 5% with 1% / 2%. Rule as written above: (2) replaces (1) only if it earns at least as much on
2026 in the worst of the three speeds. Read at the same moment as information only: the new band without the second order; (2) with only a third of the exit trades; (2) with orders of $500, $1,000 and $5,000 on cash of five orders.

**Correction before the read (03:53 on 2026-12-21).** A first try at the read (03:45) was stopped by me two and a half minutes in, because I had just found the second flaw below. Its numbers were computed but never shown: the log was still empty and its partial result files were deleted unread. Two things were then added to the
test, because the bot has them and the test did not: the emergency brake on ordinary days (results count when a position is closed), and a deeper order gets only what the nearer order left of a sweep.
2025 booked again with both (net dollars, three speeds): old setting 2,300 / 2,006 / 2,003; new band 2,399 / 2,159 / 2,061; new band with the second order at 5%: 3,738 / 3,241 / 3,242 (+57% in the worst speed, both halves
higher; with a third of the exit trades 3,154); second order at 6%: 2,826; at 8%: 2,173. Give-up time and pause unchanged. The choice, the frozen settings and the rule stay exactly as written above.

# Version 2: the read of 2026 and what follows (04:22 on 2026-12-21)

**The read** (research/wide2.py final, results/far_orders_v2_2026_unseen.log). Net dollars on $10,000 in the 12 unseen days, after order moves and server, one wallet, no hedge, with the brake:
| | orders follow after 0.5 s | 1 s | everything slow (2 s) |
|---|---|---|---|
| (1) old setting: 3%, moved at 0.5% | $1,124 | $762 | $402 |
| (2) new setting: 3% moved at 1% closer / 0.5% farther, and a second order at 5% | **$1,627** | **$1,282** | **$772** |
| information: the new band without the second order | $1,170 | $724 | $300 |
| information: (2) when it gets only a third of the exit trades | $1,554 | $1,151 | $744 |
| information: (2) with orders of $500 on $2,500 | $403 | $322 | $193 |
| information: (2) with orders of $1,000 on $5,000 | $855 | $729 | $466 |
| information: (2) with orders of $5,000 on $25,000 (brake left at $200 / $500, so too tight there) | $4,016 | $2,565 | $1,587 |

**(2) earns more than (1) in the worst speed ($772 against $402), so by the written rule it replaces it in the paper bot.** As planned: 62 fills, 79% won, 10 of 12 days up, worst day -$14, $1,437 without the best coin,
$1,193 without the best day; the brake never came on and the cash was never short. That is $136 / $107 / $64 a day on those days.
What the gain is made of: the second order (6 fills, $471 of the $1,675). The new band by itself is no gain in money on 2026 ($1,170 / $724 / $300 against $1,124 / $762 / $402): it moves its orders 45% less
(13,000 instead of 23,800 times a day), and at slow speeds it is hit a little more often in real price moves. The old band together with the second order was not a frozen candidate and is not tested.
Size, as information: the result is nearly in proportion to the money between $2,500 and $25,000 (16 to 17% in the 12 days as planned). Below about $2,500 the fixed costs take it: order moves cost $3 to $8 a day and a server $1,
whatever the size.

**Two corrections made on the way** (both before any number of 2026 was seen; see "Correction before the read" above), and one after it:
the day limit of the brake now also counts a loss that is closed while an hour's stop is on (bot/engine.py and research/wide2.py; on the test days of both years no result changes, the worst day is far from -$500).

**Ordinary days** (research/wide2_everyday.py, results/far_orders_v2_every_day.log). Certain fills only, every day since 30 October, 15-minute candles, one wallet, safety rule: the order at 3% earns $27 to $30 a day (25 to 28 fills
in 52 days), the order at 5% $15 to $17 (8 or 9 fills); together $42 to $47. The same count on the 12 test days of 2026 finds $645 to $717 and $289 to $384 where the trade-by-trade test has $1,204 and $471, so the
candles see 54 to 60% of the nearer order's result and 61 to 82% of the deeper one's. That gives about $45 to $56 plus $18 to $27 = $63 to $83 a day before order moves and server, **about $60 to $80 a day as planned, $47 to $63 with orders that follow after 1 s,
$28 to $37 when everything is slow**. The test days were about twice as busy as these 52 days (1.9 to 2.0 times in this count; scaled down by that, the test itself gives $68 to $72, $54 to $56 and $32 to $34 a day); the last 14 days were quieter again (3 or 4 certain fills, about a third of the 52-day rate).
In the 4-hour candles, which cover both years, 2026 has about half the certain fills of 2025 (0.80 against 1.63 a day), and November and December 2026 two thirds of the 2026 average. The trade-by-trade test
says the same: 2025 $3,738, 2026 $1,627. So the edge is shrinking; a further halving would leave the slow case near $15 a day.
**So on paper about $28 to $80 a day on $10,000 at the activity of the last two months (roughly 100 to 290% a year, not compounding), and a third of that in a stretch like the last two weeks.**
Real accounts that do something similar make -28 to +172% a year, the middle one 70%. All of it is far above the 20% bar on paper; none of it is proven with real orders.

**The coin days the test leaves out** (research/wide2_left_out.py, research/wide2_calm_fills.py, results/far_orders_v2_left_out_days.log). The test only simulates coin days on which some Hyperliquid trade was more than 1.5%
away from the 60-second median (421 of 1,667 in 2025, 464 of 1,499 in 2026), to save time. Could the other 2,249 coin days hide losing fills? An order is never nearer than 2%, so a fill needs a trade 2% away from where the
price stood a moment before. On the left-out days not one Hyperliquid trade is 2% away from Hyperliquid's own price 0.6 or 2.1 s earlier (largest: 1.67%). The only other way is the fair price itself running onto the
order while Hyperliquid stands still (a wick on Bybit); on the days with full data that is 4 of 62 fills in 2026 and 1 or 2 of about 100 in 2025, and together they earned money (+$76, +$131 to +$192). So nothing material is left out.

**The crash night** (10 October 2025, worst case, results/far_orders_v2_crash_night.log): -$457 to -$680 with the brake, cash for five positions. Without the brake the account is down $11,400 to $27,600 at its lowest point at the slower speeds (it ends between +$4,600 and -$27,100): more than everything in it.
The brake needs a bot that is alive and connected; a real version would also need the exchange's own timer that cancels all orders when the bot falls silent (scheduleCancel).

**The bot** (bot/engine.py, bot/bot.py) now runs these rules: two orders a side, the band, post-only refusal, no hedge, cash at leverage 1 instead of "seven positions", brake on closed results. Its book is new (bot/data_v2);
the first version's book stays in bot/data. Tests: tests/test_engine.py (40 hand-checked cases then, 61 after the review), tests/test_wide2.py (25 for the simulator and the account rules), tests/test_bot.py: the engine replayed on the recorded
days makes 52 of the simulator's 62 fills of 2026 (84%, 64 in all) and 82 of 94 in 2025 (87%, 95 in all); the differences are orders that stand a little nearer or farther at the moment of the hit
(results/far_orders_v2_engine_and_checks.log). research/wide2.py check still reproduces the first test to the dollar (70 fills, $2,472).

**Money and accounts.** One account on one exchange: a Hyperliquid account (one wallet address, funded with USDC) and an API key of that account for the bot, which signs trades and by the exchange's design cannot withdraw (read in its documents, not tried). Nothing on Bybit or
anywhere else: Bybit's prices are public. Waiting orders do not tie up cash on Hyperliquid (measured, see "Too strict on cash" above), so the $10,000 only has to carry what is hit at the same time: five full orders.
Tested default: $10,000 with orders of $2,000. It works in proportion from about $5,000 (orders of $1,000) to $25,000; at $2,500 order moves take 15 to 23% of the result; more accounts add nothing that bigger orders
on the one account do not give: a second account's order would wait behind the first one's at the same price and get what it leaves, exactly like the second $2,000 of a bigger order. A second exchange is needed only for the hedged version, which did not earn more.

**The paper run of version 2: how it will be judged** (written before its first trade). As for the first version: look after 7 days, decide after 30 days of running time.
**Pass:** at least $164 net after order moves and server (20% a year on $10,000), still positive without its best day, at least 15 trades, emergency brake at most twice. **Fail:** anything else; then no money goes in.
Nothing in the rules is changed during the run. The first version's paper run ends without a verdict: it ran for some hours of one night and is replaced.

# Version 2 after the independent review: the way out against the recorded order book (rule written 04:50 on 2026-12-21, before 2026 is looked at this way)

The review's main point: the test prices the way out from the trades that followed, plus 0.1 to 0.2% slippage, and nobody had checked that against a real order book; the engine test used the last trade prices
as the book, which is too kind. Recorded books exist for the same test days (20 levels a side, about two pictures a second, tardis.dev; research/wide2_books.py). tests/test_bot.py now replays each day
through the bot's own engine, all coins of the day in one engine (so cash and brake work across coins), and the engine sells into the recorded book exactly as the live bot would: it waits until the book holds
the whole size within 0.5% of the fair price, then takes what the next picture shows 0.74 s later; two positions of one coin do not get the same depth twice.
**2025 (the choosing year), before order moves and server:** $4,122 / $3,591 / $3,610 at the three speeds (orders count after 0.5 s; 1 s; 2 s with the way out looked for after 3 s), against the simulator's
$3,774 / about $3,280 / about $3,280. 94 fills, 91% won, out after 2.6 s in the middle case, nine in ten within 20 s. So on 2025 the simulator was not too kind on the way out.
**2026:** the same replay is run once, at the three speeds, for the frozen setting (2). Nothing is chosen from it. **From now on the figure that counts at each speed is the lower of the two: the simulator's or the
engine's against the recorded book.**

**2026, read once this way (05:01, logged in research/holdout_reads.txt)** (results/far_orders_v2_order_book_exits.log). Engine against the recorded book, before order moves and server:
$1,696 / $1,410 / $628, against the simulator's $1,675 / about $1,330 / about $820. As planned and at 1 s the simulator was not too kind on the way out; when everything is slow it was. There the order at 3%
is hit mostly by real price moves (58 fills for $223) and the order at 5% carries the result (13 fills, $405). The way out itself is quick: 3 s in the middle case, nine in ten within 9 s, one took 107 minutes.
The engine also finds fills on coin days for which no book was downloaded (7, 15 and 26 fills); through the last trade prices they add $189 / $154 / $157; they are not counted.
The live feed shows only 5 levels of the book a side (the full 20 come only every 14 s); with 5 levels the replay gives the same ($4,124 for 2025, $1,697 for 2026).

**The figure that counts** (the lower of the two at each speed, after requests and server; research/wide2_final_table.py, results/far_orders_v2_after_review.log), on $10,000:
| | orders count after 0.5 s | 1 s | everything slow (2 s) |
|---|---|---|---|
| 2025, 12 days (the choosing year) | $3,714 | $3,217 | $3,218 |
| 2026, 12 days (the check year) | **$1,613** | **$1,268** | **$593** |

That is $134 / $106 / $49 a day on those days, 79% / 68% / 65% of the fills won. It replaces the table of the read above ($1,627 / $1,282 / $772).

# Version 2 after the independent review: what else it found, and what was done (05:43 on 2026-12-21)

One reviewer (not the author) read all of the version-2 code and results with the task of finding what makes them look better than real trading. It found no look-ahead and every number it checked matched its log.
Its findings, each checked before anything was changed:

1. **The way out was never tested against a real book.** Right. Done above; the slow case came down from $772 to $593.
2. **2026 is a check year, not an unseen one.** Right. The same 12 days were read three times for the first version (21:59, 22:36, 00:05 in research/holdout_reads.txt), and the fixed points of version 2
   (no hedge, the safety rule) were decided after those reads. Only the band and the second order were chosen blind, on 2025, and only the comparison of (2) against (1) was a fair test; (2) won it.
   The dollar figures of 2026 are a check, not a proof. The clean test is the paper run, and after it small real orders.
3. **The estimate for ordinary days leaned on a burst.** Right; restated below.
4. **Requests were undercounted.** Right. The engine sends 22% (2026) to 31% (2025) more than the per-second count the simulator's cost used, because it follows the fair price trade by trade
   (research/wide2_requests.py). Orders taken away are requests too and are now counted (bot/engine.py: cancels). On the test days that is about 20,600 requests a day, $10 before the free ones; it lowers
   the 2026 result by $14, which is in the table above. Live, on a quiet night, the new bot sent about 250 an hour in a ten-minute sample (6,000 a day, $3); the first version sent 850 an hour.
5. **A long paper run could stop, stall or flatter itself.** Right, four ways; all fixed in bot/bot.py and bot/engine.py and tested (tests/test_engine.py 62 cases, tests/test_shell.py 12):
   the clock check every 10 minutes ended the run on one network error (now it carries on with the old correction); positions still open at a stop were never booked and the brake was forgotten (now open
   positions, the results the brake counts and the brake itself are written at every change and taken up again at a restart, and the report counts open positions at the last trade prices);
   a position waited for ever when no picture of the order book came (now the bot asks for the book again every 10 s and says so, a picture older than 5 s is not used, and after a day the
   position is closed even without one, booked 1% worse than the last trade); a programming error inside a message was logged as "connection lost" (now it is written to errors.log with its reason, and
   after 50 of them the bot stops). Also: the coin list is read again once a day (it was fixed at the start); two positions of one coin do not use the same depth of the book twice.
6. **Messages from the exchanges were assumed, not checked.** Checked live (tests/test_feeds.py): side "B" is the buyer as aggressor (219 of 234 trades at the selling side of the book), the fast book comes 1.9 times a
   second with 5 levels, Bybit's last trade in a message is the newest (248 of 248).
7. **The test may have used Binance prices where Bybit lacks a coin; the bot reads only Bybit.** Checked against Bybit's list of contracts (research/wide2_reference.py): 58 of the 62 fills of 2026 ($1,664 of $1,675)
   are in coins Bybit had that day; the other 4 (+$11) are in coins it has delisted since or never had. 2025: 88 of 94.
8. **"More accounts add nothing" was wrong as written.** Corrected above: a second account does what a bigger order on the first one does, no more.
9. **The crash night was quoted by its end result.** Corrected above: lowest point, not end.

**Ordinary days, restated** (this replaces the "Ordinary days" paragraph above). Two steps, both rough.
(a) How busy: certain fills in 15-minute candles, the order at 3%: 1.04 a day on the 12 test days of 2026, 0.50 a day in the 52 days since 30 October; the order at 5%: 0.29 against 0.16. So an ordinary day of
the last two months is about half a test day. About half of those two months' money came in four days (3 to 6 December); in the last 14 days the rate was a third of the two-month average.
(b) What a day brings: half of the figure that counts before costs ($140 / $111 / $52 a day), less about $3 for requests and $1 for a server:
| on $10,000, on paper | orders count after 0.5 s | 1 s | everything slow |
|---|---|---|---|
| the 12 test days (busy) | $134 a day | $106 | $49 |
| average of the last two months | about $66 a day (240% a year) | $51 (190%) | $22 (80%) |
| a stretch like the last two weeks | about $20 a day (75% a year) | $15 (55%) | $5 (18%) |

Percent a year is without compounding. What these numbers cannot carry: the candle count has few fills (25 to 28 in 52 days), it sees only clean spikes, and activity has halved from 2025 to 2026.
Real accounts that keep orders this far away earn 14%, 24% and 30% a year; the ones that earn 70 to 170% sit closer with faster systems; one loses 28% (results/far_orders_real_accounts.log).
**The author's own expectation for real money (a judgment, not a measurement): about half of the paper figures, so most likely 30 to 60% a year on $10,000 at the activity of the last two months, and below 20% if
orders are slow in a market as quiet as the last two weeks.**

**Money and accounts, restated.** One account on one exchange: Hyperliquid, one wallet, funded with USDC, leverage 1 on every coin, plus an API key of that account that can trade and, by the exchange's design,
not withdraw. No account on Bybit: only its public prices are read. Tested size: $10,000 with orders of $2,000. Requests and server cost about the same $4 to $11 a day whatever the size, so:
$2,500 earns next to nothing once it is quiet or slow; $5,000 is the least that makes sense (about $9 to $31 a day on ordinary days, nothing when quiet and slow); $10,000 as in the table; up to $25,000 the result
grows nearly with the money (2.5 times at the planned speed, 2.0 times when slow; the brake must grow with it); above that it grows more slowly (first version: 1.28% a day at $10,000, 0.94% at $50,000).
A real version also needs: a computer that is on all the time, close to the exchange if possible (speed is the difference between $134 and $49 a day); buying requests ahead (the exchange gives one per dollar traded,
this bot needs more); the exchange's own timer that cancels all orders when the bot falls silent.

**Still not tested, because only real orders can show it:** how fast the bot's own orders are when the chain is busy; whether the exchange cancels an order the cash does not cover (read in its documents);
what happens to the old order when a move is refused (the bot takes it away); what requests cost in practice; other bots leaving less. Different in the paper book: a refusal is judged by the last trade
price (the exchange judges by its book); a buy and a sell position of one coin are kept side by side (the exchange would net them, which is cheaper). The crash night was not replayed against a recorded book.

**The paper run:** judged by the rule written above, unchanged (30 days of running, at least $164 net, positive without the best day, at least 15 trades, brake at most twice). Net now means: closed trades plus open
positions at the last trade prices, less every request beyond one per dollar traded, less $1 a day.

## Wild days: does the bot gain or lose? (asked 21 December; research/wide2_wild_days.py, results/far_orders_v2_wild_days.log)

Each tested day's result (engine against the recorded order book, before requests and server, $10,000) beside how far prices moved that day (high over low of eight big alts on Bybit, median).

| the 24 test days | alts' range | planned, a day | 1 s | slow | days down when slow |
|---|---|---|---|---|---|
| wildest third (8 days) | 8.4% | $416 | $423 | $391 | 1 of 8 (worst -$79) |
| middle third | 5.6% | $155 | $50 | $67 | 2 of 8 (worst -$265) |
| calmest third | 3.3% | $156 | $136 | $72 | 2 of 8 (worst -$173) |

The wildest third made 57% / 69% / 74% of the whole result. BTC's own range says nothing about the day's result (rank correlation 0.0); the alts' range says a little (0.26 to 0.37, 24 days). In the candle
count of the last 53 days the wildest third of days made 71% of the money ($95 a day against $17 to $20); 3 to 6 December (BTC -10%, -14%, -5%, +8%) gave $1,232 of $2,256. That count sees only spikes on
Hyperliquid alone: it cannot show a losing fill and has no brake, so for those four days it is the upper end.

What loses is not a wild market but a price that really runs away faster than the orders can follow: the worst tested day is 1 April 2025 (-$5 / -$647 / -$265): REZ jumped about 15% within seconds for real and
both sell orders were hit (-$541 at 1 s). A whole market doing that is the crash night of 10 October 2025 (BTC 21% high over low, the big alts down 66% from their high): -$457 to -$680 with the brake, at every
speed; without the brake +$23,200 at the planned speed (lowest point -$2,030) and the whole account at the slower ones. The brake gives up that gain on purpose: on such a night nobody can count on the speed.
Per trade (2026, planned to slow): a winner brings $34 to $40 on a $2,000 order, a loser costs $19 to $37, worst single -$83 to -$100; 79% to 65% win; half are closed within 3 to 5 seconds, nine in ten within 13.

**First trade of the paper bot (21 December 08:01, NOT):** Bybit fell 3% within 0.4 seconds and Hyperliquid followed 0.2 seconds later: the buy order was hit before it could be moved ($236 of it), sold 2.5 seconds
later, -$3.37. The losing case in small, booked as the test books it. It showed one thing the test and the paper book leave out: order prices are not rounded to the exchange's price steps. Today 5 of 101 coins
have a step above 0.1% of the price (NOT 0.38%, MEME 0.30%, W, EIGEN, GALA); in the tested trades such coins gave 1 fill of about 160, worth $1, so the figures stand. A real version must round each order away
from the market to the coin's step. The same morning one feed fell silent once: all 392 orders were taken away and placed again (as designed; 784 requests).

# Version 3: the exchange holds margin for waiting orders (rules written 01:15 on 2026-12-22, before any version-3 result of 2025 or 2026 was looked at)

**What was wrong with versions 1 and 2.** Both let 392 orders of $2,000 wait on a $10,000 account and counted money only when an order was hit ("at most five positions"). This sheet listed "whether the
exchange cancels an order the cash does not cover" among the things only real orders can show. It can be seen without an order, in public account data, and the answer is worse than assumed:
**Hyperliquid holds margin for a waiting order exactly as for a position, from the moment the order is placed.** Per coin: margin = the larger of |position + all waiting buy orders| and
|position - all waiting sell orders|, each order at its own price, divided by the leverage set for that coin. The sum over all coins must stay under the account's value, or a new order is refused
("Insufficient margin to place order"). Orders far from the market count in full. A buy and a sell order of one coin cost only the larger side.

Checked on 22 December against accounts that run this very idea (found among the resting buyers of the NOT wick of 21 December): one keeps 268 far orders of about $25 on 134 coins and the exchange holds
$2,846 for them; the formula gives $2,846. Another keeps 354 orders of $12 on 177 coins: held $530, formula $530. For three large accounts the exchange's own "available to trade" on ETH, ETH and ZEC equals
the formula to the dollar (20,103; -4,946; -3,737).

**What follows.** Version 2's orders need $392,000 of margin at leverage 1, or about $77,000 with every coin at its highest leverage. On $10,000 the exchange refuses all but the first few. Every version-1
and version-2 money figure in this sheet (the tables above, "30 to 60% a year", "$10,000 tested, $5,000 the least") describes an account that cannot exist, and is withdrawn. The paper runs of 20 and 21
December had the same fault. What stays true: the wicks are real; three fills in four were filled in full (the sweeps are far larger than $2,000), so the result of a fill is close to proportional to the
order's size; per dollar waiting the 3% order earned about twice as much as the 5% order (2025, planned speed: $2,784 from 74 fills against $1,338 from 20).

**Rules of version 3** (what is not named here is unchanged from version 2: the fair price, the way out, the safety rule, the three speeds, the fees)
1. One order a side on every coin of the list (over $200,000 a day on Hyperliquid, a partner on Bybit, shared margin allowed), 3% from the fair price. No 5% order.
2. Size: the orders of one side are together worth the account. Each order = account value / number of coins, set at the start and once a day (about $70 to $100 on $10,000). If every order of one side is
   hit at once the positions are worth the account and no more: the same worst case as version 2's five positions.
3. Leverage setting 3 on every coin (the coin's highest if that is lower). The exchange then holds about a third of the account for the orders, so in ordinary running the margin rule stops nothing. The bot
   applies the exchange's formula before every order and again when an order is hit, and counts every refusal.
4. Band: the order is moved when the fair price has come 1% closer. How far it may drift away before it is moved (1%, 2% or 3%) is chosen on 2025, by the worst of the three speeds after requests.
5. The exchange's own rules, as its documents state them: a price is rounded to the coin's step, away from the market (at most 5 significant figures and 6 minus the size decimals); sizes in whole lots; no
   order under $10; a post-only order is refused if it would trade against the best bid or ask; no orders in a coin that stands at the exchange's open-interest cap; funding is paid or received at each full
   hour on open positions.
6. The exchange's cancel-all timer: set 5 minutes ahead and renewed every 150 seconds (576 requests a day). If the bot cannot reach the exchange, its orders stay in force until the timer's time, can be hit
   like any order, and a position found afterwards is closed by the rules. The exchange fires the timer at most 10 times a day; after the tenth, no orders until midnight UTC.
7. Emergency brake, the same share of the account as before: 2% lost in an hour = no orders for an hour, 5% in a day = none until midnight UTC ($200 and $500). New: the account 35% under its highest value
   closes the book for good.
8. Requests: every order placed, moved or taken away and every timer renewal costs $0.0005 beyond the free ones (10,000 once, then one per dollar traded). They are counted on ALL coins of the list, hit or not.

**The test** (research/wide3.py): the bot's own engine with these rules, all coins of a day in one $10,000 account, on the recorded first days of each month. 2025 chooses the band. 2026 is then read once
with that band. The crash night of 10 October 2025 is replayed afterwards, as information. The recorded days are busier than ordinary days, so the yearly figure is taken from the ordinary days of the last
two months, scaled to the order's size. The same test with the orders of one side worth 2 and 3 times the account is reported as information only; the bot runs at 1.

**What decides.** Positive on 2026 after requests at all three speeds: the paper bot is built on these rules and run. Not positive: no paper run. The owner's bar is 20% a year; the report says plainly
whether the ordinary-day figure reaches it.

# Version 3: what 2025 says (02:00 on 2026-12-22; 2026 still unread for version 3)

Twelve recorded days, $10,000, orders of $66 to $82 on 122 to 152 coins (research/wide3.py, results/far_orders_v3_2025.log; the log counts the timer at 1,440 requests a day, this table at the rule's 576). Net = after requests, planned / 1 s / slow:

| band (closer / farther) | fills | before requests | net, 12 days | net a day |
|---|---|---|---|---|
| 1% / 3% | 63 / 62 / 69 | $98 / $81 / $68 | $74.7 / $57.6 / $44.8 | $6.22 / $4.80 / $3.73 |
| 1% / 2% | 68 / 69 / 77 | $108 / $90 / $82 | $74.7 / $56.6 / $48.7 | $6.23 / $4.72 / $4.06 |
| 1% / 1% | 79 / 81 / 88 | $123 / $100 / $87 | $58.8 / $35.6 / $23.5 | $4.90 / $2.96 / $1.96 |

By the rule (the worst of the three speeds) the band is 1% / 2%. No order was refused for margin, none was under $10, the brake never fired; 84 to 96% of the fills won, +1.4 to +2.2% of the order each.
These are busy days. Ordinary days (candles of the last 52 days, certain hits only): 26 hits of the 3% order on 21 coins, about $1.5 a day before requests of about $1 a day at this size (too low, see the last section).
So with the orders of one side worth the account, $10,000 earns a few percent a year: far below the 20% bar. Three times the exposure would lift it to roughly 20%, with a crash night costing three times as much. (Both too kind, see the last section.)
Where the hits fall: on 2025's busy days more on the most traded coins, on the recent ordinary days evenly over the list, so no coin selection is added.
Not done yet: the one read of 2026, the crash night, the paper bot (bot.py on branch wip-version-3-bot is unfinished and untested).

# Retired on 22 December 2026, with a correction

**Correction.** The section above put the requests at "about $1 a day" on ordinary days. That was an estimate, and too low. Counted on the same candles (research/wide3_ordinary_days.py,
results/far_orders_v3_ordinary_days.log) the orders are moved 3,300 to 4,400 times a day, and with the timer the requests cost about $2 a day. First figure: 52 days of 15-minute candles; second: 17 days of
5-minute candles. Only certain hits are counted, so the true number of hits is somewhat higher; refused orders are not counted, so the requests are somewhat higher too.

| orders of one side, $10,000 | hits, a day | requests, a day | net, a day | a year |
|---|---|---|---|---|
| 1 x the account (the rule) | $1.55 / $2.37 | $1.91 / $2.40 | -$0.35 / -$0.03 | -1% / 0% |
| 2 x (never tested in a crash) | $3.11 / $4.74 | $1.85 / $2.32 | +$1.26 / +$2.42 | +5% / +9% |
| 3 x (never tested in a crash) | $4.66 / $7.11 | $1.80 / $2.23 | +$2.86 / +$4.88 | +10% / +18% |

So under the exchange's real margin rule the idea earns about nothing on ordinary days, and stays under the 20% bar even at three times the exposure.

**Retired.** No paper run of version 3, no real money, nothing of it runs any more. Left undone: the read of the recorded days of 2026 and the crash night for version 3, and the version-3 bot.
