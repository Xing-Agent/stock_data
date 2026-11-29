# -*- coding: utf-8 -*-
"""《859》三道筛子加在《543》的「箱体突破、等回踩接」上。引擎外，engine/ 不动。
底子完全照《543》：同一批票（19 只 ETF + 研发池里 2004 年就有数据的 632 只个股；币不在这单）、同一批突破、之前至少 5 次走完的突破才算；
挂单深度用「同一天之前同类所有票合在一起的中位数」，止损 = 成交那根针尖下 0.5 倍 ATR，1.5R 平一半、剩下挪到成本，最多 120 天。另留「突破就追」。
三道筛子（都只用突破那天及以前的数）：
  强：过去 126 天、剔除最近 5 天的涨幅（收盘[t−5] ÷ 收盘[t−131] − 1），在当天同类（个股 / ETF）有数的票里排名，前 20%（另试 10%、30%）。
  收窄：到突破前一天为止的 5 日 ATR ÷ 20 日 ATR < 0.70（另试 0.60、0.80）。
  量：突破前 3 天均量 ÷ 前 20 天均量 < 0.80，且突破当天量 ÷ 前 20 天均量 > 1.5（另试 1.3、2.0）。前 20 天 = 突破前一天往前数 20 天。
随机进场对照（1,000 次）：在突破后的第 1~20 天里随机挑一天，按那天收盘进，止损 = 那天最低价下 0.5 倍 ATR，出场同一套。
  甲：随机进场、不过筛子 —— 从同一段的全部突破里随机抽一样多的笔数；乙：随机进场、也过同样的筛子 —— 就在过了筛子的那些突破里抽日子。
扣掉同期标普：每笔 R − 同一段持有期（进场日到最后平仓日）SPY 复权涨幅 × 进场价 ÷ 每股风险（按整笔拿到最后算，半仓提前平的那部分没单独扣）。"""
import os, importlib.util, numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out_859"); os.makedirs(OUT, exist_ok=True)
sp = importlib.util.spec_from_file_location("甲", os.path.join(HERE, "习惯甲_突破后回踩_1129.py")); 甲 = importlib.util.module_from_spec(sp); sp.loader.exec_module(甲)
FEE = 0.0005; MAXH = 120


@njit(cache=True)
def 出场(o, h, l, c, k, E, S):
    n = len(c); risk = E - S
    if not (risk > 0): return np.nan, -1
    tgt = E + 1.5 * risk; rem = 1.0; got = 0.0; fee = E * FEE / risk; st = S; half = False; last = k
    for j in range(k + 1, min(n, k + 1 + MAXH)):
        if np.isnan(c[j]): continue
        last = j
        if l[j] <= st:
            fp = min(o[j], st) if not np.isnan(o[j]) else st
            return got + rem * (fp - E) / risk - (fee + rem * fp * FEE / risk), j
        if not half and h[j] >= tgt:
            fp = max(o[j], tgt) if not np.isnan(o[j]) else tgt
            got += 0.5 * (fp - E) / risk; fee += 0.5 * fp * FEE / risk; rem = 0.5; half = True; st = E
    return got + rem * (c[last] - E) / risk - (fee + rem * c[last] * FEE / risk), last


@njit(cache=True)
def 挂单(o, h, l, c, atr, t, lim, buf):
    n = len(c)
    if lim < 0:
        k = t; E = c[t]; S = l[t] - buf * atr[t]
    else:
        k = -1; E = np.nan
        for j in range(t + 1, min(n, t + 21)):
            if np.isnan(l[j]): continue
            if l[j] <= lim:
                k = j; E = min(o[j], lim) if not np.isnan(o[j]) else lim; break
        if k < 0: return np.nan, -1, -1, np.nan
        S = l[k] - buf * atr[k]
    R, x = 出场(o, h, l, c, k, E, S)
    return R, k, x, E / (E - S)


@njit(cache=True)
def 随机日(o, h, l, c, atr, t, buf, out):
    n = len(c)
    for d in range(1, 21):
        k = t + d
        if k >= n or np.isnan(c[k]) or np.isnan(atr[k]): out[d - 1] = np.nan; continue
        R, x = 出场(o, h, l, c, k, c[k], l[k] - buf * atr[k]); out[d - 1] = R


if __name__ == "__main__":
    S = 甲.读数据(); S = {k: v for k, v in S.items() if v[0] != "币"}
    T = pd.read_parquet(os.path.join(HERE, "out_甲/逐次.parquet")); T = T[(T.缓冲 == 0.5) & (T.之前次数 >= 5) & (T.类 != "币")]
    E = pd.read_parquet(os.path.join(HERE, "out_甲/全部突破.parquet"))[["票", "日", "i", "L", "A"]]
    T = T.merge(E, on=["票", "日"], how="left")
    spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), parse_dates=["date"]).set_index("date").adjusted_close
    # 强弱排名要用当天同类所有有数的票
    动量 = {}
    for cls in ("个股", "ETF"):
        cc = {s: pd.Series(v[5], index=v[1]) for s, v in S.items() if v[0] == cls}; C = pd.DataFrame(cc)
        m = C.shift(5) / C.shift(131) - 1; 动量[cls] = m.rank(axis=1, pct=True, ascending=False)     # 0~1，越小越强
    rows = []; RND = []
    for r in T.itertuples():
        cls, idx, o, h, l, c, v = S[r.票]; t = r.i
        pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
        a14 = pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()
        a5 = np.nanmean(tr[t - 5:t]); a20 = np.nanmean(tr[t - 20:t]); v20 = np.nanmean(v[t - 20:t]); v3 = np.nanmean(v[t - 3:t])
        rk = 动量[cls].at[idx[t], r.票] if idx[t] in 动量[cls].index else np.nan
        rec = dict(票=r.票, 类=cls, 日=r.日, 段=("ETF" if cls == "ETF" else ("2005-2014" if r.日.year <= 2014 else "2015-2021")), 强排名=rk, 收窄=a5 / a20, 箱内量=v3 / v20, 突破量=v[t] / v20,
                   原放量50天=v[t] / np.nanmean(v[t - 50:t]))
        for nm, lim in (("等回踩", r.照合在一起_挂单), ("突破就追", -1.0)):
            R, k, x, lev = 挂单(o, h, l, c, a14, t, lim, 0.5)
            b = np.nan
            if k >= 0 and x >= 0 and idx[k] in spy.index and idx[x] in spy.index: b = (spy[idx[x]] / spy[idx[k]] - 1) * lev
            rec[nm + "_R"] = R; rec[nm + "_扣标普"] = R - b if np.isfinite(b) else np.nan
        out = np.full(20, np.nan); 随机日(o, h, l, c, a14, t, 0.5, out); RND.append(out); rows.append(rec)
    D = pd.DataFrame(rows); D.to_parquet(os.path.join(OUT, "逐次.parquet")); np.save(os.path.join(OUT, "随机日_R.npy"), np.array(RND)); print("DONE", len(D))
