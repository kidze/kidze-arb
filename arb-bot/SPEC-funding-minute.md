# Second idea: be there only for the funding payment (rules written 18:50 on 2026-12-20, before any price around an event was seen)

**Trade.** Some coins pay 0.5% to 4% in ONE funding payment. Open a few minutes before the payment on the side that receives it, close a few minutes after.
It earns the payment. It loses if the price moves against that side by as much, which is what an efficient market would do.

**Events (corrected 18:55, before any 2026 result).** The first version picked events by the size of the payment itself. That is not known 15 minutes
earlier, and a coin that jumps in those 15 minutes also gets a bigger payment, so it faked a profit. Now the signal is the PREVIOUS payment of that coin on
that exchange, which is settled and public: at least 0.5% (Bybit and Aster, coins with at least $2M a day). The position then earns whatever the next payment
turns out to be. 2025 = look freely. 2026 = read once, with one frozen setting.

**Versions.** Alone (one exchange), and hedged (the opposite position on a second exchange over the same minutes, which also settles its own funding).

**Grid.** Previous payment at least 0.5 / 1 / 1.5 / 2%. Open 1, 2, 5 or 15 minutes before. Close 1, 2, 5 or 15 minutes after. Side: pays longs, pays shorts, both.

**Costs.** Taker fee and fitted slippage on every fill, slippage doubled, because these are stressed moments.

**Size.** $10,000 account, at most 4 events at a time, $2,500 each, never more than 0.2% of the coin's daily volume.

**Pass mark.** 2026: at least 20% a year, worst drop under 20%, still positive without the best 3 coins and with costs doubled again, median event positive.
