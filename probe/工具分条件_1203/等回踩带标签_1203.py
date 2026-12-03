# -*- coding: utf-8 -*-
"""任务板 12-03 跑批老会话 990 / 991 的底子：等回踩的每一笔单子，带上分条件要用的标签和三套出场。引擎外，engine/ 不动。只读到 2021-12-31。
用法：python3 等回踩带标签_1203.py 新|2015      → out/单子_<池>.parquet

单子：照《880》《980》《987》——同一批箱体突破（《543》找突破），突破那天在流动性池（中档）里、这只票之前至少 5 次走完的突破；
  挂单价 = 起涨线 − 深度中位 × ATR，等 20 根；止损 = 成交那根最低 − 0.5 ATR。含退市池；剔留出池、剔《875》那 5 只那几段、剔一天涨 ≥ 1.8 倍的。
三套出场（同一笔都算）：
  老规矩：1.5R 平一半、止损挪成本，最多 120 根（《650》）。另记「平一半之前打到原止损」。
  稳的那套（《816》第 3 条，细节我定）：2.0R 平一半、挪成本，剩下收盘跌破 50 日线次日开盘走，最多 250 根。
  妖的那套：1.2R 平六成、挪成本，剩下收盘跌破 10 日线次日开盘走，最多 120 根。
标签（都在突破那天，只用当天及以前）：
  平台：站上 200 日线以后的第几次突破。突破那天收盘在 200 日线下 = 0（线下）；上一次突破到这一次之间只要有一天收盘跌破 200 日线，就重新从 1 数。
        相邻：跌破 200 日线 × 0.95 才清零。
  离 200 日线：收盘 ÷ 200 日线 − 1。
  股性：过去 252 天里「ATR20 ÷ 收盘」的中位数。分界 2.8% / 5%（相邻 2.5% / 4.5%、3.1% / 5.5%，各挪一成上下）。
  标普在 200 日线上 / 下（SPY 复权收盘）。
  谁在带：QQQ÷RSP、IWM÷SPY 各自 63 天涨幅；IWM÷SPY 在涨且涨得比 QQQ÷RSP 多 = 小票带；QQQ÷RSP 在涨且涨得比 IWM÷SPY 多 = 大科技带；其余 = 都不带。
"""
import os, sys, io, json, bisect, glob, importlib.util
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
SRC = os.path.join(ROOT, "probe/每只票的脾气_1129")
for f in glob.glob(os.path.join(SRC, "__pycache__", "*.nb*")): os.remove(f)
def mod(n, f):
    sp = importlib.util.spec_from_file_location(n, f); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
甲 = mod("甲543", os.path.join(SRC, "习惯甲_突破后回踩_1129.py"))
sys.path.insert(0, os.path.join(ROOT, "probe/补退市池_1129")); import 环境2004补退市_1129 as E
池 = sys.argv[1]; BUF = 0.5; FEE = 5e-4
hs = set(json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8"))["留出池名单"])
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}


@njit(cache=False)
def 成交(o, l, c, atr, t, lim):
    n = len(c)
    if lim < 0: return t, c[t], l[t] - BUF * atr[t]
    for j in range(t + 1, min(n, t + 21)):
        if np.isnan(l[j]): continue
        if l[j] <= lim:
            Ep = min(o[j], lim) if not np.isnan(o[j]) else lim
            return j, Ep, l[j] - BUF * atr[j]
    return -1, np.nan, np.nan


@njit(cache=False)
def 出场(o, h, l, c, ma, k, Ep, S, tR, frac, 跟, maxh):
    """跟=False：老规矩（到目标平 frac、挪成本、到期走）；跟=True：剩下的收盘跌破 ma 次日开盘走。返回 R（扣成本）, 出场日, 平一半前打到原止损"""
    n = len(c); risk = Ep - S
    if not (risk > 0): return np.nan, -1, False
    tgt = Ep + tR * risk; st = S; w = 1.0; pnl = 0.0; half = False; last = k
    for j in range(k + 1, min(n, k + 1 + maxh)):
        if np.isnan(c[j]): continue
        last = j; oo = o[j] if not np.isnan(o[j]) else c[j]
        if 跟 and half and np.isfinite(ma[j - 1]) and np.isfinite(c[j - 1]) and c[j - 1] < ma[j - 1]:
            pnl += w * (oo - Ep); return pnl / risk - 2 * FEE * Ep / risk, j, False
        if l[j] <= st:
            fp = min(oo, st); pnl += w * (fp - Ep); return pnl / risk - 2 * FEE * Ep / risk, j, not half
        if (not half) and h[j] >= tgt:
            fp = max(oo, tgt); pnl += frac * (fp - Ep); w = 1 - frac; half = True; st = Ep
    return (pnl + w * (c[last] - Ep)) / risk - 2 * FEE * Ep / risk, last, False


if 池 == "新":
    P = {f: pd.read_parquet(os.path.join(ROOT, f"probe/等回踩补没成交_1129/面板_补退市_{f}.parquet")) for f in ("open", "high", "low", "close", "volume")}
    for f in P: P[f].index = pd.to_datetime(P[f].index)
    MK = E.掩膜("新", "中"); 起, 止 = "2005-01-01", "2014-12-31"
else:
    P = E.读面板(os.path.join(ROOT, "probe/newpool_1106/ohlcv_panel_newpool.parquet")); 起, 止 = "2015-01-01", "2021-12-31"
    P = {f: d.loc[:止] for f, d in P.items() if f != "dollar_volume"}
    MK = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/out_箱体突破/流动性池掩膜_2015到2021_中_1129.parquet"))
syms = [s for s in MK.columns[MK.any().to_numpy()] if s not in hs and s in P["close"].columns]
idx = P["close"].index; MKr = MK.reindex(idx).fillna(False).astype(bool)
def 收(p): return pd.read_csv(os.path.join(ROOT, p), parse_dates=["date"]).set_index("date").adjusted_close.loc[:"2021-12-31"]
spy = 收("market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"); qqq = 收("market_ext_1105/指数ETF长历史_1120/QQQ_日线.csv")
rsp = 收("market_ext_1105/指数ETF长历史_1120/RSP_日线.csv"); iwm = 收("market_ext_1105/指数ETF长历史_1120/IWM_日线.csv")
标200 = (spy > spy.rolling(200).mean()).reindex(idx).ffill().fillna(False).to_numpy()
rq = (qqq / rsp).pct_change(63).reindex(idx).ffill(); ri = (iwm / spy).pct_change(63).reindex(idx).ffill()
带 = np.where((ri > 0) & (ri >= rq), "小票带", np.where((rq > 0) & (rq > ri), "大科技带", "都不带")); 带[(rq.isna() | ri.isna()).to_numpy()] = "没数据"

ALL = []; ARR = {}
for s in syms:
    a = [P[f][s].to_numpy(float) for f in ("open", "high", "low", "close", "volume")]
    a = [np.where(x == 0, 1e-4, x) if k < 4 else x for k, x in enumerate(a)]
    o, h, l, c, v = a
    ev, atr = 甲.找突破(o, h, l, c, v)
    cv = np.flatnonzero(np.isfinite(c)); jump = np.zeros(len(c), bool)
    if len(cv) > 1: rr = c[cv[1:]] / c[cv[:-1]]; jump[cv[1:][rr >= 1.8]] = True
    cj = np.r_[0, np.cumsum(jump)]; cs = pd.Series(c)
    ma200 = cs.rolling(200).mean().to_numpy(); ma50 = cs.rolling(50).mean().to_numpy(); ma10 = cs.rolling(10).mean().to_numpy()
    pr = pd.Series(atr / c).rolling(252, min_periods=150).median().to_numpy()
    下 = np.r_[0, np.cumsum(c < ma200)]; 下95 = np.r_[0, np.cumsum(c < 0.95 * ma200)]
    ARR[s] = (o, h, l, c, atr, ma50, ma10); m = MKr[s].to_numpy(); 上次 = None; 台 = 0; 台95 = 0
    for e in ev:
        i = e["i"]; j2 = min(len(c), i + 251)
        if np.isfinite(ma200[i]) and c[i] > ma200[i]:
            台 = 1 if (上次 is None or 下[i] - 下[上次 + 1] > 0) else 台 + 1
            台95 = 1 if (上次 is None or 下95[i] - 下95[上次 + 1] > 0) else 台95 + 1
            pt, pt95 = 台, 台95
        else:
            pt, pt95 = 0, 0; 台 = 0; 台95 = 0
        上次 = i
        ALL.append(dict(e, 在池=bool(m[i]), 票=s, 日=idx[i], 走完日=idx[min(len(idx) - 1, e["走完ix"])] if e["done"] else pd.Timestamp("2100-01-01"),
                        跳变=bool(cj[j2] - cj[i + 1] > 0), 平台=pt, 平台95=pt95, 离200=(c[i] / ma200[i] - 1) if np.isfinite(ma200[i]) else np.nan,
                        股性=pr[i], 标普200上=bool(标200[i]), 带=带[i]))
del P
Ev = pd.DataFrame(ALL).sort_values("日").reset_index(drop=True); print(池, "全部突破", len(Ev), flush=True)
D = Ev[Ev.done].sort_values("走完日").reset_index(drop=True); dW = D.走完日.to_numpy(); ptr = 0; 票记 = {}; 类记 = [0, 0, []]
rows = []
for r in Ev.itertuples():
    while ptr < len(D) and dW[ptr] < np.datetime64(r.日):
        q = D.iloc[ptr]; 票记[q.票] = 票记.get(q.票, 0) + 1; 类记[0] += 1
        if q.踩: 类记[1] += 1; bisect.insort(类记[2], q.深)
        ptr += 1
    if 票记.get(r.票, 0) < 5 or not r.在池 or r.跳变 or not (pd.Timestamp(起) <= r.日 <= pd.Timestamp(止)): continue
    if 池 == "新" and r.票 in 剔875 and r.日 <= pd.Timestamp(剔875[r.票]): continue
    dl = 类记[2]; mm = len(dl); d_all = np.nan if mm == 0 else (dl[mm // 2] if mm % 2 else 0.5 * (dl[mm // 2 - 1] + dl[mm // 2]))
    无 = (类记[0] == 0 or 类记[1] / 类记[0] < 1 / 3 or not np.isfinite(d_all))
    o, h, l, c, atr, ma50, ma10 = ARR[r.票]
    k, Ep, S = 成交(o, l, c, atr, r.i, -1.0 if 无 else r.L - d_all * r.A)
    if k < 0: continue
    R0, x0, 打 = 出场(o, h, l, c, ma10, k, Ep, S, 1.5, 0.5, False, 120)
    R稳, x稳, _ = 出场(o, h, l, c, ma50, k, Ep, S, 2.0, 0.5, True, 250)
    R妖, x妖, _ = 出场(o, h, l, c, ma10, k, Ep, S, 1.2, 0.6, True, 120)
    if not np.isfinite(R0): continue
    rows.append(dict(票=r.票, 日=r.日, 进场=idx[k], R老=R0, 打到原止损=打, 天老=x0 - k, R稳套=R稳, 天稳=x稳 - k, R妖套=R妖, 天妖=x妖 - k,
                     平台=r.平台, 平台95=r.平台95, 离200=r.离200, 股性=r.股性, 标普200上=r.标普200上, 带=r.带))
X = pd.DataFrame(rows); X.to_parquet(os.path.join(OUT, f"单子_{池}.parquet")); print("成交单", len(X), flush=True)
print(X.describe().round(3).to_string())
