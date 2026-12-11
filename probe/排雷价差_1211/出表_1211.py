# -*- coding: utf-8 -*-
"""《685》附录表（跑批-5 · 2026-12-11）。用法：python3 出表_1211.py > out/表.md"""
import os, pandas as pd, numpy as np
O = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
r = pd.read_csv(os.path.join(O, "排雷汇总.csv")); r = r[~r.规.str.startswith("（")]
f = lambda v, n=1: "" if pd.isna(v) else f"{v:.{n}f}"
print("| 段 | 规 | 剔掉几单（占候选%） | 年化% | 最深亏损% | 利润因子 | 胜率% | 被剔的：赚 / 亏 / 平均每笔% | 留下的平均每笔% | 随机剔同样多·年化中位% | 排在随机第几分位 |"); print("|---|---|---|---|---|---|---|---|---|---|---|")
for _, a in r.iterrows():
    w = " ⚠" if 0 < a.剔掉几单 < 50 else ""
    print(f"| {a.段} | {a.规} | {int(a.剔掉几单)}（{f(a.占候选pct)}）{w} | {f(a.年化pct,2)} | {f(a.最深亏损pct)} | {f(a.利润因子,2)} | {f(a.胜率pct)} | {'' if pd.isna(a.被剔的_赚几笔) else f'{int(a.被剔的_赚几笔)} / {int(a.被剔的_亏几笔)} / {f(a.被剔的_平均每笔pct,2)}'} | {f(a.留下的_平均每笔pct,2)} | {f(a.随机剔同样多_年化中位,2)} | {f(a.年化排在随机第几分位)} |")
P = pd.read_csv(os.path.join(O, "价差成交额每单.csv"))
P["成交额档"] = pd.cut(P.成交额20日, [0, 1e7, 5e7, np.inf], labels=["< 1,000 万（不发信号）", "1,000 万 – 5,000 万（提醒限价）", "≥ 5,000 万"])
print("\n### 成交额三档（前 20 天日均，美元）\n"); print("| 段 | 档 | 笔数（占%） | 胜率% | 平均每笔% |"); print("|---|---|---|---|---|")
for (s, k), g in P.groupby(["段", "成交额档"], observed=True):
    n = (P.段 == s).sum(); print(f"| {s} | {k} | {len(g)}（{len(g)/n*100:.1f}） | {(g.每笔收益pct>0).mean()*100:.1f} | {g.每笔收益pct.mean():.2f} |")
for c, nm in (("CS价差pct", "Corwin-Schultz 原式"), ("Gemini简化式pct", "Gemini 简化式")):
    P["档"] = pd.cut(P[c], [-1, 0.08, 0.25, 100], labels=["< 0.08%", "0.08 – 0.25%（提醒限价）", "> 0.25%（放弃）"])
    print(f"\n### 估出来的价差 · {nm}\n"); print("| 段 | 档 | 笔数 | 胜率% | 平均每笔% |"); print("|---|---|---|---|---|")
    for (s, k), g in P.groupby(["段", "档"], observed=True):
        print(f"| {s} | {k} | {len(g)} | {(g.每笔收益pct>0).mean()*100:.1f} | {g.每笔收益pct.mean():.2f} |")
b = pd.read_csv(os.path.join(O, "被剔的单子.csv"))
print("\n### 案例：市值那一条剔掉的单子（一笔一笔）\n"); print("| 段 | 规 | 票 | 下单日 | 这一单赚% | 市值（亿美元） |"); print("|---|---|---|---|---|---|")
for _, a in b[b.规.isin(["④市值<5亿", "④市值<10亿"])].iterrows():
    print(f"| {a.段} | {a.规} | {a.票} | {a.下单日} | {a.每笔收益pct:.1f} | {a.市值/1e8:.1f} |")
