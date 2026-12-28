# -*- coding: utf-8 -*-
"""策略1: 双均线 MA5/MA20 金叉开多、死叉平仓"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _etf_base import run_strategy

STRATEGY_ID = "01_double_ma"
STRATEGY_NAME = "双均线趋势策略"
STRATEGY_DESC = "MA5 上穿 MA20 金叉开多, MA5 下穿 MA20 死叉平仓"

SHORT_PERIOD = 5
LONG_PERIOD = 20


def backtest(df):
    if len(df) < LONG_PERIOD + 1:
        return [], []
    df = df.copy()
    df["ma_short"] = df["close"].rolling(SHORT_PERIOD).mean()
    df["ma_long"] = df["close"].rolling(LONG_PERIOD).mean()

    buy_signals = []
    sell_signals = []
    for i in range(LONG_PERIOD, len(df)):
        if df["ma_short"].iloc[i-1] is None or df["ma_long"].iloc[i-1] is None:
            continue
        prev_short = df["ma_short"].iloc[i-1]
        prev_long = df["ma_long"].iloc[i-1]
        cur_short = df["ma_short"].iloc[i]
        cur_long = df["ma_long"].iloc[i]
        if prev_short <= prev_long and cur_short > cur_long:
            buy_signals.append(i)
        elif prev_short >= prev_long and cur_short < cur_long:
            sell_signals.append(i)
    return buy_signals, sell_signals


if __name__ == "__main__":
    run_strategy(STRATEGY_ID, STRATEGY_NAME, STRATEGY_DESC, backtest)
