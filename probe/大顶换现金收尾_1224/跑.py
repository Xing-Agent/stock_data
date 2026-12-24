# -*- coding: utf-8 -*-
"""《1544》第二件：大顶换现金收尾。只用「收盘跌破 200 日线连续 3 天、一次减完」；买回只留「连续 N 天站回 200 日线」（N = 5/10/20），
去掉「跌了分批买回」；减 25/50/75%。另跑《1135》原版（带跌了买回）当对照。按金额记账，现金按 3 个月国债利率计息。只到 2021-12-31。"""
import sys, pandas as pd, numpy as np
sys.path.insert(0, "../大顶换现金_1216"); import os; os.chdir("../大顶换现金_1216")
from 回测_1216 import 跑, 指标, 账户, 随机, 资产, idx, PERIODS, DATES
os.chdir("../大顶换现金收尾_1224")
rows = []
for asset in ["SPY", "QQQ"]:
    apx = 资产(asset)
    for pn in ["2000–2010", "2011–2021"] + (["1993–2021"] if asset == "SPY" else []):
        i0, i1 = idx(*PERIODS[pn])
        h = 指标(账户(apx, np.zeros(i1 - i0 + 1), i0, i1), i0)
        cfgs = [("《1135》原版：减 25%，跌了分批买回 + 站回 10 天", dict(cut=.25, b_days=10))]
        for cut in [.25, .50, .75]:
            for nb in [5, 10, 20]:
                cfgs.append(("只等站回 %d 天，减 %d%%" % (nb, int(cut * 100)), dict(cut=cut, b_days=nb, buy=())))
        for nm, kw in cfgs:
            eq, cf, ev = 跑(asset, i0, i1, nday=3, mode="只看跌破", apx=apx, **kw)
            m = 指标(eq, i0); m2 = 指标(账户(apx, cf, i0, i1), i0); R = 随机(apx, cf, i0, i1, n=500, seed=7)
            rows.append(dict(资产=asset, 时间段=pn, 做法=nm, 年化=m["年化"], 年化差=m["年化"] - h["年化"], 最深亏损=m["最深亏损"], 浅了几点=m["最深亏损"] - h["最深亏损"],
                             最长水下天数=m["最长水下天数"], 少熬几天=h["最长水下天数"] - m["最长水下天数"], 最差一年=m["最差一年"],
                             减几次=sum(e["动作"] == "减" for e in ev), 买回几次=sum(e["动作"] == "买回" for e in ev), 平均放现金=cf.mean() * 100,
                             年化排在随机百分之几=(R.年化 < m2["年化"]).mean() * 100, 最深亏损排在随机百分之几=(R.最深亏损 < m2["最深亏损"]).mean() * 100,
                             原样_年化=h["年化"], 原样_最深亏损=h["最深亏损"], 原样_最长水下=h["最长水下天数"]))
d = pd.DataFrame(rows).round(2); d.to_csv("out/全部.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(d[["资产", "时间段", "做法", "年化差", "浅了几点", "少熬几天", "减几次", "平均放现金", "年化排在随机百分之几", "最深亏损排在随机百分之几", "原样_最深亏损"]].to_string())
