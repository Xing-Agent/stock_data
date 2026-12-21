# -*- coding: utf-8 -*-
"""《1249》A 股：趋势单短拿版过账户 + 和「超卖抄底」合一个账户（预备-A股港股，2026-12-22）

起因：《1245》测出突破的劲只在头 5~10 天、0.5 ATR 止损被洗；主-策略 12-18 派「短持版过账户」。
趋势单（都加大盘开关「沪深 300 在向上的 200 日线上」，都剔掉个股自己在跌的：200 日线下且线向下）：
  进场和《1244》一样（箱体突破后等回踩），只做强弱前两成；另报不限强弱的全部突破（样本大）。
  出场并排：最多拿 10 / 20 天；止损 0.5 / 1.0 / 1.5 ATR（盘中碰到走），或 1.5 / 2.5 ATR 按收盘破、第二天开盘走（Gemini 说的）；
  1.5 倍风险平一半、挪成本：有 / 没有。
A 股规矩、成本、账户（950 套）同《1244》。随机对照：同一天池子里随机换一只、止损同样几倍 ATR、出场一样，50 次。
合账户：趋势单（挑最好的一档）和《1247》R4「超卖才开」各占一份资金（50/50、70/30），两份各管各的、不互相挪钱，每天净值相加。
"""
import os, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out_1249"); os.makedirs(OUT, exist_ok=True)
z = np.load(os.path.join(HERE, "数_A.npz"), allow_pickle=True)
O, H, L, C, ATR = (z[k] for k in ("O", "H", "L", "C", "ATR")); rawC = z["rawC"]
一字涨, 一字跌, 收涨停, M = z["一字涨"], z["一字跌"], z["收涨停"], z["M"]
idx = pd.DatetimeIndex(z["idx"].astype("datetime64[D]")); hs = z["hs300"]; nd, ns = C.shape
ev = pd.read_parquet(os.path.join(HERE, "突破_A.parquet"))
COMM_SLIP = 0.00125
def 印花(dt):
    if dt < pd.Timestamp("2007-05-30"): return 0.001, 0.001
    if dt < pd.Timestamp("2008-04-24"): return 0.003, 0.003
    if dt < pd.Timestamp("2008-09-19"): return 0.001, 0.001
    if dt < pd.Timestamp("2023-08-28"): return 0.0, 0.001
    return 0.0, 0.0005
税买 = np.array([印花(d)[0] for d in idx]); 税卖 = np.array([印花(d)[1] for d in idx])
Cdf = pd.DataFrame(C).ffill(limit=20); ma = Cdf.rolling(200, min_periods=180).mean()
个股跌 = ((Cdf < ma) & (ma < ma.shift(20))).to_numpy(); del Cdf, ma
ev["个股跌"] = 个股跌[ev.t.to_numpy(), ev.j.to_numpy()]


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
            if L[d, j] <= lim: return d, (min(O[d, j], lim) if not np.isnan(O[d, j]) else lim)
        d += 1
    return -1, 0.0


@njit(cache=True)
def 出场(O, H, L, C, 一字跌, j, k, E, S, maxh, 收盘止损, 平半):
    nd = C.shape[0]; ED = np.full(3, -1, np.int64); EF = np.zeros(3); EP = np.zeros(3)
    risk = E - S; tgt = E + 1.5 * risk; st = S; half = False; n = 0; last = k; ne = 0; 欠 = False
    d = k + 1
    while d < nd:
        if np.isnan(C[d, j]): d += 1; continue
        n += 1; last = d
        if 欠:
            if not 一字跌[d, j]:
                ED[ne] = d; EF[ne] = -9.0; EP[ne] = O[d, j] if not np.isnan(O[d, j]) else C[d, j]; return ED, EF, EP
            d += 1; continue
        if 收盘止损:
            if C[d, j] < st: 欠 = True
        elif L[d, j] <= st:
            if 一字跌[d, j]: 欠 = True; d += 1; continue
            ED[ne] = d; EF[ne] = -9.0; EP[ne] = min(O[d, j], st) if not np.isnan(O[d, j]) else st; return ED, EF, EP
        if 平半 and (not half) and (not 欠) and H[d, j] >= tgt:
            ED[ne] = d; EF[ne] = -0.5; EP[ne] = max(O[d, j], tgt); ne += 1; half = True; st = E
        if (not 欠) and n >= maxh:
            if 一字跌[d, j]: 欠 = True
            else:
                ED[ne] = d; EF[ne] = -9.0; EP[ne] = C[d, j]; return ED, EF, EP
        d += 1
    ED[ne] = last; EF[ne] = -9.0; EP[ne] = C[last, j]; return ED, EF, EP


@njit(cache=True)
def 账户(C, J, K, E, A0, KEY, RAW, ED, EF, EP, d0, d1, fee, 税买, 税卖):
    nd = C.shape[0]; N = J.shape[0]; eq = np.full(nd, np.nan); cash = 1e6; npos = np.zeros(nd)
    sh = np.zeros(N); plan = np.zeros(N); open_ = np.zeros(N, np.bool_); lastpx = np.zeros(N); cost0 = np.zeros(N); got = np.zeros(N); took = np.zeros(N, np.bool_)
    order = np.argsort(KEY); act = np.empty(N, np.int64); nact = 0; ntr = 0
    for d in range(d0, d1 + 1):
        a2 = 0
        for u in range(nact):
            q = act[u]
            for e in range(3):
                if ED[q, e] == d and ED[q, e] > K[q]:
                    s_ = sh[q] if EF[q, e] < -1 else min(sh[q], plan[q] * 0.5)
                    v = s_ * EP[q, e] * (1 - fee - 税卖[d]); cash += v; got[q] += v; sh[q] -= s_
                    if EF[q, e] < -1: open_[q] = False
            if open_[q]: act[a2] = q; a2 += 1
        nact = a2; eqprev = eq[d - 1] if d > d0 else 1e6
        for q in order:
            if K[q] != d or nact >= 10: continue
            px = E[q]
            if not (A0[q] > 0): continue
            full = eqprev * 0.01 / (0.8 * A0[q])
            if full * px > 0.20 * eqprev: full = 0.20 * eqprev / px
            if full * px * (1 + fee + 税买[d]) > cash: full = cash / (px * (1 + fee + 税买[d]))
            lots = np.floor(full * RAW[q] / 100.0); full = lots * 100.0 / RAW[q]
            if full * px < 0.002 * eqprev: continue
            c_ = full * px * (1 + fee + 税买[d]); plan[q] = full; sh[q] = full; cash -= c_; cost0[q] = c_; open_[q] = True; took[q] = True; ntr += 1
            lastpx[q] = px; act[nact] = q; nact += 1
        val = cash; a2 = 0
        for u in range(nact):
            q = act[u]
            if open_[q]:
                p = C[d, J[q]]
                if not np.isnan(p): lastpx[q] = p
                val += sh[q] * lastpx[q]; act[a2] = q; a2 += 1
        nact = a2; eq[d] = val; npos[d] = nact
    for q in range(N):
        if open_[q]: got[q] += sh[q] * lastpx[q]
    return eq, npos, ntr, took, cost0, got


def 造单(rows, 档):
    Q = []
    for r in rows.itertuples():
        lim = r.线 - r.合深度 * r.A if np.isfinite(r.合深度) else -1.0
        k, E = 进场(O, L, C, 一字涨, 收涨停, int(r.j), int(r.t), float(lim))
        if k < 0: continue
        a = ATR[k, r.j]; S = (L[k, r.j] - 档["m"] * a) if not 档["收盘"] else (E - 档["m"] * a)
        if not (E - S > 0) or not np.isfinite(S): continue
        ED, EF, EP = 出场(O, H, L, C, 一字跌, int(r.j), int(k), float(E), float(S), 档["maxh"], 档["收盘"], 档["平半"])
        A0 = ATR[k - 1, r.j] if k > 0 and np.isfinite(ATR[k - 1, r.j]) else a
        Q.append((int(r.j), int(k), float(E), float(S), float(A0), float(r.adv60 if np.isfinite(r.adv60) else 0), ED, EF, EP, float(rawC[k, r.j] / C[k, r.j]) if np.isfinite(rawC[k, r.j]) else 1.0))
    return Q
def 打包(Q):
    return (np.array([q[0] for q in Q], np.int64), np.array([q[1] for q in Q], np.int64), np.array([q[2] for q in Q]), np.array([q[3] for q in Q]),
            np.array([q[4] for q in Q]), -np.array([q[5] for q in Q]), np.array([q[9] for q in Q]), np.vstack([q[6] for q in Q]), np.vstack([q[7] for q in Q]), np.vstack([q[8] for q in Q]))
def 量(eq, d0, d1):
    s = pd.Series(eq[d0:d1 + 1], index=idx[d0:d1 + 1]).dropna(); yrs = len(s) / 245
    yr = s.groupby(s.index.year).agg(lambda x: x.iloc[-1]); prev = np.r_[s.iloc[0], yr.values[:-1]]; yr = yr / prev - 1
    out = dict(年化pct=round(((s.iloc[-1] / s.iloc[0]) ** (1 / yrs) - 1) * 100, 1), 最深回撤pct=round((s / s.cummax() - 1).min() * 100, 1),
               最差一年pct=round(yr.min() * 100, 1), 赚钱年数=f"{int((yr > 0).sum())}/{len(yr)}")
    for y in (2007, 2008, 2015, 2018, 2020, 2021, 2022, 2024, 2025):
        if y in yr.index: out[str(y)] = round(yr[y] * 100, 1)
    return out
def 笔(took, c0, got):
    m = took & (c0 > 0); P = got[m] / c0[m] - 1
    if len(P) == 0: return dict(成交笔数=0)
    g = P[P > 0].sum(); l_ = -P[P < 0].sum()
    return dict(成交笔数=int(m.sum()), 胜率pct=round(float((P > 0).mean() * 100), 1), 利润因子=round(float(g / l_), 2) if l_ > 0 else np.nan, 每笔平均pct=round(float(P.mean() * 100), 2))

段们 = [("一", "2005–2014", "2005-01-04", "2014-12-31"), ("二", "2015–2024", "2015-01-05", "2024-12-31"), ("近", "2025–今天", "2025-01-02", "2026-12-16")]
档们 = [
    dict(名="T0 原样（拿 120 天、0.5 ATR 盘中、平半）", maxh=120, m=0.5, 收盘=False, 平半=True),
    dict(名="T1 拿 10 天、0.5 ATR 盘中、平半", maxh=10, m=0.5, 收盘=False, 平半=True),
    dict(名="T2 拿 10 天、1.0 ATR 盘中、平半", maxh=10, m=1.0, 收盘=False, 平半=True),
    dict(名="T3 拿 10 天、1.5 ATR 盘中、平半", maxh=10, m=1.5, 收盘=False, 平半=True),
    dict(名="T4 拿 10 天、1.5 ATR 收盘破次日走、平半", maxh=10, m=1.5, 收盘=True, 平半=True),
    dict(名="T5 拿 10 天、2.5 ATR 收盘破次日走、平半（Gemini）", maxh=10, m=2.5, 收盘=True, 平半=True),
    dict(名="T6 拿 10 天、1.5 ATR 收盘破、不平半", maxh=10, m=1.5, 收盘=True, 平半=False),
    dict(名="T7 拿 20 天、1.5 ATR 收盘破、平半", maxh=20, m=1.5, 收盘=True, 平半=True),
]
rng = np.random.default_rng(1249); res = []; eqs = {}
for 样本, sel in (("强弱前两成", lambda e: e.强_老 <= 0.2), ("全部突破", lambda e: e.强_老 <= 1.01)):
    for 档 in 档们:
        if 样本 == "全部突破" and 档["名"][:2] not in ("T0", "T4", "T5", "T6"): continue
        for 段k, 段, a, b in 段们:
            d0 = int(idx.searchsorted(pd.Timestamp(a))); d1 = int(idx.searchsorted(pd.Timestamp(b), side="right")) - 1
            e_ = ev[(ev.t >= d0) & (ev.t <= d1) & ev.灯 & ~ev.个股跌]; e_ = e_[sel(e_)]
            Q = 造单(e_, 档)
            if not Q: continue
            J, K, E, S, A0, KEY, RAW, ED, EF, EP = 打包(Q)
            eq, npos, ntr, took, c0, got = 账户(C, J, K, E, A0, KEY, RAW, ED, EF, EP, d0, d1, COMM_SLIP, 税买, 税卖)
            eqs[(样本, 档["名"][:2], 段k)] = eq
            r = dict(样本=样本, 档=档["名"], 段=段, **量(eq, d0, d1), **笔(took, c0, got), 平均拿几只=round(float(np.nanmean(npos[d0:d1 + 1])), 1))
            if 档["名"][:2] in ("T0", "T4", "T5"):
                mult = (E - S) / np.array([ATR[k, j] for j, k in zip(J, K)]); ys = []
                for s_ in range(50):
                    R_ = []
                    for q in range(len(J)):
                        k = K[q]; cand = np.flatnonzero(M[k] & np.isfinite(C[k]) & ~收涨停[k] & np.isfinite(ATR[k]))
                        if len(cand) == 0: continue
                        j2 = int(rng.choice(cand)); E2 = float(C[k, j2]); S2 = E2 - mult[q] * float(ATR[k, j2])
                        if not (E2 - S2 > 0): continue
                        ED2, EF2, EP2 = 出场(O, H, L, C, 一字跌, j2, int(k), E2, S2, 档["maxh"], 档["收盘"], 档["平半"])
                        A02 = ATR[k - 1, j2] if np.isfinite(ATR[k - 1, j2]) else ATR[k, j2]
                        R_.append((j2, int(k), E2, S2, float(A02), float(-KEY[q]), ED2, EF2, EP2, float(rawC[k, j2] / C[k, j2])))
                    if not R_: continue
                    P_ = 打包(R_); ys.append(量(账户(C, P_[0], P_[1], P_[2], P_[4], P_[5], P_[6], P_[7], P_[8], P_[9], d0, d1, COMM_SLIP, 税买, 税卖)[0], d0, d1)["年化pct"])
                ys = np.array(ys); r["随机年化中位pct"] = round(float(np.median(ys)), 1); r["随机里排第几"] = f"{int((ys > r['年化pct']).sum()) + 1}/{len(ys) + 1}"
            res.append(r); print({k_: r.get(k_) for k_ in ("样本", "档", "段", "年化pct", "最深回撤pct", "成交笔数", "随机里排第几")}, flush=True)
pd.DataFrame(res).to_csv(os.path.join(OUT, "表_短持版.csv"), index=False, encoding="utf-8-sig")
np.savez(os.path.join(OUT, "趋势净值.npz"), **{f"{a}|{b}|{c}": v for (a, b, c), v in eqs.items()})

# ---------- 合账户 ----------
R4 = np.load(os.path.join(HERE, "R4净值.npz")); 合 = []
for 样本 in ("强弱前两成", "全部突破"):
    for 趋 in ("T0", "T4", "T5", "T6"):
        for 段k, 段, a, b in 段们:
            if (样本, 趋, 段k) not in eqs: continue
            d0 = int(idx.searchsorted(pd.Timestamp(a))); d1 = int(idx.searchsorted(pd.Timestamp(b), side="right")) - 1
            t_ = eqs[(样本, 趋, 段k)] / 1e6; r_ = R4[段k] / np.nanmax(R4[段k][d0:d0 + 1])
            for w in (1.0, 0.7, 0.5, 0.3, 0.0):
                eq = (w * t_ + (1 - w) * r_) * 1e6
                合.append(dict(样本=样本, 趋势档=趋, 段=段, 趋势占比=w, **量(eq, d0, d1)))
pd.DataFrame(合).to_csv(os.path.join(OUT, "表_合账户.csv"), index=False, encoding="utf-8-sig")
print("ALL DONE", flush=True)
