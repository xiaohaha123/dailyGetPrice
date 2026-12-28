# -*- coding: utf-8 -*-
"""策略8: RSI 均值回归 - RSI<30 开多, RSI>70 平仓"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _etf_base import run_strategy

STRATEGY_ID = "03_rsi_mean_reversion"
STRATEGY_NAME = "RSI均值回归策略"
STRATEGY_DESC = "RSI<30 超卖开多, RSI>70 超买平仓"

PERIOD = 14
BUY_THRESHOLD = 30
SELL_THRESHOLD = 70


def backtest(df):
    if len(df) < PERIOD + 1:
        return [], []
    df = df.copy()
    delta = df["close"].diff()
    gain = delta.where(delta > 0, 0.0)
    loss = (-delta).where(delta < 0, 0.0)
    avg_gain = gain.rolling(PERIOD).mean()
    avg_loss = loss.rolling(PERIOD).mean()
    rs = avg_gain / avg_loss.replace(0, 1e-10)
    df["rsi"] = 100 - (100 / (1 + rs))

    buy_signals = []
    sell_signals = []
    for i in range(PERIOD, len(df)):
        if str(df["rsi"].iloc[i]) == "nan":
            continue
        if df["rsi"].iloc[i-1] >= BUY_THRESHOLD and df["rsi"].iloc[i] < BUY_THRESHOLD:
            buy_signals.append(i)
        elif df["rsi"].iloc[i-1] <= SELL_THRESHOLD and df["rsi"].iloc[i] > SELL_THRESHOLD:
            sell_signals.append(i)
    return buy_signals, sell_signals


if __name__ == "__main__":
    run_strategy(STRATEGY_ID, STRATEGY_NAME, STRATEGY_DESC, backtest)
