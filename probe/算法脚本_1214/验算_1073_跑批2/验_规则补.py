# -*- coding: utf-8 -*-
"""跑批-2：backtest_rules 剩下的规则，用 pandas 另写一遍比信号日期。"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 共用 import 载, 复权表, 票
from 验_回测 import 事件, 我的RSI, 连
BR = 载("backtest_rules")
def 我(df, r):
    c, o, h, l, v = df.close, df.open, df.high, df.low, df.volume; m20 = c.rolling(20).mean(); m50 = c.rolling(50).mean()
    if r == "up_streak": return 连(c > c.shift(1), 3)
    if r == "big_drop": return c / c.shift(1) - 1 <= -0.05
    if r == "big_rise": return c / c.shift(1) - 1 >= 0.05
    if r == "new_low": return 事件(c < c.shift(1).rolling(20).min())
    if r == "below_ma": return 事件(c < m50)
    if r == "ma_cross_down": return 事件(m50 < c.rolling(200).mean())
    if r == "pullback_ma":
        above = (c > m20).astype(int); prior = above.shift(1).rolling(5).sum() == 5
        return prior & (l <= m20 * 1.01) & (c > m20)
    if r == "rsi_above": return 事件(我的RSI(c, 14) > 70)
    if r == "far_below_ma": return 事件(c <= m20 * 0.9)
    if r == "far_above_ma": return 事件(c >= m20 * 1.1)
    if r == "volume_surge": return v >= 2 * v.shift(1).rolling(20).mean()
    if r == "volume_dry": return v <= 0.5 * v.shift(1).rolling(20).mean()
    if r == "gap_up": return o / c.shift(1) - 1 >= 0.03
    if r == "turtle_55": return 事件(c > c.shift(1).rolling(55).max())
    if r == "darvas_xing":
        hi = h.shift(1).rolling(25).max(); lo = l.shift(1).rolling(25).min(); avg = c.shift(1).rolling(25).mean()
        return 事件(((hi - lo) / avg <= 0.2) & (c > hi))
    if r == "weinstein_xing":
        hi = h.shift(1).rolling(25).max(); lo = l.shift(1).rolling(25).min(); avg = c.shift(1).rolling(25).mean(); m = c.rolling(150).mean()
        return 事件(((hi - lo) / avg <= 0.2) & (c > hi) & (m >= m.shift(20)))
    if r == "faber_10m":
        d = pd.Series(df.index, index=df.index); me = d.str[:7] != d.str[:7].shift(-1); me.iloc[-1] = False
        mc = c[me]; st = mc > mc.rolling(10).mean(); ev = st & (st.shift(1) == False) & mc.rolling(10).mean().shift(1).notna()
        out = pd.Series(False, index=df.index); out[ev[ev].index] = True; return out
    if r == "weinstein_stage2":
        dt = pd.to_datetime(df.index); iso = dt.isocalendar(); key = (iso.year.astype(str) + "-" + iso.week.astype(str)).to_numpy()
        g = pd.DataFrame({"h": h.values, "c": c.values, "v": v.values, "k": key, "i": range(len(df))}).groupby("k", sort=False).agg(h=("h", "max"), c=("c", "last"), v=("v", "sum"), i=("i", "last"))
        ok = (g.c > g.h.shift(1).rolling(13).max()) & (g.v >= 2 * g.v.shift(1).rolling(4).mean())
        if dt[-1].weekday() != 4: ok.iloc[-1] = False
        out = pd.Series(False, index=df.index); out.iloc[g.i[ok].to_numpy()] = True; return out
    if r == "turtle_soup":
        L = l.to_numpy(); C = c.to_numpy(); H = h.to_numpy(); n = len(L); setup = np.zeros(n, bool)
        for t in range(20, n):
            w = L[t - 20:t]; sl = w.min(); age = 20 - int(np.flatnonzero(w == sl)[-1])
            setup[t] = age >= 4 and L[t] < sl and C[t] > sl
        s = np.zeros(n, bool); s[1:] = setup[:-1] & (C[1:] > H[:-1]); return pd.Series(s, index=df.index)
规则 = ["up_streak", "big_drop", "big_rise", "new_low", "below_ma", "ma_cross_down", "pullback_ma", "rsi_above", "far_below_ma", "far_above_ma", "volume_surge", "volume_dry", "gap_up",
      "turtle_55", "darvas_xing", "weinstein_xing", "faber_10m", "weinstein_stage2", "turtle_soup"]
for s in 票:
    df = 复权表(s); bars = [dict(date=i, **{k: float(r[k]) for k in ("open", "high", "low", "close", "volume")}) for i, r in df.iterrows()]
    for r in 规则:
        a = set(df.index[我(df, r).fillna(False).to_numpy(bool)]); b = set(df.index[np.array(BR.signals(bars, r), bool)])
        if a != b: print(s, r, "我有他没有", sorted(a - b)[:3], "他有我没有", sorted(b - a)[:3], len(a), len(b))
print("完")
