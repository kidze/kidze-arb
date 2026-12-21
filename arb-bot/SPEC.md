# Cross-exchange funding arbitrage: rules fixed before any result was read (2026-12-20)

**Trade.** Same coin, same number of coins: long on the exchange where longs pay least, short where shorts are paid most.
Earns the funding difference. Loses if the price gap between the two exchanges widens, or if costs exceed the funding.

**Exchanges.** Lighter (0% fee), Hyperliquid (0.045%), Aster (0.04%), Bybit (0.055%), Binance (0.05%, from its public archive, which ends
2026-11-30). All fills are taker fills.

**Data.** Settled funding and 4-hour candles from each exchange, 2025-01-01 to the last complete bar. Delisted coins included.
Assets are matched by price, not by name.

**Split.** 2025 = choose settings. 2026 = sealed. Amended 18:02, before any 2026 result, because Hyperliquid's history takes longer to download.
Three settings are frozen, each chosen by the rule below from its own exchanges, and each is read on 2026 once. All three are reported:
**A** = the best of every combination of Lighter, Aster, Bybit and Binance. This one decides the verdict.
**A2** = Lighter + Bybit only, as support (it needs no second Binance program on this PC).
**B** = only what a wallet such as MetaMask can reach (Lighter, Hyperliquid, Aster).
**C** = added 19:44 after A and A2 were read (both missed), because the user said any exchange is fine: the best combination of Hyperliquid with Bybit or
Binance, with or without Lighter. Same rule, same pass mark, one read.

**Safety rule.** When a coin has risen so much that a leg is worth `trim` times its opening dollars, both legs are cut back to the opening size.
Settings with and without this rule are tried.

**How the setting is chosen (written 17:39, before any Lighter or Hyperliquid result).** 2025 only. A setting counts only if it and every setting one step
away from it were never liquidated. Among those, the winner is the one whose *neighbourhood* (itself plus every setting one step away) has the
highest median yearly result, not the one with the highest result. If no such setting reaches 20% a year in 2025, the idea has already missed the bar,
and 2026 is read only to report the honest number.

If no setting qualifies for a set of exchanges, that set is out. (Added 18:23 after an independent code review, before any 2026 result. The same review
led to these corrections: the doubled-cost test now keeps the same trades, the 4-hours-late test now delays every order and every input,
money in transit counts as ours, and the wipe-out test counts a gain on another leg only if it is still there at the bar's close.)

**Final search grid (written 17:54, before any 2026 result).** past window 6/12/18 bars, smallest spread 20/40% a year, close when the spread is gone,
assumed stay 3/5 days, 4/6/8 positions, one side up to 1.0/1.5/2.0 times the account, cut-back at 1.25/1.5/never, cash cover 0.25/0.4/0.5 of what
an exchange carries. 972 settings for each set of exchanges.

**Costs.** Entry-tier taker fee plus slippage fitted on live order books, on all four fills. $1 per transfer between exchanges.

**Account.** One account split over the exchanges. A profit on one exchange cannot save a losing leg on another until the money
has been moved, which takes one 4-hour bar. Forced liquidation is checked on the worst price inside every bar. The liquidated leg is closed
at that worst price, the other leg only at the bar's close, plus a 1.5% penalty.

**Pass mark (the user's bar is 20% a year).** All of these on sealed 2026, at $10,000:
1. at least 20% a year on the whole account after all costs;
2. still at least 10% a year with slippage doubled, and with every order one bar (4 hours) late;
3. no liquidation, 2025-10-10 included, at the chosen size;
4. not carried by a lucky few: still positive without the best 3 coins;
5. settings next to the chosen one also make money.
A miss on any of these is reported as a miss.

**D, added 21:02 after A, A2, B and C were read.** Those made little but also dropped little, so the open question is bigger bets. Same rule, same pass mark, 1 to 4 coins
at a time instead of 4 to 8 (up to twice the account on one coin), Lighter with Bybit, Binance, Hyperliquid or Aster. Chosen on 2025 only, 2026 read once.

# Results (each setting read on 2026 once: A and A2 at 18:38, B and C at 19:53, D at 21:09 on 2026-12-20)

Percent a year on a $10,000 account, after all costs.

| | Exchanges | 2025 | **2026** | slippage doubled | 4 h late | without best 3 coins | worst drop | liquidations | verdict |
|---|---|---|---|---|---|---|---|---|---|
| A | Lighter + Binance | 26.8 | **2.3** | 0.4 | 2.8 | -3.2 | -6.0 | 0 | miss |
| A2 | Lighter + Bybit | 18.5 | **7.5** | 4.9 | 6.0 | 0.4 | -1.2 | 0 | miss |
| B | Lighter + Hyperliquid | 6.6 | **2.8** | 0.5 | 0.3 | 0.9 | -2.4 | 0 | miss |
| C | Lighter + Hyperliquid + Bybit | 16.0 | **-29.9** | -32.4 | -30.1 | -35.3 | -33.8 | 2 | miss |
| D | Lighter + Binance, bigger bets | 28.0 | **1.4** | -2.0 | 0.5 | -3.8 | -5.2 | 0 | miss |

C lost it in one night: on 2026-02-11 BERA went from $0.51 to above $1.33 and the short leg was liquidated.

**With hindsight** (the best of 972 settings per set in 2026, never liquidated; not a result anyone could have had): Lighter+Bybit 11.1,
Lighter+Hyperliquid+Aster 8.2, Lighter+Hyperliquid+Bybit 6.6, Lighter+Binance 6.3, Lighter+Aster 5.6, Lighter+Hyperliquid 4.0. Only sets that join Aster
with Bybit or Binance reach 28 to 30, in 0.6 to 4.2% of their settings, while their typical setting lost 22 to 26.
With bigger bets (1 to 3 coins at a time) the luckiest setting made 11.0 (Lighter+Bybit), 8.9 (Lighter+Binance), 5.7 (Lighter+Hyperliquid), 5.6 (Lighter+Aster).
