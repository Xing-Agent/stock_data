# -*- coding: utf-8 -*-
"""《1248》港股：美股默认做法原样搬过去（预备-A股港股，2026-12-21）

和《1244》A 股同一套做法、同一个账户（950 套），只换港股的规矩：
  没有涨跌停、T+0（成交当天碰到止损也能走，和美股一样）；
  印花税买卖双方都收：2021-08-01 前 0.1%、到 2023-11-16 是 0.13%、之后 0.1%；佣金+滑点单边 0.125%（同 A 股）；
  池子：20 日日均成交额 ≥ 5,000 万港元、原价 ≥ 2 港元（剔仙股）、上市满一年；价格用复权（hk_daily close × cum_adjfactor）；
  大盘开关：恒生指数站在向上的 200 日线上。
  一手股数：只有「现在」的每手股数，历史改过的看不出来，这一版不按手取整（写明）。
另跑：拿 5/10/20/60/120 天纯拿、比同一天随机买一只多赚多少（同《1245》）。
"""
import os, glob, bisect
import numpy as np, pandas as pd
from numba import njit
ROOT = "/home/claude/stock_data"; D = f"{ROOT}/market_cn_1213"; D2 = f"{ROOT}/market_cn_第二批_1221"
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out_1248"); os.makedirs(OUT, exist_ok=True)
WIN = 20; BUF, MAXH = 0.5, 120; FEE = 0.00125

# ---------- 读数 ----------
d = pd.concat([pd.read_csv(f, usecols=["ts_code", "trade_date", "open", "high", "low", "close", "vol", "amount"], dtype={"ts_code": str, "trade_date": str})
               for f in sorted(glob.glob(f"{D}/hk_daily/*.csv.gz"))], ignore_index=True)
af = pd.read_csv(f"{D2}/hk_adjfactor.csv.gz", usecols=["ts_code", "trade_date", "cum_adjfactor"], dtype={"ts_code": str, "trade_date": str})
af = af[af.trade_date >= "20031201"]
d = d.merge(af, on=["ts_code", "trade_date"], how="left")
d["cum_adjfactor"] = d.groupby("ts_code").cum_adjfactor.ffill().bfill().fillna(1.0)
d["date"] = pd.to_datetime(d.trade_date)
idx = pd.DatetimeIndex(sorted(d.date.unique())); syms = np.array(sorted(d.ts_code.unique())); nd, ns = len(idx), len(syms)
print("港股", ns, "只", nd, "天", flush=True)
def 宽(col): return d.pivot(index="date", columns="ts_code", values=col).reindex(index=idx, columns=syms).to_numpy(np.float32)
rawC = 宽("close"); AFw = 宽("cum_adjfactor"); O = 宽("open") * AFw; H = 宽("high") * AFw; L = 宽("low") * AFw; C = rawC * AFw
VOL = 宽("vol"); AMT = 宽("amount"); del d
for X in (O, H, L): X[~np.isfinite(C)] = np.nan
lst = pd.read_csv(f"{D}/hk_list.csv", dtype=str, encoding="utf-8-sig").set_index("ts_code")
上市 = pd.to_datetime(lst.reindex(syms).list_date, errors="coerce").to_numpy()
满一年 = (idx.values[:, None] - 上市[None, :]) >= np.timedelta64(365, "D")
adv20 = pd.DataFrame(AMT).rolling(20, min_periods=15).mean().to_numpy(); adv60 = pd.DataFrame(AMT).rolling(60, min_periods=40).mean().to_numpy()
M = np.isfinite(C) & (满一年 | np.isnat(上市)[None, :]) & (adv20 >= 5e7) & (rawC >= 2.0)
Cs = pd.DataFrame(C).ffill(limit=20)
强_老 = (Cs.shift(5) / Cs.shift(131) - 1).where(M).rank(axis=1, pct=True, ascending=False).to_numpy(np.float32)
pc = np.vstack([np.full(ns, np.nan, np.float32), C[:-1]]); tr = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc)))
ATR = pd.DataFrame(tr).rolling(14, min_periods=14).mean().to_numpy(np.float32)
hsi = pd.read_csv(f"{D}/hk_index/恒生指数.csv", dtype={"trade_date": str}); hsi["date"] = pd.to_datetime(hsi.trade_date)
hsi = hsi.set_index("date").close.sort_index(); ma = hsi.rolling(200).mean()
灯 = ((hsi > ma) & (ma > ma.shift(20))).reindex(idx).ffill().fillna(False).to_numpy(bool); hsiw = hsi.reindex(idx).ffill().to_numpy()
def 印花(dt):
    if dt < pd.Timestamp("2021-08-01"): return 0.001
    if dt < pd.Timestamp("2023-11-17"): return 0.0013
    return 0.001
税 = np.array([印花(x) for x in idx])

# ---------- 箱体突破（同《543》/《1244》） ----------
def 找突破(h, l, c, v, atr):
    n = len(c); a1 = np.r_[np.nan, atr[:-1]]
    top = pd.Series(h).shift(1).rolling(WIN, min_periods=WIN).max().to_numpy(); bot = pd.Series(l).shift(1).rolling(WIN, min_periods=WIN).min().to_numpy()
    va = pd.Series(v).shift(1).rolling(50, min_periods=40).mean().to_numpy(); ev = []; last = -99
    with np.errstate(invalid="ignore"):
        cand = np.where((c > top + 0.3 * a1) & (v > 1.4 * va) & ((top - bot) >= 2 * a1) & ((top - bot) <= 6 * a1))[0]
    for i in cand:
        if i - last < WIN or i + 1 >= n: continue
        if (h[i - WIN:i] >= top[i] - 0.25 * a1[i]).sum() < 2 or (l[i - WIN:i] <= bot[i] + 0.25 * a1[i]).sum() < 2: continue
        last = i; ev.append((int(i), float(top[i]), float(atr[i])))
    return ev
ev = []
for j in range(ns):
    ok = np.isfinite(C[:, j])
    if ok.sum() < 300: continue
    rows = np.flatnonzero(ok); h, l, c, v, a = (X[rows, j].astype(float) for X in (H, L, C, VOL, ATR))
    for (i, line, A) in 找突破(h, l, c, v, a):
        seg = l[i + 1:i + 1 + WIN]; 深 = (line - np.nanmin(seg)) / A if len(seg) and A > 0 else np.nan
        ev.append((j, rows[i], line, A, 深, rows[min(i + WIN, len(rows) - 1)]))
ev = pd.DataFrame(ev, columns=["j", "t", "线", "A", "深", "走完t"]).sort_values("t").reset_index(drop=True)
done = ev.sort_values("走完t"); dt_ = done.走完t.to_numpy(); dd = done.深.to_numpy(); ptr = 0; 踩 = []; 合 = np.full(len(ev), np.nan)
for k, r in enumerate(ev.itertuples()):
    while ptr < len(done) and dt_[ptr] < r.t:
        if np.isfinite(dd[ptr]) and dd[ptr] >= -0.25: bisect.insort(踩, dd[ptr])
        ptr += 1
    if len(踩) >= 30: 合[k] = 踩[len(踩) // 2]
ev["合深度"] = 合; tt = ev.t.to_numpy(); jj = ev.j.to_numpy()
ev["在池"] = M[tt, jj]; ev["强_老"] = 强_老[tt, jj]; ev["adv60"] = adv60[tt, jj]; ev["灯"] = 灯[tt]; ev["在池1亿"] = adv20[tt, jj] >= 1e8
ev = ev[ev.在池].reset_index(drop=True)
print("够格的突破", len(ev), "强弱前两成", int((ev.强_老 <= 0.2).sum()), "合深度中位", round(float(np.nanmedian(ev.合深度)), 2), flush=True)
ev.to_parquet(os.path.join(HERE, "突破_HK.parquet"))


@njit(cache=True)
def 进场(O, L, C, j, t, lim):
    nd = C.shape[0]
    if lim < 0: return t, C[t, j]
    cnt = 0; d = t + 1
    while d < nd and cnt < 20:
        if not np.isnan(C[d, j]):
            cnt += 1
            if L[d, j] <= lim: return d, (min(O[d, j], lim) if not np.isnan(O[d, j]) else lim)
        d += 1
    return -1, 0.0


@njit(cache=True)
def 出场(O, H, L, C, j, k, E, S, maxh, 当天起):
    nd = C.shape[0]; ED = np.full(3, -1, np.int64); EF = np.zeros(3); EP = np.zeros(3)
    risk = E - S; tgt = E + 1.5 * risk; st = S; half = False; n = 0; last = k; ne = 0
    d = k if 当天起 else k + 1
    while d < nd:
        if np.isnan(C[d, j]): d += 1; continue
        if d > k: n += 1
        last = d
        if L[d, j] <= st:
            fp = min(O[d, j], st) if (d > k and not np.isnan(O[d, j])) else st
            ED[ne] = d; EF[ne] = -9.0; EP[ne] = fp; return ED, EF, EP
        if (not half) and H[d, j] >= tgt and d > k:
            ED[ne] = d; EF[ne] = -0.5; EP[ne] = max(O[d, j], tgt); ne += 1; half = True; st = E
        if n >= maxh: break
        d += 1
    ED[ne] = last; EF[ne] = -9.0; EP[ne] = C[last, j]; return ED, EF, EP


@njit(cache=True)
def 账户(C, J, K, E, A0, KEY, ED, EF, EP, d0, d1, fee, 税, maxpos):
    nd = C.shape[0]; N = J.shape[0]; eq = np.full(nd, np.nan); cash = 1e6; npos = np.zeros(nd)
    sh = np.zeros(N); plan = np.zeros(N); open_ = np.zeros(N, np.bool_); lastpx = np.zeros(N); cost0 = np.zeros(N); got = np.zeros(N); took = np.zeros(N, np.bool_)
    order = np.argsort(KEY); act = np.empty(N, np.int64); nact = 0; ntr = 0
    for d in range(d0, d1 + 1):
        a2 = 0
        for u in range(nact):
            q = act[u]
            for e in range(3):
                if ED[q, e] == d and (ED[q, e] > K[q] or e == 0):
                    if ED[q, e] == K[q] and not took[q]: continue
                    s_ = sh[q] if EF[q, e] < -1 else min(sh[q], plan[q] * 0.5)
                    v = s_ * EP[q, e] * (1 - fee - 税[d]); cash += v; got[q] += v; sh[q] -= s_
                    if EF[q, e] < -1: open_[q] = False
            if open_[q]: act[a2] = q; a2 += 1
        nact = a2; eqprev = eq[d - 1] if d > d0 else 1e6
        for q in order:
            if K[q] != d or nact >= maxpos: continue
            px = E[q]
            if not (A0[q] > 0): continue
            full = eqprev * 0.01 / (0.8 * A0[q])
            if full * px > 0.20 * eqprev: full = 0.20 * eqprev / px
            if full * px * (1 + fee + 税[d]) > cash: full = cash / (px * (1 + fee + 税[d]))
            if full * px < 0.002 * eqprev: continue
            c_ = full * px * (1 + fee + 税[d]); plan[q] = full; sh[q] = full; cash -= c_; cost0[q] = c_; open_[q] = True; took[q] = True; ntr += 1
            lastpx[q] = px; act[nact] = q; nact += 1
            # 当天就碰到止损（T+0）：当天走
            if ED[q, 0] == d and EF[q, 0] < -1:
                v = sh[q] * EP[q, 0] * (1 - fee - 税[d]); cash += v; got[q] += v; sh[q] = 0; open_[q] = False; nact -= 1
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


def 造单(rows):
    Q = []
    for r in rows.itertuples():
        lim = r.线 - r.合深度 * r.A if np.isfinite(r.合深度) else -1.0
        k, E = 进场(O, L, C, int(r.j), int(r.t), float(lim))
        if k < 0: continue
        a = ATR[k, r.j]; S = L[k, r.j] - BUF * a
        if not (E - S > 0) or not np.isfinite(S): continue
        ED, EF, EP = 出场(O, H, L, C, int(r.j), int(k), float(E), float(S), MAXH, True)
        A0 = ATR[k - 1, r.j] if k > 0 and np.isfinite(ATR[k - 1, r.j]) else a
        Q.append((int(r.j), int(k), float(E), float(S), float(A0), float(r.adv60 if np.isfinite(r.adv60) else 0), ED, EF, EP))
    return Q
def 打包(Q):
    if not Q: return [np.zeros(0, np.int64)] * 2 + [np.zeros(0)] * 4 + [np.zeros((0, 3), np.int64), np.zeros((0, 3)), np.zeros((0, 3))]
    return (np.array([q[0] for q in Q], np.int64), np.array([q[1] for q in Q], np.int64), np.array([q[2] for q in Q]), np.array([q[3] for q in Q]),
            np.array([q[4] for q in Q]), -np.array([q[5] for q in Q]), np.vstack([q[6] for q in Q]), np.vstack([q[7] for q in Q]), np.vstack([q[8] for q in Q]))
def 量(eq, d0, d1):
    s = pd.Series(eq[d0:d1 + 1], index=idx[d0:d1 + 1]).dropna(); yrs = len(s) / 245
    yr = s.groupby(s.index.year).agg(lambda x: x.iloc[-1]); prev = np.r_[s.iloc[0], yr.values[:-1]]; yr = yr / prev - 1
    out = dict(年化pct=round(((s.iloc[-1] / s.iloc[0]) ** (1 / yrs) - 1) * 100, 1), 最深回撤pct=round((s / s.cummax() - 1).min() * 100, 1),
               最差一年pct=round(yr.min() * 100, 1), 最差那年=int(yr.idxmin()), 赚钱年数=f"{int((yr > 0).sum())}/{len(yr)}")
    for y in (2008, 2015, 2018, 2020, 2021, 2022, 2024):
        if y in yr.index: out[str(y)] = round(yr[y] * 100, 1)
    return out
def 笔(took, cost0, got):
    m = took & (cost0 > 0); P = got[m] / cost0[m] - 1
    if len(P) == 0: return dict(成交笔数=0)
    g = P[P > 0].sum(); l_ = -P[P < 0].sum()
    return dict(成交笔数=int(m.sum()), 胜率pct=round(float((P > 0).mean() * 100), 1), 利润因子=round(float(g / l_), 2) if l_ > 0 else np.nan, 每笔平均pct=round(float(P.mean() * 100), 2))

段们 = [("2005–2014", "2005-01-04", "2014-12-31"), ("2015–2024", "2015-01-02", "2024-12-31"), ("2025–今天", "2025-01-02", "2026-12-18")]
rng = np.random.default_rng(1248); res = []
for 段, a, b in 段们:
    d0 = int(idx.searchsorted(pd.Timestamp(a))); d1 = int(idx.searchsorted(pd.Timestamp(b), side="right")) - 1
    e_ = ev[(ev.t >= d0) & (ev.t <= d1)]
    hs_ = pd.Series(hsiw[d0:d1 + 1]); 背景 = dict(恒指同期年化pct=round(((hs_.iloc[-1] / hs_.iloc[0]) ** (245 / len(hs_)) - 1) * 100, 1), 恒指最深回撤pct=round(float((hs_ / hs_.cummax() - 1).min() * 100), 1))
    for 档, rows, mp in (("原样（不加大盘开关）", e_[e_.强_老 <= 0.2], 10), ("原样 + 大盘开关（恒指向上的 200 日线）", e_[(e_.强_老 <= 0.2) & e_.灯], 10),
                         ("+ 开关 + 同时最多 4 只（Gemini）", e_[(e_.强_老 <= 0.2) & e_.灯], 4), ("+ 开关 + 池子成交额 ≥ 1 亿港元", e_[(e_.强_老 <= 0.2) & e_.灯 & e_.在池1亿], 10)):
        J, K, E, S, A0, KEY, ED, EF, EP = 打包(造单(rows))
        eq, npos, ntr, took, c0, got = 账户(C, J, K, E, A0, KEY, ED, EF, EP, d0, d1, FEE, 税, mp)
        r = dict(段=段, 档=档, 候选突破=len(rows), **量(eq, d0, d1), **笔(took, c0, got), 平均拿几只=round(float(np.nanmean(npos[d0:d1 + 1])), 1), 一年做几笔=round(ntr / ((d1 - d0 + 1) / 245), 1), **背景)
        if 档.startswith("原样 + "):
            mult = (E - S) / np.array([ATR[k, j] for j, k in zip(J, K)]); ys = []; pfs = []
            for s_ in range(100):
                R_ = []
                for q in range(len(J)):
                    k = K[q]; cand = np.flatnonzero(M[k] & np.isfinite(C[k]) & np.isfinite(ATR[k]))
                    if len(cand) == 0: continue
                    j2 = int(rng.choice(cand)); E2 = float(C[k, j2]); S2 = E2 - mult[q] * float(ATR[k, j2])
                    if not (E2 - S2 > 0): continue
                    ED2, EF2, EP2 = 出场(O, H, L, C, j2, int(k), E2, S2, MAXH, False)
                    A02 = ATR[k - 1, j2] if np.isfinite(ATR[k - 1, j2]) else ATR[k, j2]
                    R_.append((j2, int(k), E2, S2, float(A02), float(-KEY[q]), ED2, EF2, EP2))
                P_ = 打包(R_); eq2, _, _, t2, c2, g2 = 账户(C, P_[0], P_[1], P_[2], P_[4], P_[5], P_[6], P_[7], P_[8], d0, d1, FEE, 税, mp)
                ys.append(量(eq2, d0, d1)["年化pct"])
            ys = np.array(ys); r["随机100次里年化排第几"] = int((ys > r["年化pct"]).sum()) + 1; r["随机年化中位pct"] = round(float(np.median(ys)), 1)
        res.append(r); print({k: r[k] for k in ("段", "档", "年化pct", "最深回撤pct", "成交笔数")}, r.get("随机100次里年化排第几", ""), flush=True)
pd.DataFrame(res).to_csv(os.path.join(OUT, "表_原样搬_港股.csv"), index=False, encoding="utf-8-sig")

# ---------- 拿 N 天纯拿，比随机多赚多少（同《1245》） ----------
@njit(cache=True)
def 纯拿(C, j, k, N):
    n = 0; d = k + 1; last = k
    while d < C.shape[0]:
        if not np.isnan(C[d, j]):
            n += 1; last = d
            if n >= N: break
        d += 1
    return C[last, j], last
rows = []
for r in ev.itertuples():
    lim = r.线 - r.合深度 * r.A if np.isfinite(r.合深度) else -1.0
    k, E = 进场(O, L, C, int(r.j), int(r.t), float(lim))
    if k < 0: continue
    seg = next((n for n, a, b in 段们 if pd.Timestamp(a) <= idx[k] <= pd.Timestamp(b)), None)
    if seg is None: continue
    cand = np.flatnonzero(M[k] & np.isfinite(C[k]))
    for N in (5, 10, 20, 60, 120):
        px, dx = 纯拿(C, int(r.j), int(k), N); ret = px / E * (1 - FEE - 税[dx]) / (1 + FEE + 税[k]) - 1
        rr = []
        for _ in range(20):
            j2 = int(rng.choice(cand)); p2, d2 = 纯拿(C, j2, int(k), N); rr.append(p2 / C[k, j2])
        rnd = np.mean(rr) * (1 - FEE - 税[dx]) / (1 + FEE + 税[k]) - 1
        rows.append((seg, bool(r.强_老 <= 0.2), N, ret, rnd))
t = pd.DataFrame(rows, columns=["段", "强弱前两成", "拿几天", "策略", "随机"])
out = []
for (seg, s2, N), g in t.groupby(["段", "强弱前两成", "拿几天"]):
    out.append(dict(段=seg, 样本="强弱前两成" if s2 else "其余突破", 拿几天=N, 笔数=len(g), 策略平均pct=round(g.策略.mean() * 100, 2), 随机平均pct=round(g.随机.mean() * 100, 2), 多赚pct=round((g.策略 - g.随机).mean() * 100, 2)))
for (seg, N), g in t.groupby(["段", "拿几天"]):
    out.append(dict(段=seg, 样本="全部突破", 拿几天=N, 笔数=len(g), 策略平均pct=round(g.策略.mean() * 100, 2), 随机平均pct=round(g.随机.mean() * 100, 2), 多赚pct=round((g.策略 - g.随机).mean() * 100, 2)))
pd.DataFrame(out).to_csv(os.path.join(OUT, "表_港股拿几天.csv"), index=False, encoding="utf-8-sig")
print("ALL DONE", flush=True)
