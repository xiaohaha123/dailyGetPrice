# -*- coding: utf-8 -*-
"""
更新成分股列表
==============
从中证指数公司下载的中证1000(000852)和中证2000(932000)成分股 Excel 文件,
合并并筛选 00/60/30 开头(沪深主板+创业板), 生成 1000_2000_stocks.xlsx。

使用前提:
  1. 访问 https://www.csindex.com.cn/
  2. 下载中证1000(000852)成分股, 保存为 000852cons.xls (覆盖旧文件)
  3. 下载中证2000(932000)成分股, 保存为 932000cons.xls (覆盖旧文件)
  4. 运行本脚本: python update_cons.py

用法:
  python update_cons.py
"""

import os
import sys
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONS_DIR = os.path.dirname(os.path.abspath(__file__))

FILE_1000 = os.path.join(CONS_DIR, "000852cons.xls")
FILE_2000 = os.path.join(CONS_DIR, "932000cons.xls")
OUT_FILE = os.path.join(CONS_DIR, "1000_2000_stocks.xlsx")


def main():
    if not os.path.exists(FILE_1000):
        sys.exit(f"未找到中证1000成分股文件: {FILE_1000}\n请从 https://www.csindex.com.cn/ 下载")
    if not os.path.exists(FILE_2000):
        sys.exit(f"未找到中证2000成分股文件: {FILE_2000}\n请从 https://www.csindex.com.cn/ 下载")

    print(f"读取中证1000成分股: {FILE_1000}")
    df1 = pd.read_excel(FILE_1000)
    print(f"  {len(df1)} 行")

    print(f"读取中证2000成分股: {FILE_2000}")
    df2 = pd.read_excel(FILE_2000)
    print(f"  {len(df2)} 行")

    combined = pd.concat([df1, df2], ignore_index=True)
    print(f"合并后: {len(combined)} 行")

    code_col = combined.columns[4]
    combined[code_col] = combined[code_col].astype(int).astype(str).str.zfill(6)

    filtered = combined[combined[code_col].str.match(r"^(00|60|30)")]
    filtered = filtered.drop_duplicates(subset=[code_col])
    print(f"筛选 00/60/30 开头并去重后: {len(filtered)} 行")

    for prefix in ["00", "30", "60"]:
        print(f"  {prefix} 开头: {(filtered[code_col].str.startswith(prefix)).sum()} 只")

    filtered.to_excel(OUT_FILE, index=False)
    print(f"\n已生成: {OUT_FILE}")
    print(f"共 {len(filtered)} 只股票")


if __name__ == "__main__":
    main()
