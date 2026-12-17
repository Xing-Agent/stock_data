# -*- coding: utf-8 -*-
import pandas as pd, numpy as np
d = pd.read_csv("out/全部组合_1216.csv"); r = pd.read_csv("out/和随机比_1216.csv")
o = pd.read_csv("out/1134版/全部组合_1216.csv")
def g(df, a, mode, b1, pn):
    q = df[(df.资产 == a) & (df.做法 == mode) & (df.时间段 == pn) & (df.减几成 == 25) & (df.跌破连续几天 == 3)]
    if mode == "两批": q = q[(q.高出200日线 == 10) & (q.宽度回落 == 10) & (q.第一批的钱 == b1)]
    return q.iloc[0]
NM = [("两批", "等跌破", "两批·第一批等跌破"), ("两批", "创新高", "两批·第一批创新高就买回"), ("只看跌破", "-", "只看跌破、一次减完")]
L = ["| 持仓 | 时间段 | 做法 | 《1134》年化 | 现在年化 | 《1134》最深亏损 | 现在最深亏损 | 《1134》减/买回 | 现在减/买回 |", "|---|---|---|---|---|---|---|---|---|"]
for a in ["SPY", "QQQ", "60/40"]:
    for pn in ["2000–2010", "2011–2021"] + (["1993–2021"] if a == "SPY" else []):
        for mode, b1, nm in NM:
            x, y = g(o, a, mode, b1, pn), g(d, a, mode, b1, pn)
            L.append("| %s | %s | %s | %.1f%% | %.1f%% | %.1f%% | %.1f%% | %d/%d | %d/%d |" % (a, pn, nm, x.年化, y.年化, x.最深亏损, y.最深亏损, x.减仓次数, x.买回次数, y.减仓次数, y.买回次数))
open("out/表0_和1134比.md", "w").write("\n".join(L) + "\n")
s = r[r.时间段 != "1993–2021"]
both = []
for (a, nm), q in s.groupby(["资产", "做法"]):
    if (q.年化比随机高的比例 >= 90).all() and (q.最深亏损比随机浅的比例 >= 90).all(): both.append((a, nm))
print("两段两项都前一成：", both)
for a in ["SPY", "QQQ", "60/40"]:
    for pn in ["2000–2010", "2011–2021"]:
        h = g(d, a, "两批", "等跌破", pn)
        for mode, b1, nm in NM:
            y = g(d, a, mode, b1, pn)
            print(a, pn, nm, "年化差 %+.1f" % (y.年化 - y.拿着不动_年化), "浅 %.1f" % (y.最深亏损 - y.拿着不动_最深亏损))
