# -*- coding: utf-8 -*-
"""把 out/ 排成《684》的表（跑批-5 · 2026-12-09）。用法：python3 出报告_1209.py > out/表.md"""
import os, json, re, pandas as pd, numpy as np
O = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
r = json.load(open(os.path.join(O, "结果.json"))); 成 = pd.read_csv(os.path.join(O, "各版本两段成绩.csv"))
def 简(v): return v.replace("_", " ").replace("·唯一点", "")
def 行(v, 笔):
    out = []
    for 段 in ("2005-2014", "2015-2021"):
        a = 成[(成.版本 == v) & (成.段 == 段)]
        out.append("—" if a.empty else f"{a.年化pct.iloc[0]:.1f} / {a.最深亏损pct.iloc[0]:.0f} / {a.利润因子.iloc[0]} / {a.胜率pct.iloc[0]:.0f} / {a.笔数.iloc[0]}（{a.起.iloc[0][:4]}起）")
    return f"| {简(v)} | {笔}{' ⚠' if 笔 < 500 else ''} | {out[0]} | {out[1]} |"
for 层 in ("每条策略一个代表", "全部版本"):
    R = r[层]; print(f"\n## {层}（{len(R['名单'])} 个）\n")
    for 档, gs in R["合并"].items():
        print(f"\n### {档}：合并完剩 **{len(gs)}** 组\n")
        print("| 组 | 条（版本） | 两段都算上的笔数 | 2005–2014：年化% / 最深亏损% / 利润因子 / 胜率% / 笔数 | 2015–2021：同左 |"); print("|---|---|---|---|---|")
        for i, g in enumerate(gs, 1):
            for k, v in enumerate(g):
                print(行(v, R["笔数"][v]).replace("| ", f"| {i if k == 0 else ''} | ", 1))
        if 层 == "全部版本": break
    pc = R["主成分"]
    print("\n**主成分（要几个互不相干的方向才能讲清八成的每天涨跌）**\n"); print("| 用哪段 | 几条 | 天数 | 要几个 | 前几个方向累计讲清了多少 |"); print("|---|---|---|---|---|")
    for k, (n, d, c) in pc.items():
        print(f"| {k} | | {d} | **{n}** | {', '.join(f'{x*100:.0f}%' for x in c[:n])} |")
