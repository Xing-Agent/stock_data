# -*- coding: utf-8 -*-
"""《814》第 7 条（主 chat 12-02 17:35 改为测，只做单笔，不进账户）：震荡单，规则照《813》问 4 原文。引擎外，engine/ 不动。只读到 2021-12-31。
用法：python3 震荡单_1202.py 新|2015

认震荡（在 d 天看，箱子和条件都只用 d 之前 N 天，不含 d）：ADX14(d−1) < 门槛；50 日线 20 天内变化绝对值 < 1.5%；N 天里收盘穿过 20 日线 ≥ 3 次；
  箱高（N 天最高价 − 最低价）在 2.5 ~ 6.0 倍 ATR20 之间；N 天里至少 2 个局部高点（比前后一天都高）落在 [箱顶 − 0.4 ATR, 箱顶]，至少 2 个局部低点落在 [箱底, 箱底 + 0.4 ATR]。
进场：d 天最低价跌进买区 [箱底, 箱底 + 0.35 ATR]（箱子定在 d 那天，之后不再动）；从 d 起 5 天内出现一根「收 > 开 且 收 > 前一天收」、收盘还在箱子中线下方、
  期间没跌破止损的确认 K 线（记 m），次日（m+1）开盘买。m+1 那天标普（SPY 复权）要在 200 日线上方。
止损：箱底 − k × ATR20。中线（箱顶箱底一半）平 f 成、止损挪到成本；对边（箱顶 − 0.35 ATR）全平。
  拿着的时候收盘站上箱顶 = 往上破：剩下的改成收盘跌破 EMA20 次日开盘走。最多拿 60 天（我定的，原文没写）。成本单边 5 个基点。
三档（原文）：偏紧 N=20 / ADX<18 / k=0.5 / f=0.6；默认 N=30 / ADX<20 / k=0.75 / f=0.5；偏宽 N=45 / ADX<23 / k=1.0 / f=0.4。
对照（「同一只票随机挑一天进」）：每笔真单，在同一只票同一段里、在池且标普在 200 日线上的日子里随机挑一天开盘进；
  止损、中线、对边按真单的「离进场价几倍 ATR」放，同样平仓规矩（没有往上破那条），1,000 次。
票：2005–2014 丁补全的池子（含退市），2015–2021 那张面板；在池（中档）才算；剔留出池、剔《875》那 5 只那几段、剔持仓期间一天涨 ≥ 1.8 倍的。
"""
import os, sys, io, json
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
KD = os.path.join(ROOT, "probe/关键位等确认_1201")
池 = sys.argv[1]; FEE = 5e-4; MAXH = 60
档 = {"偏紧": (20, 18.0, 0.5, 0.6), "默认": (30, 20.0, 0.75, 0.5), "偏宽": (45, 23.0, 1.0, 0.4)}


@njit(cache=False)
def 指标(h, l, c):
    n = len(c); tr = np.full(n, np.nan); pdm = np.zeros(n); ndm = np.zeros(n)
    for i in range(1, n):
        if np.isfinite(h[i]) and np.isfinite(l[i]) and np.isfinite(c[i - 1]):
            tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
            up = h[i] - h[i - 1]; dn = l[i - 1] - l[i]
            pdm[i] = up if (up > dn and up > 0) else 0.0; ndm[i] = dn if (dn > up and dn > 0) else 0.0
    atr20 = np.full(n, np.nan); adx = np.full(n, np.nan)
    for i in range(20, n):
        s = 0.0; k = 0
        for q in range(i - 19, i + 1):
            if np.isfinite(tr[q]): s += tr[q]; k += 1
        if k >= 15: atr20[i] = s / k
    # Wilder 14
    a = 0.0; p = 0.0; m = 0.0; dxs = np.full(n, np.nan); ok = 0
    for i in range(1, n):
        if not np.isfinite(tr[i]): continue
        ok += 1
        if ok <= 14:
            a += tr[i]; p += pdm[i]; m += ndm[i]
            continue
        a = a - a / 14 + tr[i]; p = p - p / 14 + pdm[i]; m = m - m / 14 + ndm[i]
        if a > 0:
            pdi = 100 * p / a; ndi = 100 * m / a
            dxs[i] = 100 * abs(pdi - ndi) / (pdi + ndi) if (pdi + ndi) > 0 else 0.0
    av = np.nan; cnt = 0
    for i in range(n):
        if not np.isfinite(dxs[i]): continue
        cnt += 1
        if cnt < 14:
            av = dxs[i] if cnt == 1 else av + dxs[i]
            continue
        if cnt == 14: av = (av + dxs[i]) / 14
        else: av = (av * 13 + dxs[i]) / 14
        adx[i] = av
    return atr20, adx


@njit(cache=False)
def 出场(o, h, l, c, ema, k, E, S, mid, top, f, 末, 可破):
    """k 天开盘进。返回 收益率(扣成本), R, 出场日"""
    risk = E - S
    if not (risk > 0): return np.nan, np.nan, -1
    w = 1.0; pnl = 0.0; st = S; half = False; 破 = False
    for j in range(k, min(末, k + MAXH) + 1):
        if not np.isfinite(c[j]): continue
        oo = o[j] if (np.isfinite(o[j]) and j > k) else E
        if 破:
            if j > k and np.isfinite(ema[j - 1]) and c[j - 1] < ema[j - 1]:
                pnl += w * (oo - E); return pnl / E - 2 * FEE, pnl / risk - 2 * FEE * E / risk, j
            if l[j] <= st:
                px = min(oo, st); pnl += w * (px - E); return pnl / E - 2 * FEE, pnl / risk - 2 * FEE * E / risk, j
        else:
            if l[j] <= st:
                px = min(oo, st); pnl += w * (px - E); return pnl / E - 2 * FEE, pnl / risk - 2 * FEE * E / risk, j
            if (not half) and h[j] >= mid:
                px = max(oo, mid); pnl += f * (px - E); w = 1 - f; half = True; st = E
            if half and h[j] >= top:
                px = max(oo, top); pnl += w * (px - E); return pnl / E - 2 * FEE, pnl / risk - 2 * FEE * E / risk, j
            if 可破 and half and c[j] > top + 0.35 * 0 and np.isfinite(c[j]) and c[j] > (top + 0.0):
                pass
        if j == min(末, k + MAXH):
            pnl += w * (c[j] - E); return pnl / E - 2 * FEE, pnl / risk - 2 * FEE * E / risk, j
    return np.nan, np.nan, -1


@njit(cache=False)
def 出场2(o, h, l, c, ema, k, E, S, mid, top, 箱顶, f, 末):
    """真单的出场：和上面一样，另加「收盘站上箱顶 → 剩下的改跟 EMA20」。"""
    risk = E - S
    if not (risk > 0): return np.nan, np.nan, -1
    w = 1.0; pnl = 0.0; st = S; half = False; 破 = False
    for j in range(k, min(末, k + MAXH) + 1):
        if not np.isfinite(c[j]): continue
        oo = o[j] if (np.isfinite(o[j]) and j > k) else E
        if 破 and j > k and np.isfinite(ema[j - 1]) and c[j - 1] < ema[j - 1]:
            pnl += w * (oo - E); return pnl / E - 2 * FEE, pnl / risk - 2 * FEE * E / risk, j
        if l[j] <= st:
            px = min(oo, st); pnl += w * (px - E); return pnl / E - 2 * FEE, pnl / risk - 2 * FEE * E / risk, j
        if (not half) and h[j] >= mid:
            px = max(oo, mid); pnl += f * (px - E); w = 1 - f; half = True; st = E
        if (not 破) and half and h[j] >= top:
            if c[j] > 箱顶: 破 = True          # 当天收盘站上箱顶：不在对边平，改跟 EMA20
            else:
                px = max(oo, top); pnl += w * (px - E); return pnl / E - 2 * FEE, pnl / risk - 2 * FEE * E / risk, j
        if (not 破) and c[j] > 箱顶: 破 = True
        if j == min(末, k + MAXH):
            pnl += w * (c[j] - E); return pnl / E - 2 * FEE, pnl / risk - 2 * FEE * E / risk, j
    return np.nan, np.nan, -1


@njit(cache=False)
def 找(o, h, l, c, atr, adx, ma20, ma50, ema, ok, 始, 末, N, thr, kk, f, out):
    q = 0; d = max(N + 60, 始); n = len(c)
    while d <= 末 - 2:
        if not (ok[d] and np.isfinite(atr[d - 1]) and np.isfinite(adx[d - 1]) and np.isfinite(ma50[d - 1]) and np.isfinite(ma50[d - 21])):
            d += 1; continue
        A = atr[d - 1]
        if adx[d - 1] >= thr or abs(ma50[d - 1] / ma50[d - 21] - 1) >= 0.015: d += 1; continue
        H = -np.inf; L = np.inf; 穿 = 0; 好 = True
        for p in range(d - N, d):
            if not (np.isfinite(h[p]) and np.isfinite(l[p]) and np.isfinite(c[p]) and np.isfinite(ma20[p])): 好 = False; break
            H = max(H, h[p]); L = min(L, l[p])
            if p > d - N and (c[p] - ma20[p]) * (c[p - 1] - ma20[p - 1]) < 0: 穿 += 1
        if not 好 or 穿 < 3 or not (2.5 * A <= H - L <= 6.0 * A): d += 1; continue
        nh = 0; nl = 0
        for p in range(d - N + 1, d - 1):
            if h[p] >= h[p - 1] and h[p] >= h[p + 1] and h[p] >= H - 0.4 * A: nh += 1
            if l[p] <= l[p - 1] and l[p] <= l[p + 1] and l[p] <= L + 0.4 * A: nl += 1
        if nh < 2 or nl < 2: d += 1; continue
        if not (l[d] <= L + 0.35 * A): d += 1; continue
        S = L - kk * A; mid = 0.5 * (H + L); top = H - 0.35 * A; m = -1
        for p in range(d, min(d + 5, 末 - 1) + 1):
            if not (np.isfinite(c[p]) and np.isfinite(o[p])): continue
            if l[p] <= S: break
            if c[p] > o[p] and c[p] > c[p - 1] and c[p] < mid: m = p; break
        if m < 0: d += 1; continue
        k = m + 1
        if k > 末 or not np.isfinite(o[k]) or not ok[k] or o[k] <= S or o[k] >= mid: d = m + 1; continue
        r, R, x = 出场2(o, h, l, c, ema, k, o[k], S, mid, top, H, f, 末)
        if x >= 0:
            out[q, 0] = d; out[q, 1] = k; out[q, 2] = x; out[q, 3] = r; out[q, 4] = R
            out[q, 5] = (o[k] - S) / A; out[q, 6] = (mid - o[k]) / A; out[q, 7] = (top - o[k]) / A; q += 1
            d = x + 1
        else:
            d = m + 1
    return q


# ---------- 票 ----------
src = open(os.path.join(KD, "跑_1201.py"), encoding="utf-8").read().split("剔875 = {")[0]
g = {"__name__": "x", "__file__": os.path.join(KD, "跑_1201.py")}; sys.argv = [sys.argv[0], "股05" if 池 == "新" else "股15"]; exec(compile(src, "跑_1201.py", "exec"), g)
起 = "2005-01-01" if 池 == "新" else "2015-01-01"
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}
spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), parse_dates=["date"]).set_index("date").adjusted_close.loc[:"2021-12-31"]
rows = []; 随 = {}
for s, idx, o, h, l, c, v, mk, cj in g["票们"]():
    if not np.isfinite(c).any(): continue
    atr, adx = 指标(h, l, c); cs = pd.Series(c)
    ma20 = cs.rolling(20).mean().to_numpy(); ma50 = cs.rolling(50).mean().to_numpy(); ema = cs.ewm(span=20, adjust=False).mean().to_numpy()
    sp = (spy.reindex(idx) > spy.rolling(200).mean().reindex(idx)).fillna(False).to_numpy(bool)
    ok = mk & sp
    if s in 剔875: ok &= (idx > pd.Timestamp(剔875[s]))
    始 = int(idx.searchsorted(pd.Timestamp(起))); 末 = int(np.flatnonzero(np.isfinite(c)).max())
    for 名, (N, thr, kk, f) in 档.items():
        out = np.full((len(c) // 5 + 5, 8), np.nan); q = 找(o, h, l, c, atr, adx, ma20, ma50, ema, ok, 始, 末, N, thr, kk, f, out)
        for r in out[:q]:
            k = int(r[1]); x = int(r[2])
            if cj[x + 1] - cj[k + 1] > 0: continue   # 持仓期间一天涨 ≥ 1.8 倍
            rows.append(dict(票=s, 档=名, 起点=idx[int(r[0])], 进场=idx[k], 出场=idx[x], 收益pct=r[3] * 100, R=r[4], 天=x - k, 止损ATR=r[5], 中线ATR=r[6], 对边ATR=r[7], f=f))
    days = np.flatnonzero(ok[始:末 - 1]) + 始
    if len(days): 随[s] = (o, h, l, c, atr, ema, days, 末)
T = pd.DataFrame(rows); T.to_csv(os.path.join(OUT, f"单子_{池}.csv"), index=False, encoding="utf-8-sig"); print(池, "单子", T.groupby("档").size().to_dict(), flush=True)

rng = np.random.default_rng(8147); 段 = "2005-2014" if 池 == "新" else "2015-2021"; res = []
for 名 in 档:
    X = T[T.档 == 名].reset_index(drop=True)
    if not len(X): continue
    sims = np.full(1000, np.nan); simsp = np.full(1000, np.nan); 票表 = X.票.to_numpy()
    for it in range(1000):
        Rs = []; Ps = []
        for i in range(len(X)):
            o, h, l, c, atr, ema, days, 末 = 随[票表[i]]; k = days[rng.integers(0, len(days))]
            if not (np.isfinite(o[k]) and np.isfinite(atr[k - 1])): continue
            A = atr[k - 1]; E = o[k]
            r, R, x = 出场(o, h, l, c, ema, k, E, E - X.止损ATR[i] * A, E + X.中线ATR[i] * A, E + X.对边ATR[i] * A, X.f[i], 末, False)
            if np.isfinite(R): Rs.append(R); Ps.append(r)
        sims[it] = np.mean(Rs); simsp[it] = np.mean(Ps) * 100
        if it == 199 and len(X) > 20000: break
    sims = sims[np.isfinite(sims)]; simsp = simsp[np.isfinite(simsp)]
    R = X.R.to_numpy(); P = X.收益pct.to_numpy(); n = len(R); d1 = max(1, n // 100)
    res.append(dict(段=段, 档=名, 笔数=n, 每笔pct=round(P.mean(), 2), 每笔R=round(R.mean(), 3), 胜率pct=round((R > 0).mean() * 100, 1),
                    利润因子=round(R[R > 0].sum() / -R[R < 0].sum(), 2), 去掉最好1pct每笔R=round(np.sort(R)[:n - d1].mean(), 3), 平均拿几天=round(X.天.mean(), 1),
                    中位拿几天=float(X.天.median()), 随机每笔R中位=round(np.median(sims), 3), 随机95=round(np.percentile(sims, 95), 3), 排随机第几分位=round((sims < R.mean()).mean() * 100, 1),
                    随机每笔pct中位=round(np.median(simsp), 2), 随机次数=len(sims),
                    每年=json.dumps({str(y): [int(len(gg)), round(gg.R.mean(), 2)] for y, gg in X.groupby(X.进场.dt.year)}, ensure_ascii=False)))
    print(res[-1], flush=True)
pd.DataFrame(res).to_csv(os.path.join(OUT, f"表_{池}.csv"), index=False, encoding="utf-8-sig"); print("DONE")
