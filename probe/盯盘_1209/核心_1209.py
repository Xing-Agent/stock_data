# -*- coding: utf-8 -*-
"""预备-盯盘 · 共用的东西（2026-12-09）。

读 备数_1209.py 存的表：B[票, 天, 第几根(0..6), (开,高,低,收,量)]，第 0 根 = 美东 09:30–10:30，第 k 根 = 09:30+k 小时起，第 6 根 = 15:30–16:00。
「下单那一刻知道什么」：
  - 日线向上、流动性、20 天均量、ATR：全部只用到前一天收盘（第 d-1 天及以前）。
  - 盘中条件：第 k 根收盘时，只用第 0..k 根。进场价 = 第 k 根收盘价。
  - 出场从第 k+1 根起：最低碰到止损 → 按 min(开盘, 止损) 走（跳空越过按开盘价）；否则拿到收盘（第 6 根收盘 = 16:00）。
  - 挪成本：某根最高碰到 进场价 + K 倍风险，**下一根起**止损才挪到进场价（同一根里先后不知道，偏保守）。
成本：进、出各 5 个基点（按进场价算，折成 R 扣掉）。
"""
import os
import numpy as np, pandas as pd

CACHE = os.environ.get("XING_CACHE", "/tmp/w")
成本 = 0.0005


def 读(段):
    z = np.load(os.path.join(CACHE, f"盯盘_{段}.npz"), allow_pickle=True)
    B = z["B"]; syms = z["syms"]; days = z["days"].astype("datetime64[D]")
    O, H, L, C, V = (np.ascontiguousarray(B[..., i]) for i in range(5)); del B
    全 = np.isfinite(C).all(2) & np.isfinite(O).all(2) & (C > 0).all(2)       # 7 根都在
    dO = O[:, :, 0]; dH = np.nanmax(H, 2); dL = np.nanmin(L, 2); dC = C[:, :, 6]; dV = np.nansum(V, 2)
    dO = np.where(全, dO, np.nan); dH = np.where(全, dH, np.nan); dL = np.where(全, dL, np.nan); dC = np.where(全, dC, np.nan)
    D = dict(O=O, H=H, L=L, C=C, V=V, 全=全, syms=syms, days=days, dO=dO, dH=dH, dL=dL, dC=dC, dV=dV)
    # ---- 只用到前一天的东西（第 d 格 = 第 d 天开盘前就知道）----
    def 前(x): y = np.full_like(x, np.nan); y[:, 1:] = x[:, :-1]; return y
    C_ = pd.DataFrame(dC.T)
    sma50 = C_.rolling(50, min_periods=40).mean().to_numpy().T
    D["前收"] = 前(dC); D["前高"] = 前(dH); D["前低"] = 前(dL)
    D["前sma50"] = 前(sma50); s50 = 前(sma50); s50_10 = np.full_like(s50, np.nan); s50_10[:, 10:] = s50[:, :-10]
    D["日线向上"] = (D["前收"] > D["前sma50"]) & (s50 > s50_10)
    D["日线向下"] = (D["前收"] < D["前sma50"]) & (s50 < s50_10)
    dollar = pd.DataFrame((dC * dV).T).rolling(20, min_periods=15).mean().to_numpy().T
    D["前20天成交额"] = 前(dollar)
    v0 = np.where(全, V[:, :, 0], np.nan)
    D["前20天头一小时量"] = 前(pd.DataFrame(v0.T).rolling(20, min_periods=15).mean().to_numpy().T)
    pc = 前(dC); tr = np.fmax(dH - dL, np.fmax(np.abs(dH - pc), np.abs(dL - pc)))
    D["前ATR14"] = 前(pd.DataFrame(tr.T).rolling(14, min_periods=10).mean().to_numpy().T)
    gap = dO / D["前收"] - 1
    D["跳空"] = gap
    # 能做：7 根都在、前收 ≥ 5 美元、前 20 天日均成交额 ≥ 1,000 万美元（卡里「小票」的线）、跳空不超过 ±30%（超过多半是漏记拆股）
    D["能做"] = 全 & (D["前收"] >= 5) & (D["前20天成交额"] >= 1e7) & (np.abs(gap) < 0.30)
    return D


def 出场(D, s, d, k, E, S, 方向=1, K挪=None, 止损起=None):
    """逐笔：第 k 根收盘进，从第 k+1 根起走。方向 1 = 多，-1 = 空。返回 (出场价, 怎么走的: 0 收盘 / 1 止损 / 2 挪成本后打回成本)。"""
    O = D["O"][s, d]; H = D["H"][s, d]; L = D["L"][s, d]; C = D["C"][s, d]
    n = len(s); px = C[:, 6].astype(float).copy(); how = np.zeros(n, np.int8); done = np.zeros(n, bool)
    st = S.astype(float).copy(); R = np.abs(E - S); 挪了 = np.zeros(n, bool)
    for j in range(1, 7):
        act = (~done) & (j > k)
        if 方向 == 1:
            hit = act & (L[:, j] <= st)
            p = np.minimum(O[:, j], st)
        else:
            hit = act & (H[:, j] >= st)
            p = np.maximum(O[:, j], st)
        px[hit] = p[hit]; how[hit] = np.where(挪了[hit], 2, 1); done |= hit
        if K挪 is not None:
            if 方向 == 1: up = act & ~done & ~挪了 & (H[:, j] >= E + K挪 * R)
            else: up = act & ~done & ~挪了 & (L[:, j] <= E - K挪 * R)
            st[up] = E[up]; 挪了 |= up
    return px, how


def R倍(E, S, X, 方向=1):
    R = np.abs(E - S)
    return np.where(R > 0, (方向 * (X - E) - 成本 * E - 成本 * X) / np.where(R > 0, R, 1), np.nan)


def 赚pct(E, X, 方向=1):
    """每笔扣完成本赚了进场价的百分之几。"""
    return (方向 * (X - E) - 成本 * E - 成本 * X) / E * 100


def 量(r, p=None):
    if p is not None: p = p[np.isfinite(r)]
    r = r[np.isfinite(r)]
    if len(r) == 0: return dict(笔数=0)
    w = r[r > 0]; lo = r[r <= 0]
    out = dict(笔数=len(r), 胜率pct=round(float((r > 0).mean() * 100), 1),
               盈亏比=round(float(w.mean() / -lo.mean()), 2) if len(w) and len(lo) and lo.mean() < 0 else np.nan,
               每笔平均R=round(float(r.mean()), 3), 利润因子=round(float(w.sum() / -lo.sum()), 2) if lo.sum() < 0 else np.nan)
    if p is not None: out["每笔平均赚pct"] = round(float(np.nanmean(p)), 3)
    out["样本少"] = "⚠不到50笔" if len(r) < 50 else ""
    return out


def 账户(days_idx, r, rank, 每天最多=5, 风险=0.005, nd=None):
    """一天最多做 每天最多 笔（按 rank 从小到大挑），每笔风险 0.5%，当天收盘全平，复利。返回 (年化%, 最深亏损%, 做了几笔, 最长连亏天数)。"""
    ok = np.isfinite(r)
    df = pd.DataFrame({"d": days_idx[ok], "r": r[ok], "k": rank[ok]}).sort_values(["d", "k"])
    df = df.groupby("d").head(每天最多)
    day = df.groupby("d").r.sum() * 风险
    nd = nd or (int(days_idx.max()) + 1)
    ret = np.zeros(nd); ret[day.index.to_numpy()] = day.to_numpy()
    eq = np.cumprod(1 + ret); yrs = nd / 252
    cagr = (eq[-1] ** (1 / yrs) - 1) * 100
    dd = (eq / np.maximum.accumulate(eq) - 1).min() * 100
    return round(float(cagr), 2), round(float(dd), 1), int(len(df))


def 分位(实际, 池, n, reps=200, seed=0):
    """从池里随便抽 n 个求平均，做 reps 次；实际平均排在第几分位。"""
    池 = 池[np.isfinite(池)]
    if n == 0 or len(池) == 0: return np.nan, np.nan
    g = np.random.default_rng(seed)
    m = np.array([池[g.integers(0, len(池), n)].mean() for _ in range(reps)])
    return round(float((m < 实际).mean() * 100)), round(float(np.median(m)), 3)
