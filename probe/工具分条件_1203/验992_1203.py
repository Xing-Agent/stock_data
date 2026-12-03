# -*- coding: utf-8 -*-
"""992：《817》四样工具在 Gemini 说的适用条件里再验一遍（拿现成逐笔结果重新分格，不重跑）。只读到 2021-12-31。
宽度一律用《派发顶_1121》那份（我们股票池算的「站上 50 日线占比」），不是标普成分股（《817》也说了要代替）。
"""
import os, json, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
w = pd.read_csv(os.path.join(ROOT, "probe/派发顶_1121/宽度和派发日_每日.csv"), parse_dates=["date"]).set_index("date").b50
spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), parse_dates=["date"]).set_index("date").adjusted_close.loc[:"2021-12-31"]
L = []
def 标(n): return f"{n}" + (" ⚠<50" if n < 50 else "")

# ---- 1 真假突破提前走：适用 = 宽度 < 55%；不适用 = 宽度 ≥ 55% ----
L.append("## 一、真假突破提前走（适用：大盘偏弱，宽度 < 55%）\n")
L.append("每格：笔数 / 老规矩每笔 R / 提前走（3 天 / 0.25 ATR）每笔 R / **提前走比老规矩多多少**。另两档（2 天 / 0、5 天 / 0.40）的差在括号里。\n")
L.append("| 段 | 进法 | 适用（宽度 < 55%） | 不适用（宽度 ≥ 55%） | 门槛挪两成：< 44% | 门槛挪两成：< 66% |"); L.append("|---|---|---|---|---|---|")
for p, 段 in (("新", "2005-2014"), ("2015", "2015-2021")):
    X = pd.read_parquet(os.path.join(ROOT, f"probe/真假突破_1202/out/逐次_{p}.parquet")); X["b50"] = w.reindex(X.日).to_numpy()
    for 进法 in ("等回踩", "追"):
        def 格(m):
            g = X[m]; a = g[f"{进法}|0,0.0"].dropna()
            if not len(a): return "—"
            d = {k: (g[f"{进法}|{k}"].dropna().mean() - a.mean()) for k in ("2,0.0", "3,0.25", "5,0.4")}
            return f"{标(len(a))} / {a.mean():+.2f} / {g[f'{进法}|3,0.25'].dropna().mean():+.2f} / **{d['3,0.25']:+.2f}**（{d['2,0.0']:+.2f}、{d['5,0.4']:+.2f}）"
        L.append(f"| {段} | {进法} | {格(X.b50 < 55)} | {格(X.b50 >= 55)} | {格(X.b50 < 44)} | {格(X.b50 < 66)} |")

# ---- 2 震荡单：适用 = 标普 40 天涨跌在 ±4% 内 且 宽度 40%~60% ----
L.append("\n## 二、震荡单（适用：标普 40 天涨跌在 ±4% 内，且宽度在 40%~60%）\n")
L.append("每格：笔数 / 每笔 R / 胜率。「适用比不适用多」= 适用格每笔 R 减不适用格。\n")
L.append("| 段 | 档 | 适用 | 不适用 | 适用比不适用多 | 门槛挪两成（±3.2%、宽度 42~58%） | 门槛挪两成（±4.8%、宽度 38~62%） |"); L.append("|---|---|---|---|---|---|---|")
s40 = spy.pct_change(40)
for p, 段 in (("新", "2005-2014"), ("2015", "2015-2021")):
    T = pd.read_csv(os.path.join(ROOT, f"probe/震荡单_1202/out/单子_{p}.csv"), parse_dates=["进场"])
    d = T.进场 - pd.Timedelta(days=1); T["s40"] = s40.reindex(d, method="ffill").to_numpy(); T["b50"] = w.reindex(d, method="ffill").to_numpy()
    for 档 in ("偏紧", "默认", "偏宽"):
        g = T[T.档 == 档]
        def 适(a, lo, hi): return (g.s40.abs() <= a) & (g.b50 >= lo) & (g.b50 <= hi)
        def f(m): x = g[m].R; return f"{标(len(x))} / {x.mean():+.2f} / {(x>0).mean()*100:.0f}%" if len(x) else "—"
        m = 适(0.04, 40, 60)
        def dd(m): return f"{g[m].R.mean() - g[~m].R.mean():+.2f}" if m.sum() and (~m).sum() else "—"
        L.append(f"| {段} | {档} | {f(m)} | {f(~m)} | **{dd(m)}** | {dd(适(0.032, 42, 58))} | {dd(适(0.048, 38, 62))} |")

# ---- 3 周线均线第几次碰：适用 = 指数和龙头、40 周线向上时第 1、2 次；不适用 = 第 4 次以后 ----
L.append("\n## 三、周线均线第几次碰（适用：40 周线向上时的第 1、2 次；不适用：第 4 次以后）\n")
L.append("拿《985》的逐次数，只看 40 周线（我们的数法本来就要求均线向上才算上弦）。每格：次数 / 13 周后中位涨跌 / 13 周后为正 / 26 周内跌穿。按碰的那周分两段。\n")
C = pd.read_csv(os.path.join(ROOT, "probe/周线碰均线_1202/out/每一次碰.csv"), parse_dates=["周"]); C = C[C.均线 == "40周"]
C["段2"] = np.where(C.周.dt.year <= 2014, np.where(C.周.dt.year >= 2005, "2005-2014", "2004 年以前"), "2015-2021")
L.append("| 段 | 票 | 第 1、2 次（适用） | 第 3 次 | 第 4 次以后（不适用） | 第 1、2 次比第 4 次以后，13 周多几个百分点 |"); L.append("|---|---|---|---|---|---|")
for 段 in ("2004 年以前", "2005-2014", "2015-2021"):
    for 名, 票 in (("指数（标普、纳指、SPY、QQQ、DIA）", ["标普500指数", "纳指综合", "SPY", "QQQ", "DIA"]), ("行业 ETF 和 IWM、SMH", None)):
        g = C[(C.段2 == 段) & (C.票.isin(票) if 票 else ~C.票.isin(["标普500指数", "纳指综合", "SPY", "QQQ", "DIA"]))]
        def f(x):
            if not len(x): return "—"
            return f"{标(len(x))} / {x.后13周pct.median():+.1f}% / {(x.后13周pct.dropna()>0).mean()*100:.0f}% / {x['26周内跌穿'].dropna().astype(float).mean()*100:.0f}%"
        a = g[g.第几次 <= 2]; b = g[g.第几次 == 3]; c = g[g.第几次 >= 4]
        dd = f"{a.后13周pct.median() - c.后13周pct.median():+.1f}" if len(a) and len(c) else "—"
        L.append(f"| {段} | {名} | {f(a)} | {f(b)} | {f(c)} | **{dd}** |")

# ---- 4 大顶预警：亮了就把仓位砍半 ----
L.append("\n## 四、大顶预警：亮了就把仓位砍半（适用：已连涨一年以上、离高点回撤 5%~12% 时）\n")
import importlib.util, sys
src = open(os.path.join(ROOT, "probe/大顶合成规则_1202/大顶合成_1202.py"), encoding="utf-8").read().split("事件 = {")[0]
g = {"__name__": "x", "__file__": os.path.join(ROOT, "probe/大顶合成规则_1202/大顶合成_1202.py")}; exec(compile(src, "大顶", "exec"), g)
S = g["信号"](); c = g["c"]; ma200 = c.rolling(200).mean(); r1y = c.pct_change(252); dd = 1 - c / c.rolling(252).max()
def 跑(亮, 门):
    """亮了（且满足门）→ 仓位 50%，直到收盘重新站上 200 日线才回 100%。用 SPY 复权收盘，次日生效。"""
    pos = np.ones(len(c)); on = False; 次 = 0
    for i in range(1, len(c)):
        if on and c.iloc[i - 1] > ma200.iloc[i - 1]: on = False
        if (not on) and 亮.iloc[i - 1] and 门.iloc[i - 1]: on = True; 次 += 1
        pos[i] = 0.5 if on else 1.0
    r = c.pct_change().fillna(0).to_numpy() * pos; eq = np.cumprod(1 + r)
    return pd.Series(eq, index=c.index), 次, pos
def 段数(eq, a, b):
    x = eq.loc[a:b]; return f"{((x.iloc[-1] / x.iloc[0]) ** (365.25 / (x.index[-1] - x.index[0]).days) - 1) * 100:.1f}% / {(x / x.cummax() - 1).min() * 100:.0f}%"
全 = pd.Series(True, index=c.index); 适 = (r1y > 0) & (dd >= 0.05) & (dd <= 0.12)
L.append("每格：年化 / 最深回撤（SPY 复权，砍半以后一直到收盘重新站上 200 日线才加回去，次日生效）。「亮了几次」= 2005–2021 砍半了几回。\n")
L.append("| 怎么用 | 亮了几次 | 2007-10 ~ 2009-03 那一段的回撤 | 2005–2014 | 2015–2021 |"); L.append("|---|---|---|---|---|")
base, _, _ = 跑(pd.Series(False, index=c.index), 全)
L.append(f"| 不用（一直满仓 SPY） | 0 | {(base.loc['2007-10-09':'2009-03-09'] / base.loc['2007-10-09':'2009-03-09'].cummax() - 1).min()*100:.0f}% | {段数(base, '2005-01-01', '2014-12-31')} | {段数(base, '2015-01-01', '2021-12-31')} |")
for 名, s in (("合成规则", S["合成"]), ("只用 B（宽度 + 新低）", S["B"]), ("只用 A（利差抬升 ≥0.8）", S["A"])):
    for 门名, 门 in (("什么时候亮都砍", 全), ("只在适用条件里才砍", 适)):
        eq, n, _ = 跑(s, 门); x = eq.loc["2007-10-09":"2009-03-09"]
        n2 = int(((pd.Series(_, index=c.index).diff() < 0).loc["2005-01-01":]).sum())
        L.append(f"| {名} · {门名} | {n2} | {(x / x.cummax() - 1).min()*100:.0f}% | {段数(eq, '2005-01-01', '2014-12-31')} | {段数(eq, '2015-01-01', '2021-12-31')} |")
open(os.path.join(OUT, "表992.md"), "w", encoding="utf-8").write("\n".join(L)); print("\n".join(L))
