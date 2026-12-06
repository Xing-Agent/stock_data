# -*- coding: utf-8 -*-
"""《784》第四包（乙 · 报告 940）的核心：一个能加仓、减仓、换仓位算法、加大环境开关的账户（乙 · 2026-12-06）

底子 = 丁《961》的「950 不偷看」账户，一点不改：100 万起，最多 10 只，每笔 1% 净值风险 ÷（0.8 × 成交前一天 14 日 ATR），单只 ≤ 20%，
进出各 5 个基点，钱不够就少买，同一天先买 60 天成交额大的。单子 = 强弱老定义前 20% + 等回踩 + 1.5R 平一半挪成本 + 最多 120 天。
在这上面一次只多一样：
  · 开[d]：这天能不能开新单（大环境开关；都用前一天收盘的数）
  · 起仓[q]：首笔买默认的几成（欧奈尔 / 金字塔写法一 = 0.5）
  · 腿（加仓）：LQ 哪一笔、LD 哪天、LP 价、LF 加默认整仓的几成；加的那份跟这一笔最后一次全卖一起走，不参与 1.5R 平一半
  · 减（减仓）：TQ、TD、TP、TF（卖掉当时持股的几成）
  · 份数算法：0 默认；1 = 1% ÷（kA × ATR）；2 = 每只一样多的钱（w × 净值）
  · 连亏 / 回撤减半：连亏 nL 笔或回撤 dd，之后每笔风险 × 0.5，净值回到触发时的高点再恢复
  · 同板块上限：同一板块同时最多 kS 笔，且这几笔没挪成本的风险加起来 ≤ rS
"""
import numpy as np
from numba import njit

起始 = 1_000_000.0


@njit(cache=True)
def 账户(C, ED, EF, EP, RPS, A0, JJ, KEY, 用, M, 开, 起仓, LQ, LD, LP, LF, TQ, TD, TP, TF,
       份法, kA, w, nL, ddL, 板, kS, rS, 单只顶, d0, d1, fee):
    nd = C.shape[0]; N = ED.shape[0]; NL = LQ.shape[0]; NT = TQ.shape[0]
    eq = np.full(nd, np.nan); npos = np.zeros(nd); inv = np.zeros(nd); cash = 起始; ntr = 0
    sh = np.zeros(N); plan = np.zeros(N); fullp = np.zeros(N); open_ = np.zeros(N, np.bool_); lastpx = np.zeros(N); rk = np.zeros(N)
    spent = np.zeros(N); got = np.zeros(N); taken = np.zeros(N, np.bool_); eq_in = np.zeros(N); 减半中 = np.zeros(N, np.bool_)
    lsh = np.zeros(NL); lopen = np.zeros(NL, np.bool_); lfill = np.zeros(NL, np.bool_); lpnl = np.zeros(NL); lcost = np.zeros(NL)
    tdone = np.zeros(NT, np.bool_)
    # 每笔挂着的腿（按 LQ 排好）
    order = np.argsort(KEY); first = ED[:, 0]; cnt = np.zeros(nd + 1, np.int64)
    for q in range(N):
        if 用[q] and first[q] >= 0: cnt[first[q] + 1] += 1
    for d in range(nd): cnt[d + 1] += cnt[d]
    buck = np.empty(cnt[nd], np.int64); fill = cnt[:-1].copy()
    for q in order:
        if 用[q] and first[q] >= 0: buck[fill[first[q]]] = q; fill[first[q]] += 1
    lc = np.zeros(nd + 1, np.int64)
    for l in range(NL): lc[LD[l] + 1] += 1
    for d in range(nd): lc[d + 1] += lc[d]
    lb = np.empty(NL, np.int64); lf_ = lc[:-1].copy()
    for l in range(NL): lb[lf_[LD[l]]] = l; lf_[LD[l]] += 1
    tc = np.zeros(nd + 1, np.int64)
    for u in range(NT): tc[TD[u] + 1] += 1
    for d in range(nd): tc[d + 1] += tc[d]
    tb = np.empty(NT, np.int64); tf_ = tc[:-1].copy()
    for u in range(NT): tb[tf_[TD[u]]] = u; tf_[TD[u]] += 1
    # 每笔的腿列表（CSR）
    qc = np.zeros(N + 1, np.int64)
    for l in range(NL): qc[LQ[l] + 1] += 1
    for q in range(N): qc[q + 1] += qc[q]
    qb = np.empty(NL, np.int64); qf = qc[:-1].copy()
    for l in range(NL): qb[qf[LQ[l]]] = l; qf[LQ[l]] += 1
    act = np.empty(N, np.int64); nact = 0
    peak = 起始; 连亏 = 0; 半 = False; 恢复线 = 0.0
    for d in range(d0, d1 + 1):
        eqprev = eq[d - 1] if d > d0 else 起始
        if eqprev > peak: peak = eqprev
        if 半 and eqprev >= 恢复线: 半 = False; 连亏 = 0
        if (not 半) and ((nL > 0 and 连亏 >= nL) or (ddL > 0 and eqprev < peak * (1 - ddL))): 半 = True; 恢复线 = peak
        # 1) 减仓（开盘就做，排在当天出场前面：同一天又碰止损的，按先减后出算，偏保守）
        for b in range(tc[d], tc[d + 1]):
            u = tb[b]; q = TQ[u]
            if open_[q] and sh[q] > 0:
                s_ = sh[q] * TF[u]; v = s_ * TP[u] * (1 - fee); cash += v; got[q] += v; sh[q] -= s_; tdone[u] = True
        # 2) 老仓的出场事件；这一笔当天全走的，当天该加的那份按「先买进去、再按出场价一起走」算（偏保守）
        a2 = 0
        for u in range(nact):
            q = act[u]
            for e in range(1, 4):
                if ED[q, e] == d and open_[q]:
                    px = EP[q, e]; f = EF[q, e]; s_ = sh[q] if f < -1 else min(sh[q], plan[q] * (-f))
                    cash += s_ * px * (1 - fee); got[q] += s_ * px * (1 - fee); sh[q] -= s_; rk[q] = 0.0
                    if f < -1:
                        open_[q] = False
                        for bb in range(qc[q], qc[q + 1]):
                            l = qb[bb]
                            if LD[l] == d and not lfill[l]:
                                cur = 0.0
                                for b2 in range(qc[q], qc[q + 1]):
                                    if lopen[qb[b2]]: cur += lsh[qb[b2]] * LP[l]
                                cur += (sh[q] + s_) * LP[l]
                                want = LF[l] * fullp[q]; room = 单只顶 * eqprev - cur
                                if room <= 0: continue
                                if want * LP[l] > room: want = room / LP[l]
                                cost = want * LP[l] * (1 + fee)
                                if cost > cash: want = cash / (LP[l] * (1 + fee)); cost = cash
                                if want * LP[l] < 0.002 * eqprev: continue
                                lsh[l] = want; lopen[l] = True; lfill[l] = True; lcost[l] = cost; cash -= cost; spent[q] += cost
                        for b in range(qc[q], qc[q + 1]):
                            l = qb[b]
                            if lopen[l]:
                                v = lsh[l] * px * (1 - fee); cash += v; got[q] += v; lpnl[l] = v - lcost[l]; lopen[l] = False; lsh[l] = 0.0
                        p_ = got[q] - spent[q]
                        if p_ < 0: 连亏 += 1
                        else: 连亏 = 0
            if open_[q]: act[a2] = q; a2 += 1
        nact = a2
        # 3) 加仓（排在当天出场后面、开新单前面）
        for b in range(lc[d], lc[d + 1]):
            l = lb[b]; q = LQ[l]
            if not open_[q]: continue
            px = LP[l]; want = LF[l] * fullp[q]
            cur = sh[q] * px
            for bb in range(qc[q], qc[q + 1]):
                if lopen[qb[bb]]: cur += lsh[qb[bb]] * px
            room = 单只顶 * eqprev - cur
            if room <= 0: continue
            if want * px > room: want = room / px
            cost = want * px * (1 + fee)
            if cost > cash: want = cash / (px * (1 + fee)); cost = cash
            if want * px < 0.002 * eqprev: continue
            lsh[l] = want; lopen[l] = True; lfill[l] = True; lcost[l] = cost; cash -= cost; spent[q] += cost
        # 4) 开新单
        tot = 0.0
        for u in range(nact): tot += rk[act[u]]
        if 开[d]:
            for b in range(cnt[d], cnt[d + 1]):
                if nact >= 10: break
                q = buck[b]; px = EP[q, 0]; r1 = 0.01 * M[q] * (0.5 if 半 else 1.0)
                if r1 <= 0 or not (A0[q] > 0): continue
                if 板[q] >= 0 and kS > 0:
                    n_ = 0; rr = 0.0
                    for u in range(nact):
                        if 板[act[u]] == 板[q]: n_ += 1; rr += rk[act[u]]
                    if n_ >= kS: continue
                    if rr + eqprev * r1 > rS * eqprev: continue   # 新单风险按下单时的估计（1% 净值）算，真止损要成交当天收盘才知道
                if 份法 == 0: full = eqprev * r1 / (0.8 * A0[q])
                elif 份法 == 1: full = eqprev * r1 / (kA * A0[q])
                else: full = w * eqprev / px * (0.5 if 半 else 1.0) * M[q]
                if full * px > 0.20 * eqprev: full = 0.20 * eqprev / px
                fp = full; full = full * 起仓[q]
                cost = full * px * (1 + fee)
                if cost > cash: full = cash / (px * (1 + fee)); cost = cash
                if full * px < 0.002 * eqprev: continue
                plan[q] = full; fullp[q] = fp; sh[q] = full; cash -= cost; spent[q] += cost; open_[q] = True; ntr += 1; taken[q] = True
                eq_in[q] = eqprev; 减半中[q] = 半
                rk[q] = full * RPS[q]; tot += rk[q]
                lastpx[q] = C[d, JJ[q]] if not np.isnan(C[d, JJ[q]]) else px; act[nact] = q; nact += 1
                for e in range(1, 4):
                    if ED[q, e] == d and EF[q, e] < 0:
                        v = sh[q] * EP[q, e] * (1 - fee); cash += v; got[q] += v; sh[q] = 0.0; open_[q] = False; rk[q] = 0.0
                        if got[q] - spent[q] < 0: 连亏 += 1
                        else: 连亏 = 0
        # 5) 记净值
        val = cash; iv = 0.0; a2 = 0
        for u in range(nact):
            q = act[u]
            if open_[q]:
                p = C[d, JJ[q]]
                if not np.isnan(p): lastpx[q] = p
                iv += sh[q] * lastpx[q]
                for b in range(qc[q], qc[q + 1]):
                    if lopen[qb[b]]: iv += lsh[qb[b]] * lastpx[q]
                act[a2] = q; a2 += 1
        nact = a2; val += iv; eq[d] = val; npos[d] = nact; inv[d] = iv / val if val > 0 else 0.0
    return eq, npos, inv, ntr, taken, spent, got, eq_in, 减半中, lfill, lpnl, lcost, tdone


# ---------- 每笔自己的路径：哪天加、加多少 ----------
@njit(cache=True)
def 腿_价位(O, H, C, j, k, X, B, lv, fr, 要保本, 顶价, out_d, out_p, out_f, out_be):
    """挂好的买入停止单：到价就按 max(开盘, 价位) 成交。出场那天也算（同一天到价又止损，按买进去再止损算）。要保本 = 只在平了一半、挪了成本以后（B 那天之后）才加。顶价 = 超过就不再加。"""
    i = 0; m = 0
    for d in range(k + 1, X + 1):
        if i >= lv.shape[0]: break
        if np.isnan(H[d, j]): continue
        if 要保本 and d <= B: continue
        while i < lv.shape[0] and H[d, j] >= lv[i]:
            px = lv[i] if np.isnan(O[d, j]) else max(O[d, j], lv[i])
            if px > 顶价: return m
            out_d[m] = d; out_p[m] = px; out_f[m] = fr[i]; out_be[m] = d > B; m += 1; i += 1
    return m


@njit(cache=True)
def 腿_新平台(O, H, C, j, t, k, X, B, P, 最多, fr, 要保本, out_d, out_p, out_f, out_be):
    """新平台：从突破那天起的最高价 HH；连着 P 天没创新高算横出一个平台；之后哪天最高价过 HH（挂在 HH 的买入停止单）就加。最多加 最多 次。"""
    HH = -1.0; last = t
    for d in range(t, k + 1):
        if not np.isnan(H[d, j]) and H[d, j] > HH: HH = H[d, j]; last = d
    m = 0
    for d in range(k + 1, X + 1):
        if np.isnan(H[d, j]): continue
        if H[d, j] > HH:
            if d - 1 - last >= P and m < 最多 and ((not 要保本) or d > B):
                px = HH if np.isnan(O[d, j]) else max(O[d, j], HH)
                out_d[m] = d; out_p[m] = px; out_f[m] = fr; out_be[m] = d > B; m += 1
            HH = H[d, j]; last = d
    return m


@njit(cache=True)
def 腿_回踩50(O, L, C, V, MA50, V50, j, k, X, B, fr, 量比, 要保本, out_d, out_p, out_f, out_be):
    """进场后第一次碰到 50 日线（最低 ≤ 50 日线）：那天收盘守在线上、量 < 量比 × 前 50 天均量 → 第二天开盘加；第一次碰线没守住就不加。"""
    for d in range(k + 1, X):
        if np.isnan(L[d, j]) or np.isnan(MA50[d, j]): continue
        if L[d, j] <= MA50[d, j]:
            if C[d, j] >= MA50[d, j] and V[d, j] < 量比 * V50[d, j] and ((not 要保本) or d + 1 > B) and not np.isnan(O[d + 1, j]):
                out_d[0] = d + 1; out_p[0] = O[d + 1, j]; out_f[0] = fr; out_be[0] = d + 1 > B; return 1
            return 0
    return 0


@njit(cache=True)
def 减_离200(O, C, V, MA200, V50, j, k, X, 倍, 量倍):
    """收盘 ≥ 倍 × 200 日线、量 ≥ 量倍 × 前 50 天均量、收盘不高于前一天（涨不动）→ 第二天开盘卖三分之一。只减一次。返回 (天, 价)。"""
    for d in range(k + 1, X):
        if np.isnan(C[d, j]) or np.isnan(MA200[d, j]) or np.isnan(C[d - 1, j]) or np.isnan(V50[d, j]): continue
        if C[d, j] >= 倍 * MA200[d, j] and V[d, j] >= 量倍 * V50[d, j] and C[d, j] <= C[d - 1, j] and not np.isnan(O[d + 1, j]):
            return d + 1, O[d + 1, j]
    return -1, 0.0
