# -*- coding: utf-8 -*-
"""《876》第 4 条出表：改好的《801》每月检查 vs《653》写法（BP）vs Gemini 第一版（BG）vs 统一数（A），同一批票月比猜错（平方误差）。"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out", "PH")
R = pd.read_parquet(os.path.join(OUT, "每月检查.parquet")); M = pd.read_parquet(os.path.join(HERE, "out", "每月.parquet"))
M["月"] = (M.月.astype("period[M]") + 1).astype(str); M["组"] = np.where(M.类 == "ETF", "ETF", np.where(M.成交额 > 5e7, "大票", "小票"))
R = R.merge(M[["票", "月", "组"]], on=["票", "月"], how="left"); R["组"] = R.组.fillna("小票"); R["段"] = np.where(R.月 < "2015", "2005-2014", "2015-2021")
猜 = {"801原门槛": "猜2.5/4.5", "801挑的门槛": "猜4.0/8.0", "801不检变点": "猜1000000000.0/1000000000.0", "801原门槛不截断": "猜原门槛不截断", "BP_653写法": "BP", "BG_Gemini第一版": "BG", "A_统一数": "A"}
R = R.dropna(subset=list(猜.values()) + ["目标"]); rows = []
for (hb, 段, G), x in pd.concat([R, R.assign(段="2005-2021")]).groupby(["习惯", "段", "组"]):
    e = {k: ((x[c] - x.目标) ** 2).mean() for k, c in 猜.items()}; r = dict(习惯=hb, 段=段, 组=G, 票月=len(x))
    for k in 猜: r[k + "_比BP少猜错pct"] = round((1 - e[k] / e["BP_653写法"]) * 100, 1)
    s = x["状态2.5/4.5"]; r.update(原门槛_刚变占比=s.isin([1, 3]).mean(), 其中只因截断=(s == 3).mean(), 不截断时刚变占比=(x["状态原门槛不截断"] == 1).mean(), 原门槛_不稳占比=(s == 2).mean(), 原门槛_这个月检出占比=x["检出2.5/4.5"].mean(), 挑的门槛_刚变占比=x["状态4.0/8.0"].isin([1, 3]).mean())
    d = x["检出2.5/4.5"].astype(bool)
    if d.sum() >= 30:   # 检出变点的那些票月：砍掉旧历史以后猜得比不砍好吗
        r["检出那些票月_砍了比不砍少猜错pct"] = round((1 - ((x.loc[d, 猜["801原门槛"]] - x.目标[d]) ** 2).mean() / ((x.loc[d, 猜["801不检变点"]] - x.目标[d]) ** 2).mean()) * 100, 1)
    rows.append(r)
T = pd.DataFrame(rows); T.to_csv(os.path.join(OUT, "表_每月检查谁更准.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30); print(T.round(3).to_string())
