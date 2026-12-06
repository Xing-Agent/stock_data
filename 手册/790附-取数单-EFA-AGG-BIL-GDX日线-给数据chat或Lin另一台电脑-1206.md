# 790 附 · 取数单 · 四只 ETF 日线（EFA、AGG、BIL、GDX）（新策略 chat · 2026-12-06，随任务单《790》）

**一句话：缺四只 ETF 的日线，格式照「指数 ETF 长历史」那批，2003-01-01 起，放 `market_ext_1105/指数ETF长历史_1120/`。**

## 背景（大白话）

Gemini 在《824》里推荐了两样新策略，要用这几只 ETF：
- **股债轮动：** 美股（SPY）和海外股（EFA）比谁强，都不行就换成债（AGG），用短期国债（BIL）当「现金」的门槛。要 EFA、AGG、BIL。
- **ETF 配对：** 要 GDX（金矿股）。

这几只仓库里现在都没有。SH、PSQ 已经有了（在 `market_ext_1105/ETF和币_1120/日线/`），不用再取。

## 要干啥

| 代码 | 是什么 | 起 | 止 |
|---|---|---|---|
| EFA | iShares 海外发达市场股票 | 2003-01-01（2001 年上市） | 最新 |
| AGG | iShares 美国综合债券 | 2003-01-01（2003-09 上市，从上市日起） | 最新 |
| BIL | SPDR 1–3 个月短期国债 | 上市日起（2007-05 上市） | 最新 |
| GDX | VanEck 金矿股 | 上市日起（2006-05 上市） | 最新 |

- **格式：** 同 `market_ext_1105/指数ETF长历史_1120/SPY_日线.csv`，列为 `date, open, high, low, close, volume, dividend_amount, split_coefficient, open_adj, high_adj, low_adj, close_adj, volume_adj, adj_factor, adjusted_close, source_ticker`。
  - 原始价（不复权）和只折拆股的 `_adj` 都要；`adjusted_close` 拆股分红都折。
- **分红要全：** 这几只都按月或按季派息（AGG、BIL 每月派），分红漏了总回报会差很多。Polygon 早年漏记的话，照上次 RSP、IWM 那样用 Yahoo 补，逐条记下来补了哪几次。
- **放哪：** `market_ext_1105/指数ETF长历史_1120/`，文件名 `EFA_日线.csv` 这样；README 里加四行说明。
- **取到以后：** 推到 GitHub。主 chat 用，回测只读到 2021-12-31。

## 已知要留意的

- AGG 2003-09、BIL 2007-05、GDX 2006-05 才上市，更早的没有就空着，**不用别的东西顶**，在 README 里写清楚从哪天起。
- Polygon 最早一般只到 2003-09-10，EFA 2003 年 1–9 月拿不到就算了，写明。
