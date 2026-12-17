# -*- coding: utf-8 -*-
"""《1244》第 4 步 · 第一步：A 股备数（预备-A股港股，2026-12-17）

大白话：把 market_cn_1213 的 A 股日线整理成「每天 × 每只票」的表（后复权价算信号和赚亏，原价对涨跌停），
算好池子（够流动、不是 ST、上市满一年、不是北交所）、强弱老定义（126 天剔最近 5 天，池子里排名）、
沪深 300 的 200 日线开关，再照美股《543》的 找突破() 找全部箱体突破、算「合深度」（只用当时已经走完的老突破）。
和美股 准备_1201.py 同一套写法，只换数据。存 数_A.npz + 突破_A.parquet。
"""
import os, glob, bisect
import numpy as np, pandas as pd
ROOT = "/home/claude/stock_data"; D = f"{ROOT}/market_cn_1213"; HERE = os.path.dirname(os.path.abspath(__file__))
WIN = 20
ADV_MIN = 5e7            # 20 日日均成交额 ≥ 5000 万元（对照美股「中档」池子；Gemini 的 1 亿另跑）

# ---------- 读日线、复权、涨跌停 ----------
年s = sorted(os.path.basename(f)[:4] for f in glob.glob(f"{D}/a_daily/*.csv.gz"))
dt = {"ts_code": str, "trade_date": str}
# 先过一遍拿全部日子和票
ds = set(); ss = set()
for y in 年s:
    x = pd.read_csv(f"{D}/a_daily/{y}.csv.gz", usecols=["ts_code", "trade_date"], dtype=str)
    x = x[~x.ts_code.str.endswith(".BJ")]; ds |= set(x.trade_date); ss |= set(x.ts_code)
idx = pd.DatetimeIndex(sorted(pd.to_datetime(list(ds)))); syms = np.array(sorted(ss)); nd, ns = len(idx), len(syms)
print("票", ns, "天", nd, flush=True)
di = {d_: i for i, d_ in enumerate(idx.strftime("%Y%m%d"))}; si = {s: j for j, s in enumerate(syms)}
def 空(): return np.full((nd, ns), np.nan, np.float32)
rawO, rawH, rawL, rawC, AF, UP, DN, AMT, VOL = (空() for _ in range(9))
def 填(子, cols, arrs):
    for y in 年s:
        f = f"{D}/{子}/{y}.csv.gz"
        if not os.path.exists(f): continue
        x = pd.read_csv(f, usecols=["ts_code", "trade_date"] + cols, dtype=dt)
        x = x[x.ts_code.isin(si)]
        r = x.trade_date.map(di).to_numpy(); c = x.ts_code.map(si).to_numpy(); ok = ~pd.isna(r)
        r = r[ok].astype(int); c = c[ok].astype(int)
        for col, A_ in zip(cols, arrs): A_[r, c] = x[col].to_numpy(np.float32)[ok]
        print(子, y, flush=True)
填("a_daily", ["open", "high", "low", "close", "amount", "vol"], [rawO, rawH, rawL, rawC, AMT, VOL])
填("a_adjfactor", ["adj_factor"], [AF]); 填("a_limit", ["up_limit", "down_limit"], [UP, DN])
AF = pd.DataFrame(AF).ffill().bfill().to_numpy(np.float32); AMT *= 1000.0
O, H, L, C = rawO * AF, rawH * AF, rawL * AF, rawC * AF
del rawO, AF
# 一字涨停 / 一字跌停（全天一个价且在板上）、收在涨停
eps = 0.006
一字涨 = np.isfinite(rawH) & (rawH - rawL < eps) & np.isfinite(UP) & (rawH >= UP - eps)
一字跌 = np.isfinite(rawH) & (rawH - rawL < eps) & np.isfinite(DN) & (rawL <= DN + eps)
收涨停 = np.isfinite(rawC) & np.isfinite(UP) & (rawC >= UP - eps)
del rawH, rawL, UP, DN

# ---------- ST、上市满一年 ----------
nc = pd.read_csv(f"{D}/a_namechange.csv", dtype=str, encoding="utf-8-sig")
nc = nc[nc.name.str.contains("ST", na=False)]
ST = np.zeros(C.shape, bool); col = {s: j for j, s in enumerate(syms)}
for r in nc.itertuples():
    j = col.get(r.ts_code)
    if j is None: continue
    a = pd.Timestamp(r.start_date); b = pd.Timestamp(r.end_date) if isinstance(r.end_date, str) and r.end_date else idx[-1]
    ST[(idx >= a) & (idx <= b), j] = True
lst = pd.read_csv(f"{D}/a_list.csv", dtype=str, encoding="utf-8-sig").set_index("ts_code")
上市 = pd.to_datetime(lst.reindex(syms).list_date, errors="coerce").to_numpy()
满一年 = (idx.values[:, None] - 上市[None, :]) >= np.timedelta64(365, "D")
板 = lst.reindex(syms).market.fillna("").to_numpy()

# ---------- 池子、强弱、ATR ----------
adv20 = pd.DataFrame(AMT).rolling(20, min_periods=15).mean().to_numpy()
adv60 = pd.DataFrame(AMT).rolling(60, min_periods=40).mean().to_numpy()
M = np.isfinite(C) & ~ST & 满一年 & (adv20 >= ADV_MIN)
M1 = np.isfinite(C) & ~ST & 满一年 & (adv20 >= 1e8)
Cs = pd.DataFrame(C).ffill(limit=20)        # 停牌几天用最后价算强弱
r126 = (Cs.shift(5) / Cs.shift(131) - 1).where(M)
强_老 = r126.rank(axis=1, pct=True, ascending=False).to_numpy(np.float32)
r20 = (Cs / Cs.shift(20) - 1).where(M); 近月跌 = r20.rank(axis=1, pct=True, ascending=True).to_numpy(np.float32)   # 越小 = 近一月跌得越多
pc = np.vstack([np.full(len(syms), np.nan, np.float32), C[:-1]])
tr = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc)))
ATR = pd.DataFrame(tr).rolling(14, min_periods=14).mean().to_numpy(np.float32)

# ---------- 大盘：沪深 300 站在向上的 200 日线上（收盘后知道，第二天起用） ----------
hs = pd.read_csv(glob.glob(f"{D}/a_index/000300*")[0], dtype={"trade_date": str})
hs["date"] = pd.to_datetime(hs.trade_date); hs = hs.set_index("date").close.sort_index()
ma = hs.rolling(200).mean(); 灯 = ((hs > ma) & (ma > ma.shift(20))).reindex(idx).ffill().fillna(False).to_numpy(bool)
hs300 = hs.reindex(idx).ffill().to_numpy()

# ---------- 箱体突破（照《543》找突破，逐只票，用后复权价） ----------
def 找突破(o, h, l, c, v, atr):
    n = len(c); a1 = np.r_[np.nan, atr[:-1]]
    top = pd.Series(h).shift(1).rolling(WIN, min_periods=WIN).max().to_numpy(); bot = pd.Series(l).shift(1).rolling(WIN, min_periods=WIN).min().to_numpy()
    va = pd.Series(v).shift(1).rolling(50, min_periods=40).mean().to_numpy()
    ev = []; last = -99
    with np.errstate(invalid="ignore"):
        cand = np.where((c > top + 0.3 * a1) & (v > 1.4 * va) & ((top - bot) >= 2 * a1) & ((top - bot) <= 6 * a1))[0]
    for i in cand:
        if i - last < WIN or i + 1 >= n: continue
        hh = h[i - WIN:i]; ll = l[i - WIN:i]
        if (hh >= top[i] - 0.25 * a1[i]).sum() < 2 or (ll <= bot[i] + 0.25 * a1[i]).sum() < 2: continue
        last = i; ev.append((int(i), float(top[i]), float(atr[i])))
    return ev

ev = []
for j in range(len(syms)):
    ok = np.isfinite(C[:, j])
    if ok.sum() < 300: continue
    rows = np.flatnonzero(ok)                      # 停牌日去掉（按交易过的日子数 20 根，和美股一样的「根」）
    o, h, l, c, v, a = (X[rows, j].astype(float) for X in (O, H, L, C, VOL, ATR))
    for (i, line, A) in 找突破(o, h, l, c, v, a):
        t = rows[i]; seg = l[i + 1:i + 1 + WIN]
        深 = (line - np.nanmin(seg)) / A if len(seg) and A > 0 else np.nan
        走完 = rows[min(i + WIN, len(rows) - 1)]
        ev.append((j, t, line, A, 深, 走完))
ev = pd.DataFrame(ev, columns=["j", "t", "线", "A", "深", "走完t"]).sort_values("t").reset_index(drop=True)
done = ev.sort_values("走完t"); dt_ = done.走完t.to_numpy(); dd = done.深.to_numpy(); ptr = 0; 踩深 = []; 合深 = np.full(len(ev), np.nan)
for k, r in enumerate(ev.itertuples()):
    while ptr < len(done) and dt_[ptr] < r.t:
        if np.isfinite(dd[ptr]) and dd[ptr] >= -0.25: bisect.insort(踩深, dd[ptr])
        ptr += 1
    if len(踩深) >= 30: 合深[k] = 踩深[len(踩深) // 2]
ev["合深度"] = 合深
tt = ev.t.to_numpy(); jj = ev.j.to_numpy()
ev["在池"] = M[tt, jj]; ev["在池1亿"] = M1[tt, jj]; ev["强_老"] = 强_老[tt, jj]; ev["近月跌"] = 近月跌[tt, jj]
ev["adv60"] = adv60[tt, jj]; ev["灯"] = 灯[tt]; ev["日"] = idx[tt]; ev["票"] = syms[jj]; ev["板"] = 板[jj]
ev = ev[ev.在池].reset_index(drop=True)
print("够格的突破", len(ev), "其中强弱前两成", int((ev.强_老 <= 0.2).sum()), flush=True)
np.savez(os.path.join(HERE, "数_A.npz"), O=O, H=H, L=L, C=C, rawC=rawC, ATR=ATR, M=M, 一字涨=一字涨, 一字跌=一字跌, 收涨停=收涨停,
         强_老=强_老, 近月跌=近月跌, adv60=adv60.astype(np.float32), 灯=灯, hs300=hs300, idx=idx.values.astype("datetime64[D]").astype(str), syms=syms)
ev.to_parquet(os.path.join(HERE, "突破_A.parquet")); print("DONE", flush=True)
