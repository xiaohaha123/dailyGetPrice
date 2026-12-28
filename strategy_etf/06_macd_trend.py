# -*- coding: utf-8 -*-
"""策略2: MACD 趋势策略 - DIF/DEA 金叉开多、死叉平仓"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _etf_base import run_strategy

STRATEGY_ID = "06_macd_trend"
STRATEGY_NAME = "MACD趋势策略"
STRATEGY_DESC = "DIF 上穿 DEA 金叉开多, DIF 下穿 DEA 死叉平仓"

FAST = 12
SLOW = 26
SIGNAL = 9


def backtest(df):
    if len(df) < SLOW + SIGNAL:
        return [], []
    df = df.copy()
    ema_fast = df["close"].ewm(span=FAST, adjust=False).mean()
    ema_slow = df["close"].ewm(span=SLOW, adjust=False).mean()
    dif = ema_fast - ema_slow
    dea = dif.ewm(span=SIGNAL, adjust=False).mean()

    buy_signals = []
    sell_signals = []
    for i in range(SLOW + SIGNAL, len(df)):
        if dif.iloc[i-1] <= dea.iloc[i-1] and dif.iloc[i] > dea.iloc[i]:
            buy_signals.append(i)
        elif dif.iloc[i-1] >= dea.iloc[i-1] and dif.iloc[i] < dea.iloc[i]:
            sell_signals.append(i)
    return buy_signals, sell_signals


if __name__ == "__main__":
    run_strategy(STRATEGY_ID, STRATEGY_NAME, STRATEGY_DESC, backtest)
