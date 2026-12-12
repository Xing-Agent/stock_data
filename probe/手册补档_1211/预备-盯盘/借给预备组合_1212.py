# -*- coding: utf-8 -*-
"""给预备-组合《1045》借数（2026-12-12）：温斯坦（技-3-原著）逐笔 + 同一个排名拿前 30/10/5/3 只等权，两段。
信号日 = 进场日前一个交易日（引擎约定：t 日收盘出信号，t+1 日开盘成交）。交易日历用 SPY 日线（只读到 2021-12-31）。
排名 = 引擎默认的 rank_by: rs_rank（名额不够时按强弱分取前几只）。等权 = 每只 1/N 仓位（max_weight = 1/N，每笔风险设 100% 让单只上限说了算）。"""
import os, json, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(HERE, "借给预备-组合_1212")
cal = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), usecols=["date"]).date.astype(str).str[:10]
cal = sorted(cal[cal <= "2021-12-31"]); prev = dict(zip(cal[1:], cal[:-1]))
rows = []
for seg, tag in (("2015-2021", "一"), ("2005-2014", "二")):
    for n in ["技-3-原著", "技-3-原著·前30只等权", "技-3-原著·前10只等权", "技-3-原著·前5只等权", "技-3-原著·前3只等权"]:
        L = pd.read_csv(os.path.join(HERE, f"out_{seg}", f"流水_{tag}_{n}.csv"))
        x = pd.DataFrame({"票": L.symbol, "信号日": L.entry_date.astype(str).map(prev), "进场日": L.entry_date, "进场价": L.entry_price.round(4), "止损": L.initial_stop.round(4),
                          "出场日": L.exit_date, "出场价": L.exit_price.round(4), "出场原因": L.reason, "R_不扣成本": L.r_multiple.round(3), "R_扣成本": L.r_multiple_net.round(3), "投入金额": L.notional_in.round(0)})
        x.to_csv(os.path.join(OUT, f"逐笔_{n}_{seg}.csv"), index=False, encoding="utf-8-sig")
        d = json.load(open(os.path.join(HERE, f"out_{seg}", f"成绩单_{n}.json"), encoding="utf-8"))["结果"]["策略"]
        rows.append(dict(版本=n, 段=seg, 每年赚pct=d["每年赚pct"], 最深亏损pct=d["最深亏损pct"], 最差一年pct=d["最差一年pct"], 利润因子=d["利润因子"], 笔数=len(x), 赚钱的笔pct=d["赚钱的笔pct"], 平均仓位pct=d["平均仓位pct"]))
T = pd.DataFrame(rows); T.to_csv(os.path.join(OUT, "汇总_1212.csv"), index=False, encoding="utf-8-sig"); print(T.to_string())
