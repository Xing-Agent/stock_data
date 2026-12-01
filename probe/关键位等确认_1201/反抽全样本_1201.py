# -*- coding: utf-8 -*-
"""《894》第 1 件第 ② 样 / 《807》第 4 条：反抽改用全样本数（不只数事后跌成熊市的大顶）。
用法：python3 反抽全样本_1201.py ETF|股05|股15
事件（每个高点最多一次）：
  高点 P = 过去 252 天最高收盘；某天收盘第一次跌到 50 日线下方（前一天还在上方），且此时离 P 回撤 8%~15%（另报 5%~8% 和 15%~25% 两档当相邻）。
  同一个 P 只算第一次；P 被刷新以后才能再起新事件。
第一段：之后要先有一天收盘离开 50 日线 1 倍 ATR 以上（真的「走下去」），60 天内没离开的记「没走远」。
反抽（一次测试）：离开以后 60 天内第一天 最高价 ≥ 50 日线 − 1×ATR，或 最高价 ≥ 第一段最低 + （P − 第一段最低）的一半。60 天内没碰到的记「没反抽直接走」。
测试之后 20 天：连续 2 天收在 50 日线上方 = 过去了；否则又跌破第一段最低 = 没过去·破新低；都没有 = 没过去·悬着。
之后怎么走（从测试那天收盘算；「没反抽」的从离开那天算）：20 / 60 / 120 天涨跌、250 天内离 P 最深跌了多少（≥ 20% 记「跌成熊市」）、250 天内有没有创新高。
  看不满（超过 2021-12-31 或面板末尾）的那几项记空，不进平均。
个股：跌破那天在流动性池（中档）里才算；剔留出池、剔《875》那 5 只那几段、剔一天收盘涨 ≥ 1.8 倍的那几只（整只票的那次事件）。
"""
import os, sys, io, json
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
sys.path.insert(0, HERE); import 核心_1201 as H
宇 = sys.argv[1]


@njit(cache=False)
def 扫(h, l, c, atr, lo_dd, hi_dd, 始, 末):
    n = len(c); res = np.full((n // 20 + 10, 16), np.nan); q = 0
    ma = np.full(n, np.nan)
    for i in range(49, n):
        s = 0.0; ok = True
        for p in range(i - 49, i + 1):
            if not np.isfinite(c[p]): ok = False; break
            s += c[p]
        if ok: ma[i] = s / 50
    usedP = -1
    for t in range(252, 末 + 1):
        if t < 始 or not (np.isfinite(c[t]) and np.isfinite(ma[t]) and np.isfinite(ma[t - 1]) and np.isfinite(c[t - 1]) and np.isfinite(atr[t])): continue
        if not (c[t] < ma[t] and c[t - 1] >= ma[t - 1]): continue
        P = -np.inf; pi = -1
        for p in range(t - 251, t + 1):
            if np.isfinite(c[p]) and c[p] >= P: P = c[p]; pi = p
        if pi == usedP: continue
        dd = 1 - c[t] / P
        if not (lo_dd <= dd <= hi_dd): continue
        usedP = pi
        # 第一段：先离开
        lv = -1
        for p in range(t, min(t + 60, 末) + 1):
            if np.isfinite(c[p]) and np.isfinite(ma[p]) and np.isfinite(atr[p]) and c[p] < ma[p] - atr[p]: lv = p; break
        状态 = 0.0; τ = -1; L = np.inf
        for p in range(pi, (lv if lv >= 0 else t) + 1):
            if np.isfinite(l[p]) and l[p] < L: L = l[p]
        if lv < 0:
            状态 = 0.0   # 没走远
        else:
            for p in range(lv + 1, min(lv + 60, 末) + 1):
                if not np.isfinite(h[p]): continue
                if (np.isfinite(ma[p]) and np.isfinite(atr[p]) and h[p] >= ma[p] - atr[p]) or h[p] >= L + 0.5 * (P - L): τ = p; break
                if l[p] < L: L = l[p]
            if τ < 0: 状态 = 1.0   # 没反抽直接走
            else:
                状态 = 4.0   # 没过去·悬着
                up = 0; 定 = min(τ + 20, 末)
                for p in range(τ + 1, min(τ + 20, 末) + 1):
                    if not np.isfinite(c[p]): continue
                    if np.isfinite(ma[p]) and c[p] > ma[p]: up += 1
                    else: up = 0
                    if up >= 2: 状态 = 2.0; 定 = p; break           # 过去了
                    if np.isfinite(l[p]) and l[p] < L: 状态 = 3.0; 定 = p; break   # 没过去·破新低
        b0 = τ if τ >= 0 else (lv if lv >= 0 else t)
        if τ < 0: 定 = -1
        res[q, 0] = t; res[q, 1] = pi; res[q, 2] = dd; res[q, 3] = 状态; res[q, 4] = lv; res[q, 5] = τ; res[q, 6] = b0
        for k, dd_ in enumerate((20, 60, 120)):
            if b0 + dd_ <= 末 and np.isfinite(c[b0 + dd_]): res[q, 7 + k] = c[b0 + dd_] / c[b0] - 1
        if b0 + 250 <= 末:
            mn = np.inf; nh = 0.0
            for p in range(b0, b0 + 251):
                if np.isfinite(l[p]) and l[p] < mn: mn = l[p]
                if np.isfinite(c[p]) and c[p] > P: nh = 1.0
            res[q, 10] = 1 - mn / P; res[q, 11] = nh
        res[q, 12] = (P - L) / P   # 第一段跌了多少
        if τ >= 0:
            res[q, 13] = 定
            for k, dd_ in enumerate((60, 120)):
                if 定 + dd_ <= 末 and np.isfinite(c[定 + dd_]) and np.isfinite(c[定]): res[q, 14 + k] = c[定 + dd_] / c[定] - 1
        q += 1
    return res[:q]


def 票们():
    src = open(os.path.join(HERE, "跑_1201.py"), encoding="utf-8").read().split("剔875 = {")[0]
    g = {"__name__": "x", "__file__": os.path.join(HERE, "跑_1201.py"), "sys": sys}
    sys.argv = [sys.argv[0], 宇]; exec(compile(src, "跑_1201.py", "exec"), g)
    return g["票们"]()


剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}
起 = {"ETF": "2004-01-01", "股05": "2005-01-01", "股15": "2015-01-01"}[宇]
rows = []
for s, idx, o, h, l, c, v, mk, cj in 票们():
    if not np.isfinite(c).any(): continue
    atr, _, _, _ = H.指标(h, l, c, v); 始 = int(idx.searchsorted(pd.Timestamp(起))); 末 = int(np.flatnonzero(np.isfinite(c)).max())
    for 档, (a, b) in (("8~15%", (0.08, 0.15)), ("5~8%", (0.05, 0.08)), ("15~25%", (0.15, 0.25))):
        r = 扫(h, l, c, atr, a, b, 始, 末)
        if not len(r): continue
        t = r[:, 0].astype(int)
        if mk is not None:
            ok = mk[t] & ((cj[np.minimum(len(c) - 1, t + 400)] - cj[np.maximum(0, t - 252)]) == 0)
            if s in 剔875: ok &= idx[t] > pd.Timestamp(剔875[s])
            r = r[ok]; t = t[ok]
        if not len(r): continue
        d = pd.DataFrame(r, columns=["t", "pi", "回撤", "状态", "lv", "τ", "b0", "后20", "后60", "后120", "250天内最深", "250天内创新高", "第一段跌幅", "定日", "判定后60", "判定后120"])
        d["票"] = s; d["档"] = 档; d["日"] = idx[t]; d["高点日"] = idx[d.pi.astype(int)]
        d["测试日"] = [idx[int(x)] if x >= 0 else pd.NaT for x in d.τ]
        rows.append(d)
D = pd.concat(rows, ignore_index=True)
D["状态名"] = D.状态.map({0: "没走远", 1: "没反抽直接走", 2: "反抽·过去了", 3: "反抽·没过去·破新低", 4: "反抽·没过去·悬着"})
D = D[D.日 <= "2021-12-31"]
D.to_parquet(os.path.join(OUT, f"反抽全样本_{宇}.parquet"))
D["段"] = np.where(D.日.dt.year <= 2014, "2005-2014", "2015-2021")
if 宇 == "ETF": D = D[D.日.dt.year >= 2005]
def 汇(x):
    return pd.Series(dict(次数=len(x), 后20中位pct=round(x.后20.median() * 100, 1), 后60中位pct=round(x.后60.median() * 100, 1), 后120中位pct=round(x.后120.median() * 100, 1),
                          后60为正pct=round((x.后60.dropna() > 0).mean() * 100, 1) if x.后60.notna().any() else None,
                          判定后60中位pct=round(x.判定后60.median() * 100, 1), 判定后120中位pct=round(x.判定后120.median() * 100, 1),
                          判定后60为正pct=round((x.判定后60.dropna() > 0).mean() * 100, 1) if x.判定后60.notna().any() else None,
                          跌成熊市pct=round((x["250天内最深"].dropna() >= 0.20).mean() * 100, 1) if x["250天内最深"].notna().any() else None,
                          一年内创新高pct=round(x["250天内创新高"].dropna().mean() * 100, 1) if x["250天内创新高"].notna().any() else None, 看满一年的=int(x["250天内最深"].notna().sum())))
T = D.groupby(["档", "段", "状态名"]).apply(汇).reset_index()
T.to_csv(os.path.join(OUT, f"反抽全样本表_{宇}.csv"), index=False, encoding="utf-8-sig")
# 「先反抽一大截」那句的两种数法：全部事件里有反抽的占比 vs 只看后来跌成熊市的
K = []
for (档, 段), x in D.groupby(["档", "段"]):
    有 = x.状态.isin([2, 3, 4]); 熊 = x["250天内最深"] >= 0.20; 看满 = x["250天内最深"].notna()
    K.append(dict(档=档, 段=段, 事件=len(x), 有反抽pct=round(有.mean() * 100, 1),
                  后来跌成熊市的=int((熊 & 看满).sum()), 其中先有反抽pct=round(有[熊 & 看满].mean() * 100, 1) if (熊 & 看满).any() else None,
                  没跌成熊市的=int((~熊 & 看满).sum()), 其中先有反抽pct_没成熊=round(有[~熊 & 看满].mean() * 100, 1) if (~熊 & 看满).any() else None,
                  反抽里过去了pct=round((x.状态 == 2)[有].mean() * 100, 1) if 有.any() else None))
K = pd.DataFrame(K); K.to_csv(os.path.join(OUT, f"反抽全样本_先反抽占比_{宇}.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); print(K.to_string(index=False)); print(T[T.档 == "8~15%"].to_string(index=False)); print("DONE")
