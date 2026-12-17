# -*- coding: utf-8 -*-
"""《1245》A 股：同一条趋势策略拿 5 / 10 / 20 / 60 / 120 天，各是什么结果（预备-A股港股，2026-12-17）

起因：Lin 12-17 16:07 的判断「A 股趋势好使但走不长」，主-策略 20:30 派的第一轮。
趋势策略 = 《1244》同一批单子：箱体突破后等回踩进场，只做强弱前两成（另报不限强弱的全部突破，看样本大的时候是不是一样）。
进场和 A 股规矩和《1244》完全一样（T+1、一字涨停买不进、一字跌停卖不出顺延、停牌拿着、印花税按日期、佣金+滑点单边 0.125%）。
三种出场，拿 N 天（N = 5、10、20、60、120 个交易日，从成交第二天起数）：
  甲 纯拿 N 天：第 N 天收盘走，中间不管。
  乙 带止损拿 N 天：止损 = 成交那天最低 − 0.5 ATR，碰到就走；没碰到第 N 天收盘走。
  丙 默认出场、最多拿 N 天：1.5 倍风险平一半、剩下挪到成本，最多 N 天（N=120 就是《1244》的默认）。
随机对照：每一笔，同一天在池子里随机换一只票按收盘进，同样纯拿 N 天，每笔抽 20 次取平均。
分组：三段（2005–2014 / 2015–2024 / 2025–今天）× 大盘开关开/关 × 这只票自己在涨/横/跌（信号那天：收盘在 200 日线上且 200 日线比 20 天前高 = 涨；在下且线向下 = 跌；其余 = 横）。
只报每笔的成绩（平均、中位、胜率、利润因子），不过账户，这样拿 5 天和拿 120 天能直接比。
"""
import os
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out_1245"); os.makedirs(OUT, exist_ok=True)
z = np.load(os.path.join(HERE, "数_A.npz"), allow_pickle=True)
O, H, L, C, ATR = (z[k] for k in ("O", "H", "L", "C", "ATR"))
一字涨, 一字跌, 收涨停, M = z["一字涨"], z["一字跌"], z["收涨停"], z["M"]
idx = pd.DatetimeIndex(z["idx"].astype("datetime64[D]")); nd, ns = C.shape
ev = pd.read_parquet(os.path.join(HERE, "突破_A.parquet"))
NS = (5, 10, 20, 60, 120); BUF = 0.5; FEE = 0.00125
def 印花(dt):
    if dt < pd.Timestamp("2007-05-30"): return 0.001, 0.001
    if dt < pd.Timestamp("2008-04-24"): return 0.003, 0.003
    if dt < pd.Timestamp("2008-09-19"): return 0.001, 0.001
    if dt < pd.Timestamp("2023-08-28"): return 0.0, 0.001
    return 0.0, 0.0005
税买 = np.array([印花(d)[0] for d in idx]); 税卖 = np.array([印花(d)[1] for d in idx])

# 每只票自己的行情（信号那天）
Cdf = pd.DataFrame(C).ffill(limit=20); ma = Cdf.rolling(200, min_periods=180).mean()
涨 = ((Cdf > ma) & (ma > ma.shift(20))).to_numpy(); 跌 = ((Cdf < ma) & (ma < ma.shift(20))).to_numpy()
del Cdf, ma


@njit(cache=True)
def 进场(O, L, C, 一字涨, 收涨停, j, t, lim):
    nd = C.shape[0]
    if lim < 0:
        if 一字涨[t, j]: return -1, 0.0
        if 收涨停[t, j]: return t, C[t, j] * 1.0025
        return t, C[t, j]
    cnt = 0; d = t + 1
    while d < nd and cnt < 20:
        if not np.isnan(C[d, j]):
            cnt += 1
            if L[d, j] <= lim:
                return d, (min(O[d, j], lim) if not np.isnan(O[d, j]) else lim)
        d += 1
    return -1, 0.0


@njit(cache=True)
def 走(O, H, L, C, 一字跌, j, k, E, S, N, 模式):
    """模式 0 纯拿；1 带止损；2 默认出场。返回 (按份额加权的出场均价, 最后出场日)。"""
    nd = C.shape[0]; risk = E - S; tgt = E + 1.5 * risk; st = S; half = False; got = 0.0; left = 1.0
    n = 0; d = k + 1; last = k; 欠 = False      # 欠 = 该走了但一字跌停卖不出
    while d < nd:
        if np.isnan(C[d, j]): d += 1; continue
        n += 1; last = d
        if 欠:
            if not 一字跌[d, j]: return got + left * O[d, j], d
            d += 1; continue
        if 模式 >= 1 and L[d, j] <= st:
            if 一字跌[d, j]: 欠 = True; d += 1; continue
            fp = min(O[d, j], st); return got + left * fp, d
        if 模式 == 2 and (not half) and H[d, j] >= tgt:
            got += 0.5 * max(O[d, j], tgt); left = 0.5; half = True; st = E
        if n >= N:
            if 一字跌[d, j]: 欠 = True; d += 1; continue
            return got + left * C[d, j], d
        d += 1
    return got + left * C[last, j], last


@njit(cache=True)
def 随机拿(C, 一字跌, cand, k, N):
    """cand：当天池子里能买的票；随机一只按收盘进、纯拿 N 天，返回毛收益。"""
    j = cand[np.random.randint(cand.shape[0])]; E = C[k, j]
    n = 0; d = k + 1; last = k; 欠 = False
    while d < C.shape[0]:
        if np.isnan(C[d, j]): d += 1; continue
        n += 1; last = d
        if 欠 and not 一字跌[d, j]: return C[d, j] / E - 1.0, d
        if n >= N and not 一字跌[d, j]: return C[d, j] / E - 1.0, d
        if n >= N: 欠 = True
        d += 1
    return C[last, j] / E - 1.0, last


np.random.seed(1245)
段们 = [("2005–2014", "2005-01-04", "2014-12-31"), ("2015–2024", "2015-01-05", "2024-12-31"), ("2025–今天", "2025-01-02", "2026-12-16")]
def 段of(t):
    for 名, a, b in 段们:
        if idx[t] >= pd.Timestamp(a) and idx[t] <= pd.Timestamp(b): return 名
    return None

cand_cache = {}
def cand(k):
    if k not in cand_cache:
        cand_cache[k] = np.flatnonzero(M[k] & np.isfinite(C[k]) & ~收涨停[k] & ~一字涨[k]).astype(np.int64)
    return cand_cache[k]

rows = []
for r in ev.itertuples():
    seg = 段of(r.t)
    if seg is None: continue
    lim = r.线 - r.合深度 * r.A if np.isfinite(r.合深度) else -1.0
    k, E = 进场(O, L, C, 一字涨, 收涨停, int(r.j), int(r.t), float(lim))
    if k < 0: continue
    S = L[k, r.j] - BUF * ATR[k, r.j]
    if not (E - S > 0): continue
    行情 = "涨" if 涨[r.t, r.j] else ("跌" if 跌[r.t, r.j] else "横")
    cs = cand(k)
    for N in NS:
        for 模式, 名 in ((0, "甲 纯拿"), (1, "乙 带止损"), (2, "丙 默认出场")):
            px, dx = 走(O, H, L, C, 一字跌, int(r.j), int(k), float(E), float(S), N, 模式)
            ret = px / E * (1 - FEE - 税卖[dx]) / (1 + FEE + 税买[k]) - 1
            rows.append((seg, bool(r.强_老 <= 0.2), bool(r.灯), 行情, N, 名, ret, idx[k].year))
        if len(cs):
            rr = [随机拿(C, 一字跌, cs, int(k), N) for _ in range(20)]
            ret = np.mean([a / 1 * 1 for a, _ in rr]); dx = rr[0][1]
            ret = (1 + ret) * (1 - FEE - 税卖[dx]) / (1 + FEE + 税买[k]) - 1
            rows.append((seg, bool(r.强_老 <= 0.2), bool(r.灯), 行情, N, "随机 纯拿", ret, idx[k].year))
df = pd.DataFrame(rows, columns=["段", "强弱前两成", "大盘开关开", "个股行情", "拿几天", "出场", "每笔", "年"])
df.to_parquet(os.path.join(OUT, "每笔_拿几天.parquet"))

def 汇(g):
    p = g.每笔; w = p[p > 0].sum(); l_ = -p[p < 0].sum()
    return pd.Series(dict(笔数=len(p), 平均每笔pct=round(p.mean() * 100, 2), 中位pct=round(p.median() * 100, 2), 胜率pct=round((p > 0).mean() * 100, 1),
                          利润因子=round(w / l_, 2) if l_ > 0 else np.nan))
keys = ["段", "拿几天", "出场"]
for 名, sub in (("强弱前两成_全部", df[df.强弱前两成]), ("强弱前两成_大盘开关开", df[df.强弱前两成 & df.大盘开关开]), ("全部突破_全部", df)):
    t = sub.groupby(keys).apply(汇).reset_index()
    t.to_csv(os.path.join(OUT, f"表_{名}.csv"), index=False, encoding="utf-8-sig")
t = df[df.强弱前两成].groupby(["段", "个股行情", "拿几天", "出场"]).apply(汇).reset_index()
t.to_csv(os.path.join(OUT, "表_强弱前两成_按个股行情.csv"), index=False, encoding="utf-8-sig")
t = df[df.强弱前两成 & (df.出场 != "随机 纯拿")].groupby(["年", "拿几天", "出场"]).apply(汇).reset_index()
t.to_csv(os.path.join(OUT, "表_强弱前两成_逐年.csv"), index=False, encoding="utf-8-sig")
print("ALL DONE", len(df), flush=True)
