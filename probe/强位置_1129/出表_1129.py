# -*- coding: utf-8 -*-
"""《854》出表。读 out/逐笔.parquet，写 out/表_*.csv。"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "out"); pd.set_option("display.width", 260); pd.set_option("display.max_rows", 300)
df = pd.read_parquet(os.path.join(D, "逐笔.parquet"))


def st(g):
    r = g.R.to_numpy(); w = r[r > 0]; lo = -r[r < 0].sum(); s = np.sort(r)
    return pd.Series(dict(笔数=len(r), 止损距离占价_中位pct=round(g.止损距离占价.median() * 100, 2), 每笔R=round(r.mean(), 3), 中位R=round(np.median(r), 3), 赚钱笔pct=round((r > 0).mean() * 100, 1),
                          赚的那些平均R=round(w.mean(), 2) if len(w) else np.nan, 到3R以上pct=round((r >= 3).mean() * 100, 1), 到5R以上pct=round((r >= 5).mean() * 100, 1),
                          利润因子=round(w.sum() / lo, 2) if lo > 0 else np.nan, t=round(r.mean() / (r.std(ddof=1) / np.sqrt(len(r))), 1) if len(r) > 2 else np.nan,
                          去掉最好1pct每笔R=round(s[: max(1, int(len(s) * 0.99))].mean(), 3), 样本="样本不够" if len(r) < 30 else ""))


主 = ["Gemini主口径", "542的位置", "542的位置_挪开+2.5ATR", "542的位置_挪开-2.5ATR", "Gemini_挪开+2.5ATR", "Gemini_挪开-2.5ATR"]
序 = 主 + ["去掉①波段低点", "去掉②放量", "去掉③快速反弹", "K=3", "K=8", "量1.5倍", "量3.0倍", "N=2天", "N=5天", "反弹1.5ATR", "反弹3.0ATR"]
A = df.groupby(["进法", "组", "段"]).apply(st, include_groups=False).reset_index()
A["o"] = A.组.map({k: i for i, k in enumerate(序)}); A = A.sort_values(["进法", "o", "段"]).drop(columns="o"); A.to_csv(os.path.join(D, "表_一_分段.csv"), index=False)
B = df.groupby(["进法", "组"]).apply(st, include_groups=False).reset_index()
B["o"] = B.组.map({k: i for i, k in enumerate(序)}); B = B.sort_values(["进法", "o"]).drop(columns="o"); B.to_csv(os.path.join(D, "表_二_两段合起来.csv"), index=False)
# 强位置有多少：每只票每年几次进场
g = df[df.组 == "Gemini主口径"]; print("Gemini 主口径每只票每年进场", round(len(g) / df.票.nunique() / 17, 2))
print(A.to_string(index=False)); print(B.to_string(index=False))
