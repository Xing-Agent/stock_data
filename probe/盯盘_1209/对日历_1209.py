# -*- coding: utf-8 -*-
"""《682》逐笔里的「进场日」是丁那张表的第几天；拿 SPY 日线的交易日（只读到 2021-12-31）找起点，用进场价落不落在那天小时线拼的最高最低之间来对。"""
import os, sys, importlib, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
K = importlib.import_module("核心_1209")
dates = []
with open(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), encoding="utf-8") as f:
    next(f)
    for line in f:
        d = line[:10]
        if d >= "2022-01-01": break
        dates.append(d)
dates = np.array(dates, dtype="datetime64[D]")
x = pd.read_parquet(os.path.join(ROOT, "probe/小挂件_1208/out/逐笔.parquet"))
x = x[x.样.str.contains("对照B") & x.进成 & (x.周期 == "1小时")]
for 段, 段名 in (("二", "2015-2021"), ("一", "2005-2014")):
    D = K.读(段); sm = {s: i for i, s in enumerate(D["syms"])}; dm = {d: i for i, d in enumerate(D["days"])}
    b = x[(x.段 == 段名) & x.票.isin(sm.keys())]
    best = None
    for o in range(0, len(dates) - 100):
        hit = n = 0
        for _, t in b.head(300).iterrows():
            i = o + int(t.进场日)
            if i >= len(dates): break
            j = dm.get(dates[i]);
            if j is None: continue
            s = sm[t.票]; n += 1
            if D["dL"][s, j] - 1e-3 <= t.进场价 <= D["dH"][s, j] + 1e-3: hit += 1
        if n > 100 and (best is None or hit / n > best[1]): best = (o, hit / n, n, str(dates[o]))
    print(段名, "起点", best, flush=True)
