# -*- coding: utf-8 -*-
"""《1037》成本版：进出成本按 FE[天, 票]（每只票每天自己的单边成本）算；其他和 引擎_1211 一样。
原说明：《1031》融合派重做用的日线账户（跑批-5 · 2026-12-11）。不用 engine/，照 probe/大盘强弱换尺子_1201 的路子另写。

一天的先后：
  开盘 → 先卖前一天收盘就定了要走的（按开盘价）→ 再买前一天收盘出的信号（按开盘价，按优先分数排，空位不够就不买）
  → 盘中碰止损按 min(开盘, 止损) 走（当天买的当天也算）→ 收盘更新吊灯、看收盘离场条件、拿满天数，定下明天开盘走的 → 记净值 → 收盘出明天的买入信号。
仓位：份法 0 = 每笔买账户的 w（按前一天收盘的净值）；份法 1 = 每笔亏 1%（股数 = 1% 净值 ÷ 初始止损距离），单只不超过 20%。进出各 5 个基点。
"""
import numpy as np
from numba import njit

起始 = 1_000_000.0


@njit(cache=True)
def 跑(O, H, L, C, ATR, 信号, 优先, 收盘走, k止损, 吊灯, 吊灯倍, 最多天, 份法, w, 最多只, d0, d1, FE):
    nd, ns = C.shape
    eq = np.full(nd, np.nan); 用钱 = np.zeros(nd); cash = 起始
    持 = np.zeros(ns, np.bool_); 股 = np.zeros(ns); 进天 = np.full(ns, -1, np.int64); 进价 = np.zeros(ns); 止 = np.zeros(ns); 高 = np.zeros(ns)
    明走 = np.zeros(ns, np.bool_); 上价 = np.zeros(ns); 成本 = np.zeros(ns); 权 = np.zeros(ns)
    # 成交记录
    cap = 200000; T_s = np.zeros(cap, np.int64); T_a = np.zeros(cap, np.int64); T_b = np.zeros(cap, np.int64); T_pa = np.zeros(cap); T_pb = np.zeros(cap)
    T_w = np.zeros(cap); T_pnl = np.zeros(cap); T_typ = np.zeros(cap, np.int64); nt = 0
    待买 = np.zeros(0, np.int64)
    for d in range(d0, d1 + 1):
        eqprev = eq[d - 1] if d > d0 else 起始
        # 1) 开盘卖
        for j in range(ns):
            if 持[j] and 明走[j]:
                px = O[d, j] if not np.isnan(O[d, j]) else 上价[j]
                v = 股[j] * px * (1 - FE[d, j]); cash += v
                T_s[nt] = j; T_a[nt] = 进天[j]; T_b[nt] = d; T_pa[nt] = 进价[j]; T_pb[nt] = px; T_w[nt] = 权[j]; T_pnl[nt] = v - 成本[j]; T_typ[nt] = 0 if not np.isnan(O[d, j]) else 2; nt += 1
                持[j] = False; 明走[j] = False
        # 2) 开盘买
        n持 = 0
        for j in range(ns):
            if 持[j]: n持 += 1
        for k in range(待买.shape[0]):
            if n持 >= 最多只: break
            j = 待买[k]
            if 持[j] or np.isnan(O[d, j]) or O[d, j] <= 0 or np.isnan(ATR[d - 1, j]): continue
            px = O[d, j]; sd = k止损 * ATR[d - 1, j] if k止损 > 0 else 0.0
            if 份法 == 0: sh = w * eqprev / px
            else:
                if sd <= 0: continue
                sh = 0.01 * eqprev / sd
            if sh * px > 0.20 * eqprev and 份法 == 1: sh = 0.20 * eqprev / px
            c_ = sh * px * (1 + FE[d, j])
            if c_ > cash: sh = cash / (px * (1 + FE[d, j])); c_ = cash
            if sh * px < 0.002 * eqprev: continue
            cash -= c_; 持[j] = True; 股[j] = sh; 进天[j] = d; 进价[j] = px; 成本[j] = c_; 权[j] = c_ / eqprev
            止[j] = px - sd if sd > 0 else -1.0; 高[j] = px; 上价[j] = px; n持 += 1
        # 3) 盘中止损、4) 收盘
        iv = 0.0
        for j in range(ns):
            if not 持[j]: continue
            if 止[j] > 0 and not np.isnan(L[d, j]) and L[d, j] <= 止[j]:
                px = min(O[d, j], 止[j]) if not np.isnan(O[d, j]) else 止[j]
                v = 股[j] * px * (1 - FE[d, j]); cash += v
                T_s[nt] = j; T_a[nt] = 进天[j]; T_b[nt] = d; T_pa[nt] = 进价[j]; T_pb[nt] = px; T_w[nt] = 权[j]; T_pnl[nt] = v - 成本[j]; T_typ[nt] = 1; nt += 1
                持[j] = False; 明走[j] = False; continue
            if np.isnan(C[d, j]):
                明走[j] = True; iv += 股[j] * 上价[j]; continue      # 停牌 / 退市：下一个有价的开盘走，没有就按最后价
            上价[j] = C[d, j]; iv += 股[j] * C[d, j]
            if 吊灯 == 1: 高[j] = max(高[j], H[d, j])
            elif 吊灯 == 2: 高[j] = max(高[j], C[d, j])
            if 吊灯 > 0 and not np.isnan(ATR[d, j]):
                s2 = 高[j] - 吊灯倍 * ATR[d, j]
                if s2 > 止[j]: 止[j] = s2
            if 收盘走[d, j] or (最多天 > 0 and d - 进天[j] + 1 >= 最多天): 明走[j] = True
        eq[d] = cash + iv; 用钱[d] = iv / eq[d] if eq[d] > 0 else 0.0
        # 5) 收盘出信号
        c = 0
        for j in range(ns):
            if 信号[d, j] and not 持[j]: c += 1
        cand = np.empty(c, np.int64); sc = np.empty(c); c = 0
        for j in range(ns):
            if 信号[d, j] and not 持[j]: cand[c] = j; sc[c] = -优先[d, j]; c += 1
        待买 = cand[np.argsort(sc, kind="mergesort")]
    return eq, 用钱, T_s[:nt], T_a[:nt], T_b[:nt], T_pa[:nt], T_pb[:nt], T_w[:nt], T_pnl[:nt], T_typ[:nt]


@njit(cache=True)
def 随机重放(O, C, 池, Ta, Tb, Tw, Ttyp, d0, d1, FE, seed):
    """同样的进场日、同样拿到哪天、同样占净值多少，只把买哪只换成那天池子里随机一只（按进场日开盘买；原来开盘走的按那天开盘卖、盘中止损的按那天收盘卖）。"""
    np.random.seed(seed); nd, ns = C.shape; n = Ta.shape[0]
    eq = np.full(nd, np.nan); cash = 起始
    sym = np.full(n, -1, np.int64); sh = np.zeros(n); last = np.zeros(n); 开 = np.zeros(n, np.bool_)
    order = np.argsort(Ta, kind="mergesort")
    p = 0
    for d in range(d0, d1 + 1):
        eqprev = eq[d - 1] if d > d0 else 起始
        for i in range(n):
            if 开[i] and Tb[i] == d and Ttyp[i] == 0:
                px = O[d, sym[i]] if not np.isnan(O[d, sym[i]]) else last[i]
                cash += sh[i] * px * (1 - FE[d, sym[i]]); 开[i] = False
        while p < n and Ta[order[p]] <= d:
            i = order[p]; p += 1
            if Ta[i] < d: continue
            for _ in range(50):
                j = np.random.randint(0, ns)
                if 池[d - 1, j] and not np.isnan(O[d, j]) and O[d, j] > 0: break
            else:
                continue
            c_ = Tw[i] * eqprev
            if c_ > cash: c_ = cash
            if c_ <= 0: continue
            sym[i] = j; sh[i] = c_ / (O[d, j] * (1 + FE[d, j])); cash -= c_; last[i] = O[d, j]; 开[i] = True
        iv = 0.0
        for i in range(n):
            if not 开[i]: continue
            j = sym[i]
            if not np.isnan(C[d, j]): last[i] = C[d, j]
            if Tb[i] == d and Ttyp[i] == 1:
                cash += sh[i] * last[i] * (1 - FE[d, j]); 开[i] = False; continue
            iv += sh[i] * last[i]
        eq[d] = cash + iv
    return eq


@njit(cache=True)
def 定票重放(O, C, sym0, Ta, Tb, Tw, Ttyp, 池, d0, d1, FE, seed, 随机, 归零):
    """给定的单子（票、进场日、走的那天、占净值多少）重放成一个账户；随机=True 时把票换成那天池子里随机一只。按进场日开盘买；Ttyp=0 那天开盘卖，=1 那天收盘卖。"""
    np.random.seed(seed); nd, ns = C.shape; n = Ta.shape[0]
    eq = np.full(nd, np.nan); 用 = np.zeros(nd); cash = 起始
    sym = sym0.copy(); sh = np.zeros(n); last = np.zeros(n); 开 = np.zeros(n, np.bool_); pnl = np.zeros(n); 成 = np.zeros(n); done = np.zeros(n, np.bool_)
    order = np.argsort(Ta, kind="mergesort"); p = 0
    for d in range(d0, d1 + 1):
        eqprev = eq[d - 1] if d > d0 else 起始
        for i in range(n):
            if 开[i] and Tb[i] == d and Ttyp[i] == 0:
                px = O[d, sym[i]] if not np.isnan(O[d, sym[i]]) else last[i]
                px = 0.0 if 归零[i] else px; v = sh[i] * px * (1 - FE[d, sym[i]]); cash += v; pnl[i] = v - 成[i]; 开[i] = False; done[i] = True
        while p < n and Ta[order[p]] <= d:
            i = order[p]; p += 1
            if Ta[i] < d: continue
            if 随机:
                ok = False
                for _ in range(50):
                    j = np.random.randint(0, ns)
                    if 池[d - 1, j] and not np.isnan(O[d, j]) and O[d, j] > 0: ok = True; break
                if not ok: continue
                sym[i] = j
            j = sym[i]
            if j < 0 or np.isnan(O[d, j]) or O[d, j] <= 0: continue
            c_ = Tw[i] * eqprev
            if c_ > cash: c_ = cash
            if c_ <= 0: continue
            sh[i] = c_ / (O[d, j] * (1 + FE[d, j])); cash -= c_; 成[i] = c_; last[i] = O[d, j]; 开[i] = True
        iv = 0.0
        for i in range(n):
            if not 开[i]: continue
            j = sym[i]
            if not np.isnan(C[d, j]): last[i] = C[d, j]
            if (Tb[i] == d and Ttyp[i] == 1) or d == d1:
                v = sh[i] * last[i] * (1 - FE[d, j])
                if Tb[i] == d and Ttyp[i] == 1:
                    cash += v; pnl[i] = v - 成[i]; 开[i] = False; done[i] = True; continue
            iv += sh[i] * last[i]
        eq[d] = cash + iv; 用[d] = iv / eq[d] if eq[d] > 0 else 0.0
    for i in range(n):
        if 开[i]: pnl[i] = sh[i] * last[i] * (1 - FE[d1, sym[i]]) - 成[i]; done[i] = True
    return eq, 用, pnl, done
