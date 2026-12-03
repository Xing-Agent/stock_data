# -*- coding: utf-8 -*-
"""990 / 991 出表：读 out/单子_*.parquet。"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
X = pd.concat([pd.read_parquet(os.path.join(OUT, "单子_新.parquet")).assign(段="2005-2014"), pd.read_parquet(os.path.join(OUT, "单子_2015.parquet")).assign(段="2015-2021")], ignore_index=True)
def 类(p, a, b): return np.where(p < a, "稳", np.where(p > b, "妖", "标准"))
X["股性类"] = 类(X.股性, 0.028, 0.05); X["大盘"] = np.where(X.标普200上, "标普在200日线上", "标普在200日线下")
def 台(p): return np.where(p == 0, "0 线下", np.where(p <= 2, "1~2", np.where(p == 3, "3", "≥4")))
def 远(d, a=0.25, b=0.5): return np.where(d < a, f"<{int(a*100)}%", np.where(d <= b, f"{int(a*100)}~{int(b*100)}%", f">{int(b*100)}%"))
def st(g, col="R老"):
    r = g[col].dropna(); n = len(r)
    if n == 0: return "—"
    s = f"{n} / {r.mean():+.2f} / {(r > 0).mean()*100:.0f}%"
    if col == "R老": s += f" / {g.打到原止损.mean()*100:.0f}%"
    return s + (" ⚠<50" if n < 50 else (" ⚠<100" if n < 100 else ""))
lines = []
def 表(标题, 组列, 组们, 条件列=None, col="R老"):
    lines.append(f"\n**{标题}**（每格：笔数 / 每笔 R / 胜率{' / 平一半前打到原止损' if col=='R老' else ''}）\n")
    头 = ["段", "条件"] + 组们; lines.append("| " + " | ".join(头) + " |"); lines.append("|" + "---|" * len(头))
    for 段, S in X.groupby("段"):
        conds = [("全部", S)] if 条件列 is None else [("全部", S)] + [(f"{k}", g) for k, g in S.groupby(条件列)]
        for nm, g in conds:
            lines.append("| " + " | ".join([段, nm] + [st(g[g[组列] == z], col) for z in 组们]) + " |")
X["台"] = 台(X.平台); X["台95"] = 台(X.平台95); X["远"] = 远(X.离200); X["远2"] = 远(X.离200, 0.2, 0.4); X["远3"] = 远(X.离200, 0.3, 0.6)
lines.append("# 990 表")
for 条件 in (None, "大盘", "带", "股性类"):
    表(f"第几个平台 · 按{条件 or '全部'}", "台", ["0 线下", "1~2", "3", "≥4"], 条件)
表("第几个平台（相邻：跌破 200 日线 ×0.95 才清零）", "台95", ["0 线下", "1~2", "3", "≥4"])
for 条件 in (None, "大盘", "带", "股性类"):
    表(f"离 200 日线多远 · 按{条件 or '全部'}", "远", ["<25%", "25~50%", ">50%"], 条件)
表("离 200 日线（相邻 20% / 40%）", "远2", ["<20%", "20~40%", ">40%"]); 表("离 200 日线（相邻 30% / 60%）", "远3", ["<30%", "30~60%", ">60%"])
# 991
lines.append("\n# 991 表")
for a, b in ((0.025, 0.045), (0.028, 0.05), (0.031, 0.055)):
    X["类x"] = 类(X.股性, a, b)
    lines.append(f"\n**分界 {a*100:.1f}% / {b*100:.1f}%**（每格：笔数 / 老规矩每笔 R / 稳的那套 / 妖的那套；专用 = 稳的用稳套、妖的用妖套、标准的用老规矩）\n")
    lines.append("| 段 | 条件 | 类 | 笔数 | 老规矩 | 稳的那套 | 妖的那套 | 专用比老规矩多 |"); lines.append("|---|---|---|---|---|---|---|---|")
    for 段, S in X.groupby("段"):
        for 条件列 in (None, "大盘", "带"):
            conds = [("全部", S)] if 条件列 is None else list(S.groupby(条件列))
            for nm, g0 in conds:
                for k in ("稳", "标准", "妖"):
                    g = g0[g0.类x == k]; n = len(g)
                    if n == 0: continue
                    专 = {"稳": "R稳套", "标准": "R老", "妖": "R妖套"}[k]
                    lines.append(f"| {段} | {nm} | {k} | {n}{' ⚠<50' if n<50 else (' ⚠<100' if n<100 else '')} | {g.R老.mean():+.3f} | {g.R稳套.mean():+.3f} | {g.R妖套.mean():+.3f} | {g[专].mean()-g.R老.mean():+.3f} |")
    for 段, S in X.groupby("段"):
        专 = np.where(S.类x == "稳", S.R稳套, np.where(S.类x == "妖", S.R妖套, S.R老))
        lines.append(f"| {段} | 合计 | 三类各用专用 | {len(S)} | {S.R老.mean():+.3f} | | | {np.mean(专)-S.R老.mean():+.3f}（专用 {np.mean(专):+.3f}） |")
open(os.path.join(OUT, "表990_991.md"), "w", encoding="utf-8").write("\n".join(lines)); print("\n".join(lines))
