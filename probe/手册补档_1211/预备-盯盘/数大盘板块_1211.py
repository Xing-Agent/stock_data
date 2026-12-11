# -*- coding: utf-8 -*-
"""两个计数：① 温斯坦大盘开关（k = 1 / 4 / 8 周）两段各开着几成的日子；② 技-3-原著那批单子里，查得到板块（有行业分类）的占几成。只读到 2021-12-31。"""
import os, sys, glob, io, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); R = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
import 变体_1211 as V
x = pd.read_csv(os.path.join(R, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), usecols=["date", "close"]); x = x[x.date <= "2021-12-31"]
spy = pd.Series(x.close.to_numpy(float), index=pd.to_datetime(x.date))
cls = set(pd.read_csv(os.path.join(R, "market_ext_1105/行业分类_1120.csv"), usecols=["代码"]).代码)
out = {}
for 段, a, b in (("2005-2014", "2005-01-03", "2014-12-31"), ("2015-2021", "2015-01-02", "2021-12-31")):
    idx = spy.loc[:b].index
    for k in (1, 4, 8):
        m = V.大盘第二阶段(spy, idx, k); w = (idx >= a)
        out[f"{段}·大盘{k}周·开着的日子pct"] = round(float(m[w].mean() * 100), 1)
    L = pd.read_csv(glob.glob(os.path.join(HERE, f"out_{段}", "流水_*_技-3-原著.csv"))[0])
    out[f"{段}·技-3-原著的单子·查得到板块pct"] = round(float(L.symbol.isin(cls).mean() * 100), 1)
print(json.dumps(out, ensure_ascii=False, indent=1))
json.dump(out, io.open(os.path.join(HERE, "大盘板块计数_1211.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
