# -*- coding: utf-8 -*-
"""《581》做多组合 · 小时线版（照技术面大师卡原样：日线和 4 小时定方向，1 小时找扳机）· 引擎外 · 只读
同一套程序跑两遍：
  小时线版：方向 = 前一个已经收完的交易日是「日线上涨」+ 最近一根已经收完的 4 小时线趋势向上；位置（这一段上涨、等待区）在 4 小时线上量；扳机、止损、出场在 1 小时线上。
  日线版：  把 4 小时、1 小时都换成日线，其余一行不改（方向 = 前一天日线上涨 + 当天收完的日线趋势向上）。
4 小时线怎么拼：美股按常规时段，每天两根 —— 9:30–13:30（4 根 1 小时线）、13:30–16:00（3 根，最后一根只有半小时）；半日市只有第一根。币按 UTC 00/04/08/12/16/20 整 4 小时。
只用已经收完的 K 线（防偷看，见 防偷看检查_1129.py）：
  · 第 i 根 1 小时线收盘进场时，只用到「收盘时刻 ≤ 第 i 根收盘」的 4 小时线：第 i 根正好是那根 4 小时线的最后一根，那根算收完；否则只到上一根。
  · 日线只用前一个交易日（今天还没收完）。V 形事件也是前一天收盘认出、第二天起才算。
  · 4 小时摆动低点 / 高点要右边 S 根 4 小时线都收完才算认出。
规则（卡里原文，第三节计划表、第二节五道闸、第六节定义；卡里没给死数的打 ★，跑相邻三档）：
  日线上涨：收盘 > 20 日线 > 50 日线、20 日线比 3 天前高（第一点五节）。
  ★ 4 小时趋势向上（卡里没写定义）：默认 = 4 小时 20 均线 > 50 均线、20 均线比 3 根前高；另试「再加收盘在 50 均线上」「只要 20 均线 > 50 均线」。
  V 形那套：方向 = 《465》转涨触发（跌 8%，照《491》/《560》认法，在日线上认）之后 60 个交易日内、没跌破这一轮最低点；不另加 4 小时趋势。
  这一段上涨：起点 = 最近一个认出的 4 小时摆动低点（★ 左右各 S=5 根，另试 2、3；卡里定义表写 2 根）；V 那套起点 = V 最低点那天。高点 = 起点之后到上一根 1 小时线的最高价。
  等待区：强弱三项（回踩用时 ≤ 上涨用时、回踩缩量、回踩期间收完的 4 小时线收盘都守在 4 小时 20 均线上）三项 0.382 / 两项 0.5 / 其余 0.618 起等；最低价跌破 0.786 作废。BTC、ETH 至少 0.5。
  扳机：1 小时线长下影收回（下影 ≥ 实体 2 倍、收在上半截）或看涨吞没，那根收盘进。美股只看常规时段。
  硬止损：扳机那根最低价 − 0.5 × 1 小时 ATR(14)。第一目标 = 这一段高点；第二目标 = 上方最近一个认出的 4 小时摆动高点，没有就「回踩低点 + 这一段长度」。
  盈亏比够：到第一目标 ≥ 1.3R，且一半第一目标一半第二目标加权 ≥ 2R。
  出场：到第一目标平 50%（BTC 65%、ETH 50%），剩下止损移到成本；到第二目标全平；★ 最多拿 60 个交易日（另试 40、120）。同一根里既碰止损又碰目标按先碰止损；跳空过止损按开盘价；单边成本 0.05%。
  同一只票同时一笔；加了位置以后同一段上涨只进一次。闸⑤（只做前两次回踩）没加。
逐个加（《581》的次序）：1 只有扳机 → 2 加方向 → 3 加位置（等待区）→ 4 加盈亏比。
单子按平仓日 ≤ 2021-12-31 挑：到 2021 年底还没平的不算（另报笔数）。"""
import os, sys, importlib.util
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.dirname(HERE))
import 做多组合_1128 as K0          # 《560》那份：指标、V 事件、一笔 都直接用
from 做多组合_1128 import 一笔 as 一笔0
FEE = 0.0005


@njit(cache=True)
def 均(x, n):
    m = len(x); out = np.full(m, np.nan)
    for i in range(n - 1, m): out[i] = x[i - n + 1:i + 1].mean()
    return out


@njit(cache=True)
def 真波幅(h, l, c, n=14):
    m = len(c); tr = np.empty(m)
    for i in range(m):
        pc = c[i - 1] if i > 0 else c[i]
        tr[i] = max(h[i] - l[i], abs(h[i] - pc), abs(l[i] - pc))
    return 均(tr, n)


@njit(cache=True)
def 核(o, h, l, c, v, kdone, bstart, dprev, dstart, 可进,
       o4, h4, l4, c4, v4, dUp, dLow, Vt, Vj,
       套, S, 趋势式, 起等下限, 缓冲, 平, 拿, fee, 起i, 止i):
    """小时线版和日线版共用。小周期 = o..v（扳机、出场）；大周期 = o4..v4（4 小时趋势、摆动点、守 20 均线）；日线 = dUp、dLow、V 事件。
    kdone[i] = 第 i 根小周期收盘时最近一根已经收完的大周期 K 线；bstart[k] = 大周期第 k 根里的第一根小周期；
    dprev[i] = 第 i 根所在交易日的前一个交易日（日线序号）；dstart[d] = 第 d 个交易日的第一根小周期（没有 = -1）。"""
    n = len(c); nb = len(c4)
    atr = 真波幅(h, l, c, 14)
    m20 = 均(c4, 20); m50 = 均(c4, 50)
    # 大周期摆动点：第 j 根要 j+S 收完才认出
    swl = np.zeros(nb, np.bool_); swh = np.zeros(nb, np.bool_)
    for j in range(S, nb - S):
        lo = True; hi = True
        for q in range(j - S, j + S + 1):
            if l4[q] < l4[j]: lo = False
            if h4[q] > h4[j]: hi = False
        swl[j] = lo; swh[j] = hi
    out = np.full((n, 10), np.nan)
    lastL = -1; seen = -1; vk = 0; curT = -1; curJ = -1
    for i in range(1, n):
        k = kdone[i]
        if k < 60: continue
        while seen < k - S:            # 新认出的摆动低点
            seen += 1
            if seen >= 0 and swl[seen]: lastL = seen
        d = dprev[i]
        if d < 0: continue
        # ---- 方向
        if 套 == 1:
            while vk < len(Vt) and Vt[vk] <= d:
                curT = Vt[vk]; curJ = Vj[vk]; vk += 1
            if curT < 0 or d - curT > 60: dirx = False
            else: dirx = True
        else:
            t4 = m20[k] > m50[k] and m20[k] > m20[k - 3]
            if 趋势式 == 1: t4 = t4 and c4[k] > m50[k]
            elif 趋势式 == 2: t4 = m20[k] > m50[k]
            dirx = dUp[d] and t4
        # ---- 这一段上涨
        st = -1; Lp = np.nan
        if 套 == 1:
            if curT >= 0 and d - curT <= 60 and dstart[curJ] >= 0:
                st = dstart[curJ]; Lp = dLow[curJ]
                bad = False
                for q in range(curJ + 1, d + 1):
                    if dLow[q] < Lp: bad = True; break
                if not bad:
                    for q in range(st, i + 1):
                        if l[q] < Lp: bad = True; break
                if bad: st = -1; dirx = False
        else:
            if lastL >= 0:
                st = bstart[lastL]; Lp = l4[lastL]
        Hx = -1; hv = -1.0
        if st >= 0:
            for q in range(st, i):
                if h[q] > hv: hv = h[q]; Hx = q
        E = c[i]
        body = abs(c[i] - o[i]); lw = min(o[i], c[i]) - l[i]
        trig = ((h[i] > l[i]) and lw >= 2 * body and c[i] >= (h[i] + l[i]) / 2) or (c[i] > o[i] and o[i - 1] > c[i - 1] and c[i] >= o[i - 1] and o[i] <= c[i - 1])
        zone = False; t2 = np.nan; mn = np.nan
        if Hx >= 0 and i > Hx and hv > Lp:
            leg = hv - Lp
            t_up = Hx - st; t_dn = i - Hx
            vu = v[st + 1:Hx + 1].mean() if Hx > st else 0.0; vd = v[Hx + 1:i + 1].mean()
            hold = True
            for q in range(kdone[Hx] + 1, k + 1):
                if c4[q] < m20[q]: hold = False
            mn = 1e18
            for q in range(Hx + 1, i + 1): mn = min(mn, l[q])
            sc = (t_dn <= t_up) + (vd < vu) + hold
            s0 = 0.382 if sc == 3 else (0.5 if sc == 2 else 0.618)
            s0 = max(s0, 起等下限)
            top = hv - s0 * leg; bot = hv - 0.786 * leg
            zone = mn >= bot and l[i] <= top and E < hv
            t2 = 1e18
            for q in range(max(0, k - S - 500), k - S + 1):
                if q >= 0 and swh[q] and h4[q] > hv and h4[q] < t2: t2 = h4[q]
            if t2 == 1e18: t2 = mn + leg
            if t2 <= hv: t2 = hv + 0.5 * leg
        if i < 起i or i > 止i or not 可进[i] or np.isnan(atr[i]): continue
        if not (trig or (dirx and zone)): continue
        S_ = l[i] - 缓冲 * atr[i]; R = E - S_
        if R <= 0: continue
        if Hx >= 0 and (zone or hv > E + 0.25 * atr[i]) and hv > E:
            T1 = hv; T2 = t2 if not np.isnan(t2) else hv + (hv - E)
        else:
            T1 = E + 1.5 * R; T2 = E + 3 * R
        rr = (T1 - E) >= 1.3 * R and (0.5 * (T1 - E) + 0.5 * (T2 - E)) >= 2.0 * R
        r, p, j, oe = 一笔0(o, h, l, c, i, E, S_, T1, T2, 平, 拿, fee)
        out[i, 0] = r; out[i, 1] = p; out[i, 2] = j; out[i, 3] = oe
        out[i, 4] = trig; out[i, 5] = dirx; out[i, 6] = zone; out[i, 7] = rr
        out[i, 8] = st * 1.0 * 1e6 + (Hx if Hx >= 0 else 0); out[i, 9] = R / E
    return out


def 拼4小时(H, 币=False):
    """H：一只票的 1 小时线（t = 开始时间，美东 naive 或 UTC naive），按 t 排好。返回 大周期 OHLCV、kdone、bstart。"""
    t = H.t
    if 币:
        key = t.dt.floor("4h")
    else:
        mm = t.dt.hour * 60 + t.dt.minute
        key = t.dt.normalize() + pd.to_timedelta(np.where(mm < 13 * 60 + 30, 9 * 60 + 30, 13 * 60 + 30), unit="m")
    kid = pd.factorize(key)[0]
    g = H.groupby(kid)
    B = pd.DataFrame({"open": g.open.first(), "high": g.high.max(), "low": g.low.min(), "close": g.close.last(), "volume": g.volume.sum()})
    # 最后一根：只有它本来就是这根 4 小时线的最后一根（美股 12:30、15:30 开始的那根；币 UTC 03/07/11/15/19/23 点）才算收完
    t_end = t.iloc[-1]
    end_ok = (t_end.hour % 4 == 3) if 币 else ((t_end.hour, t_end.minute) in ((12, 30), (15, 30)))
    last = np.r_[kid[1:] != kid[:-1], end_ok]
    kdone = np.where(last, kid, kid - 1).astype(np.int64)
    bstart = np.r_[0, np.flatnonzero(kid[1:] != kid[:-1]) + 1].astype(np.int64)
    return B, kdone, bstart


def 日线准备(Dd):
    """Dd：日线 OHLCV（index = 交易日）。返回 日线上涨、低点、V 事件（触发日序号、最低点日序号）。"""
    o, h, l, c = (Dd[x].to_numpy(np.float64) for x in ("open", "high", "low", "close"))
    v = Dd["volume"].fillna(0).to_numpy(np.float64) if "volume" in Dd else np.ones(len(c))
    atr, ma20, ma50, e20 = K0.指标(h, l, c, v)
    up = np.zeros(len(c), bool)
    up[3:] = (c[3:] > ma20[3:]) & (ma20[3:] > ma50[3:]) & (ma20[3:] > ma20[:-3])
    up &= ~np.isnan(ma50)
    Vt, Vj = K0.V事件(h, l, c, atr, e20)
    return up, l, Vt, Vj


def 跑一只(H, Dd, 可进日, 套, 币=False, 日线版=False, S=5, 趋势式=0, 起等下限=0.0, 平=0.5, 拿天=60, 起="2015-01-01", 止="2021-12-31"):
    """H = 1 小时线（小时线版用）；Dd = 日线。可进日 = 可以进场的交易日集合（流动性池中档），None = 都可以。"""
    Dd = Dd.dropna(subset=["open", "high", "low", "close"])
    up, dl, Vt, Vj = 日线准备(Dd)
    didx = Dd.index
    if 日线版:
        X = Dd.loc[:止].copy(); X["t"] = X.index
        n = len(X); kdone = np.arange(n, dtype=np.int64); bstart = np.arange(n, dtype=np.int64); B = X
        dprev = np.arange(n, dtype=np.int64) - 1; dstart = np.arange(len(didx), dtype=np.int64); 每天根 = 1
    else:
        X = H.reset_index(drop=True)
        B, kdone, bstart = 拼4小时(X, 币)
        day = X.t.dt.normalize().to_numpy()
        pos = np.searchsorted(didx.values, day)            # 当天在日线里的序号
        dprev = (pos - 1).astype(np.int64)
        ok = (pos < len(didx)) & (didx.values[np.minimum(pos, len(didx) - 1)] == day)
        dprev[~ok] = -1
        dstart = np.full(len(didx), -1, np.int64)
        first = np.r_[True, day[1:] != day[:-1]]
        pf = pos[first & ok]; dstart[pf] = np.flatnonzero(first & ok)
        每天根 = 24 if 币 else 7
    if len(X) < 300: return None
    o, h, l, c = (X[x].to_numpy(np.float64) for x in ("open", "high", "low", "close")); v = X["volume"].fillna(0).to_numpy(np.float64)
    tt = X.t.to_numpy()
    k_ = np.ones(len(X), bool) if 可进日 is None else pd.Index(pd.to_datetime(tt).normalize()).isin(可进日)
    a = int(np.searchsorted(tt, np.datetime64(pd.Timestamp(起)))); b = len(X) - 1
    out = 核(o, h, l, c, v, kdone, bstart, dprev, dstart, k_,
            B.open.to_numpy(np.float64), B.high.to_numpy(np.float64), B.low.to_numpy(np.float64), B.close.to_numpy(np.float64), B.volume.fillna(0).to_numpy(np.float64),
            up, dl.astype(np.float64), Vt.astype(np.int64), Vj.astype(np.int64),
            套, S, 趋势式, 起等下限, 0.5, 平, 拿天 * 每天根, FEE, a, b)
    ii = np.flatnonzero(~np.isnan(out[:, 0]))
    if not len(ii): return None
    Y = pd.DataFrame(out[ii], columns=["R", "pct", "出", "期末没走完", "扳", "向", "区", "比", "段号", "风险占价"])
    Y["进"] = ii; Y["进时"] = tt[ii]; Y["出时"] = tt[Y["出"].astype(int).to_numpy()]
    for x in ("扳", "向", "区", "比", "期末没走完"): Y[x] = Y[x] > 0
    return Y


def 挑(X, 步):
    """《581》次序：1 扳机 → 2 + 方向 → 3 + 位置 → 4 + 盈亏比。同一只同时一笔；第 3 步起同一段只进一次。"""
    m = X["扳"].to_numpy().copy()
    if 步 >= 2: m &= X["向"].to_numpy()
    if 步 >= 3: m &= X["区"].to_numpy()
    if 步 >= 4: m &= X["比"].to_numpy()
    Y = X[m]; keep = []; busy = -1; used = set()
    for r in Y.itertuples():
        if r.进 <= busy: continue
        if 步 >= 3 and r.段号 in used: continue
        keep.append(r.Index); busy = int(r.出); used.add(r.段号)
    return X.loc[keep]
