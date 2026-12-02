# -*- coding: utf-8 -*-
"""《814》第 5 条（主 chat 12-02 17:35 定）：真假突破。引擎外，engine/ 不动。只读到 2021-12-31。
用法：python3 真假突破_1202.py 新|2015

底子照《880》《980》：同一批箱体突破（《543》找突破），突破那天在流动性池（中档）里、这只票之前至少 5 次走完的突破；
  等回踩：挂单价 = 起涨线 L − 深度中位 × ATR，等 20 根；止损 = 成交那根最低 − 0.5 ATR；1.5R 平一半挪成本，最多 120 根（《650》）。
  另报「突破当天收盘追」那种进法。
提前走（三档）：成交后第 1 ~ N 天，只要有一天收盘 < L − b × ATR(成交那天)，次日开盘走（剩下的全部；已经平了一半的，剩下那半走）。
  (N, b) = (2, 0)、(3, 0.25)、(5, 0.40)。另报：提前走的那批，照老规矩拿下去，后来有几成打到原止损。
合成分（《813》问 5 前四样，每样 1 分）：① 突破后 1~3 天收盘都守在 L 上方；② 突破当天量 ≥ 50 日均量 1.5 倍；
  ③ 突破当天收盘位置（收 − 低）÷（高 − 低）≥ 0.70；④ 突破当天 SPY 复权收盘在 50 日线上方。
  ① 要等到突破后第 3 天收盘才知道，所以另报只用 ②③④ 的分（突破当天就知道）。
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
池 = sys.argv[1]; BUF = 0.5; MAXH = 120; FEE = 5e-4
hs = set(json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8"))["留出池名单"])
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}
档 = [(0, 0.0), (2, 0.0), (3, 0.25), (5, 0.40)]   # (0, 0) = 老规矩


@njit(cache=False)
def 一笔(o, h, l, c, atr, t, lim, L, N, b):
    """返回 R（扣成本）, 成交日, 出场日, 是否提前走, 老规矩 R（同一笔不提前走）, 老规矩是否打到原止损"""
    n = len(c)
    if lim < 0:
        k = t; Ep = c[t]
    else:
        k = -1; Ep = np.nan
        for j in range(t + 1, min(n, t + 21)):
            if np.isnan(l[j]): continue
            if l[j] <= lim: k = j; Ep = min(o[j], lim) if not np.isnan(o[j]) else lim; break
        if k < 0: return np.nan, -1, -1, False, np.nan, False
    S = l[k] - BUF * atr[k]
    if not (Ep - S > 0): return np.nan, -1, -1, False, np.nan, False
    risk = Ep - S; tgt = Ep + 1.5 * risk; 线 = L - b * atr[k]
    # 老规矩
    st = S; half = False; pnl = 0.0; w = 1.0; R0 = np.nan; 打止损 = False; last = k
    for j in range(k + 1, min(n, k + 1 + MAXH)):
        if np.isnan(c[j]): continue
        last = j
        if l[j] <= st:
            fp = min(o[j], st) if not np.isnan(o[j]) else st; pnl += w * (fp - Ep); 打止损 = not half; R0 = pnl / risk; break
        if (not half) and h[j] >= tgt:
            fp = max(o[j], tgt) if not np.isnan(o[j]) else tgt; pnl += 0.5 * (fp - Ep); w = 0.5; half = True; st = Ep
    if np.isnan(R0): R0 = (pnl + w * (c[last] - Ep)) / risk
    R0 -= 2 * FEE * Ep / risk
    if N == 0: return R0, k, last, False, R0, 打止损
    # 提前走
    st = S; half = False; pnl = 0.0; w = 1.0; cnt = 0; j = k
    while j + 1 < min(n, k + 1 + MAXH):
        j += 1
        if np.isnan(c[j]): continue
        cnt += 1
        if l[j] <= st:
            fp = min(o[j], st) if not np.isnan(o[j]) else st; pnl += w * (fp - Ep); return pnl / risk - 2 * FEE * Ep / risk, k, j, False, R0, 打止损
        if (not half) and h[j] >= tgt:
            fp = max(o[j], tgt) if not np.isnan(o[j]) else tgt; pnl += 0.5 * (fp - Ep); w = 0.5; half = True; st = Ep
        if cnt <= N and c[j] < 线:
            q = j + 1
            while q < n and np.isnan(o[q]): q += 1
            if q >= n: q = j
            fp = o[q] if not np.isnan(o[q]) else c[j]; pnl += w * (fp - Ep); return pnl / risk - 2 * FEE * Ep / risk, k, q, True, R0, 打止损
    return (pnl + w * (c[j] - Ep)) / risk - 2 * FEE * Ep / risk, k, j, False, R0, 打止损


# ---------- 读票（照《980》） ----------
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
spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), parse_dates=["date"]).set_index("date").adjusted_close.loc[:"2021-12-31"]
大盘 = (spy > spy.rolling(50).mean()).reindex(idx).fillna(False).to_numpy()
ALL = []; ARR = {}
for s in syms:
    a = [P[f][s].to_numpy(float) for f in ("open", "high", "low", "close", "volume")]
    a = [np.where(x == 0, 1e-4, x) if k < 4 else x for k, x in enumerate(a)]
    o, h, l, c, v = a
    ev, atr = 甲.找突破(o, h, l, c, v)
    cv = np.flatnonzero(np.isfinite(c)); jump = np.zeros(len(c), bool)
    if len(cv) > 1: rr = c[cv[1:]] / c[cv[:-1]]; jump[cv[1:][rr >= 1.8]] = True
    cj = np.r_[0, np.cumsum(jump)]; v50 = pd.Series(v).rolling(50, min_periods=30).mean().shift(1).to_numpy()
    ARR[s] = (o, h, l, c, atr); m = MKr[s].to_numpy()
    for e in ev:
        i = e["i"]; j2 = min(len(c), i + 141)
        守 = bool(all(np.isfinite(c[i + d]) and c[i + d] > e["L"] for d in (1, 2, 3))) if i + 3 < len(c) else False
        量 = bool(np.isfinite(v50[i]) and v50[i] > 0 and v[i] >= 1.5 * v50[i])
        clv = (c[i] - l[i]) / (h[i] - l[i]) if h[i] > l[i] else 0.5
        ALL.append(dict(e, 在池=bool(m[i]), 票=s, 日=idx[i], 走完日=idx[min(len(idx) - 1, e["走完ix"])] if e["done"] else pd.Timestamp("2100-01-01"),
                        跳变=bool(cj[j2] - cj[i + 1] > 0), 守=守, 量=量, 收高=bool(clv >= 0.70), 大盘=bool(大盘[i])))
del P
Ev = pd.DataFrame(ALL).sort_values("日").reset_index(drop=True); print(池, "全部突破", len(Ev), flush=True)
D = Ev[Ev.done].sort_values("走完日").reset_index(drop=True); dW = D.走完日.to_numpy(); ptr = 0; 票记 = {}; 类记 = [0, 0, []]
rows = []
for r in Ev.itertuples():
    while ptr < len(D) and dW[ptr] < np.datetime64(r.日):
        q = D.iloc[ptr]; x = 票记.setdefault(q.票, 0); 票记[q.票] = x + 1; 类记[0] += 1
        if q.踩: 类记[1] += 1; bisect.insort(类记[2], q.深)
        ptr += 1
    if 票记.get(r.票, 0) < 5 or not r.在池 or r.跳变 or not (pd.Timestamp(起) <= r.日 <= pd.Timestamp(止)): continue
    if 池 == "新" and r.票 in 剔875 and r.日 <= pd.Timestamp(剔875[r.票]): continue
    dl = 类记[2]; mm = len(dl); d_all = np.nan if mm == 0 else (dl[mm // 2] if mm % 2 else 0.5 * (dl[mm // 2 - 1] + dl[mm // 2]))
    无 = (类记[0] == 0 or 类记[1] / 类记[0] < 1 / 3 or not np.isfinite(d_all))
    o, h, l, c, atr = ARR[r.票]
    rec = dict(票=r.票, 日=r.日, 守=r.守, 量=r.量, 收高=r.收高, 大盘=r.大盘)
    for 进法, lim in (("等回踩", -1.0 if 无 else r.L - d_all * r.A), ("追", -1.0)):
        for N, b in 档:
            R, k, x, 早, R0, 打 = 一笔(o, h, l, c, atr, r.i, lim, r.L, N, b)
            key = f"{进法}|{N},{b}"; rec[key] = R; rec[key + "|早"] = 早; rec[key + "|原止损"] = 打; rec[key + "|天"] = (x - k) if k >= 0 else np.nan
    rows.append(rec)
X = pd.DataFrame(rows); X.to_parquet(os.path.join(OUT, f"逐次_{池}.parquet")); print("够格的突破", len(X), flush=True)

段 = "2005-2014" if 池 == "新" else "2015-2021"
T = []
for 进法 in ("等回踩", "追"):
    for N, b in 档:
        key = f"{进法}|{N},{b}"; R = X[key]; ok = R.notna(); r = R[ok]; 早 = X.loc[ok, key + "|早"].astype(bool)
        z = R.fillna(0)
        T.append(dict(段=段, 进法=进法, 提前走=("老规矩" if N == 0 else f"{N} 天 / {b} ATR"), 突破次数=len(X), 成交=int(ok.sum()), 每笔R=round(r.mean(), 3),
                      胜率pct=round((r > 0).mean() * 100, 1), 利润因子=round(r[r > 0].sum() / -r[r < 0].sum(), 2), 每次突破R=round(z.mean(), 3),
                      去掉最好1pct每笔R=round(np.sort(r.to_numpy())[:len(r) - max(1, len(r) // 100)].mean(), 3), 平均拿几天=round(X.loc[ok, key + "|天"].mean(), 1),
                      提前走几笔=int(早.sum()) if N else 0,
                      提前走的那批老规矩下打到原止损pct=round(X.loc[ok, key + "|原止损"][早].mean() * 100, 1) if N and 早.any() else None,
                      提前走的那批老规矩每笔R=round(X.loc[ok, f"{进法}|0,0.0"][早].mean(), 3) if N and 早.any() else None,
                      提前走的那批新规矩每笔R=round(r[早].mean(), 3) if N and 早.any() else None))
T = pd.DataFrame(T); T.to_csv(os.path.join(OUT, f"表_提前走_{池}.csv"), index=False, encoding="utf-8-sig")
# 合成分分桶
X["分4"] = X[["守", "量", "收高", "大盘"]].sum(axis=1); X["分3"] = X[["量", "收高", "大盘"]].sum(axis=1)
S = []
for 分 in ("分4", "分3"):
    for 进法 in ("等回踩", "追"):
        key = f"{进法}|0,0.0"
        for v, g in X.groupby(分):
            r = g[key].dropna()
            S.append(dict(段=段, 分法=分, 进法=进法, 分=int(v), 突破次数=len(g), 成交=len(r), 每笔R=round(r.mean(), 3) if len(r) else None,
                          胜率pct=round((r > 0).mean() * 100, 1) if len(r) else None, 每次突破R=round(g[key].fillna(0).mean(), 3)))
for 样 in ("守", "量", "收高", "大盘"):
    for 进法 in ("等回踩", "追"):
        key = f"{进法}|0,0.0"
        for v, g in X.groupby(样):
            r = g[key].dropna(); S.append(dict(段=段, 分法=f"单样·{样}", 进法=进法, 分=int(v), 突破次数=len(g), 成交=len(r), 每笔R=round(r.mean(), 3), 胜率pct=round((r > 0).mean() * 100, 1), 每次突破R=round(g[key].fillna(0).mean(), 3)))
S = pd.DataFrame(S); S.to_csv(os.path.join(OUT, f"表_合成分_{池}.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30); print(T.to_string(index=False)); print(S.to_string(index=False))
