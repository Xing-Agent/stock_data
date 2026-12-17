# -*- coding: utf-8 -*-
"""《1244》第 4 步 · 第二步：美股默认做法原样搬到 A 股（预备-A股港股，2026-12-17）

默认做法（和美股《640》/《961》丁那套一样，不改参数）：
  箱体突破后等回踩：挂单价 = 箱顶线 − 合深度 × ATR，20 个交易日内跌到才成交（成交价 = min(开盘, 挂单价)）；没有合深度的突破当天收盘买。
  只做强弱老定义前 20%（126 天剔最近 5 天）。止损 = 成交那天最低 − 0.5 ATR。1.5 倍风险平一半、剩下挪到成本、最多拿 120 天。
  账户 = 950 套：100 万、最多 10 只、每笔 1% 风险 ÷ 0.8 × 成交前一天 ATR、单只 ≤ 20%、按 60 日成交额大的先买。
A 股必须加的（《1240》第三节、《1242》）：
  ① T+1：成交当天不查止损，第二天起才查。② 一字涨停当天买不进；突破当天收在涨停（没封死）按收盘价多付 0.25%。
  ③ 一字跌停卖不出：碰到止损那天全天封在跌停，顺延到下一个能卖的日子按开盘价走。④ 停牌：日线里没这一天，拿着，复牌再看。
  ⑤ 退市：数据到头就按最后一价出场，另报一栏「按归零算」。⑥ 成本：佣金万 2.5 + 滑点 0.1%（单边）+ 印花税按日期。⑦ 一手 100 股。
另跑三档对照：加大盘开关（沪深 300 站在向上的 200 日线上才开新单）、不处理 A 股规矩（看虚高多少）、挑票换成「近一个月跌最多的两成」。
随机对照：每一笔默认单，同一天在池子里随机换一只票按收盘进，止损宽度用同样几倍 ATR，出场规则一样，跑 100 次，看默认排第几。
"""
import os, sys, json
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out_1244"); os.makedirs(OUT, exist_ok=True)
z = np.load(os.path.join(HERE, "数_A.npz"), allow_pickle=True)
O, H, L, C, ATR = (z[k] for k in ("O", "H", "L", "C", "ATR")); rawC = z["rawC"]
一字涨, 一字跌, 收涨停, M = z["一字涨"], z["一字跌"], z["收涨停"], z["M"]
idx = pd.DatetimeIndex(z["idx"].astype("datetime64[D]")); hs300 = z["hs300"]; nd, ns = C.shape
ev = pd.read_parquet(os.path.join(HERE, "突破_A.parquet"))
BUF, MAXH, WINF = 0.5, 120, 20
COMM_SLIP = 0.00025 + 0.001
def 印花(dt):          # 卖出印花税（单边，买入另算）
    if dt < pd.Timestamp("2007-05-30"): return 0.001, 0.001
    if dt < pd.Timestamp("2008-04-24"): return 0.003, 0.003
    if dt < pd.Timestamp("2008-09-19"): return 0.001, 0.001
    if dt < pd.Timestamp("2023-08-28"): return 0.0, 0.001
    return 0.0, 0.0005
税买 = np.array([印花(d)[0] for d in idx]); 税卖 = np.array([印花(d)[1] for d in idx])


@njit(cache=True)
def 出场(O, H, L, C, 一字跌, j, k, E, S, A股, maxh):
    """从成交日 k 起走出场。返回 (三个事件的日、份额、价) 和 (被跌停挡住的天数, 退市?)。份额：-0.5 = 平一半，-9 = 全平。"""
    nd = C.shape[0]; ED = np.full(3, -1, np.int64); EF = np.zeros(3); EP = np.zeros(3)
    risk = E - S; tgt = E + 1.5 * risk; st = S; half = False; n = 0; last = k; ne = 0; 挡 = 0
    start = k + 1 if A股 else k + 1
    d = start
    while d < nd:
        if np.isnan(C[d, j]): d += 1; continue
        n += 1; last = d
        if L[d, j] <= st:
            if A股 and 一字跌[d, j]:
                挡 += 1
            else:
                fp = min(O[d, j], st) if not np.isnan(O[d, j]) else st
                ED[ne] = d; EF[ne] = -9.0; EP[ne] = fp; return ED, EF, EP, 挡, 0
        if (not half) and H[d, j] >= tgt:
            fp = max(O[d, j], tgt) if not np.isnan(O[d, j]) else tgt
            ED[ne] = d; EF[ne] = -0.5; EP[ne] = fp; ne += 1; half = True; st = E
        if n >= maxh: break
        d += 1
    ED[ne] = last; EF[ne] = -9.0; EP[ne] = C[last, j]
    # 数据到头：最后一天之后整个样本再没这只票 → 退市
    gone = 1
    for d2 in range(last + 1, nd):
        if not np.isnan(C[d2, j]): gone = 0; break
    if last == nd - 1: gone = 0
    return ED, EF, EP, 挡, gone


@njit(cache=True)
def 进场(O, L, C, 一字涨, 收涨停, j, t, lim, A股):
    """返回 (成交日, 成交价)；-1 = 没成交。lim < 0：突破当天收盘进。"""
    nd = C.shape[0]
    if lim < 0:
        if A股 and 一字涨[t, j]: return -1, 0.0
        if A股 and 收涨停[t, j]: return t, C[t, j] * 1.0025
        return t, C[t, j]
    cnt = 0; d = t + 1
    while d < nd and cnt < 20:
        if not np.isnan(C[d, j]):
            cnt += 1
            if L[d, j] <= lim:
                return d, (min(O[d, j], lim) if not np.isnan(O[d, j]) else lim)
        d += 1
    return -1, 0.0


def 造单(rows, A股=True):
    Q = []; 统 = dict(一字涨挡=0, 跌停顺延笔=0, 跌停顺延天=0, 退市出场=0)
    for r in rows.itertuples():
        lim = r.线 - r.合深度 * r.A if np.isfinite(r.合深度) else -1.0
        k, E = 进场(O, L, C, 一字涨, 收涨停, int(r.j), int(r.t), float(lim), A股)
        if k < 0:
            if lim < 0 and A股 and 一字涨[r.t, r.j]: 统["一字涨挡"] += 1
            continue
        a = ATR[k, r.j]; S = L[k, r.j] - BUF * a
        if not (E - S > 0) or not np.isfinite(S): continue
        ED, EF, EP, 挡, gone = 出场(O, H, L, C, 一字跌, int(r.j), int(k), float(E), float(S), A股, MAXH)
        if 挡: 统["跌停顺延笔"] += 1; 统["跌停顺延天"] += int(挡)
        if gone: 统["退市出场"] += 1
        A0 = ATR[k - 1, r.j] if k > 0 and np.isfinite(ATR[k - 1, r.j]) else a
        Q.append((int(r.j), int(k), float(E), float(S), float(A0), float(r.adv60 if np.isfinite(r.adv60) else 0), ED, EF, EP, int(gone), float(rawC[k, r.j] / C[k, r.j]) if np.isfinite(rawC[k, r.j]) else 1.0))
    return Q, 统


def 打包(Q):
    N = len(Q)
    J = np.array([q[0] for q in Q], np.int64); K = np.array([q[1] for q in Q], np.int64); E = np.array([q[2] for q in Q]); S = np.array([q[3] for q in Q])
    A0 = np.array([q[4] for q in Q]); KEY = -np.array([q[5] for q in Q]); RAW = np.array([q[10] for q in Q]); GONE = np.array([q[9] for q in Q], np.int64)
    ED = np.vstack([q[6] for q in Q]) if N else np.zeros((0, 3), np.int64); EF = np.vstack([q[7] for q in Q]) if N else np.zeros((0, 3)); EP = np.vstack([q[8] for q in Q]) if N else np.zeros((0, 3))
    return J, K, E, S, A0, KEY, RAW, GONE, ED, EF, EP


@njit(cache=True)
def 账户(C, J, K, E, A0, KEY, RAW, GONE, ED, EF, EP, d0, d1, fee, 税买, 税卖, 归零):
    nd = C.shape[0]; N = J.shape[0]; eq = np.full(nd, np.nan); cash = 1e6; npos = np.zeros(nd)
    sh = np.zeros(N); plan = np.zeros(N); open_ = np.zeros(N, np.bool_); lastpx = np.zeros(N); cost0 = np.zeros(N); got = np.zeros(N); took = np.zeros(N, np.bool_)
    order = np.argsort(KEY); act = np.empty(N, np.int64); nact = 0; ntr = 0
    for d in range(d0, d1 + 1):
        a2 = 0
        for u in range(nact):
            q = act[u]
            for e in range(3):
                if ED[q, e] == d and ED[q, e] > K[q]:
                    px = EP[q, e]
                    if 归零 and GONE[q] == 1 and EF[q, e] < -1: px = 0.0
                    s_ = sh[q] if EF[q, e] < -1 else min(sh[q], plan[q] * 0.5)
                    v = s_ * px * (1 - fee - 税卖[d]); cash += v; got[q] += v; sh[q] -= s_
                    if EF[q, e] < -1: open_[q] = False
            if open_[q]: act[a2] = q; a2 += 1
        nact = a2; eqprev = eq[d - 1] if d > d0 else 1e6
        for q in order:
            if K[q] != d or nact >= 10: continue
            px = E[q]
            if not (A0[q] > 0): continue
            full = eqprev * 0.01 / (0.8 * A0[q])
            if full * px > 0.20 * eqprev: full = 0.20 * eqprev / px
            c_ = full * px * (1 + fee + 税买[d])
            if c_ > cash: full = cash / (px * (1 + fee + 税买[d]))
            lots = np.floor(full * RAW[q] / 100.0)            # 一手 100 股（原价股数）
            full = lots * 100.0 / RAW[q]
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
    # 段末还拿着的按最后价算进 got
    for q in range(N):
        if open_[q]: got[q] += sh[q] * lastpx[q]
    return eq, npos, ntr, took, cost0, got


def 量(eq, d0, d1):
    s = pd.Series(eq[d0:d1 + 1], index=idx[d0:d1 + 1]).dropna(); yrs = len(s) / 245
    年化 = (s.iloc[-1] / s.iloc[0]) ** (1 / yrs) - 1; dd = (s / s.cummax() - 1).min()
    yr = s.groupby(s.index.year).agg(lambda x: x.iloc[-1]); yr = yr / pd.concat([pd.Series([s.iloc[0]], index=[yr.index[0] - 1]), yr.iloc[:-1]]).values - 1
    out = dict(年化pct=round(年化 * 100, 1), 最深回撤pct=round(dd * 100, 1), 最差一年pct=round(yr.min() * 100, 1), 最差那年=int(yr.idxmin()))
    for y in (2007, 2008, 2015, 2018, 2019, 2024):
        if y in yr.index: out[f"{y}年pct"] = round(yr[y] * 100, 1)
    return out


def 笔统计(took, cost0, got):
    m = took & (cost0 > 0); P = got[m] / cost0[m] - 1
    if len(P) == 0: return dict(笔数=0)
    g = P[P > 0].sum(); l_ = -P[P < 0].sum()
    return dict(成交笔数=int(m.sum()), 赚钱占比pct=round(float((P > 0).mean() * 100), 1), 利润因子=round(float(g / l_), 2) if l_ > 0 else np.nan, 每笔平均pct=round(float(P.mean() * 100), 2))


段们 = [("一", "2005-2014", "2005-01-04", "2014-12-31"), ("二", "2015-2024", "2015-01-05", "2024-12-31"), ("近", "2025-2026.12", "2025-01-02", "2026-12-16")]
rng = np.random.default_rng(1244)
res = []; rnd = []; 计 = []

for 段, 名, a, b in 段们:
    d0 = int(idx.searchsorted(pd.Timestamp(a))); d1 = int(idx.searchsorted(pd.Timestamp(b), side="right")) - 1
    e_ = ev[(ev.t >= d0) & (ev.t <= d1)]
    hsS = pd.Series(hs300[d0:d1 + 1], index=idx[d0:d1 + 1]); hsY = (hsS.iloc[-1] / hsS.iloc[0]) ** (245 / len(hsS)) - 1; hsDD = (hsS / hsS.cummax() - 1).min()
    背景 = dict(沪深300同期年化pct=round(hsY * 100, 1), 沪深300最深回撤pct=round(hsDD * 100, 1))
    档们 = [("原样（不加大盘开关）", e_[e_.强_老 <= 0.2], True),
            ("原样 + 大盘开关（沪深300 向上的200日线）", e_[(e_.强_老 <= 0.2) & e_.灯], True),
            ("对照：不处理 A 股规矩（看虚高多少）", e_[(e_.强_老 <= 0.2) & e_.灯], False),
            ("换挑票：近一个月跌最多的两成 + 大盘开关", e_[(e_.近月跌 <= 0.2) & e_.灯], True),
            ("换池子：成交额 ≥ 1 亿 + 大盘开关", e_[(e_.强_老 <= 0.2) & e_.灯 & e_.在池1亿], True)]
    for 档, rows, A股 in 档们:
        Q, 统 = 造单(rows, A股); J, K, E, S, A0, KEY, RAW, GONE, ED, EF, EP = 打包(Q)
        for 归零 in ((False, True) if 档.startswith("原样 + ") else (False,)):
            eq, npos, ntr, took, cost0, got = 账户(C, J, K, E, A0, KEY, RAW, GONE, ED, EF, EP, d0, d1, COMM_SLIP, 税买 if A股 else 税买 * 0, 税卖 if A股 else 税卖 * 0, 归零)
            res.append(dict(段=名, 档=档 + ("（退市按归零）" if 归零 else ""), 候选突破=len(rows), 能成交=len(Q), **量(eq, d0, d1), **笔统计(took, cost0, got),
                            平均拿几只=round(float(np.nanmean(npos[d0:d1 + 1])), 1), 一年做几笔=round(ntr / ((d1 - d0 + 1) / 245), 1), **背景))
        if A股: 计.append(dict(段=名, 档=档, **统))
        # 随机对照（只对「原样 + 大盘开关」做）
        if 档.startswith("原样 + "):
            mult = (E - S) / np.array([ATR[k, j] for j, k in zip(J, K)])
            base = res[-2]
            for s_ in range(100):
                R_ = []
                for q in range(len(J)):
                    k = K[q]
                    cand = np.flatnonzero(M[k] & np.isfinite(C[k]) & ~收涨停[k] & np.isfinite(ATR[k]))
                    if len(cand) == 0: continue
                    j2 = int(rng.choice(cand)); E2 = float(C[k, j2]); S2 = E2 - mult[q] * float(ATR[k, j2])
                    if not (E2 - S2 > 0): continue
                    ED2, EF2, EP2, _, g2 = 出场(O, H, L, C, 一字跌, j2, int(k), E2, S2, True, MAXH)
                    A02 = ATR[k - 1, j2] if np.isfinite(ATR[k - 1, j2]) else ATR[k, j2]
                    R_.append((j2, int(k), E2, S2, float(A02), float(-KEY[q]), ED2, EF2, EP2, int(g2), float(rawC[k, j2] / C[k, j2])))
                J2, K2, E2_, S2_, A02_, KEY2, RAW2, GONE2, ED2_, EF2_, EP2_ = 打包(R_)
                eq2, _, _, took2, c2, g2_ = 账户(C, J2, K2, E2_, A02_, KEY2, RAW2, GONE2, ED2_, EF2_, EP2_, d0, d1, COMM_SLIP, 税买, 税卖, False)
                m2 = 量(eq2, d0, d1); p2 = 笔统计(took2, c2, g2_)
                rnd.append(dict(段=名, 次=s_, 年化pct=m2["年化pct"], 最深回撤pct=m2["最深回撤pct"], 利润因子=p2.get("利润因子", np.nan)))
            r_ = pd.DataFrame([x for x in rnd if x["段"] == 名])
            base["随机100次里年化排第几（1=最好）"] = int((r_.年化pct > base["年化pct"]).sum()) + 1
            base["随机年化中位pct"] = round(float(r_.年化pct.median()), 1)
            base["随机利润因子中位"] = round(float(r_.利润因子.median()), 2)
        print(名, 档, "done", flush=True)

pd.DataFrame(res).to_csv(os.path.join(OUT, "表_原样搬_A股.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(rnd).to_csv(os.path.join(OUT, "表_随机对照100次.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(计).to_csv(os.path.join(OUT, "表_A股规矩挡了多少.csv"), index=False, encoding="utf-8-sig")
print("ALL DONE", flush=True)
