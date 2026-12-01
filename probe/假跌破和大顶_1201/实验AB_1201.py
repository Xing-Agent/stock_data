# -*- coding: utf-8 -*-
"""《810》第四节第 5 条（主 chat 12-01 12:10 定照做）：关键位拆成两个新实验。引擎外，engine/ 不动。
用法：python3 实验AB_1201.py A|B 股05|股15|ETF

A · 小箱子假跌破做多（只做个股）
  箱子 = 前 20 天：箱底 N = 最低收盘，箱顶 = 最高收盘。
  起点 t：收盘跌破箱底（c < N），这天收盘在 200 日线上方、200 日线比 20 天前高（向上）。
  跌破不超过 1.5 倍 ATR：t 起到站回那天，最低价都不低于 N − 1.5×ATR(t)，否则作废。
  站回：t+1 ~ t+7 里第一根收盘 ≥ N 的（记 m），次日（m+1）开盘买。
  止损：t 到 m 的最低价 − 0.5×ATR(m)。
  出场：碰到箱顶，或碰到 20 日线（进场那天 20 日线在进场价上方才算），先碰到哪个按那个价走（跳空按开盘）；最多拿 15 天，到期收盘走。
  成本单边 5 个基点。
  对照：同一天、同一池子里「收盘在向上的 200 日线上方」的票随机挑一只，次日开盘买；止损距离 = 同样多倍的 ATR（按那只票自己的 ATR）；
        目标 = 那只票的 20 天最高收盘或 20 日线，最多 15 天。笔数和日期跟真单一一对上，抽 1,000 次，比每笔 R。
B · 大顶颈线反抽做空（ETF + 个股）
  顶部横盘：在跌破那天 t 往前看 X 天（X 从 150 往下到 60，每次少 10 天，取最长的那个满足条件的）：
    这 X 天里最高收盘 ÷ 最低收盘 ≤ 1.25（算「横」）；颈线 N = 这 X 天的最低收盘；
    这 X 天之前一年（X 天窗口起点往前 252 天）的最低收盘到这 X 天最高收盘涨 ≥ 50%（ETF ≥ 30%）。
  派发日：t 之前 25 天里，收盘比前一天跌 ≥ 0.2% 且量比前一天大的天数 ≥ 5。
  跌破：收盘 < N − 0.3×ATR(t)。标普（SPY 复权收盘）在 200 日线下方：在进场那天判断。
  反抽：跌破后 20 天内第一根最高价 ≥ N − 0.5×ATR(t)（记 j）；之后 10 天内第一根「收阴（收 < 开）且收盘 < 前一天最低价、收盘 < N + 0.5×ATR」的（记 m），次日开盘空。
  止损：跌破次日到 m 的最高价 + 0.3×ATR(m)；另加收盘站回 N 上方就走。到 1.5 倍风险平一半、止损挪到成本，剩下收盘站上 20 日线就走，最多 250 天。
  对照：同一批跌破事件、同一时间，跌破后第 1~20 天里随机挑一天次日开盘空，止损和出场同样规矩，1,000 次。
个股池：2005–2014 用丁补全的池子（含退市），2015–2021 用 2015 那张面板；起点那天在流动性池（中档）里才算；剔留出池、剔《875》那 5 只那几段、
       剔持仓那段里收盘一天涨 ≥ 1.8 倍的（《608》#159）。2021-12-31 以后不读。
"""
import os, sys, json, io
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
KD = os.path.join(ROOT, "probe/关键位等确认_1201"); sys.path.insert(0, KD); import 核心_1201 as H
实验, 宇 = sys.argv[1], sys.argv[2]
FEE = 5e-4


@njit(cache=False)
def ma(c, n):
    out = np.full(len(c), np.nan)
    for i in range(n - 1, len(c)):
        s = 0.0; ok = True
        for p in range(i - n + 1, i + 1):
            if not np.isfinite(c[p]): ok = False; break
            s += c[p]
        if ok: out[i] = s / n
    return out


@njit(cache=False)
def 多出场(o, h, l, c, k, E, S, 顶, m20, 末):
    """A 的出场：k 当天开盘进；止损 S；目标 = 箱顶 / 20 日线（每天的 20 日线，进场那天它在进场价上方才算）；最多 15 天。返回 R（扣成本）, 出场日。"""
    risk = E - S
    if not (risk > 0): return np.nan, -1
    用20 = np.isfinite(m20[k]) and m20[k] > E
    for j in range(k, min(末, k + 15) + 1):
        if not np.isfinite(c[j]): continue
        oo = o[j] if (np.isfinite(o[j]) and j > k) else E
        if l[j] <= S:
            px = min(oo, S); return (px - E) / risk - (E + px) * FEE / risk, j
        tg = 顶
        if 用20 and np.isfinite(m20[j]) and m20[j] < tg: tg = m20[j]
        if h[j] >= tg and tg > E:
            px = max(oo, tg); return (px - E) / risk - (E + px) * FEE / risk, j
        if j == min(末, k + 15):
            return (c[j] - E) / risk - (E + c[j]) * FEE / risk, j
    return np.nan, -1


@njit(cache=False)
def 找A(o, h, l, c, atr, m20, m200, 始, 末, out):
    q = 0; t = 220
    while t <= 末 - 2:
        if t < 始 or not (np.isfinite(c[t]) and np.isfinite(atr[t]) and np.isfinite(m200[t]) and np.isfinite(m200[t - 20])): t += 1; continue
        N = np.inf; 顶 = -np.inf; ok = True
        for p in range(t - 20, t):
            if not np.isfinite(c[p]): ok = False; break
            N = min(N, c[p]); 顶 = max(顶, c[p])
        if not ok or not (c[t] < N and c[t] > m200[t] and m200[t] > m200[t - 20]): t += 1; continue
        底 = N - 1.5 * atr[t]; lo = l[t]; m = -1; 废 = lo < 底
        for p in range(t + 1, min(t + 7, 末 - 1) + 1):
            if 废: break
            if not np.isfinite(c[p]): continue
            lo = min(lo, l[p])
            if lo < 底: 废 = True; break
            if c[p] >= N: m = p; break
        if 废 or m < 0: t += 1; continue
        k = m + 1
        while k <= 末 and not np.isfinite(o[k]): k += 1
        if k > 末: break
        E = o[k]; S = lo - 0.5 * atr[m]
        R, x = 多出场(o, h, l, c, k, E, S, 顶, m20, 末)
        if x >= 0:
            out[q, 0] = t; out[q, 1] = k; out[q, 2] = x; out[q, 3] = R; out[q, 4] = (E - S) / atr[m]; q += 1
        t = m + 1
    return q


@njit(cache=False)
def 随机A(o, h, l, c, atr, m20, k, 倍, 末):
    """随机那只：k 天开盘进，止损 = 进场价 − 倍×ATR(k−1)，目标 = 前 20 天最高收盘 / 20 日线。"""
    if k < 21 or k > 末 or not (np.isfinite(o[k]) and np.isfinite(atr[k - 1])): return np.nan
    顶 = -np.inf
    for p in range(k - 21, k - 1):
        if np.isfinite(c[p]): 顶 = max(顶, c[p])
    E = o[k]; S = E - 倍 * atr[k - 1]
    if 顶 <= E: 顶 = E + 1e9          # 已经在 20 天最高上方：只剩 20 日线和止损、到期
    R, x = 多出场(o, h, l, c, k, E, S, 顶, m20, 末)
    return R


@njit(cache=False)
def 找B(o, h, l, c, v, atr, m20, 涨, 始, 末, spyok, out, ev):
    q = 0; ne = 0; t = 420; skip = -1
    while t <= 末 - 2:
        if t <= skip or t < 始 or not (np.isfinite(c[t]) and np.isfinite(atr[t])): t += 1; continue
        X = -1; N = np.nan
        for XX in range(150, 59, -10):
            hi = -np.inf; lo = np.inf; ok = True
            for p in range(t - XX, t):
                if not np.isfinite(c[p]): ok = False; break
                hi = max(hi, c[p]); lo = min(lo, c[p])
            if not ok or hi / lo > 1.25: continue
            pre = np.inf
            for p in range(t - XX - 252, t - XX):
                if np.isfinite(c[p]): pre = min(pre, c[p])
            if hi / pre - 1 >= 涨: X = XX; N = lo; break
        if X < 0 or not (c[t] < N - 0.3 * atr[t]): t += 1; continue
        dd = 0
        for p in range(t - 25, t):
            if np.isfinite(c[p]) and np.isfinite(c[p - 1]) and np.isfinite(v[p]) and np.isfinite(v[p - 1]) and c[p] <= c[p - 1] * 0.998 and v[p] > v[p - 1]: dd += 1
        if dd < 5: t += 1; continue
        ev[ne, 0] = t; ev[ne, 1] = N; ne += 1; skip = t + 30
        j = -1
        for p in range(t + 1, min(t + 20, 末) + 1):
            if np.isfinite(h[p]) and h[p] >= N - 0.5 * atr[t]: j = p; break
        if j < 0: t += 1; continue
        m = -1
        for p in range(j, min(j + 10, 末 - 1) + 1):
            if not (np.isfinite(c[p]) and np.isfinite(o[p]) and np.isfinite(l[p - 1])): continue
            if c[p] < o[p] and c[p] < l[p - 1] and c[p] < N + 0.5 * atr[t]: m = p; break
        if m < 0: t += 1; continue
        k = m + 1
        while k <= 末 and not np.isfinite(o[k]): k += 1
        if k > 末 or not spyok[k]: t += 1; continue
        hi = -np.inf
        for p in range(t + 1, m + 1):
            if np.isfinite(h[p]): hi = max(hi, h[p])
        E = o[k]; S = hi + 0.3 * atr[m]
        R, x, f = H.出场(o, h, l, c, m20, k - 1, E, S, -1, N, True, 末)   # 出场从 k 当天收盘后开始看（k 当天按开盘进，当天的高低不再算）
        if x >= 0:
            out[q, 0] = t; out[q, 1] = k; out[q, 2] = x; out[q, 3] = R - (E / (S - E)) * 2 * FEE; q += 1
        t += 1
    return q, ne


@njit(cache=False)
def 随机B(o, h, l, c, atr, m20, t, N, 末, spyok, res):
    hi = -np.inf
    for d in range(1, 21):
        m = t + d; k = m + 1
        if k > 末: break
        if np.isfinite(h[m]): hi = max(hi, h[m])
        if not (np.isfinite(o[k]) and np.isfinite(atr[m])) or not spyok[k]: continue
        E = o[k]; S = hi + 0.3 * atr[m]
        R, x, f = H.出场(o, h, l, c, m20, k - 1, E, S, -1, N, True, 末)
        if x >= 0: res[d - 1] = R - (E / (S - E)) * 2 * FEE


# ---------- 票 ----------
src = open(os.path.join(KD, "跑_1201.py"), encoding="utf-8").read().split("剔875 = {")[0]
g = {"__name__": "x", "__file__": os.path.join(KD, "跑_1201.py")}; sys.argv = [sys.argv[0], 宇]; exec(compile(src, "跑_1201.py", "exec"), g)
起 = {"ETF": "2004-01-01", "股05": "2005-01-01", "股15": "2015-01-01"}[宇]
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}
spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), parse_dates=["date"]).set_index("date").adjusted_close.loc[:"2021-12-31"]
spy200 = spy.rolling(200).mean()
rows = []; 池 = {}; rnd_rows = []
for s, idx, o, h, l, c, v, mk, cj in g["票们"]():
    if not np.isfinite(c).any(): continue
    atr, _, m20, _ = H.指标(h, l, c, v); m200 = ma(c, 200)
    始 = int(idx.searchsorted(pd.Timestamp(起))); 末 = int(np.flatnonzero(np.isfinite(c)).max())
    def 留(t):
        t = t.astype(int)
        if mk is None: return np.ones(len(t), bool)
        ok = mk[t] & ((cj[np.minimum(len(c) - 1, t + 300)] - cj[t + 1]) == 0)
        if s in 剔875: ok &= idx[t] > pd.Timestamp(剔875[s])
        return ok
    if 实验 == "A":
        out = np.full((len(c) // 3 + 5, 5), np.nan); q = 找A(o, h, l, c, atr, m20, m200, 始, 末, out); out = out[:q]
        if q: out = out[留(out[:, 0])]
        for r in out: rows.append(dict(票=s, 起点=idx[int(r[0])], 进场=idx[int(r[1])], 出场=idx[int(r[2])], R=r[3], 止损几倍ATR=r[4]))
        # 随机池：每只票每天是否「收盘在向上的 200 日线上方」且在池
        up = (c > m200) & (m200 > np.r_[np.full(20, np.nan), m200[:-20]])
        if mk is not None: up &= mk
        池[s] = (o, h, l, c, atr, m20, up, idx, 末)
    else:
        sp = (spy.reindex(idx) < spy200.reindex(idx)).fillna(False).to_numpy(bool)
        out = np.full((len(c) // 10 + 5, 4), np.nan); ev = np.full((len(c) // 10 + 5, 2), np.nan)
        q, ne = 找B(o, h, l, c, v, atr, m20, 0.30 if 宇 == "ETF" else 0.50, 始, 末, sp, out, ev); out = out[:q]; ev = ev[:ne]
        if q: out = out[留(out[:, 0])]
        if ne: ev = ev[留(ev[:, 0])]
        for r in out: rows.append(dict(票=s, 跌破=idx[int(r[0])], 进场=idx[int(r[1])], 出场=idx[int(r[2])], R=r[3]))
        for e in ev:
            res = np.full(20, np.nan); 随机B(o, h, l, c, atr, m20, int(e[0]), e[1], 末, sp, res)
            for d in range(20):
                if np.isfinite(res[d]): rnd_rows.append((s, idx[int(e[0])], d + 1, res[d]))
T = pd.DataFrame(rows); T.to_csv(os.path.join(OUT, f"单子_{实验}_{宇}.csv"), index=False, encoding="utf-8-sig")
print(实验, 宇, "单子", len(T), flush=True)
rng = np.random.default_rng(8105)
if 实验 == "A" and len(T):
    # 每笔真单 → 同一天在池、在向上 200 日线上方的票里随机挑一只
    名单 = list(池); 日 = 池[名单[0]][7]
    UP = np.array([池[n][6] for n in 名单])            # 票 × 天
    kk = 日.get_indexer(T.进场); 倍 = T.止损几倍ATR.to_numpy()
    cand = [np.flatnonzero(UP[:, k - 1]) if k > 0 else np.array([], int) for k in kk]
    sims = np.full(1000, np.nan)
    for it in range(1000):
        acc = []
        for i, k in enumerate(kk):
            if len(cand[i]) == 0: continue
            n = 名单[cand[i][rng.integers(0, len(cand[i]))]]; o, h, l, c, atr, m20, up, idx, 末 = 池[n]
            acc.append(随机A(o, h, l, c, atr, m20, k, 倍[i], 末))
        sims[it] = np.nanmean(acc)
        if it == 199: print("随机 200 次", flush=True)
    np.save(os.path.join(OUT, f"随机_A_{宇}.npy"), sims)
if 实验 == "B":
    pd.DataFrame(rnd_rows, columns=["票", "跌破", "第几天", "R"]).to_csv(os.path.join(OUT, f"随机池_B_{宇}.csv"), index=False, encoding="utf-8-sig")
print("DONE", flush=True)
