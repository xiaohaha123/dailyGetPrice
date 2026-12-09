# -*- coding: utf-8 -*-
"""
期货近60日极值附近品种筛选
========================
读取汇总 CSV (8列 MetaStock ASCII), 对每个品种判断:
  - 近低: 最新收盘价 ≤ 60日最低收盘价 × 1.02 (含创新低)
  - 近高: 最新收盘价 ≥ 60日最高收盘价 × 0.98 (含创新高)
输出: extreme_60_futures.md (含K线图)

用法:
  python extreme_60_futures.py output_futures/futures_main_daily_20261208.csv
"""

import os
import sys
import datetime
from collections import defaultdict

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from strategy_futures.get_price_futures import VARIETIES, load_metastock_df
from strategy_futures._plot_kline import plot_futures_kline

LOOKBACK = 60
NEAR_PCT = 2.0

PATTERN_OUTPUT_DIR = os.path.join(BASE_DIR, "strategy_futures_output")


def _tick_of(code: str) -> float:
    from strategy_futures.pattern_fullscan_futures import TICK_MAP, tick_of
    return tick_of(code)


def fmt(price, tick=1):
    from strategy_futures.pattern_fullscan_futures import fmt as _fmt
    return _fmt(price, tick)


def main():
    if len(sys.argv) < 2:
        print("用法: python extreme_60_futures.py <汇总CSV>")
        print("示例: python extreme_60_futures.py output_futures/futures_main_daily_20261208.csv")
        sys.exit(1)
    path = sys.argv[1]
    if not os.path.isabs(path):
        path = os.path.abspath(path)
    if not os.path.exists(path):
        sys.exit(f"文件不存在: {path}")

    df = load_metastock_df(path)

    out_dir = os.path.join(PATTERN_OUTPUT_DIR, "extreme_60")
    img_dir = os.path.join(out_dir, "extreme_60_img")
    os.makedirs(img_dir, exist_ok=True)
    for f in os.listdir(img_dir):
        if f.endswith(".png"):
            try:
                os.remove(os.path.join(img_dir, f))
            except OSError:
                pass

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    lines = []
    lines.append("# 期货近60日极值附近品种筛选")
    lines.append("")
    lines.append(f"- 数据文件: `{os.path.basename(path)}`")
    lines.append(f"- 生成时间: {now}")
    lines.append(f"- 筛选条件: 收盘价在60日最低价的+{NEAR_PCT}%范围内(近低), 或最高价的-{NEAR_PCT}%范围内(近高)")
    lines.append("")

    near_low = []
    near_high = []
    n_var = df["合约代码"].nunique()
    var_done = 0

    for code, grp in df.groupby("合约代码", sort=False):
        grp = grp.sort_values("日期").reset_index(drop=True)
        if len(grp) < LOOKBACK + 1:
            continue
        name = grp.iloc[0]["品种名称"]
        variety_code = grp.iloc[0]["品种代码"]
        tick = _tick_of(variety_code)
        n = len(grp)
        latest = str(grp["日期"].iloc[-1])
        close = float(grp["收盘价"].iloc[-1])

        recent60 = grp.iloc[-(LOOKBACK + 1):-1]
        min_close_60 = float(recent60["收盘价"].min())
        max_close_60 = float(recent60["收盘价"].max())

        near_low_hit = close <= min_close_60 * (1 + NEAR_PCT / 100)
        near_high_hit = close >= max_close_60 * (1 - NEAR_PCT / 100)

        var_done += 1

        if near_low_hit:
            pct_low = (close - min_close_60) / min_close_60 * 100
            near_low.append({
                "code": code, "name": name, "date": latest, "close": close,
                "min_60": min_close_60, "pct": pct_low,
                "grp": grp, "tick": tick, "n": n,
            })
            print(f"[{var_done}/{n_var}] {code} {name}  近低! 收盘{fmt(close,tick)} 60日最低{fmt(min_close_60,tick)} +{pct_low:.2f}%")
        elif near_high_hit:
            pct_high = (close - max_close_60) / max_close_60 * 100
            near_high.append({
                "code": code, "name": name, "date": latest, "close": close,
                "max_60": max_close_60, "pct": pct_high,
                "grp": grp, "tick": tick, "n": n,
            })
            print(f"[{var_done}/{n_var}] {code} {name}  近高! 收盘{fmt(close,tick)} 60日最高{fmt(max_close_60,tick)} {pct_high:.2f}%")
        else:
            print(f"[{var_done}/{n_var}] {code} {name}  —")

    # 近低汇总表
    lines.append(f"## 近低 (收盘价在60日最低价+{NEAR_PCT}%范围内)")
    lines.append("")
    lines.append(f"共 {len(near_low)} 个品种")
    lines.append("")
    if near_low:
        near_low.sort(key=lambda x: x["pct"])
        lines.append("| 品种 | 名称 | 最新日期 | 收盘 | 60日最低 | 超出幅度 |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for r in near_low:
            lines.append(f"| {r['code']} | {r['name']} | {r['date']} | {fmt(r['close'],r['tick'])} | {fmt(r['min_60'],r['tick'])} | +{r['pct']:.2f}% |")
        lines.append("")

    # 近高汇总表
    lines.append(f"## 近高 (收盘价在60日最高价-{NEAR_PCT}%范围内)")
    lines.append("")
    lines.append(f"共 {len(near_high)} 个品种")
    lines.append("")
    if near_high:
        near_high.sort(key=lambda x: -x["pct"])
        lines.append("| 品种 | 名称 | 最新日期 | 收盘 | 60日最高 | 跌幅 |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for r in near_high:
            lines.append(f"| {r['code']} | {r['name']} | {r['date']} | {fmt(r['close'],r['tick'])} | {fmt(r['max_60'],r['tick'])} | {r['pct']:.2f}% |")
        lines.append("")

    # K线图详情
    has_img = False
    if near_low or near_high:
        lines.append("## 命中品种K线图")
        lines.append("")

        if near_low:
            lines.append("### 近低品种")
            lines.append("")
            for r in near_low:
                png_name = f"{r['code']}_{r['name']}_low.png"
                png_path = os.path.join(img_dir, png_name)
                title = f"{r['code']} {r['name']}  近低  收盘{fmt(r['close'],r['tick'])} 60日最低{fmt(r['min_60'],r['tick'])} +{r['pct']:.2f}%"
                try:
                    bars = [type('B', (), {'date': row['日期'], 'o': row['开盘价'], 'h': row['最高价'],
                                           'l': row['最低价'], 'c': row['收盘价'], 'v': row['成交量']})
                            for _, row in r['grp'].iterrows()]
                    plot_futures_kline(bars, png_path, title, mark_idx=len(bars)-1, mark_direction="多")
                    lines.append(f"#### {r['code']} {r['name']}")
                    lines.append("")
                    lines.append(f"![{r['code']} {r['name']}](extreme_60_img/{png_name})")
                    lines.append("")
                    has_img = True
                except Exception as e:
                    lines.append(f"#### {r['code']} {r['name']}")
                    lines.append("")
                    lines.append(f"[绘图失败: {e}]")
                    lines.append("")

        if near_high:
            lines.append("### 近高品种")
            lines.append("")
            for r in near_high:
                png_name = f"{r['code']}_{r['name']}_high.png"
                png_path = os.path.join(img_dir, png_name)
                title = f"{r['code']} {r['name']}  近高  收盘{fmt(r['close'],r['tick'])} 60日最高{fmt(r['max_60'],r['tick'])} {r['pct']:.2f}%"
                try:
                    bars = [type('B', (), {'date': row['日期'], 'o': row['开盘价'], 'h': row['最高价'],
                                           'l': row['最低价'], 'c': row['收盘价'], 'v': row['成交量']})
                            for _, row in r['grp'].iterrows()]
                    plot_futures_kline(bars, png_path, title, mark_idx=len(bars)-1, mark_direction="空")
                    lines.append(f"#### {r['code']} {r['name']}")
                    lines.append("")
                    lines.append(f"![{r['code']} {r['name']}](extreme_60_img/{png_name})")
                    lines.append("")
                    has_img = True
                except Exception as e:
                    lines.append(f"#### {r['code']} {r['name']}")
                    lines.append("")
                    lines.append(f"[绘图失败: {e}]")
                    lines.append("")

    index_md = os.path.join(out_dir, "extreme_60_futures.md")
    with open(index_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"\n汇总报告: {index_md}")
    print(f"完成: {var_done}/{n_var} 个品种, 近低{len(near_low)}个, 近高{len(near_high)}个")


if __name__ == "__main__":
    main()
