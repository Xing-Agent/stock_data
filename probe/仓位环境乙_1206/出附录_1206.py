# -*- coding: utf-8 -*-
"""把 out/ 里的三张表排成报告《940》附录用的 markdown（乙 · 2026-12-06）。用法：python3 出附录_1206.py > out/附录.md"""
import os, pandas as pd, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(H, "out")
t = pd.read_csv(os.path.join(O, "总表.csv")); r = pd.read_csv(os.path.join(O, "随机.csv")); l = pd.read_csv(os.path.join(O, "腿.csv"))
for d in (t, r, l): d["档"] = d["档"].fillna("")
x = t.merge(r[["段", "名", "档", "随机年化中位", "排在随机第几分位"]], how="left", on=["段", "名", "档"])
def f(v, n=1):
    return "" if pd.isna(v) else (f"{v:.{n}f}" if isinstance(v, float) else str(v))
def 格(段, sub):
    print(f"\n**{段}**\n")
    print("| 名 | 档 | 年化% | 最深亏损% | 利润因子 | 胜率% | 做了几笔 | 随机中位年化% | 排在随机第几分位 | 条件里：笔数 / 每笔多赚(万分点) | 条件外：笔数 / 每笔多赚 | 标普200上 / 下每笔多赚 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for _, a in sub.iterrows():
        w1 = "⚠" if (not pd.isna(a.get("条件里笔数")) and a["条件里笔数"] < 50) else ""; w2 = "⚠" if (not pd.isna(a.get("条件外笔数")) and a["条件外笔数"] < 50) else ""
        print(f"| {a['名']} | {a['档']} | {f(a['年化pct'],2)} | {f(a['最深亏损pct'])} | {f(a['利润因子'],2)} | {f(a['胜率pct'])} | {int(a['做了几笔'])} | {f(a['随机年化中位'],2)} | {f(a['排在随机第几分位'])} | "
              f"{f(a.get('条件里笔数'),0)} / {f(a.get('条件里每笔多赚bp'))}{w1} | {f(a.get('条件外笔数'),0)} / {f(a.get('条件外每笔多赚bp'))}{w2} | {f(a.get('标普200上每笔多赚bp'))} / {f(a.get('标普200下每笔多赚bp'))} |")
for 类 in ("大环境", "仓位", "减仓", "加仓"):
    print(f"\n### 附 · {类}（每样每档一行；底子一并列出）")
    for 段 in ("2005-2014", "2015-2021"):
        格(段, x[(x.段 == 段) & ((x.类 == 类) | (x.类 == "底子"))])
print("\n### 附 · 加上去的那几份自己的成绩（跟着这一笔最后一次全卖一起走）\n")
print("| 段 | 名 | 档 | 哪种 | 真加上几次 | 每次赚% | 赚钱占比% | 利润因子 | 每次占净值(万分点) |")
print("|---|---|---|---|---|---|---|---|---|")
for _, a in l[l.真加上几次 > 0].iterrows():
    print(f"| {a['段']} | {a['名']} | {a['档']} | {a['哪种']} | {int(a['真加上几次'])}{'⚠' if a['真加上几次'] < 50 else ''} | {f(a['每次赚pct'],2)} | {f(a['赚钱占比pct'])} | {f(a['利润因子'],2)} | {f(a['每次占净值bp'])} |")
