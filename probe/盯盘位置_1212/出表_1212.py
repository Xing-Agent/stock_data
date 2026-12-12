# -*- coding: utf-8 -*-
"""盯-10、盯-11 出表（预备-盯盘，2026-12-12）。读 out/主档带随机_1212.parquet 和 out/逐笔_*.parquet。"""
import os, glob, json
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
M = pd.read_parquet(os.path.join(OUT, "主档带随机_1212.parquet"))
M["市"] = np.where(M.名.isin(["BTC", "ETH"]), M.名, "ETF")
M["t"] = pd.to_datetime(M.t, utc=True)
M["年"] = M.t.dt.year


def 汇(g, 列="RA"):
    x = g[列]
    s = np.sort(x.values)[::-1]
    return pd.Series(dict(
        笔数=len(g), 胜率=(x > 0).mean() * 100, 每笔R=x.mean(), 中位R=x.median(),
        去掉最好5笔R=s[5:].mean() if len(s) > 10 else np.nan,
        不扣成本R=g["毛" + 列[-1]].mean(), 每笔赚pct=g["赚" + 列[-1]].mean(),
        随机R=g["随" + 列].mean(), 比随机R=(x - g["随" + 列]).mean(),
        随机胜率=g["随胜" + 列[-1]].mean() * 100,
        风险占价pct=g.风险占价.median() * 100,
        平半后打回pct=(g["吐" + 列[-1]].sum() / max(g["平半" + 列[-1]].sum(), 1)) * 100,
    ))


def 年同向(g, 列="RA"):
    """核心 − 半山腰 的每笔 R，按年算，几年是正的。"""
    p = g.groupby(["年", "组"])[列].mean().unstack()
    if "核心" not in p or "半山腰" not in p: return ""
    d = (p["核心"] - p["半山腰"]).dropna()
    return "%d/%d" % ((d > 0).sum(), len(d))


rows = []
for (市, 粒, 缓, 种, 组), g in M.groupby(["市", "粒", "缓", "种", "组"]):
    for 列 in ("RA", "RB"):
        r = 汇(g, 列); r = r.to_dict()
        r.update(市=市, 粒=粒, 缓=缓, 种=种, 组=组, 出场="A 区间目标" if 列 == "RA" else "B 1.5R/3R")
        rows.append(r)
T = pd.DataFrame(rows)
yy = []
for (市, 粒, 缓, 种), g in M.groupby(["市", "粒", "缓", "种"]):
    for 列 in ("RA", "RB"):
        yy.append(dict(市=市, 粒=粒, 缓=缓, 种=种, 出场="A 区间目标" if 列 == "RA" else "B 1.5R/3R", 核心好过半山腰的年份=年同向(g, 列)))
T = T.merge(pd.DataFrame(yy), on=["市", "粒", "缓", "种", "出场"])
cols = ["市", "粒", "缓", "种", "出场", "组", "笔数", "胜率", "每笔R", "中位R", "去掉最好5笔R", "不扣成本R", "每笔赚pct", "随机R", "比随机R", "随机胜率", "风险占价pct", "平半后打回pct", "核心好过半山腰的年份"]
T[cols].round(3).to_csv(os.path.join(OUT, "盯10_总表_1212.csv"), index=False, encoding="utf-8-sig")

# ---- 相邻档：k（区间高度）、m（站稳根数）----
A = pd.concat([pd.read_parquet(f) for f in glob.glob(os.path.join(OUT, "逐笔_*_1212.parquet"))])
A["市"] = np.where(A.名.isin(["BTC", "ETH"]), A.名, "ETF")
A = A[~((A.种 == "假突破") & (A.m != 4))]
kk = A[A.组 == "核心"].groupby(["市", "粒", "缓", "种", "k", "m"]).agg(笔数=("RA", "size"), 胜率=("RA", lambda x: (x > 0).mean() * 100), 每笔RA=("RA", "mean"), 中位RA=("RA", "median"), 每笔RB=("RB", "mean"), 不扣成本RA=("毛A", "mean")).round(3).reset_index()
kk.to_csv(os.path.join(OUT, "盯10_相邻档_核心_1212.csv"), index=False, encoding="utf-8-sig")

# ---- 盯-11 时间 ----
def 美股段(t):
    et = t.tz_convert("America/New_York"); m = et.hour * 60 + et.minute
    return np.select([m < 600, m < 690, m < 900], ["1 开盘头30分钟(09:30-10:00)", "2 10:00-11:30", "3 午盘 11:30-15:00"], "4 最后一小时 15:00-16:00")


def 币标(t):
    bj = t.tz_convert("Asia/Shanghai"); et = t.tz_convert("America/New_York")
    em = et.hour * 60 + et.minute; 工作日 = et.weekday < 5
    周末 = bj.weekday >= 5
    return pd.DataFrame(dict(
        北京小时=bj.hour, 周末=周末,
        早上7到9点=(bj.hour >= 7) & (bj.hour < 9),
        美股盘前=工作日 & (em >= 240) & (em < 570),
        美股开盘头半小时=工作日 & (em >= 570) & (em < 600)))


# 进场时刻 = 信号那根收完的时刻；分组按信号那根「开始」的时刻（15 分钟线）。
M15 = M[(M.粒 == "15m")]
e = M15[M15.市 == "ETF"].copy()
e["段"] = 美股段(pd.DatetimeIndex(e.t))
t11 = []
for (缓, 种, 组, 段), g in e.groupby(["缓", "种", "组", "段"]):
    for 列 in ("RA", "RB"):
        r = 汇(g, 列).to_dict(); r.update(市="ETF", 缓=缓, 种=种, 组=组, 段=段, 出场=列)
        r["每年R"] = json.dumps({int(y): round(v, 2) for y, v in g.groupby("年")[列].mean().items()})
        t11.append(r)
c = M15[M15.市 != "ETF"].copy()
c = pd.concat([c.reset_index(drop=True), 币标(pd.DatetimeIndex(c.t)).reset_index(drop=True)], axis=1)
for 标 in ["早上7到9点", "美股盘前", "美股开盘头半小时", "周末"]:
    for (缓, 种, 组, v), g in c.groupby(["缓", "种", "组", 标]):
        for 列 in ("RA", "RB"):
            r = 汇(g, 列).to_dict(); r.update(市="币", 缓=缓, 种=种, 组=组, 段="%s=%s" % (标, "是" if v else "否"), 出场=列)
            r["每年R"] = json.dumps({int(y): round(vv, 2) for y, vv in g.groupby("年")[列].mean().items()})
            t11.append(r)
for (缓, 种, 组, h), g in c.groupby(["缓", "种", "组", "北京小时"]):
    for 列 in ("RA", "RB"):
        r = 汇(g, 列).to_dict(); r.update(市="币", 缓=缓, 种=种, 组=组, 段="北京%02d点" % h, 出场=列); t11.append(r)
pd.DataFrame(t11).round(3).to_csv(os.path.join(OUT, "盯11_时间_1212.csv"), index=False, encoding="utf-8-sig")
print("ok")
