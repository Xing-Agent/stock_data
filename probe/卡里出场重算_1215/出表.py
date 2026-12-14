# -*- coding: utf-8 -*-
"""卡出场_单笔.parquet → 表。整笔赚钱占比、每笔平均几倍风险、最长连亏（同一段同一方向，按碰到等待区那天先后排，同一天按票号）、
任意 20 笔里出现连亏 4 笔以上的占比；两段 × 做多做空 × 涨跌横盘（个股周线 30 周线标签，和《1115》同一个）；随机对照同出场办法。"""
import os, sys, numpy as np, pandas as pd
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, f"{ROOT}/probe/工具箱按个股行情_1212"); import 行情标签 as G
行名 = {1: "涨", -1: "跌", 0: "横盘", -9: "数据不够"}
A = pd.read_parquet(os.path.join(HERE, "卡出场_单笔.parquet")); B = pd.read_parquet(os.path.join(HERE, "卡出场_逆势单_单笔.parquet"))
for 段 in ("一", "二"):
    z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段}.npz", allow_pickle=True); RG = G.周线30(z["C"], z["idx"])
    for X in (A, B):
        m = X.段 == 段; X.loc[m, "行情"] = [行名[int(v)] for v in RG[X.t[m].values, X.j[m].values]]
A = A[A.碰到 == 1].copy(); B = B[B.碰到 == 1].copy(); B["方向"] = "逆势多单"


def 连亏(win):
    win = np.asarray(win, bool); n = len(win); best = c = 0; k = hitw = 0
    runs = np.zeros(n, int)
    for i, w in enumerate(win):
        c = 0 if w else c + 1; runs[i] = c; best = max(best, c)
    for s in range(0, n - 19):
        k += 1; cc = 0; h = False
        for v in ~win[s:s + 20]:
            cc = cc + 1 if v else 0
            if cc >= 4: h = True; break
        hitw += h
    return best, (round(hitw / k * 100, 1) if k else np.nan)


def 数(g):
    g = g.dropna(subset=["R"]).sort_values(["碰到日", "j"]); n = len(g)
    if n == 0: return dict(笔数=0)
    r = g.R.to_numpy(); w = r > 0; best, p4 = 连亏(w)
    走 = g.怎么走的.value_counts(normalize=True) * 100
    return dict(笔数=n, 整笔赚钱占比pct=round(w.mean() * 100, 1), 每笔平均R=round(r.mean(), 3), 中位R=round(float(np.median(r)), 2),
                最长连亏=best, 任意20笔里有连亏4笔以上的pct=p4,
                直接止损pct=round(走.get("止损", 0), 1), 平一半后在成本走掉pct=round(走.get("平一半后剩下的在成本走掉", 0), 1),
                平一半后到目标pct=round(走.get("平一半后剩下的到目标", 0) + 走.get("平一半后剩下的到目标（同一天）", 0), 1),
                目标比1点5倍近整笔到目标pct=round(走.get("第一目标比 1.5 倍近，整笔到目标", 0), 1),
                六十天到期pct=round(走.get("60 天到期按收盘", 0) + 走.get("平一半后 60 天到期按收盘", 0), 1),
                随机同距离_赚钱占比pct=round(g.随机赚钱占比.mean() * 100, 1), 随机同距离_平均R=round(g.随机平均R.mean(), 3))


rows = []
X = pd.concat([A, B], ignore_index=True)
for 段 in ("一", "二", "合"):
    g0 = X if 段 == "合" else X[X.段 == 段]
    for 方向 in ("long", "short", "逆势多单"):
        for 强弱 in (("合计", "强", "中", "弱") if 方向 != "逆势多单" else ("合计",)):
            for 行 in ("合计", "涨", "跌", "横盘"):
                g = g0[g0.方向 == 方向]
                if 强弱 != "合计": g = g[g.强弱 == 强弱]
                if 行 != "合计": g = g[g.行情 == 行]
                rows.append(dict(段={"一": "2005–2014", "二": "2015–2021", "合": "2005–2021"}[段], 方向={"long": "做多（等回踩）", "short": "做空（等反抽）", "逆势多单": "下跌行情逆势多单"}[方向],
                                 强弱=强弱, 行情=行, **数(g)))
T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "表_卡出场.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 330); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 300)
print(T[(T.行情 == "合计")].to_string()); print(T[(T.强弱 == "合计") & (T.行情 != "合计")].to_string())
