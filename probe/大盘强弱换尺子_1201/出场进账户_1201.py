# -*- coding: utf-8 -*-
"""《898》：「全程跟均线」「吊灯」两种出场放进账户里跑（丁 · 2026-12-01）

大白话：进场不变（箱体突破后等回踩接，《543》《880》的写法，补全的池子、含退市）。出场 7 种并排：
  老规矩（1.5 倍风险平一半、剩下挪到成本、最多 120 天）；
  跟均线（不设目标；先等收盘站上均线一次，之后收盘跌破就走；初始止损同老规矩；最多 250 天）—— 30 / 50 / 100 日线；
  吊灯（不设目标；止损 = 进场以来最高价 − k 倍 ATR，只往上挪；初始止损同老规矩；最多 250 天）—— k = 2.5 / 3 / 4。
账户两套都跑：
  950 套：单只最多 20%，按「1% 风险 ÷ 每股风险（进场价 − 初始止损）」下单，不筛价格和成交额，同一天先买成交额大的，空着的钱不算利息。
  952 套：单只最多 10%，取「10% 净值」和「1% 风险 ÷ 1.5 倍 ATR」里小的，只做收盘 ≥10 美元、20 日成交额 ≥2,000 万的，按新强弱排名先买，空着的钱算国债利息。
都不筛强弱、不加大盘，最多 10 只，进出各扣 5 个基点。一共 7 种出场 × 2 套账户 × 2 段 = 28 组。
顺带：单笔按 60 日成交额分三档，各报每笔赚多少、拿多久（不经过账户）。
用法：python3 出场进账户_1201.py
"""
import os, sys, io, json, time, importlib
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out3"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); A1 = importlib.import_module("账户_1201")
FEE = 0.0005; 起始 = 1_000_000.0; 最多 = 10


@njit(cache=True)
def 新出场(O, H, L, C, ATR, MA, j, k, E, S, 类, 参, ed, ef, ep):
    """类 1 = 跟均线（MA 传进来）；类 2 = 吊灯（参 = 几倍 ATR）。"""
    n = C.shape[0]; ed[0] = k; ef[0] = 1.0; ep[0] = E; st = S; 站上 = False; 高 = H[k, j]; last = k
    for d in range(k, min(n, k + 251)):
        if np.isnan(C[d, j]): continue
        if d > k:
            last = d
            if L[d, j] <= st:
                px = st if np.isnan(O[d, j]) else min(O[d, j], st); ed[1] = d; ef[1] = -9.0; ep[1] = px; return 2
            if 类 == 1 and 站上 and not np.isnan(MA[d, j]) and C[d, j] < MA[d, j]:
                ed[1] = d; ef[1] = -9.0; ep[1] = C[d, j]; return 2
        if 类 == 1 and not np.isnan(MA[d, j]) and C[d, j] > MA[d, j]: 站上 = True
        if 类 == 2:
            if H[d, j] > 高: 高 = H[d, j]
            if not np.isnan(ATR[d, j]):
                c_ = 高 - 参 * ATR[d, j]
                if c_ > st: st = c_
    ed[1] = last; ef[1] = -9.0; ep[1] = C[last, j]; return 2


def 造单(数, ev, 出场, MAs):
    O, H, L, C, ATR = 数["O"], 数["H"], 数["L"], 数["C"], 数["ATR"]
    N = len(ev); ED = np.full((N, 4), -1, np.int64); EF = np.zeros((N, 4)); EP = np.zeros((N, 4)); ok = np.zeros(N, bool); RPS = np.full(N, np.nan); A0 = np.full(N, np.nan)
    import re
    num = re.findall(r"[\d.]+", 出场)
    类, 参 = (0, 0) if 出场 == "老规矩" else ((1, int(num[0])) if 出场.startswith("跟均") else (2, float(num[0])))
    MA = MAs.get(参) if 类 == 1 else 数["ma50"]
    for q, r in enumerate(ev.itertuples()):
        j, t = int(r.j), int(r.t); lim = -1.0
        if np.isfinite(r.合占比) and r.合占比 >= 1 / 3 and np.isfinite(r.合深度): lim = r.线 - r.合深度 * r.A
        if lim < 0: k, E, S = t, C[t, j], L[t, j] - 0.5 * ATR[t, j]
        else:
            k = -1
            for d in range(t + 1, min(C.shape[0], t + 21)):
                if np.isfinite(L[d, j]) and L[d, j] <= lim: k = d; E = lim if np.isnan(O[d, j]) else min(O[d, j], lim); break
            if k < 0: continue
            S = L[k, j] - 0.5 * ATR[k, j]
        if not (E - S > 0) or not np.isfinite(S): continue
        ed = np.full(4, -1, np.int64); ef = np.zeros(4); ep = np.zeros(4)
        if 类 == 0: A1.我们的出场(O, H, L, C, j, k, E, S, ed, ef, ep)
        else: 新出场(O, H, L, C, ATR, MA, j, k, E, S, 类, float(参), ed, ef, ep)
        ED[q], EF[q], EP[q] = ed, ef, ep; ok[q] = True; RPS[q] = E - S; A0[q] = ATR[k, j]
    return ED, EF, EP, RPS, A0, ok


@njit(cache=True)
def 账户(C, ED, EF, EP, RPS, A0, JJ, KEY, 用, tb, d0, d1, 套):
    """套 0 = 950 那套；套 1 = 952 那套。返回净值、每天拿几只、资金用了几成、一共进了几笔。"""
    nd = C.shape[0]; N = ED.shape[0]; eq = np.full(nd, np.nan); npos = np.zeros(nd); inv = np.zeros(nd); cash = 起始; ntr = 0
    sh = np.zeros(N); plan = np.zeros(N); open_ = np.zeros(N, np.bool_); lastpx = np.zeros(N)
    order = np.argsort(KEY); first = ED[:, 0]; cnt = np.zeros(nd + 1, np.int64)
    for q in range(N):
        if 用[q] and first[q] >= 0: cnt[first[q] + 1] += 1
    for d in range(nd): cnt[d + 1] += cnt[d]
    buck = np.empty(cnt[nd], np.int64); fill = cnt[:-1].copy()
    for q in order:
        if 用[q] and first[q] >= 0: buck[fill[first[q]]] = q; fill[first[q]] += 1
    act = np.empty(N, np.int64); nact = 0
    for d in range(d0, d1 + 1):
        if 套 == 1 and d > d0: cash *= (1 + tb[d - 1] / 252.0)
        a2 = 0
        for u in range(nact):
            q = act[u]
            for e in range(1, 4):
                if ED[q, e] == d:
                    px = EP[q, e]; f = EF[q, e]; s_ = sh[q] if f < -1 else min(sh[q], plan[q] * (-f))
                    cash += s_ * px * (1 - FEE); sh[q] -= s_
                    if f < -1: open_[q] = False
            if open_[q]: act[a2] = q; a2 += 1
        nact = a2; eqprev = eq[d - 1] if d > d0 else 起始
        for b in range(cnt[d], cnt[d + 1]):
            if nact >= 最多: break
            q = buck[b]; px = EP[q, 0]
            if 套 == 0:
                if not (RPS[q] > 0): continue
                full = eqprev * 0.01 / RPS[q]
                if full * px > 0.20 * eqprev: full = 0.20 * eqprev / px
            else:
                if not (A0[q] > 0): continue
                full = min(0.10 * eqprev / px, 0.01 * eqprev / (1.5 * A0[q]))
            cost = full * px * (1 + FEE)
            if cost > cash: full = cash / (px * (1 + FEE)); cost = cash
            if full * px < 0.002 * eqprev: continue
            plan[q] = full; sh[q] = full; cash -= cost; open_[q] = True; ntr += 1
            lastpx[q] = C[d, JJ[q]] if not np.isnan(C[d, JJ[q]]) else px; act[nact] = q; nact += 1
            for e in range(1, 4):
                if ED[q, e] == d and EF[q, e] < 0: cash += sh[q] * EP[q, e] * (1 - FEE); sh[q] = 0.0; open_[q] = False
        val = cash; iv = 0.0; a2 = 0
        for u in range(nact):
            q = act[u]
            if open_[q]:
                p = C[d, JJ[q]]
                if not np.isnan(p): lastpx[q] = p
                iv += sh[q] * lastpx[q]; act[a2] = q; a2 += 1
        nact = a2; val += iv; eq[d] = val; npos[d] = nact; inv[d] = iv / val if val > 0 else 0.0
    return eq, npos, inv, ntr


def 单笔(ED, EF, EP, RPS, ok):
    R = np.full(len(ok), np.nan); P = np.full(len(ok), np.nan); D = np.full(len(ok), np.nan)
    for q in np.flatnonzero(ok):
        cash = 0.0; sh = 0.0
        for e in range(4):
            if ED[q, e] < 0: break
            f = EF[q, e]; px = EP[q, e]
            if f > 0: sh += f; cash -= f * px
            else: s_ = sh if f < -1 else -f; cash += s_ * px; sh -= s_
        R[q] = cash / RPS[q]; P[q] = cash / EP[q, 0] * 100 - 0.1; D[q] = ED[q][ED[q] >= 0].max() - ED[q, 0]
    return R, P, D


if __name__ == "__main__":
    t0 = time.time(); rows = []; 档 = []
    出场们 = ["老规矩", "跟均线30日线", "跟均线50日线", "跟均线100日线", "吊灯2.5倍ATR", "吊灯3倍ATR", "吊灯4倍ATR"]
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
        idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; C = 数["C"]; yrs = (d1 - d0 + 1) / 252
        Cs = pd.DataFrame(C); MAs = {n: Cs.rolling(n, min_periods=n).mean().to_numpy() for n in (30, 50, 100)}
        JJ = ev.j.to_numpy(np.int64); flt = (ev.收盘 >= 10).to_numpy() & (ev.adv20 >= 2e7).to_numpy()
        K950 = -ev.adv60.fillna(0).to_numpy(); K952 = ev.强_新.fillna(1.0).to_numpy()
        adv = ev.adv60.to_numpy(); q1, q2 = np.nanpercentile(adv, [100 / 3, 200 / 3])
        档位 = np.where(adv <= q1, "成交额小", np.where(adv <= q2, "成交额中", "成交额大"))
        for 出场 in 出场们:
            ED, EF, EP, RPS, A0, ok = 造单(数, ev, 出场, MAs)
            R, P, D = 单笔(ED, EF, EP, RPS, ok)
            for 套, 用, KEY in (("950套", ok, K950), ("952套", ok & flt, K952)):
                eq, npos, inv, ntr = 账户(C, ED, EF, EP, RPS, A0, JJ, KEY, 用, 数["tb3"], d0, d1, 0 if 套 == "950套" else 1)
                m = A1.量(eq, idx, None, d0, d1)
                rows.append(dict(段="2005-2014" if 段 == "一" else "2015-2021", 账户=套, 出场=出场, 候选笔数=int(用.sum()), **m,
                                 平均拿几只=round(float(npos[d0:d1 + 1].mean()), 1), 资金用了pct=round(float(inv[d0:d1 + 1].mean()) * 100, 1),
                                 一年做几笔=round(ntr / yrs, 1), 单笔每笔R=round(float(np.nanmean(R[用])), 3), 单笔每笔pct=round(float(np.nanmean(P[用])), 2),
                                 单笔平均拿几天=round(float(np.nanmean(D[用])), 1)))
            for g in ("成交额小", "成交额中", "成交额大"):
                m_ = ok & (档位 == g)
                档.append(dict(段="2005-2014" if 段 == "一" else "2015-2021", 出场=出场, 档=g, 笔数=int(m_.sum()), 每笔R=round(float(np.nanmean(R[m_])), 3),
                              每笔pct=round(float(np.nanmean(P[m_])), 2), 平均拿几天=round(float(np.nanmean(D[m_])), 1), 赚钱笔pct=round(float((R[m_] > 0).mean()) * 100, 1)))
            print(段, 出场, round(time.time() - t0), "秒", flush=True)
        档.append(dict(段="2005-2014" if 段 == "一" else "2015-2021", 出场="（分档线）", 档=f"60 日成交额三分位：{q1/1e6:.0f} / {q2/1e6:.0f} 百万美元"))
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "28组.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(档).to_csv(os.path.join(OUT, "按成交额分三档.csv"), index=False, encoding="utf-8-sig"); print("DONE", round(time.time() - t0))
