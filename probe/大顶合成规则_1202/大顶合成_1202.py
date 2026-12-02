# -*- coding: utf-8 -*-
"""《814》第 6 条（主 chat 12-02 17:35 定）：大顶合成规则，先看 B（宽度 + 新低）能不能挡掉 2011、2015–16、2018 三次普通回调。
引擎外，engine/ 不动。只读到 2021-12-31。每天只用到那天为止的数据。

按天在标普上算（SPY 复权收盘，2003-09 起的宽度数据决定了从 2004-09 起才齐）：
  A 利差抬升：BAA10Y 当天 − 过去 252 天最低 ≥ 0.8 个百分点（相邻 0.6 / 1.0）。
  B 宽度 + 新低：SPY 离 60 日最高收盘 ≥ 8%；站上 50 日线的票占比 < 35%；最近 10 天里 ≥ 7 天新低股多过新高股；当天新低股占 ≥ 8%。
     宽度用《派发顶_1121》那份（我们股票池算的，不是标普成分股）。相邻：B50 < 30% / 40%，新低占 ≥ 6% / 10%。
  C 反抽失败：最近 60 天里收盘跌破过 200 日线，从第一次跌破到今天已满 20 天，这期间最高价没碰到过 200 日线。
  D 高位横盘：之前 120 天里，有过连续 ≥ 60 天收盘都在当时一年最高收盘 8% 以内。
  合成：A 和 B 在最近 20 天里都亮过，再加 C 或 D 当天亮。
看的事件：标普那几次（2007-10 大顶，2020-02 急跌，2011、2015–16、2018 三次普通回调），以及《664》41 个大顶里 2004-09 以后那些（按顶前 63 天到顶后 126 天看第一次亮）。
错报：2004-09 ~ 2021-12 里每一段亮（隔 63 天以上算新的一段），看亮的那天之后 250 天里 SPY 有没有从亮那天再跌 ≥ 15%。
"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), parse_dates=["date"]).set_index("date")
spy = spy.loc[:"2021-12-31"]; c = spy.adjusted_close; hi = spy.high_adj
w = pd.read_csv(os.path.join(ROOT, "probe/派发顶_1121/宽度和派发日_每日.csv"), parse_dates=["date"]).set_index("date").loc[:"2021-12-31"].reindex(c.index)
f = pd.read_csv(os.path.join(ROOT, "market_ext_1105/FRED_1125/BAA10Y.csv")); f.columns = ["date", "v"]; f["date"] = pd.to_datetime(f.date)
baa = pd.to_numeric(f.v, errors="coerce").set_axis(f.date).dropna().reindex(c.index).ffill()
抬 = baa - baa.rolling(252, min_periods=200).min()
ma200 = c.rolling(200).mean()


def 信号(a=0.8, b50=35, 新低=8):
    A = 抬 >= a
    离高 = 1 - c / c.rolling(60).max()
    多 = (w.新低pct > w.新高pct).astype(float).rolling(10).sum()
    B = (离高 >= 0.08) & (w.b50 < b50) & (多 >= 7) & (w.新低pct >= 新低)
    # C
    below = (c < ma200).to_numpy(); hv = hi.to_numpy(); mv = ma200.to_numpy(); n = len(c); C = np.zeros(n, bool)
    for i in range(n):
        j0 = None
        for j in range(max(0, i - 60), i + 1):
            if below[j]: j0 = j; break
        if j0 is None or i - j0 < 20: continue
        C[i] = not np.any(hv[j0 + 1:i + 1] >= mv[j0 + 1:i + 1])
    # D
    run = (c >= 0.92 * c.rolling(252, min_periods=200).max()).astype(int).to_numpy(); streak = np.zeros(n, int)
    for i in range(n): streak[i] = streak[i - 1] + 1 if (i and run[i]) else (1 if run[i] else 0)
    D = pd.Series(streak, index=c.index).rolling(120, min_periods=1).max() >= 60
    C = pd.Series(C, index=c.index)
    合 = (A.astype(int).rolling(20).max() == 1) & (B.astype(int).rolling(20).max() == 1) & (C | D)
    return dict(A=A, B=B, C=C, D=D, 合成=合)


事件 = {"2007-10 大顶": "2007-10-09", "2011 普通回调": "2011-04-29", "2015–16 普通回调": "2015-05-21", "2018 普通回调": "2018-09-20", "2020-02 急跌": "2020-02-19"}
跌 = {}
for k, d in 事件.items():
    T = pd.Timestamp(d); seg = c.loc[T:T + pd.Timedelta(days=500)]; lo = seg.idxmin() if len(seg) else T
    seg = c.loc[T:]; 跌[k] = round((c.loc[T:T + pd.Timedelta(days=400)].min() / c.loc[T] - 1) * 100, 1)


def 第一次(s, T, 前=63, 后=126):
    i = s.index.searchsorted(pd.Timestamp(T)); x = s.iloc[max(0, i - 前): i + 后 + 1]; h = np.flatnonzero(x.to_numpy())
    if not len(h): return "没亮"
    k = max(0, i - 前) + h[0] - i
    return f"顶{'后' if k >= 0 else '前'} {abs(k)} 天（{x.index[h[0]].date()}）"


def 段(s, a="2004-09-01"):
    x = s.loc[a:]; on = np.flatnonzero(x.to_numpy()); 起 = []; last = -999
    for k in on:
        if k - last > 63: 起.append(x.index[k])
        last = k
    out = []
    for d in 起:
        i = c.index.get_loc(d); nxt = c.iloc[i:i + 251]
        out.append(dict(亮=d.date(), 之后250天再跌pct=round((nxt.min() / c.iloc[i] - 1) * 100, 1), 离前高pct=round((c.iloc[i] / c.iloc[:i + 1].max() - 1) * 100, 1)))
    return out


rows = []; 段表 = []
for 名, kw in [("主档", {}), ("A 0.6", dict(a=0.6)), ("A 1.0", dict(a=1.0)), ("B50<30", dict(b50=30)), ("B50<40", dict(b50=40)), ("新低≥6%", dict(新低=6)), ("新低≥10%", dict(新低=10))]:
    S = 信号(**kw)
    for 样, s in S.items():
        if 名 != "主档" and 样 in ("C", "D"): continue
        r = dict(参数=名, 信号=样)
        for k, d in 事件.items(): r[f"{k}（之后最深 {跌[k]}%）"] = 第一次(s, d)
        sg = 段(s); r["2004-09~2021 亮了几段"] = len(sg); r["其中之后 250 天再跌 ≥15% 的"] = sum(x["之后250天再跌pct"] <= -15 for x in sg)
        rows.append(r)
        if 名 == "主档":
            for x in sg: 段表.append(dict(信号=样, **x))
R = pd.DataFrame(rows); R.to_csv(os.path.join(OUT, "五次事件和错报.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(段表).to_csv(os.path.join(OUT, "主档每一段亮.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 320); pd.set_option("display.max_colwidth", 40); print(R.to_string(index=False)); print(pd.DataFrame(段表).to_string(index=False))
