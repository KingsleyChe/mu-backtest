# MU Backtest: EMA Trend Strategy with ATR Risk Management

A Python backtest of a long-only trend-following strategy on Micron Technology (MU) daily price data, compared against buy-and-hold.

The project grew out of earlier intraday experiments with a VWAP breakout strategy on MU in TradingView. That version lost money: about 70% of trades were stopped out within a bar because a fixed 0.5% stop was far too tight for MU's volatility. This version keeps the lessons from that and rebuilds the test in Python:

| Lesson from the intraday version | How it's handled here |
|---|---|
| Fixed-percent stops got hit by normal noise | Stop and target scale with volatility (ATR) |
| Took signals against the trend | Only enters when price is above the 200-day EMA |
| Re-entered right after a loss and got whipsawed twice | Cooldown period after a losing trade |
| Too many low-quality signals | Daily bars and an EMA crossover instead of every VWAP cross |

## Strategy rules

- **Entry:** 20-day EMA crosses above the 50-day EMA **and** the close is above the 200-day EMA
- **Exit (first to trigger):**
  - Stop loss at entry − 2 × ATR(14)
  - Take profit at entry + 4 × ATR(14)
  - 20-day EMA falls back below the 50-day EMA
- **Cooldown:** wait 5 bars after a losing trade
- **Costs:** 5 bps (0.05%) per side

All parameters live in the `Params` dataclass in [`src/strategy.py`](src/strategy.py).

## Avoiding common backtest mistakes

- **No look-ahead:** signals use the close of day *t* and fill at the open of day *t+1*. A unit test checks that changing future prices never changes past results.
- **Gaps:** if the price opens past the stop, the trade fills at the open, not at the stop price.
- **Conservative intrabar order:** if a day touches both the stop and the target, the stop is assumed to have been hit first.
- **Transaction costs** are included on both entry and exit.

## Run it

```bash
git clone https://github.com/KingsleyChe/mu-backtest.git
cd mu-backtest
pip install -r requirements.txt
python src/backtest.py
```

Options:

```bash
python src/backtest.py --ticker NVDA --start 2018-01-01   # another stock or period
python src/backtest.py --csv data/mu.csv                  # your own Date,Open,High,Low,Close file
pytest                                                    # run the tests
```

Outputs go to `results/`:
- `trades.csv`: every trade with entry/exit dates, prices, return and exit reason
- `summary.json`: performance stats for the strategy and for buy-and-hold
- `equity_curve.png`: growth of $1 and drawdowns compared with buy-and-hold

## Results

Run in TradingView's Strategy Tester with the Pine Script version of the same rules ([`tradingview/ema_trend_atr.pine`](tradingview/ema_trend_atr.pine)) on the **MU daily chart, Jun 1984 – Dec 2026**, starting with $10,000, 100% of equity per trade and 0.05% commission per side.

| Metric | Strategy | Buy & hold |
|---|---|---|
| Total return | **+341.98%** | +71,880.93% |
| Annualized return (CAGR) | 3.56% | — |
| Max drawdown | 37.75% | — |
| Sharpe ratio | 0.055 | — |
| Trades | 52 | 1 |
| Win rate | 50.0% (26 / 52) | — |
| Average win / average loss | +16.10% / −8.75% | — |
| Profit factor | 1.639 | — |
| Largest win / largest loss | +$7,093 / −$4,732 | — |
| Longest losing streak | 4 trades | — |

![TradingView equity curve](tradingview/equity_curve.png)

### What the results show

- **The risk management works the way it was designed to.** Winners average about 1.8× the size of losers (+16.1% vs −8.75%), so a 50% win rate is still profitable (profit factor 1.64). This fixes the main problem in the intraday version, where tight stops produced a ~20% win rate and losses.
- **It badly lags buy-and-hold on MU.** Micron rose roughly 700× over this period. A trend filter that sits out pullbacks and exits on crossovers misses much of a long-term rally like that. A CAGR of 3.56% and a Sharpe ratio near zero mean that, on a risk-adjusted basis, the strategy adds little.
- **Recent performance is the weakest.** The largest drawdown (about −$18k from the peak) happened in 2022–2025, when MU's large, fast swings kept triggering stops.
- **The fixed profit target caps the winners.** The full trade list ([`tradingview/trades.csv`](tradingview/trades.csv)) shows a median hold of only 10 trading days, and the strategy was in the market just ~8% of the time. Every winner exited at the 4×ATR target (about +16% on average), so no single trade could ride a long rally. This is the main reason it lags buy-and-hold.
- **Trend exits never paid off.** All 6 exits on the EMA crossover were losers (−$7,984 combined). Every profit came from trades that reached the target.
- **Results by period:** 1986–2021 was profitable in every decade (win rate 50–67%), while 2022–2025 had a 22% win rate (2 of 9) and lost $10,784. The last trade closed in June 2025.
- **Possible next steps:** replace the fixed target with a trailing ATR stop so winners can run, test it on other stocks and on an index, compare it with a simple 200-day-EMA hold/exit rule, size positions by volatility instead of going all in, and use walk-forward testing so parameters aren't tuned on the same data they're judged on.

The Python version in `src/` uses the same rules and reports the same metrics (`python src/backtest.py`). Its numbers will differ slightly from TradingView's because the two fill orders differently and use different data sources.

## Limitations

- One stock and one parameter set. Results may not hold for other stocks or periods, and tuning parameters on this same data would overfit.
- Daily bars can't show the order of moves within a day, so stop and target fills are estimates.
- Long-only, fully invested per trade, with no position sizing or slippage model beyond the fixed fee.

## Tech

Python · pandas · NumPy · matplotlib · yfinance · pytest
