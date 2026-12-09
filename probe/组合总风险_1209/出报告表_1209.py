# -*- coding: utf-8 -*-
"""《1122》把 out/ 里的结果排成报告用的表（out/表.md）。"""
import os, pandas as pd, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
S = pd.read_csv(os.path.join(OUT, "汇总.csv")); Z = pd.read_csv(os.path.join(OUT, "大跌那几段.csv"))
p = lambda x: "" if pd.isna(x) else f"{x*100:.1f}%"
f2 = lambda x: "" if pd.isna(x) else f"{x:.2f}"
q = lambda x: "" if pd.isna(x) else f"{x:.0f}"
L = []
for 段 in S["段"].unique():
    s = S[S["段"] == 段]
    L.append(f"\n### {段}（{'含 2008 大熊市' if 段.startswith('2005') else '大涨行情，中间有 2020 年 3 月急跌'}）\n")
    L.append("| 组 | 年化（50 种排法中位，最低~最高） | 最深亏损（中位，最差~最好） | 年化÷回撤 | 开了几笔 | 胜率 | 盈亏比 | 利润因子 | 比不设上限多拦几笔 | 多拦的胜率 / 平均 R | 开了的平均 R | 随机拦同样多：年化 / 回撤 / 年化÷回撤 排第几分位 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in s.itertuples():
        rnd = "" if pd.isna(r.年化在随机里的分位) else f"{q(r.年化在随机里的分位)} / {q(r.回撤浅于随机的分位)} / {q(r.年化除回撤在随机里的分位)}"
        多 = "" if pd.isna(r.多拦笔数) else q(r.多拦笔数)
        多2 = "" if pd.isna(r.多拦_胜率) else f"{p(r.多拦_胜率)} / {f2(r.多拦_平均R)}"
        L.append(f"| {r.组} | {p(r.年化)}（{p(r.年化_最低)}~{p(r.年化_最高)}） | {p(r.最深亏损)}（{p(r.最深亏损_最低)}~{p(r.最深亏损_最高)}） | {f2(r.年化除回撤)} | {q(r.笔数)} | {p(r.胜率)} | {f2(r.盈亏比)} | {f2(r.利润因子)} | {多} | {多2} | {f2(r.开了_平均R)} | {rnd} |")
L.append("\n### 几次大跌里账户掉了多少（50 种排法中位）\n")
pv = Z.pivot_table(index=["段", "项"], columns="组", values="中位")
cols = ["不设上限", "总风险≤2%·拒", "笔数≤4", "笔数≤6", "相关60天≥0.5·总风险≤2%", "连亏3次冷却·总风险≤2%", "单笔0.35%·不设上限"]
L.append("| 段 | 项 | " + " | ".join(cols) + " |"); L.append("|---|---|" + "---|" * len(cols))
for (a, b), r in pv.iterrows():
    L.append(f"| {a} | {b} | " + " | ".join(p(r[c]) for c in cols) + " |")
open(os.path.join(OUT, "表.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("\n".join(L))
