# -*- coding: utf-8 -*-
import pandas as pd, numpy as np, json
from 回测_1216 import *
CFG = [("两批·第一批等跌破", dict(mode="两批", b1="等跌破")), ("两批·第一批创新高就买回", dict(mode="两批", b1="创新高")), ("只看跌破、一次减完", dict(mode="只看跌破"))]
rows = []
for asset in ["SPY", "QQQ", "60/40"]:
    apx = 资产(asset)
    for pn in ["2000–2010", "2011–2021"] + (["1993–2021"] if asset == "SPY" else []):
        i0, i1 = idx(*PERIODS[pn])
        for name, kw in CFG:
            eq, cf, ev = 跑(asset, i0, i1, cut=0.25, ext=0.10, nday=3, brd=10, apx=apx, **kw)
            m = 指标(eq, i0); m2 = 指标(账户(apx, cf, i0, i1), i0); R = 随机(apx, cf, i0, i1, n=500, seed=1)   # 排名用同一种算法（按现金占比算）比，免得算法不同带偏
            rows.append(dict(资产=asset, 时间段=pn, 做法=name, 年化=m["年化"], 随机_年化中位=R.年化.median(), 年化比随机高的比例=(R.年化 < m2["年化"]).mean() * 100,
                             最深亏损=m["最深亏损"], 随机_最深亏损中位=R.最深亏损.median(), 最深亏损比随机浅的比例=(R.最深亏损 < m2["最深亏损"]).mean() * 100,
                             最长水下=m["最长水下天数"], 随机_最长水下中位=R.最长水下天数.median()))
pd.DataFrame(rows).round(2).to_csv("out/和随机比_1216.csv", index=False, encoding="utf-8-sig")
# 逐次案例：SPY 1993–2021，默认档
apx = 资产("SPY"); i0, i1 = idx(*PERIODS["1993–2021"]); out = {}
for name, kw in CFG:
    eq, cf, ev = 跑("SPY", i0, i1, cut=0.25, ext=0.10, nday=3, brd=10, apx=apx, **kw)
    cs = 案例金额(apx, ev, i0)
    pd.DataFrame(ev).to_csv(f"out/案例_SPY_{name}.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(cs).to_csv(f"out/案例逐笔_SPY_{name}.csv", index=False, encoding="utf-8-sig")
print(pd.DataFrame(rows).round(1).to_string())
