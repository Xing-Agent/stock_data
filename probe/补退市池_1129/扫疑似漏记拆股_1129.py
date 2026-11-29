# -*- coding: utf-8 -*-
"""扫新补进来的退市股里「疑似漏记拆股 / 并股」的日子（丁 · 2026-11-29）

大白话：退市库只按 Polygon 的拆股记录折算。Polygon 漏记的拆股，在价格上就是一天跌一半（1 拆 2）或跌到四分之一（1 拆 4），
和真崩盘长得一样。例：HANS（后来的 Monster）2006-07-10 1 拆 4，库里是 203.80 → 46.23；IVGN 2008-05-28 1 拆 2，91.63 → 44.66。
光看价格和成交量分不干净（贝尔斯登 2008-03-14 真跌了 47%、DNDN 2011-08-04 真跌了 67%，也会被这条规则抓到），所以这里只「列出来」，不改数；
后面的重跑另出一版「去掉这些票」的敏感度，看结论动不动。要真改，得数据组用 1 分钟线或 SEC 公告逐条核。
规则：这一天没有拆股记录，收盘 ÷ 前一天收盘 离 1/k 或 k 在 12% 以内（k = 2、3、4、5、8、10）；往下那种前一天收盘 ≥ 5 美元。
只列在新池子里出现过的票。"""
import os, numpy as np, pandas as pd, pyarrow.parquet as pq
H = os.path.dirname(os.path.abspath(__file__))
meta = pd.read_parquet(os.path.join(H, "面板元数据_补退市_1129.parquet"))
mk = pd.read_parquet(os.path.join(H, "流动性池掩膜2004补退市_中_1129.parquet"))
inpool = set(mk.columns[mk.any().to_numpy()])
new = [s for s in meta.index[meta.来源 == "退市库1121"] if s in inpool]
pf = pq.ParquetFile(os.path.join(H, "面板_补退市_1129.parquet"))
C = pf.read(columns=[f"('close', '{s}')" for s in new]).to_pandas(); C.columns = new
C.index = pd.DatetimeIndex(pf.read(columns=["date"]).column(0).to_pandas())
r = C / C.shift(1); out = []
for k in (2, 3, 4, 5, 8, 10):
    for 向, m in (("像漏记拆股(跌)", ((r * k - 1).abs() <= 0.12) & (C.shift(1) >= 5)), ("像漏记并股(涨)", (r / k - 1).abs() <= 0.12)):
        for s in m.columns[m.any().to_numpy()]:
            for d in m.index[m[s].to_numpy()]:
                out.append({"代码": s, "日期": d.date(), "方向": 向, "像几比一": k, "收盘比前一天": round(float(r.at[d, s]), 3),
                            "前一天收盘": round(float(C[s].shift(1).at[d]), 2), "当天收盘": round(float(C.at[d, s]), 2),
                            "在不在新池子的日子里": bool(mk[s].reindex([d]).fillna(False).iloc[0]) if d in mk.index else False})
o = pd.DataFrame(out).sort_values(["代码", "日期"])
o.to_csv(os.path.join(H, "疑似漏记拆股并股_新补进来的票_1129.csv"), index=False, encoding="utf-8-sig")
print(len(o), "天", o.代码.nunique(), "只（新池子里出现过的新补票共", len(new), "只）")
print(o.方向.value_counts().to_dict())
