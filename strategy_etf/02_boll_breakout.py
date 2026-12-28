# -*- coding: utf-8 -*-
"""策略6: 布林带突破 - 上轨突破开多, 跌破中轨平仓"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _etf_base import run_strategy

STRATEGY_ID = "02_boll_breakout"
STRATEGY_NAME = "布林带突破策略"
STRATEGY_DESC = "收盘价突破布林带上轨开多, 跌破布林带中轨平仓"

PERIOD = 20
STD_DEV = 2.0


def backtest(df):
    if len(df) < PERIOD + 1:
        return [], []
    df = df.copy()
    df["ma"] = df["close"].rolling(PERIOD).mean()
    df["std"] = df["close"].rolling(PERIOD).std()
    df["upper"] = df["ma"] + STD_DEV * df["std"]
    df["lower"] = df["ma"] - STD_DEV * df["std"]

    buy_signals = []
    sell_signals = []
    for i in range(PERIOD, len(df)):
        if str(df["upper"].iloc[i-1]) == "nan":
            continue
        if df["close"].iloc[i-1] <= df["upper"].iloc[i-1] and df["close"].iloc[i] > df["upper"].iloc[i]:
            buy_signals.append(i)
        elif df["close"].iloc[i-1] >= df["ma"].iloc[i-1] and df["close"].iloc[i] < df["ma"].iloc[i]:
            sell_signals.append(i)
    return buy_signals, sell_signals


if __name__ == "__main__":
    run_strategy(STRATEGY_ID, STRATEGY_NAME, STRATEGY_DESC, backtest)
