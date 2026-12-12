# -*- coding: utf-8 -*-
"""盯-11 三句话的数：所有信号（核心 + 半山腰、两种信号）合在一起，按时间分两边比。15 分钟线、k=3、m=4，三档缓冲 × 两种出场全报。"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
M = pd.read_parquet(os.path.join(OUT, "主档带随机_1212.parquet")); M = M[M.粒 == "15m"].copy()
M["t"] = pd.to_datetime(M.t, utc=True); M["年"] = M.t.dt.year
bj = M.t.dt.tz_convert("Asia/Shanghai"); et = M.t.dt.tz_convert("America/New_York")
em = et.dt.hour * 60 + et.dt.minute
M["问1_开盘头半小时"] = em < 600
M["问2_北京7到9点"] = (bj.dt.hour >= 7) & (bj.dt.hour < 9)
M["问3_周末"] = bj.dt.weekday >= 5
rows = []
for 问, 市 in (("问1_开盘头半小时", "ETF"), ("问2_北京7到9点", "币"), ("问3_周末", "币")):
    X = M[(M.名.isin(["BTC", "ETH"])) == (市 == "币")]
    for (缓, 名), g0 in X.groupby(["缓", X.名.where(X.名.isin(["BTC", "ETH"]), "ETF四只")]):
        for 列 in ("RA", "RB"):
            y, n = g0[g0[问]], g0[~g0[问]]
            py = y.groupby("年")[列].mean(); pn = n.groupby("年")[列].mean(); d = (py - pn).dropna()
            rows.append(dict(问=问, 品种=名, 缓冲ATR=缓, 出场="A 区间目标" if 列 == "RA" else "B 1.5R/3R",
                             是_笔数=len(y), 是_胜率=(y[列] > 0).mean() * 100, 是_每笔R=y[列].mean(), 是_不扣成本R=y["毛" + 列[-1]].mean(), 是_比随机=(y[列] - y["随" + 列]).mean(),
                             否_笔数=len(n), 否_胜率=(n[列] > 0).mean() * 100, 否_每笔R=n[列].mean(), 否_不扣成本R=n["毛" + 列[-1]].mean(), 否_比随机=(n[列] - n["随" + 列]).mean(),
                             是减否=y[列].mean() - n[列].mean(), 是更好的年份="%d/%d" % ((d > 0).sum(), len(d))))
pd.DataFrame(rows).round(3).to_csv(os.path.join(OUT, "盯11_三句_1212.csv"), index=False, encoding="utf-8-sig")
# 北京每小时（币，两种合，缓冲 0.1，出场 B）
c = M[M.名.isin(["BTC", "ETH"]) & (M.缓 == 0.1)]
h = c.groupby(bj[c.index].dt.hour).agg(笔数=("RB", "size"), 胜率=("RB", lambda x: (x > 0).mean() * 100), 每笔R=("RB", "mean"), 不扣成本R=("毛B", "mean"), 比随机=("RB", lambda x: (x - c.loc[x.index, "随RB"]).mean())).round(3)
h.index.name = "北京小时"; h.to_csv(os.path.join(OUT, "盯11_币_北京每小时_1212.csv"), encoding="utf-8-sig")
print(pd.DataFrame(rows).round(3)[["问", "品种", "缓冲ATR", "出场", "是_笔数", "是_每笔R", "否_笔数", "否_每笔R", "是减否", "是_不扣成本R", "否_不扣成本R", "是更好的年份"]].to_string())
print(h.to_string())
