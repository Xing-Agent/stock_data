# -*- coding: utf-8 -*-
"""把 out/ 排成《682》用的 markdown 表（跑批-5 · 2026-12-08）。用法：python3 出报告表_1208.py > out/表.md"""
import os, pandas as pd, numpy as np
O = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
x = pd.read_csv(os.path.join(O, "汇总.csv")); x["档"] = x["档"].fillna("")
def f(v, n=1):
    return "" if pd.isna(v) else f"{v:.{n}f}"
for 周期 in ("1小时", "4小时"):
    print(f"\n### {周期}\n")
    print("| 段 | 样 · 档 | N 天 | 进成 | 等不到% | 风险%（挂件 / 同批直接进） | 胜率% | 盈亏比 | 每笔平均赚%（挂件 / 同批直接进） | 每笔几倍风险 | 冤枉单占止损%（挂件 / 同批直接进） | 年化% | 最深亏损% | 年化排在随机第几分位 | 每笔R排在随机第几分位 | 等不到的那些直接进·每笔赚% |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for _, a in x[x.周期 == 周期].iterrows():
        nm = a["样"] + ("·" + a["档"] if a["档"] else ""); w = "⚠" if a["进成"] < 50 else ""
        if a["样"].startswith("对照"):
            print(f"| {a['段']} | **{nm}** | — | {a['进成']} | {f(a['等不到pct'])} | {f(a['风险占进场价中位pct'],2)} | {f(a['胜率pct'])} | {f(a['盈亏比'],2)} | {f(a['每笔平均赚pct'],2)} | {f(a['每笔平均R'],2)} | {f(a['冤枉单占止损pct'])} | {f(a['年化pct'],2)} | {f(a['最深亏损pct'])} | | | |")
            continue
        print(f"| {a['段']} | {nm} | {a['N天']} | {a['进成']}{w} | {f(a['等不到pct'])} | {f(a['风险占进场价中位pct'],2)} / {f(a['同批直接进_风险占进场价中位pct'],2)} | {f(a['胜率pct'])} | {f(a['盈亏比'],2)} | "
              f"{f(a['每笔平均赚pct'],2)} / {f(a['同批直接进_每笔平均赚pct'],2)} | {f(a['每笔平均R'],2)} | {f(a['冤枉单占止损pct'])} / {f(a['同批直接进_冤枉单占止损pct'])} | {f(a['年化pct'],2)} | {f(a['最深亏损pct'])} | {f(a.get('年化排在随机第几分位'))} | {f(a.get('每笔R排在随机第几分位'))} | {f(a['等不到的直接进_每笔平均赚pct'],2)} |")
# 次数少的格子一笔一笔列
z = pd.read_parquet(os.path.join(O, "逐笔.parquet"))
z = z[z.进成]
IDX = {"2005-2014": np.load(os.path.join(os.environ.get("XING_CACHE", "/tmp/w"), "小挂件_一.npz"))["idx"].astype("datetime64[D]"),
       "2015-2021": np.load(os.path.join(os.environ.get("XING_CACHE", "/tmp/w"), "小挂件_二.npz"))["idx"].astype("datetime64[D]")}
print("\n### 不到 50 笔的格子，一笔一笔（4 小时线的假跌破三个收回限进的几乎是同一批，只列收回限 6 根）\n")
print("| 段 | 周期 | 样 · 档 | N | 票 | 信号日 | 进场日 | 进场价 | 止损 | 几倍风险 | 怎么走的 |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for (段, 周期, 样, 档, N), g in z.groupby(["段", "周期", "样", "档", "N天"], sort=False):
    if len(g) >= 50 or 样.startswith("对照"): continue
    if 周期 == "4小时" and 样.startswith("1") and 档 != "收回限6根": continue
    for _, r in g.iterrows():
        how = ("平过半、剩下的在成本走" if r["平半日"] >= 0 else "止损") if r["止损走"] else ("平过半、到期 / 数据断" if r["平半日"] >= 0 else "到期 / 数据断")
        print(f"| {段} | {周期} | {样}·{档} | {N} | {r['票']} | {str(r['信号日'])[:10]} | {IDX[段][int(r['进场日'])]} | {r['进场价']:.2f} | {r['止损']:.2f} | {r['R倍数']:.2f} | {how} |")
