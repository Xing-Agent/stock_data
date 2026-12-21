# -*- coding: utf-8 -*-
"""《1247》第二轮：照 Gemini 追问的回答（对话「A股短期反转因子回测与优化解析」），不用趋势开关，改用「超跌 / 恐慌」状态开仓，加波动目标仓位、剔小票、每个行业最多 2 只、成本加压（预备-A股港股，2026-12-21）

Gemini 默认（能做的全照做；做不了的写明）：
  池子：沪深主板+创业板+科创板，剔 ST、上市不满一年、20 日日均成交额 < 5,000 万、当天一字跌停、当天收盘跌停。
  排雷：收盘 > 120 日线。（「最新财报归母净利润 > 0 且扣非 > 0」——没有财报数据，这一条没做。）
  排序：过去 20 天涨跌幅，从跌得最多的排，取前 10%；再要求 5 日均量 / 20 日均量 < 0.85（缩量）；
        （「过去 20 日换手率全市场前 10% 的剔掉」——没有流通股本，这一条没做。）按跌幅取最终的票。
  持仓：拿 10 个交易日；资金分 2 份，每 5 天轮换其中 1 份，每份 10 只（合计 20 只）。
  仓位：按波动倒数配（权重 ∝ 收盘 / ATR），单只不超过总资金 8%（= 一份的 16%）。
  大盘开关：沪深 300 收盘 > 200 日线才开新单；当天全市场收盘跌停 > 50 家或中证 1000 单日跌 > 3.5%，之后 3 天不开新单。
  止损：收盘跌破「进场价 − 3 倍 ATR」，第二天开盘走（一字跌停顺延）；满 10 天收盘走。
  （我们的 ATR 是 14 日的，Gemini 说 20 日，差别很小，照用。）
A 股规矩和成本同《1244》：一字涨停买不进、一字跌停卖不出顺延、停牌照拿、T+1、佣金+滑点单边 0.125%、印花税按日期。
对照：同样的池子、排雷和大盘开关，但不按跌幅排、随机挑同样多只、等权、同样止损和拿法，跑 20 次。
"""
import os, sys, json
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out_1247"); os.makedirs(OUT, exist_ok=True)
z = np.load(os.path.join(HERE, "数_A.npz"), allow_pickle=True); zv = np.load(os.path.join(HERE, "量_A.npz"))
O, C, ATR = z["O"], z["C"], z["ATR"]; 一字涨, 一字跌, M = z["一字涨"], z["一字跌"], z["M"]; 灯 = z["灯"]; hs = z["hs300"]
VOL, 收跌停, z1000 = zv["VOL"], zv["收跌停"], zv["中证1000日跌"]
idx = pd.DatetimeIndex(z["idx"].astype("datetime64[D]")); nd, ns = C.shape
FEE = 0.00125
def 印花(dt):
    if dt < pd.Timestamp("2007-05-30"): return 0.001, 0.001
    if dt < pd.Timestamp("2008-04-24"): return 0.003, 0.003
    if dt < pd.Timestamp("2008-09-19"): return 0.001, 0.001
    if dt < pd.Timestamp("2023-08-28"): return 0.0, 0.001
    return 0.0, 0.0005
税买 = np.array([印花(d)[0] for d in idx]); 税卖 = np.array([印花(d)[1] for d in idx])

Cdf = pd.DataFrame(C).ffill(limit=20)
ret20 = (Cdf / Cdf.shift(20) - 1).to_numpy(np.float32)
ma120 = Cdf.rolling(120, min_periods=100).mean().to_numpy(np.float32)
Vdf = pd.DataFrame(VOL)
缩量比 = (Vdf.rolling(5, min_periods=4).mean() / Vdf.rolling(20, min_periods=15).mean()).to_numpy(np.float32)
del Cdf, Vdf
lst = pd.read_csv("/home/claude/stock_data/market_cn_1213/a_list.csv", dtype=str, encoding="utf-8-sig").set_index("ts_code")
行业 = lst.reindex(z["syms"]).industry.fillna("未知").to_numpy()
hsS = pd.Series(hs); 开关_200 = (hsS > hsS.rolling(200).mean()).to_numpy()
跌停家数 = 收跌停.sum(axis=1)
坏天 = (跌停家数 > 50) | (np.nan_to_num(z1000) < -0.035)
停3天 = np.zeros(nd, bool)
for d in np.flatnonzero(坏天): 停3天[d:d + 4] = True          # 当天 + 之后 3 天不开新单


@njit(cache=True)
def 跑(O, C, ATR, 一字涨, 一字跌, PICK, W, d0, d1, K, Hh, m, fee, 税买, 税卖):
    nd = C.shape[0]; N = PICK.shape[1]; P = (Hh + K - 1) // K
    eq = np.full(nd, np.nan); cash = np.full(P, 1.0 / P)
    pj = np.full((P, N), -1, np.int64); psh = np.zeros((P, N)); ppx = np.zeros((P, N)); pst = np.zeros((P, N)); pflag = np.zeros((P, N), np.bool_)
    held = np.zeros(P, np.int64); busy = np.zeros(P, np.bool_); turn = 0; ntr = 0; nstop = 0
    for d in range(d0, d1 + 1):
        # 1) 卖：昨天收盘破止损的、到期顺延的，今天开盘走
        for p in range(P):
            if not busy[p]: continue
            held[p] += 1
            for u in range(N):
                j = pj[p, u]
                if j < 0 or not pflag[p, u]: continue
                if np.isnan(C[d, j]) or 一字跌[d, j] or np.isnan(O[d, j]): continue
                cash[p] += psh[p, u] * O[d, j] * (1 - fee - 税卖[d]); pj[p, u] = -1; pflag[p, u] = False
        # 2) 买：轮到的那一份，信号日 = 昨天
        s = d - 1
        if (d - d0) % K == 0 and s >= 0:
            p = turn % P; turn += 1
            if not busy[p]:
                bud = cash[p]; got = False
                for u in range(N):
                    j = PICK[s, u]
                    if j < 0 or np.isnan(O[d, j]) or 一字涨[d, j] or not (ATR[s, j] > 0): continue
                    a = bud * W[s, u]; px = O[d, j]; sh = a / (px * (1 + fee + 税买[d]))
                    cash[p] -= a; pj[p, u] = j; psh[p, u] = sh; ppx[p, u] = px; pst[p, u] = px - m * ATR[s, j]; pflag[p, u] = False
                    got = True; ntr += 1
                if got: busy[p] = True; held[p] = 0
        # 3) 收盘：到期的收盘走；破止损的记下明天开盘走
        for p in range(P):
            if not busy[p]: continue
            left = 0
            for u in range(N):
                j = pj[p, u]
                if j < 0: continue
                if held[p] >= 1 and not np.isnan(C[d, j]) and not pflag[p, u]:
                    if held[p] >= Hh:
                        if 一字跌[d, j]: pflag[p, u] = True
                        else:
                            cash[p] += psh[p, u] * C[d, j] * (1 - fee - 税卖[d]); pj[p, u] = -1; continue
                    elif m > 0 and C[d, j] < pst[p, u]:
                        pflag[p, u] = True; nstop += 1
                left += 1
            if left == 0: busy[p] = False
        v = 0.0
        for p in range(P):
            v += cash[p]
            for u in range(N):
                j = pj[p, u]
                if j < 0: continue
                if not np.isnan(C[d, j]): ppx[p, u] = C[d, j]
                v += psh[p, u] * ppx[p, u]
        eq[d] = v
    return eq, ntr, nstop


def 选(可, N, 排, 缩量=True, 前pct=10, 权="波动", rng=None, 行业上限=0, 缩放=None):
    PICK = np.full((nd, N), -1, np.int64); W = np.zeros((nd, N))
    for s in range(nd):
        c = np.flatnonzero(可[s])
        if len(c) == 0: continue
        if rng is not None:
            k = rng.choice(c, size=min(N, len(c)), replace=False)
        else:
            sc = 排[s, c]; c = c[np.argsort(sc, kind="stable")]
            c = c[:max(1, int(np.ceil(len(c) * 前pct / 100)))]
            if 缩量:
                r = 缩量比[s, c]; c = c[np.isfinite(r) & (r < 0.85)]
            if 行业上限 > 0:
                kk = []; cnt = {}
                for j in c:
                    g = 行业[j]; n_ = cnt.get(g, 0)
                    if n_ >= 行业上限: continue
                    cnt[g] = n_ + 1; kk.append(j)
                    if len(kk) >= N: break
                k = np.array(kk, np.int64)
            else:
                k = c[:N]
        if len(k) == 0: continue
        PICK[s, :len(k)] = k
        if 权 == "波动":
            w = C[s, k] / ATR[s, k]; w = np.where(np.isfinite(w) & (w > 0), w, 0)
            if w.sum() <= 0: w = np.ones(len(k))
            w = w / w.sum()
            for _ in range(3):
                w = np.minimum(w, 0.16); w = w / w.sum()
            W[s, :len(k)] = w * len(k) / N            # 没挑满 N 只时，剩下的钱留现金（不加杠杆凑满）
        else:
            W[s, :len(k)] = 1.0 / N
        if 缩放 is not None: W[s] *= 缩放[s]
    return PICK, W


def 量(eq, d0, d1):
    s = pd.Series(eq[d0:d1 + 1], index=idx[d0:d1 + 1]).dropna(); yrs = len(s) / 245
    年化 = (s.iloc[-1] / s.iloc[0]) ** (1 / yrs) - 1; dd = (s / s.cummax() - 1).min()
    yr = s.groupby(s.index.year).agg(lambda x: x.iloc[-1]); prev = np.r_[s.iloc[0], yr.values[:-1]]; yr = yr / prev - 1
    out = dict(年化pct=round(年化 * 100, 1), 最深回撤pct=round(dd * 100, 1), 最差一年pct=round(yr.min() * 100, 1), 最差那年=int(yr.idxmin()), 赚钱年数=f"{int((yr > 0).sum())}/{len(yr)}")
    for y in (2007, 2008, 2009, 2015, 2016, 2018, 2019, 2020, 2021, 2022, 2024, 2025):
        if y in yr.index: out[str(y)] = round(yr[y] * 100, 1)
    return out



# ---- Gemini 追问给的市场状态条件（都用信号日收盘就知道的数） ----
hr = hsS.pct_change(); 波动20 = hr.rolling(20).std() * np.sqrt(245)
高波动 = (波动20 > 波动20.rolling(252, min_periods=200).quantile(0.6)).to_numpy()
Cf = pd.DataFrame(C).ffill(limit=20); ma20_ = Cf.rolling(20, min_periods=18).mean()
在20线上占比 = ((Cf > ma20_) & M).sum(axis=1).to_numpy() / np.maximum(M.sum(axis=1), 1)
低广度 = 在20线上占比 < 0.30
等权20 = np.nanmean(np.where(M, ret20, np.nan), axis=1); 普跌 = 等权20 < -0.08
dlt = hsS.diff(); up = dlt.clip(lower=0).ewm(alpha=1/14).mean(); dn = (-dlt.clip(upper=0)).ewm(alpha=1/14).mean(); RSI = (100 - 100 / (1 + up / dn)).to_numpy(); 超卖 = RSI < 35
任一 = 高波动 | 低广度 | 普跌 | 超卖
仓位缩放 = np.clip(0.15 / 波动20.to_numpy(), 0, 1); 仓位缩放 = np.where(np.isfinite(仓位缩放), 仓位缩放, 1.0)
小票线 = np.nanpercentile(np.where(M, z["adv60"], np.nan), 30, axis=1)
非小票 = z["adv60"] >= 小票线[:, None]
del Cf, ma20_
段们 = [("2005–2014", "2005-01-04", "2014-12-31"), ("2015–2024", "2015-01-05", "2024-12-31"), ("2025–今天", "2025-01-02", "2026-12-16")]
基 = M & np.isfinite(ret20) & ~一字跌 & ~收跌停 & (C > ma120)
D = dict(缩量=True, 权="波动", m=3.0, K=5, H=10, N=10)
档们 = [
    dict(名="R0 不加开关（=G6，基准）", 可=基, **D),
    dict(名="R1 只在大盘高波动时开（沪深300 20日波动 > 过去一年 60% 分位）", 可=基 & 高波动[:, None], **D),
    dict(名="R2 只在低广度时开（站上 20 日线的票 < 30%）", 可=基 & 低广度[:, None], **D),
    dict(名="R3 只在普跌时开（池子等权 20 日 < −8%）", 可=基 & 普跌[:, None], **D),
    dict(名="R4 只在超卖时开（沪深300 RSI14 < 35）", 可=基 & 超卖[:, None], **D),
    dict(名="R5 四个条件任一满足就开", 可=基 & 任一[:, None], **D),
    dict(名="R6 不加开关 + 波动目标仓位 15%", 可=基, 缩放=仓位缩放, **D),
    dict(名="R7 不加开关 + 剔最小三成（按 60 日成交额）+ 每个行业最多 2 只", 可=基 & 非小票, 行业上限=2, **D),
    dict(名="R8 R7 + 波动目标仓位 15%", 可=基 & 非小票, 行业上限=2, 缩放=仓位缩放, **D),
    dict(名="R9 R5 + R7（超跌才开 + 剔小票 + 行业上限）", 可=基 & 非小票 & 任一[:, None], 行业上限=2, **D),
]
成本档 = [("R0 不加开关，成本单边 0.25%", 0.0025), ("R0 不加开关，成本单边 0.40%", 0.004)]
RND = int(sys.argv[1]) if len(sys.argv) > 1 else 20
res = []
def 一档(档, fee=FEE, 名=None, rnd=True):
    PICK, W = 选(档["可"], 档["N"], ret20, 缩量=档["缩量"], 权=档["权"], 行业上限=档.get("行业上限", 0), 缩放=档.get("缩放"))
    nsel = (PICK >= 0).sum(axis=1); cache = {}
    for 段, a, b in 段们:
        d0 = int(idx.searchsorted(pd.Timestamp(a))); d1 = int(idx.searchsorted(pd.Timestamp(b), side="right")) - 1
        eq, ntr, nst = 跑(O, C, ATR, 一字涨, 一字跌, PICK, W, d0, d1, 档["K"], 档["H"], 档["m"], fee, 税买, 税卖)
        r = dict(档=名 or 档["名"], 段=段, **量(eq, d0, d1), 买入笔数=int(ntr), 有票的天占比pct=round(float((nsel[d0:d1 + 1] > 0).mean() * 100), 1))
        if rnd:
            ys = []
            for sd in range(RND):
                if sd not in cache:
                    cache[sd] = 选(档["可"], 档["N"], ret20, rng=np.random.default_rng(sd), 权="等", 缩放=档.get("缩放"))
                PR, WR = cache[sd]
                ys.append(量(跑(O, C, ATR, 一字涨, 一字跌, PR, WR, d0, d1, 档["K"], 档["H"], 档["m"], fee, 税买, 税卖)[0], d0, d1)["年化pct"])
            ys = np.array(ys); r["随机年化中位pct"] = round(float(np.median(ys)), 1); r["随机里排第几"] = f"{int((ys > r['年化pct']).sum()) + 1}/{len(ys) + 1}"
        res.append(r); print({k: r.get(k) for k in ("档", "段", "年化pct", "最深回撤pct", "赚钱年数", "随机里排第几")}, flush=True)
for 档 in 档们: 一档(档)
for 名, fee in 成本档: 一档(档们[0], fee=fee, 名=名, rnd=False)
pd.DataFrame(res).to_csv(os.path.join(OUT, "表_Gemini追问_超跌开仓.csv"), index=False, encoding="utf-8-sig")
print("ALL DONE", flush=True)
