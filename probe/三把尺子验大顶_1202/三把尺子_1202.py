# -*- coding: utf-8 -*-
"""《812》第四节第 5 条（主 chat 12-02 13:20 定照做）：认大顶的三把尺子，拿《664》案卷里的大顶回头验。引擎外，engine/ 不动。
美股只读到 2021-12-31；币不封。只用当时能知道的数：每把尺子每天只用到那天为止的数据算，看它在顶附近哪天第一次亮。

顶：从《664-1》~《664-8》八份案卷的「每一个顶」表里抽「大顶」（41 个，不是 43 个），另把美股那几份里的「牛市里的深调」抽出来当对照（2018、2020 都在里面）。
看的时段：顶前 63 个交易日 ~ 顶后 126 个交易日（约顶前 3 个月到顶后 6 个月）。报每把尺子第一次亮在顶前 / 顶后第几天。
尺子 1 · 信用利差急升：BAA10Y（穆迪 Baa 减 10 年国债，FRED 日线 1986 起）> 自己 200 日均线 × 1.2。1986 年以前用月线（1953 起），200 日均线换成 10 个月均线。
       HYG÷IEF 那半没做：仓库里没有 HYG、IEF 的日线。
尺子 2 · 宽度：(a) 新低股多过新高股连 5 天（《派发顶_1121》每天那份，我们股票池里的 52 周新高 / 新低占比，2003-09 起）；
              (b) 防御板块强弱线创新高：(XLU + XLP 复权收盘各自归一后等权) ÷ SPY 复权收盘，到 252 天新高（XLU、XLP 2003-09 起，2004-09 以后才有满一年）。
尺子 3 · 跌破 200 日线后 4~8 周（20~40 个交易日）里，第一次反弹的最高价碰不碰得到 200 日线：顶之后第一次收盘跌破 200 日线那天算起；
        只看第 20~40 天里最高价碰没碰到 200 日线；前 19 天碰没碰到另记。用每只票自己的价格。
"""
import os, re, glob, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
src = open(os.path.join(ROOT, "probe/案卷_881_1129/案卷_881_1129.py"), encoding="utf-8").read()
g = {"__name__": "x", "__file__": os.path.join(ROOT, "probe/案卷_881_1129/案卷_881_1129.py")}
exec(compile(src.split("# ---------------------------------------------------------------- 工具")[0], "案卷", "exec"), g)

# ---------- 顶 ----------
rows = []
for f in sorted(glob.glob(os.path.join(ROOT, "手册/664-[1-8]-*.md"))):
    tk = f.split("案卷-")[1].split("-")[0]; s = open(f, encoding="utf-8").read()
    sec = s.split("### 1. 每一个顶")[1].split("###")[0]
    for ln in sec.splitlines():
        m = re.match(r"\| (\d{4}-\d{2}-\d{2}) \| ([\d.,]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|", ln)
        if m: rows.append(dict(票=tk, 顶=pd.Timestamp(m.group(1)), 类=m.group(3).strip(), 之后=m.group(5).strip()))
顶 = pd.DataFrame(rows)
顶 = 顶[(顶.类 == "大顶") | ((顶.类 == "牛市里的深调") & 顶.票.isin(["QQQ", "SPY", "SMH"]))].reset_index(drop=True)


def 价(tk):
    if tk == "QQQ": return pd.concat([g["读指数"]("纳斯达克综合指数", None, "1999-03-09").c, g["读ETF拼"]("QQQ", "1999-03-10").c])
    if tk == "SPY": return pd.concat([g["读指数"]("标普500指数", None, "1993-01-28").c, g["读ETF拼"]("SPY", "1993-01-29").c])
    if tk in ("SMH", "SOXL"): return g["读ETF"](tk).c
    if tk in ("NVDA", "TSLA"): return g["读个股"](tk).c
    return g["读币"](tk).c


# ---------- 尺子 1：利差 ----------
d = pd.read_csv(os.path.join(ROOT, "market_ext_1105/FRED_1125/BAA10Y.csv")); d.columns = ["date", "v"]
d["date"] = pd.to_datetime(d.date); d["v"] = pd.to_numeric(d.v, errors="coerce"); 利 = d.set_index("date").v.dropna().loc[:"2021-12-31"]
利亮 = 利 > 1.2 * 利.rolling(200).mean()
m = pd.read_csv(os.path.join(ROOT, "market_macro_1105/领先信号_1128/长历史利率_1129/Baa减10年国债_月.csv"), parse_dates=["date"]).set_index("date").value_pct
利月亮 = m > 1.2 * m.rolling(10).mean()
# ---------- 尺子 2 ----------
宽 = pd.read_csv(os.path.join(ROOT, "probe/派发顶_1121/宽度和派发日_每日.csv"), parse_dates=["date"]).set_index("date").loc[:"2021-12-31"]
宽亮 = 宽.新低多于新高连5天.astype(bool) & 宽.新高pct.notna()
def adj(s): return g["读ETF"](s).c
防 = (adj("XLU") / adj("XLU").iloc[0] + adj("XLP") / adj("XLP").iloc[0]) / 2 / adj("SPY")
防 = 防.dropna(); 防亮 = (防 >= 防.rolling(252, min_periods=252).max()) & 防.rolling(252, min_periods=252).max().notna()


def 第一次亮(亮, T, 前=63, 后=126, 月=False):
    if 亮 is None or len(亮) == 0: return "没数据"
    if 月:
        a, b = T - pd.DateOffset(months=3), T + pd.DateOffset(months=6)
        if 亮.index[0] > a - pd.DateOffset(months=10): return "没数据"
        w = 亮.loc[a:b]
        if not len(w): return "没数据"
        hit = w[w]
        return "没亮" if not len(hit) else f"亮（{hit.index[0].strftime('%Y-%m')}，顶{'后' if hit.index[0] >= T else '前'} {abs((hit.index[0].to_period('M') - T.to_period('M')).n)} 个月）"
    idx = 亮.index
    if idx[0] > T - pd.Timedelta(days=400) or idx[-1] < T: return "没数据"
    i = idx.searchsorted(T); w = 亮.iloc[max(0, i - 前): i + 后 + 1]
    hit = np.flatnonzero(w.to_numpy())
    if not len(hit): return "没亮"
    k = max(0, i - 前) + hit[0] - i
    return f"亮（{w.index[hit[0]].date()}，顶{'后' if k >= 0 else '前'} {abs(k)} 天）"


def 尺子3(c, T):
    ma = c.rolling(200).mean(); i = c.index.searchsorted(T)
    if i >= len(c) or not np.isfinite(ma.iloc[i]): return "没数据", None
    br = None
    for j in range(i, min(len(c), i + 252)):
        if c.iloc[j] < ma.iloc[j]: br = j; break
    if br is None: return "一年内没跌破 200 日线", None
    seg = c.iloc[br + 1: br + 41]; mseg = ma.iloc[br + 1: br + 41]
    if len(seg) < 40: return "看不满 40 天", c.index[br].date()
    快 = bool((seg.iloc[:19] >= mseg.iloc[:19]).any())
    中 = np.flatnonzero((seg.iloc[19:40] >= mseg.iloc[19:40]).to_numpy())
    前 = "（前 19 天碰到过）" if 快 else "（前 19 天也没碰到）"
    if len(中): return f"碰到（第 {中[0] + 20} 天）{前}", c.index[br].date()
    return f"没碰到{前}", c.index[br].date()


out = []
for r in 顶.itertuples():
    c = 价(r.票).dropna()
    if r.票 not in ("BTC", "ETH"): c = c.loc[:"2021-12-31"]
    T = r.顶
    r1 = 第一次亮(利亮, T) if T >= pd.Timestamp("1987-01-01") else 第一次亮(利月亮, T, 月=True)
    r2a = 第一次亮(宽亮, T); r2b = 第一次亮(防亮, T)
    r3, 跌破日 = 尺子3(c.astype(float), T)
    i = 利.index.searchsorted(T)
    利当天 = f"{利.iloc[i]:.2f}（是 200 日均线的 {利.iloc[i] / 利.rolling(200).mean().iloc[i]:.2f} 倍）" if (T >= pd.Timestamp("1987-01-01") and T <= 利.index[-1]) else ""
    out.append(dict(票=r.票, 顶=T.date(), 类=r.类, 之后=r.之后, 利差急升=r1, 顶那天利差=利当天, 新低多于新高连5天=r2a, 防御板块强弱创新高=r2b, 跌破200日线后反弹=r3, 跌破200日线那天=跌破日))
O = pd.DataFrame(out); O.to_csv(os.path.join(OUT, "每个顶三把尺子.csv"), index=False, encoding="utf-8-sig")
# 每把尺子平时亮多少（假警报的底数）：1987–2021 / 2004–2021 每段「第一次亮」（离上一次亮隔 63 天以上才算新的一段）
def 段数(亮, a, b):
    x = 亮.loc[a:b]; on = np.flatnonzero(x.to_numpy()); n = 0; last = -999
    for k in on:
        if k - last > 63: n += 1
        last = k
    return n, round(x.mean() * 100, 1)
基 = dict(利差急升=段数(利亮, "1987-01-01", "2021-12-31"), 新低多于新高连5天=段数(宽亮, "2004-09-01", "2021-12-31"), 防御板块强弱创新高=段数(防亮, "2004-09-01", "2021-12-31"))
pd.DataFrame(基, index=["亮了几段", "亮着的天数占比pct"]).to_csv(os.path.join(OUT, "平时亮多少.csv"), encoding="utf-8-sig")
pd.set_option("display.width", 300); pd.set_option("display.max_colwidth", 60)
print(O.to_string(index=False)); print(基)
