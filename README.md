# dailyGetPrice

## 学习网站
- https://www.shinnytech.com/  (海龟策略/期货量化学习)
- https://www.csindex.com.cn/  (中证指数公司, 成分股数据来源)

国内期货与股票的日线数据获取及量化策略分析工具集。

## 项目结构

```
dailyGetPrice/
├── strategy_stocks/
│   ├── get_beyond_daily20.py           # 股票突破20日新高筛选(含涨停基因过滤)
│   ├── get_beyond_daily20_2.py         # 股票突破20日新高筛选(无涨停基因过滤)
│   ├── get_limit_up_then_down.py       # 前5日涨停后回调8%筛选
│   ├── get_new_low_60.py               # 近60日收盘价新低筛选
│   ├── _stock_data.py                  # 股票共享数据抓取模块
│   ├── _plot_kline.py                  # 股票K线图绘制模块
│   ├── update_cons.py                  # 成分股列表更新脚本
│   └── 1000_2000_stocks.xlsx           # 成分股列表(中证1000+中证2000, 沪深主板+创业板)
├── strategy_futures/
│   ├── get_price_futures.py            # 期货日线数据获取 + 主力合约识别
│   ├── pattern_fullscan_futures.py     # K线形态扫描
│   ├── daily_20_latest_open_futures.py # 海龟策略最新开仓信号
│   ├── extreme_60_futures.py           # 近60日极值附近筛选
│   ├── clean_futures_csv.py            # 期货CSV去重清理工具
│   └── _plot_kline.py                  # 期货K线图绘制模块
├── strategy_etf/
│   ├── _etf_base.py                    # ETF策略公共模块(数据获取/回测/画图/报告)
│   ├── run_all_strategies.py           # 汇总报告(跑全部11个策略)
│   ├── etf_mean_reversion.py           # ETF20日通道突破策略
│   ├── 01_double_ma.py                 # 双均线趋势策略
│   ├── 06_macd_trend.py                # MACD趋势策略
│   ├── 29_adx_trend_filter.py          # ADX趋势过滤策略
│   ├── 30_supertrend.py                # SuperTrend超级趋势策略
│   ├── 18_parabolic_sar.py             # 抛物线SAR策略
│   ├── 02_boll_breakout.py             # 布林带突破策略
│   ├── 67_squeeze_channel_breakout.py  # 窄幅压缩突破策略
│   ├── 03_rsi_mean_reversion.py        # RSI均值回归策略
│   ├── 11_mean_reversion_zscore.py     # Z-Score均值回归策略
│   └── 28_obv_trend.py                 # OBV能量潮趋势策略
└── webapp/
    ├── app.py                          # Flask 后端
    ├── templates/index.html            # 前端界面
    └── 启动.bat                         # 双击启动
```

## 各模块说明

### `strategy_futures/get_price_futures.py` — 期货日线数据获取

通过 akshare 从新浪财经获取国内主要活跃期货品种主力合约的历史日线数据。

- 覆盖 55 个品种（黑色系、化工、有色金属、农产品）
- 自动识别主力合约（按持仓量选择），换月时自动切换并合并旧历史
- 增量追加模式：日常运行仅追加新日期数据，换月/首次才全量抓取
- 当日收盘后即可获取当天数据
- 输出：单品种 CSV、汇总 CSV、汇总 Excel（可选）、主力合约列表 CSV

```bash
python -m strategy_futures.get_price_futures            # 全部品种
python -m strategy_futures.get_price_futures RB0 I0     # 指定品种
python -m strategy_futures.get_price_futures --excel    # 额外生成Excel
python -m strategy_futures.get_price_futures --force    # 强制全量刷新
```

### `strategy_stocks/get_beyond_daily20.py` — 股票突破20日新高筛选(含涨停基因过滤)

扫描沪深主板+创业板股票，筛选当天收盘价突破前20日最高价的标的。

- 默认从中证1000+中证2000成分股中筛选（共约2600只，00/60/30开头）
- 成分股数据来源：[中证指数公司](https://www.csindex.com.cn/)（中证1000代码000852、中证2000代码932000）
- 筛选条件：收盘价 > 20日最高价，且当日涨幅 ≥ 2%，收盘价 ≤ 30元
- 近10日内未出现过"收盘>前20日最高"（仅抓首次突破，防追高）
- 前30个交易日内必须出现过涨停（涨幅 ≥ 9.5%，涨停基因过滤）
- 20线程并发获取数据
- 输出：`output_stocks/beyond_daily20.md`（突破股票列表）

```bash
python -m strategy_stocks.get_beyond_daily20
python -m strategy_stocks.get_beyond_daily20 000852   # 指定指数代码
```

### `strategy_stocks/get_beyond_daily20_2.py` — 股票突破20日新高筛选(无涨停基因过滤)

与 `get_beyond_daily20.py` 几乎一致，区别：

- **去掉"前30天有涨停"的涨停基因过滤**
- 其余条件（突破20日新高、涨幅≥2%、价格≤30元、近10日首破）保持不变
- 理论上选出的股票是 `get_beyond_daily20.py` 结果的超集
- 输出：`output_stocks/beyond_daily20_2.md`

```bash
python -m strategy_stocks.get_beyond_daily20_2
python -m strategy_stocks.get_beyond_daily20_2 000852   # 指定指数代码
```

### `strategy_stocks/get_limit_up_then_down.py` — 前5日涨停后回调8%筛选

扫描沪深主板+创业板股票，筛选前5个交易日内涨停且当前收盘价跌破涨停日收盘价8%以上的标的。

- 默认从中证1000+中证2000成分股中筛选
- 筛选条件：
  - 前5个交易日内出现过涨停（涨幅≥9.5%）
  - 前10个交易日内只能有1次涨停（避免连续涨停妖股）
  - 当前收盘价 ≤ 涨停日收盘价 × 0.92（跌8%以上）
- 按跌幅升序排列（跌得少的靠前）
- 输出：`output_stocks/limit_up_then_down.md`（含K线图）

```bash
python -m strategy_stocks.get_limit_up_then_down
python -m strategy_stocks.get_limit_up_then_down 000852   # 指定指数代码
```

### `strategy_stocks/get_new_low_60.py` — 近60日收盘价新低筛选

扫描沪深主板+创业板股票，筛选收盘价创近60个交易日新低的标的。

- 默认从中证1000+中证2000成分股中筛选
- 筛选条件：收盘价 ≤ 60日最低收盘价（严格创新低）
- 按跌幅升序排列（跌得最深的靠前）
- 输出：`output_stocks/new_low_60.md`（含K线图）

```bash
python -m strategy_stocks.get_new_low_60
python -m strategy_stocks.get_new_low_60 000852   # 指定指数代码
```

### `strategy_futures/daily_20_latest_open_futures.py` — 最新开仓信号汇总

基于海龟策略，汇总所有品种的最新持仓状态和开仓信号。

- 对每个品种运行回测，判断最新一笔交易是否仍持仓
- 区分盈利持仓、亏损持仓、已平仓、无交易
- 计算当前浮盈/浮亏及10日出场通道
- 汇总最近5个交易日的新开仓品种
- 输出：`strategy_futures_output/latest_open.md`

```bash
python daily_20_latest_open_futures.py output_futures/futures_main_daily_20260730.csv
```

### `strategy_futures/pattern_fullscan_futures.py` — K线形态扫描

对全部期货品种扫描最新一根K线完成的经典形态。

- 识别 23 种经典K线形态：锤子线、流星线、十字星、吞没、孕线、早晨/黄昏之星、红三兵、三乌鸦、跳空缺口、岛形反转等
- 每种形态标注方向（多/空/中性）
- 输出：汇总表 + 命中品种详情及K线图表

```bash
python pattern_fullscan_futures.py output_futures/futures_main_daily_20260708.csv
```

### `strategy_futures/extreme_60_futures.py` — 近60日极值附近筛选

对全部期货品种筛选收盘价接近近60日最高价或最低价的标的（双向统计）。

- 近低：收盘价 ≤ 60日最低收盘价 × 1.02（如最低100，收盘≤102即命中，含创新低）
- 近高：收盘价 ≥ 60日最高收盘价 × 0.98（如最高100，收盘≥98即命中，含创新高）
- 近低按超出幅度升序，近高按跌幅降序
- 输出：`strategy_futures_output/extreme_60/extreme_60_futures.md`（含K线图）

```bash
python extreme_60_futures.py output_futures/futures_main_daily_20261208.csv
```

### `strategy_etf/` — ETF 策略回测

对 2 只 ETF（513010 恒生科技ETF易方达、159915 创业板ETF易方达）进行日线级别回测，共 11 个策略，只能先买后卖。

#### 标的

| 代码 | 名称 | 数据接口 |
|---|---|---|
| 513010 | 恒生科技ETF易方达 | `ak.fund_etf_hist_sina(symbol="sh513010")` |
| 159915 | 创业板ETF易方达 | `ak.fund_etf_hist_sina(symbol="sz159915")` |

#### 策略列表

| 策略文件 | 策略名称 | 核心逻辑 |
|---|---|---|
| `etf_mean_reversion.py` | ETF20日通道突破 | 突破20日最高价开多, 跌破20日最低价平仓 |
| `01_double_ma.py` | 双均线趋势 | MA5 上穿 MA20 开多, 下穿平仓 |
| `06_macd_trend.py` | MACD趋势 | DIF 上穿 DEA 开多, 下穿平仓 |
| `29_adx_trend_filter.py` | ADX趋势过滤 | ADX>25 且 +DI 上穿 -DI 开多, 下穿平仓 |
| `30_supertrend.py` | SuperTrend超级趋势 | ATR 动态上下轨, 上穿上轨开多, 跌破下轨平仓 |
| `18_parabolic_sar.py` | 抛物线SAR | SAR 翻多开多, 翻空平仓 |
| `02_boll_breakout.py` | 布林带突破 | 突破上轨开多, 跌破中轨平仓 |
| `67_squeeze_channel_breakout.py` | 窄幅压缩突破 | 布林带收缩后突破上轨开多, 跌破中轨平仓 |
| `03_rsi_mean_reversion.py` | RSI均值回归 | RSI<30 超卖开多, RSI>70 超买平仓 |
| `11_mean_reversion_zscore.py` | Z-Score均值回归 | Z-Score<-2 开多, Z-Score>0 平仓 |
| `28_obv_trend.py` | OBV能量潮 | OBV 短期均线上穿长期均线开多, 下穿平仓 |

#### 公共模块

`_etf_base.py` 提供数据获取、回测框架、画图、报告生成等公共功能，各策略只需实现 `backtest(df)` 返回买入/卖出信号列表。

#### 汇总报告

`run_all_strategies.py` 运行全部 11 个策略，生成 `etf_summary.md`，按 ETF 分类展示各策略收益率和最近开仓情况。

```bash
# 运行单个策略
python -m strategy_etf.01_double_ma

# 运行所有策略并生成汇总报告
python -m strategy_etf.run_all_strategies
```

## Web 界面

提供浏览器交互界面，一键或单独执行所有策略，并在线查看 md 结果报告。

### 目录结构

```
dailyGetPrice/
└── webapp/
    ├── app.py              # Flask 后端
    └── templates/
        └── index.html      # 前端界面
```

### 使用方法

```bash
# 1. 安装依赖（首次）
pip install flask

# 2. 启动服务
python webapp/app.py

# 3. 浏览器打开
http://127.0.0.1:5000
```

### 界面功能

界面分为「股票策略」「期货策略」两个主页 Tab：

| Tab | 包含策略 |
|---|---|
| 股票策略 | 突破20日新高(含涨停基因)、突破20日新高(无涨停基因)、前5日涨停后回调8%、近60日收盘价新低 |
| 期货策略 | 期货日线数据获取、K线形态扫描、海龟最新开仓信号、近60日极值附近 |
| ETF策略 | ETF策略汇总(跑全部11个策略)、ETF20日通道突破、双均线、MACD、ADX趋势过滤、SuperTrend、抛物线SAR、布林带突破、窄幅压缩突破、RSI均值回归、Z-Score均值回归、OBV能量潮 |

操作说明：

- **单独执行**：每个策略右侧"单独执行"按钮
- **一键执行**：页面顶部"一键执行所有XX策略"按钮
- **运行日志**：执行时实时输出到底部黑框（带语法着色）
- **结果查看**：右侧下拉框选 md 文件 → 自动渲染（表格、图片都支持）

股票页一键执行采用共享数据模式：先抓取一次成分股日线数据，多个策略共用，避免重复抓取（约7-10分钟，比单独执行3次快60%以上）。

期货页一键执行时，`get_price_futures` 跑完后会自动用最新的 `futures_main_daily_*.csv` 喂给 `pattern_fullscan`、`daily_20_latest_open` 和 `extreme_60`，无需手动指定参数。

**刷新页面保护**：执行过程中按 F5 刷新页面，后端任务继续运行，前端自动检测并恢复轮询，不会丢失进度。

## 成分股更新

股票策略默认使用 `strategy_stocks/1000_2000_stocks.xlsx`（中证1000+中证2000成分股，约2600只）。中证指数每半年调整一次成分股，建议每半年更新一次。

### 更新步骤

1. 访问 [中证指数公司](https://www.csindex.com.cn/)
2. 下载中证1000（000852）成分股 Excel，保存为 `strategy_stocks/000852cons.xls`（覆盖旧文件）
3. 下载中证2000（932000）成分股 Excel，保存为 `strategy_stocks/932000cons.xls`（覆盖旧文件）
4. 运行更新脚本：

```bash
cd strategy_stocks
python update_cons.py
```

脚本会自动合并两个文件，筛选 00/60/30 开头（沪深主板+创业板），生成新的 `1000_2000_stocks.xlsx`。

### `strategy_stocks/update_cons.py` — 成分股列表更新脚本

从中证指数公司下载的中证1000和中证2000成分股 Excel 文件，合并并筛选沪深主板+创业板，生成 `1000_2000_stocks.xlsx`。

- 输入：`000852cons.xls`（中证1000）、`932000cons.xls`（中证2000）
- 筛选条件：代码以 00/60/30 开头（沪深主板+创业板）
- 去重后输出：`1000_2000_stocks.xlsx`

## 环境安装

### 1. 安装 Python 3.12

从 [python.org](https://www.python.org/downloads/) 下载 Python 3.12 并安装，安装时勾选 "Add Python to PATH"。

验证：

```bash
python --version
# 应输出: Python 3.12.x
```

### 2. 配置 pip 清华源（加速下载）

```bash
pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple
```

### 3. 安装依赖库（指定版本）

```bash
pip install akshare==1.18.64 pandas==3.0.3 openpyxl==3.1.5 mplfinance==0.12.10b0 matplotlib==3.11.0 flask==3.1.3
```

验证安装：

```bash
python -c "import akshare, pandas, openpyxl, mplfinance, matplotlib, flask; print('依赖安装成功')"
```

> **注意**：请尽量使用上述指定版本，新版 akshare/pandas 可能因 API 变更导致数据获取失败。

### 4. 获取代码并启动

```bash
# 克隆或下载代码到本地
cd dailyGetPrice

# 启动 Web 界面 (双击启动.bat 或命令行启动)
python webapp/app.py

# 浏览器自动打开 http://127.0.0.1:5000
```

### 5. 首次运行

1. 双击 `webapp/启动.bat`
2. 浏览器自动打开 `http://127.0.0.1:5000`
3. 点击「股票策略」→「一键执行所有股票策略」
4. 点击「期货策略」→「一键执行所有期货策略」
5. 在右侧「结果查看」下拉框选择 md 文件查看结果

## 依赖

| 库 | 版本 | 用途 |
|---|---|---|
| Python | 3.12 | 运行环境 |
| akshare | 1.18.64 | 股票/期货数据获取 |
| pandas | 3.0.3 | 数据处理 |
| openpyxl | 3.1.5 | Excel 读写 |
| mplfinance | 0.12.10b0 | K线图绘制 |
| matplotlib | 3.11.0 | 图表渲染 |
| flask | 3.1.3 | Web 后端 |