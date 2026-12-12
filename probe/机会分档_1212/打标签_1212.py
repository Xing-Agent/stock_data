# -*- coding: utf-8 -*-
"""《1129》第 1 步：给默认做法的每一笔历史单子，在下单那一刻打六个标签（预备-组合 · 2026-12-12）

单子：《682》对照 B（默认做法，1 小时线出场）的逐笔，进成了的 1,007 + 413 笔（同《1122》《1127》）。
信号日 = 突破那天（收盘后才挂回踩买单），所以每个标签只用到信号日收盘为止的日线。

  a 大周期共振：信号日收盘在 50 日线上方、50 日线比 10 天前高；收盘在 30 周线上方、30 周线比 4 周前高（周线用信号日为止的周收盘，当周没走完的用信号日收盘）；
               并且标普（SPY）收盘在 200 日线上方。相邻档：只看这只票（不看标普）/ 照上面 / 再要标普 200 日线也向上（比 20 天前高）。
  b 突破的区间有多长：从信号日前一天往回数，最高价一直没越过「箱顶 + 0.25 倍 ATR」的天数（箱顶、ATR 用信号文件里的「线」「A」），最多数 250 天；
               数到数据开头还没碰到（多是创历史新高）、且已数了 120 天以上的，记 ≥120 那档；不到 120 天就到头的，不知道，不算。
               主档 <40 / 40~120 / ≥120 天；相邻档 30/90、50/150。
  c 这只票有多强：信号文件里的「强_老」（126 天涨幅、剔最近 5 天，在流动性池里排名）。前 5% / 5~10% / 10~20%；相邻档 4/8/20、6/12/20。
  d 前一段走得强不强：照技术面大师卡的脚本（key_levels.py 的 plan()）：左右各 5 根确认的摆动点，相邻拐点至少差 3 倍 ATR 连成段，
               取最后一段上涨（价格还在创新高就把终点顺延到最高点），幅度 ÷ 终点那天的 ATR。>7.2 强 / 4.6~7.2 中 / <4.6 弱；相邻档 6.5/4.0、8.0/5.2。
  e 突破那天的量：信号日成交量 ÷ 前 50 天均量。<1.5 / 1.5~3 / ≥3；相邻档 1.4/2.5、1.7/3.5。
  f 箱顶碰过几次：在 b 的那段区间里（最多往回 250 天），最高价到了「箱顶 − 0.25 倍 ATR」以上的日子，隔 3 天以上算新的一次。≤2 / 3 / ≥4；相邻档 ≤1/2/≥3、≤3/4/≥5。
日线：probe/机会分档_1212/取日线_1212.py 从 1 小时线拼的（只到 2021-12-31）。信号文件的价位和我们日线的折算基准不一样时，按信号日收盘的比例把「线」「A」折过来。
用法：python3 打标签_1212.py     输出：out/标签.parquet
"""
import os, glob
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
CACHE = os.environ.get("XING_CACHE2", "/tmp/w2"); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)


def 段内单子():
    d = pd.read_parquet(os.path.join(ROOT, "probe/小挂件_1208/out/逐笔.parquet"))
    T = d[d["样"].str.contains("对照B") & (d["周期"] == "1小时") & d.进成].copy()
    L = []
    for 段, 名 in (("一", "2005-2014"), ("二", "2015-2021")):
        S = pd.read_parquet(os.path.join(ROOT, f"probe/大盘强弱换尺子_1201/突破_{段}.parquet"))
        g = T[T["段"] == 名].merge(S[["票", "日", "强_老", "线", "A", "收盘"]], left_on=["票", "信号日"], right_on=["票", "日"], how="left")
        g["段号"] = 段; L.append(g)
    return pd.concat(L, ignore_index=True)


def SPY线(D=None):
    """SPY 日线：分块读、读到第一行 2022 年就停（之后的不读）。"""
    L = []
    for ch in pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), usecols=["date", "adjusted_close"], parse_dates=["date"], chunksize=250):
        L.append(ch[ch.date <= "2021-12-31"])
        if (ch.date > "2021-12-31").any(): break
    s = pd.concat(L).set_index("date").adjusted_close.sort_index()
    m = s.rolling(200, min_periods=200).mean()
    return pd.DataFrame({"上200": s > m, "200向上": m > m.shift(20)})


def atr(h, l, c, n=14):
    pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    return pd.Series(tr).rolling(n, min_periods=n).mean().to_numpy()


def 段幅(h, l, c, n=5, k=3.0):
    """照 key_levels.py plan()：最后一段上涨的幅度 ÷ 终点那天的 ATR。h、l、c 是信号日为止的日线。"""
    N = len(c)
    if N < 40: return np.nan
    a = atr(h, l, c); A = a[-1]
    if not np.isfinite(A) or A <= 0: return np.nan
    hs, ls = [], []
    for i in range(n, N - n):
        w = slice(i - n, i + n + 1)
        if h[i] == np.nanmax(h[w]) and np.all(h[i - n:i] < h[i]): hs.append(i)
        if l[i] == np.nanmin(l[w]) and np.all(l[i - n:i] > l[i]): ls.append(i)
    pts = sorted([(i, "H", h[i]) for i in hs] + [(i, "L", l[i]) for i in ls])
    piv = []
    for i, t, v in pts:
        if not piv: piv.append((i, t, v)); continue
        pi, pt, pv = piv[-1]
        if t == pt:
            if (t == "H" and v > pv) or (t == "L" and v < pv): piv[-1] = (i, t, v)
        elif abs(v - pv) >= k * A: piv.append((i, t, v))
    leg = None
    for j in range(len(piv) - 1, 0, -1):
        if piv[j][1] == "H" and piv[j - 1][1] == "L": leg = (piv[j - 1], piv[j]); break
    if leg is None: return np.nan
    (si, _, sv), (ei, _, ev) = leg
    m = int(np.nanargmax(np.where(np.arange(N) >= ei, h, -np.inf)))
    if h[m] > ev: ei, ev = m, h[m]
    ae = a[ei]
    return (ev - sv) / ae if np.isfinite(ae) and ae > 0 else np.nan


def main():
    T = 段内单子(); rows = []
    for 段 in ("一", "二"):
        D = pd.read_parquet(os.path.join(CACHE, f"日线_{段}.parquet")); spy = SPY线(D)
        G = {s: g.set_index("date").sort_index() for s, g in D[D.symbol.isin(set(T.票)) | (D.symbol == "SPY")].groupby("symbol")}
        for r in T[T.段号 == 段].itertuples():
            out = dict(段=r.段, 票=r.票, 信号日=r.信号日, R=r.R倍数, 强=r.强_老)
            g = G.get(r.票)
            if g is None or r.信号日 not in g.index: rows.append(out); continue
            g = g.loc[:r.信号日]; h, l, c, v = (g[x].to_numpy(float) for x in ("high", "low", "close", "volume"))
            k = c[-1] / r.收盘 if r.收盘 and np.isfinite(r.收盘) else 1.0; 线 = r.线 * k; A = r.A * k
            out["折算比"] = k
            # a
            ma50 = pd.Series(c).rolling(50, min_periods=50).mean().to_numpy()
            wk = g.close.resample("W-FRI").last().dropna(); w30 = wk.rolling(30, min_periods=30).mean().to_numpy()
            out["票共振"] = bool(len(c) > 60 and c[-1] > ma50[-1] and ma50[-1] > ma50[-11] and len(w30) > 35 and wk.iloc[-1] > w30[-1] and w30[-1] > w30[-5]) \
                if np.isfinite(ma50[-1]) and len(w30) > 35 and np.isfinite(w30[-1]) and np.isfinite(w30[-5]) else np.nan
            sp = spy.reindex([r.信号日]).iloc[0]
            out["标普上200"] = sp.上200 if isinstance(sp.上200, (bool, np.bool_)) else np.nan
            out["标普200向上"] = sp["200向上"] if isinstance(sp["200向上"], (bool, np.bool_)) else np.nan
            # b、f
            n = 0; touch_days = []
            for i in range(len(h) - 2, -1, -1):
                if not np.isfinite(h[i]): break
                if h[i] > 线 + 0.25 * A: break
                n += 1
                if h[i] >= 线 - 0.25 * A: touch_days.append(i)
            到头 = n >= len(h) - 1                                       # 一直数到数据开头（多是创历史新高的突破）
            ok = abs(np.log(k)) < 0.1                                    # 信号文件和我们日线的价对不上（多半是代码换了主体）→ 不用「线」
            out["区间天数"] = (min(n, 250) if (not 到头 or n >= 120) else np.nan) if ok else np.nan
            ep = 0; last = None
            for i in sorted(touch_days):
                if i < len(h) - 1 - 250: continue
                if last is None or i - last > 3: ep += 1
                last = i
            out["碰顶次数"] = (ep if (not 到头 or n >= 120) else np.nan) if ok else np.nan
            # d
            out["段幅ATR"] = 段幅(h[-300:], l[-300:], c[-300:])
            # e
            va = np.nanmean(v[-51:-1]) if len(v) >= 51 else np.nan
            out["量比"] = v[-1] / va if va and np.isfinite(va) and va > 0 else np.nan
            rows.append(out)
        print(段, "完", flush=True)
    X = pd.DataFrame(rows); X.to_parquet(os.path.join(OUT, "标签.parquet")); print(X.describe(include="all").T)


if __name__ == "__main__":
    main()
