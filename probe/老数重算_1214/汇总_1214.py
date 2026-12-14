# -*- coding: utf-8 -*-
"""把第 2 步各版本的结果并成一张：库里的数（第 1 步）vs 我独立重跑的数，逐项差。"""
import os, glob, sys, pandas as pd
只看B = True   # 技-5 主表用「8% 硬闸按进场价判」那一版（和引擎同一个读法）；按信号日收盘判的那一版另存一张
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
def 读(pat, 硬闸):
    fs = [f for f in sorted(glob.glob(OUT + pat)) if ("硬闸按进场价" in f) == 硬闸]
    x = pd.concat([pd.read_csv(f) for f in fs]); x["硬闸按"] = "进场价" if 硬闸 else "信号日收盘"; return x
A = pd.concat([读("/第2步_重跑_*.csv", False), 读("/第2步_重跑_*.csv", True)]).drop_duplicates(["版本", "段", "硬闸按"], keep="last")
A = A[~(A.版本.str.startswith("技-5") & (A.硬闸按 == "信号日收盘"))] if 只看B else A
G = pd.concat([读("/第2步_按这只票自己涨跌横盘_*.csv", False), 读("/第2步_按这只票自己涨跌横盘_*.csv", True)]).drop_duplicates(["版本", "段", "这只票自己", "硬闸按"], keep="last")
G = G[~(G.版本.str.startswith("技-5") & (G.硬闸按 == "信号日收盘"))]
K = pd.read_csv(OUT + "/第1步_从流水重算每一版.csv")
cols = ["笔数", "胜率", "利润因子", "每年赚", "最深亏", "年2008", "每笔R", "平均拿几天"]
M = K.merge(A, on=["版本", "段"], suffixes=("_库", "_我"))
rows = []
for _, r in M.iterrows():
    d = dict(条目=r.条目, 版本=r.版本, 段=r.段, 硬闸按=r.硬闸按)
    for c in cols:
        d[c + "_库"] = r[c + "_库"]; d[c + "_我"] = r[c + "_我"]
        d[c + "_差"] = round(r[c + "_我"] - r[c + "_库"], 2) if pd.notna(r[c + "_库"]) and pd.notna(r[c + "_我"]) else None
    for c in ("引擎那些笔我也有信号pct", "两边都有", "只在引擎", "只在我这", "两边都有里出场日相同pct", "止损价差中位pct", "每笔R差中位", "每笔平均涨幅pct", "随机同天同长度平均pct", "随机200次里不小于真值pct"):
        d[c] = r[c]
    rows.append(d)
T = pd.DataFrame(rows).sort_values(["条目", "版本", "段"])
# 另存：技-5 两种硬闸读法并排
A2 = pd.concat([读("/第2步_重跑_*.csv", False), 读("/第2步_重跑_*.csv", True)]); A2 = A2[A2.版本.str.startswith("技-5")]
A2[["版本", "段", "硬闸按", "笔数", "利润因子", "每年赚", "最深亏", "年2008", "两边都有", "只在引擎", "只在我这"]].sort_values(["版本", "段", "硬闸按"]).to_csv(OUT + "/第2步_技5_8pct硬闸两种读法.csv", index=False, encoding="utf-8-sig")
T.to_csv(OUT + "/第2步_库里的数vs我重跑_逐项.csv", index=False, encoding="utf-8-sig")
G.to_csv(OUT + "/第2步_按这只票自己涨跌横盘_合并.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60)
for c in cols: print(T[["版本", "段", c + "_库", c + "_我"]].to_string(index=False))
print(T[["版本", "段", "引擎那些笔我也有信号pct", "两边都有", "只在引擎", "只在我这", "两边都有里出场日相同pct", "止损价差中位pct", "每笔R差中位", "每笔平均涨幅pct", "随机同天同长度平均pct", "随机200次里不小于真值pct"]].to_string(index=False))
print(G.to_string(index=False))
