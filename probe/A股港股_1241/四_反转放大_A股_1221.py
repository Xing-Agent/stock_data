# -*- coding: utf-8 -*-
"""《1247》A 股反转挑票放大测（预备-A股港股，2026-12-21）

大白话：不再要求先有箱体突破。每隔 K 天，在池子里按「过去 L 天跌得最多」排序，挑前 N 只（可加条件），
第二天开盘等权买进，拿 H 天后收盘卖。资金分成 H/K 份轮着用（每份各自滚动），这样每天都有仓、不挤在一天。
A 股规矩：第二天开盘一字涨停买不进（这只空着，钱留现金）；到期那天一字跌停卖不出，顺延到下一个能卖的日子按开盘走；
停牌照拿、复牌再卖；T+1 自然满足（H ≥ 1）。成本：佣金+滑点单边 0.125%，印花税按日期。
对照：同样的节奏，每次从池子里随机挑 N 只，跑 50 次，看排第几。
参数照 Gemini《1246》的回答设默认，其余做相邻档并排。
"""
import os, sys, json, itertools
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out_1247"); os.makedirs(OUT, exist_ok=True)
z = np.load(os.path.join(HERE, "数_A.npz"), allow_pickle=True)
O, H, L, C, ATR = (z[k] for k in ("O", "H", "L", "C", "ATR"))
一字涨, 一字跌, M = z["一字涨"], z["一字跌"], z["M"]
灯 = z["灯"]; idx = pd.DatetimeIndex(z["idx"].astype("datetime64[D]")); nd, ns = C.shape
FEE = 0.00125
def 印花(dt):
    if dt < pd.Timestamp("2007-05-30"): return 0.001, 0.001
    if dt < pd.Timestamp("2008-04-24"): return 0.003, 0.003
    if dt < pd.Timestamp("2008-09-19"): return 0.001, 0.001
    if dt < pd.Timestamp("2023-08-28"): return 0.0, 0.001
    return 0.0, 0.0005
税买 = np.array([印花(d)[0] for d in idx]); 税卖 = np.array([印花(d)[1] for d in idx])

Cdf = pd.DataFrame(C).ffill(limit=20)
def 涨跌(Lb): return (Cdf / Cdf.shift(Lb) - 1).to_numpy(np.float32)
ma20 = Cdf.rolling(20, min_periods=18).mean().to_numpy(np.float32)
ma60 = Cdf.rolling(60, min_periods=50).mean().to_numpy(np.float32)
ma200 = Cdf.rolling(200, min_periods=180).mean()
上升 = ((Cdf > ma200) & (ma200 > ma200.shift(20))).to_numpy()
del ma200
r1 = (Cdf / Cdf.shift(1) - 1).to_numpy(np.float32)
vol20 = pd.DataFrame(r1).rolling(20, min_periods=15).std().to_numpy(np.float32)
# 「今天一字跌停 / 跌停收盘」的不挑（接刀）
跌停收 = 一字跌.copy()


@njit(cache=True)
def 跑(O, C, 一字涨, 一字跌, PICK, d0, d1, K, Hh, fee, 税买, 税卖):
    """PICK[s, :] = 信号日 s 挑中的票（-1 = 空位）。资金分 ceil(H/K) 份轮用，等权。返回每天净值。"""
    nd = C.shape[0]; N = PICK.shape[1]; P = (Hh + K - 1) // K
    eq = np.full(nd, np.nan)
    cash = np.full(P, 1.0 / P)                     # 每份现金
    pos_j = np.full((P, N), -1, np.int64); pos_sh = np.zeros((P, N)); pos_px = np.zeros((P, N))
    due = np.full(P, -1, np.int64); held = np.zeros(P, np.int64)   # 到期计数（交易日）
    owe = np.zeros((P, N), np.bool_)
    turn = 0
    for d in range(d0, d1 + 1):
        # 1) 到期卖出（含顺延）
        for p in range(P):
            if due[p] < 0: continue
            held[p] += 1
            if held[p] >= Hh:
                alldone = True
                for u in range(N):
                    j = pos_j[p, u]
                    if j < 0: continue
                    if np.isnan(C[d, j]) or 一字跌[d, j]:
                        alldone = False; continue
                    px = C[d, j] if held[p] == Hh else O[d, j]
                    if np.isnan(px): px = C[d, j]
                    cash[p] += pos_sh[p, u] * px * (1 - fee - 税卖[d]); pos_j[p, u] = -1; pos_sh[p, u] = 0.0
                if alldone: due[p] = -1
        # 2) 轮到的那一份买入（信号日 = 前一天）
        s = d - 1
        if (d - d0) % K == 0 and s >= 0:
            p = turn % P; turn += 1
            if due[p] < 0:
                n_ok = 0
                for u in range(N):
                    if PICK[s, u] >= 0: n_ok += 1
                if n_ok > 0:
                    per = cash[p] / N
                    for u in range(N):
                        j = PICK[s, u]
                        if j < 0 or np.isnan(O[d, j]) or 一字涨[d, j]: continue
                        px = O[d, j]; sh = per / (px * (1 + fee + 税买[d]))
                        cash[p] -= per; pos_j[p, u] = j; pos_sh[p, u] = sh; pos_px[p, u] = px
                    due[p] = d; held[p] = 0
        # 3) 记账
        v = 0.0
        for p in range(P):
            v += cash[p]
            for u in range(N):
                j = pos_j[p, u]
                if j < 0: continue
                if not np.isnan(C[d, j]): pos_px[p, u] = C[d, j]
                v += pos_sh[p, u] * pos_px[p, u]
        eq[d] = v
    return eq


def 挑(score, 可, N, rng=None):
    """每天按 score 从小到大挑 N 只（可=能挑的掩码）；rng 给了就随机挑。"""
    PICK = np.full((nd, N), -1, np.int64)
    for s in range(nd):
        c = np.flatnonzero(可[s])
        if len(c) == 0: continue
        if rng is not None:
            k = rng.choice(c, size=min(N, len(c)), replace=False)
        else:
            sc = score[s, c]; ok = np.isfinite(sc); c = c[ok]; sc = sc[ok]
            if len(c) == 0: continue
            k = c[np.argsort(sc, kind="stable")[:N]]
        PICK[s, :len(k)] = k
    return PICK


def 量(eq, d0, d1):
    s = pd.Series(eq[d0:d1 + 1], index=idx[d0:d1 + 1]).dropna(); yrs = len(s) / 245
    年化 = (s.iloc[-1] / s.iloc[0]) ** (1 / yrs) - 1; dd = (s / s.cummax() - 1).min()
    yr = s.groupby(s.index.year).agg(lambda x: x.iloc[-1]); prev = np.r_[s.iloc[0], yr.values[:-1]]; yr = yr / prev - 1
    out = dict(年化pct=round(年化 * 100, 1), 最深回撤pct=round(dd * 100, 1), 最差一年pct=round(yr.min() * 100, 1), 最差那年=int(yr.idxmin()),
               赚钱年数=f"{int((yr > 0).sum())}/{len(yr)}")
    for y in (2007, 2008, 2009, 2015, 2016, 2018, 2019, 2024):
        if y in yr.index: out[f"{y}"] = round(yr[y] * 100, 1)
    return out


段们 = [("2005–2014", "2005-01-04", "2014-12-31"), ("2015–2024", "2015-01-05", "2024-12-31"), ("2025–今天", "2025-01-02", "2026-12-16")]
if __name__ == "__main__":
    cfg = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
    档们 = cfg.get("档们")
    res = []
    for 档 in 档们:
        Lb, N, K, Hh = 档["L"], 档["N"], 档["K"], 档["H"]
        sc = 涨跌(Lb)
        可 = M & np.isfinite(sc) & ~跌停收
        if 档.get("上升"): 可 &= 上升
        if 档.get("站上60"): 可 &= (C > ma60)
        if 档.get("灯"): 可 &= 灯[:, None]
        if 档.get("剔最跌pct"):          # 剔掉跌得最狠的那一截（接刀）
            q = np.nanpercentile(np.where(可, sc, np.nan), 档["剔最跌pct"], axis=1)
            可 &= sc >= q[:, None]
        PICK = 挑(sc, 可, N)
        for 名, a, b in 段们:
            d0 = int(idx.searchsorted(pd.Timestamp(a))); d1 = int(idx.searchsorted(pd.Timestamp(b), side="right")) - 1
            eq = 跑(O, C, 一字涨, 一字跌, PICK, d0, d1, K, Hh, FEE, 税买, 税卖)
            r = dict(档=档["名"], 段=名, **量(eq, d0, d1))
            # 随机对照：同样的可挑范围去掉「按跌幅排序」，只保留池子+灯
            可r = M & ~跌停收
            if 档.get("灯"): 可r = 可r & 灯[:, None]
            ys = []
            for sd in range(档.get("随机次数", 30)):
                PR = 挑(None, 可r, N, rng=np.random.default_rng(sd))
                ys.append(量(跑(O, C, 一字涨, 一字跌, PR, d0, d1, K, Hh, FEE, 税买, 税卖), d0, d1)["年化pct"])
            ys = np.array(ys); r["随机年化中位pct"] = round(float(np.median(ys)), 1); r["随机里排第几"] = f"{int((ys > r['年化pct']).sum()) + 1}/{len(ys) + 1}"
            res.append(r); print(r, flush=True)
    pd.DataFrame(res).to_csv(os.path.join(OUT, cfg.get("out", "表_反转放大.csv")), index=False, encoding="utf-8-sig")
    print("ALL DONE", flush=True)
