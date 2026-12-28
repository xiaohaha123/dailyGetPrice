# -*- coding: utf-8 -*-
"""策略4: SuperTrend 超级趋势 - ATR 动态上下轨, 价格上穿上轨开多, 跌破下轨平仓"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _etf_base import run_strategy

STRATEGY_ID = "30_supertrend"
STRATEGY_NAME = "SuperTrend超级趋势策略"
STRATEGY_DESC = "ATR 动态上下轨, 价格上穿上轨开多, 跌破下轨平仓"

PERIOD = 14
MULTIPLIER = 3.0


def backtest(df):
    if len(df) < PERIOD + 1:
        return [], []
    df = df.copy()
    high = df["high"]
    low = df["low"]
    close = df["close"]

    tr = (high - low).combine((high - close.shift(1)).abs(), max).combine((low - close.shift(1)).abs(), max)
    atr = tr.rolling(PERIOD).mean()

    upper_band = (high + low) / 2 + MULTIPLIER * atr
    lower_band = (high + low) / 2 - MULTIPLIER * atr

    buy_signals = []
    sell_signals = []
    in_position = False

    for i in range(PERIOD, len(df)):
        if atr.iloc[i] is None or str(atr.iloc[i]) == "nan":
            continue
        if not in_position and close.iloc[i] > upper_band.iloc[i-1]:
            buy_signals.append(i)
            in_position = True
        elif in_position and close.iloc[i] < lower_band.iloc[i-1]:
            sell_signals.append(i)
            in_position = False
    return buy_signals, sell_signals


if __name__ == "__main__":
    run_strategy(STRATEGY_ID, STRATEGY_NAME, STRATEGY_DESC, backtest)
