# -*- coding: utf-8 -*-
"""策略3: ADX 趋势强度过滤 - ADX>25 且 +DI 上穿 -DI 开多, +DI 下穿 -DI 平仓"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _etf_base import run_strategy

STRATEGY_ID = "29_adx_trend_filter"
STRATEGY_NAME = "ADX趋势过滤策略"
STRATEGY_DESC = "ADX>25 确认趋势强度, +DI 上穿 -DI 开多, +DI 下穿 -DI 平仓"

PERIOD = 14
ADX_THRESHOLD = 25


def backtest(df):
    if len(df) < PERIOD * 3:
        return [], []
    df = df.copy()
    high = df["high"]
    low = df["low"]
    close = df["close"]

    plus_dm = high.diff()
    minus_dm = -low.diff()
    plus_dm[plus_dm < 0] = 0
    minus_dm[minus_dm < 0] = 0
    plus_dm[(plus_dm < minus_dm)] = 0
    minus_dm[(minus_dm < plus_dm)] = 0

    tr = (high - low).combine((high - close.shift(1)).abs(), max).combine((low - close.shift(1)).abs(), max)
    atr = tr.rolling(PERIOD).mean()
    plus_di = 100 * (plus_dm.rolling(PERIOD).mean() / atr)
    minus_di = 100 * (minus_dm.rolling(PERIOD).mean() / atr)
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di)
    adx = dx.rolling(PERIOD).mean()

    buy_signals = []
    sell_signals = []
    for i in range(PERIOD * 2, len(df)):
        if adx.iloc[i] is None or str(adx.iloc[i]) == "nan":
            continue
        if adx.iloc[i] < ADX_THRESHOLD:
            continue
        if plus_di.iloc[i-1] <= minus_di.iloc[i-1] and plus_di.iloc[i] > minus_di.iloc[i]:
            buy_signals.append(i)
        elif plus_di.iloc[i-1] >= minus_di.iloc[i-1] and plus_di.iloc[i] < minus_di.iloc[i]:
            sell_signals.append(i)
    return buy_signals, sell_signals


if __name__ == "__main__":
    run_strategy(STRATEGY_ID, STRATEGY_NAME, STRATEGY_DESC, backtest)
