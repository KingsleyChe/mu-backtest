"""Trend-following strategy with ATR-based risk management.

Daily-bar version of the ideas from the intraday VWAP experiments on MU:
  * only trade in the direction of the long-term trend (EMA filter)
  * enter on a fast/slow EMA crossover
  * size stops and targets by volatility (ATR) instead of a fixed percent
  * wait a few bars after a losing trade before re-entering (cooldown)

All signals are computed on the close of bar t and executed at the open of
bar t+1, so the backtest never uses information it would not have had.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Params:
    fast_ema: int = 20
    slow_ema: int = 50
    trend_ema: int = 200
    atr_len: int = 14
    stop_atr: float = 2.0      # stop loss = entry - stop_atr * ATR
    target_atr: float = 4.0    # take profit = entry + target_atr * ATR
    cooldown: int = 5          # bars to wait after a losing trade
    fee_bps: float = 5.0       # cost per side, in basis points (0.05%)


def ema(series: pd.Series, length: int) -> pd.Series:
    return series.ewm(span=length, adjust=False).mean()


def atr(df: pd.DataFrame, length: int) -> pd.Series:
    prev_close = df["Close"].shift(1)
    tr = pd.concat(
        [
            df["High"] - df["Low"],
            (df["High"] - prev_close).abs(),
            (df["Low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1 / length, adjust=False).mean()


def add_indicators(df: pd.DataFrame, p: Params) -> pd.DataFrame:
    out = df.copy()
    out["ema_fast"] = ema(out["Close"], p.fast_ema)
    out["ema_slow"] = ema(out["Close"], p.slow_ema)
    out["ema_trend"] = ema(out["Close"], p.trend_ema)
    out["atr"] = atr(out, p.atr_len)
    cross_up = (out["ema_fast"] > out["ema_slow"]) & (
        out["ema_fast"].shift(1) <= out["ema_slow"].shift(1)
    )
    out["entry_signal"] = cross_up & (out["Close"] > out["ema_trend"])
    out["exit_signal"] = out["ema_fast"] < out["ema_slow"]
    return out


def run_backtest(df: pd.DataFrame, p: Params = Params()):
    """Long-only, one position at a time, fully invested when in a trade.

    Returns (equity curve as a Series, list of trade dicts).
    """
    d = add_indicators(df, p)
    d = d.iloc[p.trend_ema:]  # skip warm-up so the trend EMA is meaningful
    fee = p.fee_bps / 10_000

    o, h, l, c = (d[k].to_numpy() for k in ("Open", "High", "Low", "Close"))
    entry_sig = d["entry_signal"].to_numpy()
    exit_sig = d["exit_signal"].to_numpy()
    atr_v = d["atr"].to_numpy()
    idx = d.index

    cash, shares = 1.0, 0.0
    in_pos = False
    stop = target = entry_px = 0.0
    entry_i = 0
    cooldown_left = 0
    pending_entry = pending_exit = False
    trades, equity = [], np.empty(len(d))

    def close_trade(i, px, reason):
        nonlocal cash, shares, in_pos, cooldown_left
        cash = shares * px * (1 - fee)
        ret = px * (1 - fee) / (entry_px * (1 + fee)) - 1
        trades.append(
            {
                "entry_date": idx[entry_i].date(),
                "exit_date": idx[i].date(),
                "entry_price": round(entry_px, 4),
                "exit_price": round(px, 4),
                "return_pct": round(ret * 100, 3),
                "bars_held": i - entry_i,
                "exit_reason": reason,
            }
        )
        shares, in_pos = 0.0, False
        if ret < 0:
            cooldown_left = p.cooldown

    for i in range(len(d)):
        # 1) orders decided on the previous close fill at today's open
        if pending_exit and in_pos:
            close_trade(i, o[i], "trend_exit")
        if pending_entry and not in_pos:
            entry_px, entry_i = o[i], i
            shares = cash * (1 - fee) / entry_px
            cash, in_pos = 0.0, True
            stop = entry_px - p.stop_atr * atr_v[i - 1]
            target = entry_px + p.target_atr * atr_v[i - 1]
        pending_entry = pending_exit = False

        # 2) intrabar stop / target (stop checked first = conservative)
        if in_pos:
            if o[i] <= stop:            # gapped through the stop
                close_trade(i, o[i], "stop")
            elif l[i] <= stop:
                close_trade(i, stop, "stop")
            elif o[i] >= target:
                close_trade(i, o[i], "target")
            elif h[i] >= target:
                close_trade(i, target, "target")

        # 3) decide tomorrow's orders from today's close
        if in_pos and exit_sig[i]:
            pending_exit = True
        elif not in_pos:
            if cooldown_left > 0:
                cooldown_left -= 1
            elif entry_sig[i]:
                pending_entry = True

        equity[i] = cash + shares * c[i]

    if in_pos:  # mark open trade closed on the final bar for reporting
        close_trade(len(d) - 1, c[-1], "end_of_data")
        equity[-1] = cash

    return pd.Series(equity, index=idx, name="strategy"), trades


def stats(equity: pd.Series, trades=None) -> dict:
    rets = equity.pct_change().dropna()
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    total = equity.iloc[-1] / equity.iloc[0] - 1
    cagr = (1 + total) ** (1 / years) - 1 if years > 0 else np.nan
    sharpe = np.sqrt(252) * rets.mean() / rets.std() if rets.std() > 0 else np.nan
    max_dd = (equity / equity.cummax() - 1).min()
    out = {
        "total_return_pct": round(total * 100, 2),
        "cagr_pct": round(cagr * 100, 2),
        "sharpe": round(sharpe, 2),
        "max_drawdown_pct": round(max_dd * 100, 2),
    }
    if trades is not None:
        r = np.array([t["return_pct"] for t in trades])
        wins, losses = r[r > 0], r[r <= 0]
        out.update(
            {
                "trades": len(r),
                "win_rate_pct": round(len(wins) / len(r) * 100, 1) if len(r) else 0,
                "avg_win_pct": round(wins.mean(), 2) if len(wins) else 0,
                "avg_loss_pct": round(losses.mean(), 2) if len(losses) else 0,
                "profit_factor": round(wins.sum() / -losses.sum(), 2)
                if losses.sum() < 0
                else np.inf,
                "exposure_pct": round(
                    sum(t["bars_held"] for t in trades) / len(equity) * 100, 1
                ),
            }
        )
    return out
