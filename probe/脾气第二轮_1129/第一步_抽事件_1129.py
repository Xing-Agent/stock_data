# -*- coding: utf-8 -*-
"""《856》脾气第二轮 · 第一步：把每只票每一次「习惯事件」抽出来，存成一张长表（票, 知道日, 习惯, 值）。
之后的按月滚动（第二步）、稳不稳（第三步）、检验程序（第四步）都只读这张表，所以可以反复跑、每月往前滚。引擎外。

「知道日」= 这件事的结果第一次能知道的那天（不是发生那天）。按月份归组时用知道日，所以「量习惯的 12 个月」里只有那时已经知道结果的事。
票：研发池里当年在池子排名表里的个股（同《542》，动态选，含退市）、19 只 ETF、BTC、ETH；小时线：研发池个股 + SPY、QQQ（2015–2021）。
美股只读到 2021-12-31，留出池不碰。币用到数据最后一天。

日线习惯（ATR = 14 日简单平均真实波幅，用前一天的，不用当天收盘以后的数）：
  回调深度 / 回调踩穿：20 日线比 5 天前高（向上）时，每个摆动低点（比前后各 2 根都低）——深度 =（20 日线 − 最低价）÷ ATR，踩穿 = 最低价 < 20 日线。要看后 2 根 → 知道日 = 低点后第 2 根。
  日线下影后3天：下影线（开收盘较低者 − 最低价）≥ 0.5 倍 ATR 的那根，之后 3 根收盘的涨跌 ÷ ATR → 知道日 = 第 3 根。
  跳空当天补 / 跳空3天内补：开盘离前一天收盘 > 0.5 倍 ATR；向上跳空当天最低价回到前收盘以下算补（向下反过来）；3 天内补看到第 3 天 → 知道日 = 第 3 天。
  前高站上：最高价碰到前 20 天最高价的那天，收盘也在它上面（1/0）。
  前低收回：最低价碰到前 20 天最低价的那天，收盘回到它上面（1/0）。
小时线习惯（常规时段，9:30–10:30 是头一根）：
  小时下影后3根：同日线的写法，ATR 用小时线 14 根；知道日 = 第 3 根所在那天。
  头一小时同向：头一根的涨跌方向（收 − 开）和全天（收 − 开）一致（1/0）。
  头一小时探低收回：头一根最低价比开盘低 ≥ 0.25 倍日线 ATR、头一根收盘回到开盘以上的日子，当天收涨（收 > 开）（1/0）。"""
import os, sys, json, glob, numpy as np, pandas as pd, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
END = "2021-12-31"
ETF19 = ["SPY", "QQQ", "IWM", "DIA", "XLK", "SMH", "XLF", "KRE", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC", "TQQQ", "SOXL"]


def 日线事件(s, idx, o, h, l, c, v):
    n = len(c); pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0); A = np.r_[np.nan, pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()[:-1]]  # 前一天的 ATR
    ma = pd.Series(c).rolling(20, min_periods=20).mean().to_numpy(); up = ma > np.r_[np.full(5, np.nan), ma[:-5]]
    ev = []
    def add(t_know, 名, val):
        if len(t_know): ev.append(pd.DataFrame({"票": s, "知道日": idx[np.asarray(t_know)], "习惯": 名, "值": np.asarray(val, "float32")}))
    ok = np.isfinite(A) & (A > 0)
    # 回调
    lo5 = pd.Series(l).rolling(5, center=True).min().to_numpy(); sw = np.where(ok & up & np.isfinite(lo5) & (l == lo5) & np.isfinite(ma))[0]; sw = sw[sw + 2 < n]
    add(sw + 2, "回调深度", (ma[sw] - l[sw]) / A[sw]); add(sw + 2, "回调踩穿", (l[sw] < ma[sw]).astype(float))
    # 日线下影
    sh = (np.minimum(o, c) - l) / A; t = np.where(ok & np.isfinite(sh) & (sh >= 0.5))[0]; t = t[t + 3 < n]
    f3 = (c[t + 3] - c[t]) / A[t]; m = np.isfinite(f3); add(t[m] + 3, "日线下影后3天", f3[m])
    # 跳空
    g = (o - pc) / A; t = np.where(ok & np.isfinite(g) & (np.abs(g) > 0.5))[0]
    upg = g[t] > 0; 当天 = np.where(upg, l[t] <= pc[t], h[t] >= pc[t]).astype(float); add(t, "跳空当天补", 当天)
    t3 = t[t + 2 < n]; upg3 = g[t3] > 0
    lmin = np.minimum.reduce([l[t3], l[t3 + 1], l[t3 + 2]]); hmax = np.maximum.reduce([h[t3], h[t3 + 1], h[t3 + 2]])
    add(t3 + 2, "跳空3天内补", np.where(upg3, lmin <= pc[t3], hmax >= pc[t3]).astype(float))
    # 前高前低
    ph = pd.Series(h).shift(1).rolling(20, min_periods=20).max().to_numpy(); pl = pd.Series(l).shift(1).rolling(20, min_periods=20).min().to_numpy()
    t = np.where(ok & np.isfinite(ph) & (h >= ph))[0]; add(t, "前高站上", (c[t] >= ph[t]).astype(float))
    t = np.where(ok & np.isfinite(pl) & (l <= pl))[0]; add(t, "前低收回", (c[t] > pl[t]).astype(float))
    # 月度的波动、成交额（给分档用；只用当月以前的）
    pct = A / c; dv = pd.Series(c * v).rolling(60, min_periods=20).mean().to_numpy()
    M = pd.DataFrame({"日": idx, "波动": pct, "成交额": dv}).dropna(); M["月"] = M.日.dt.to_period("M")
    M = M.groupby("月").last().reset_index()[["月", "波动", "成交额"]]; M["票"] = s
    return ev, M


def 读日线():
    S = {}
    for s in ETF19:
        d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index().loc[:END]; k = d.adjusted_close / d.close
        S[s] = ("ETF", d.index, (d.open * k).to_numpy(float), (d.high * k).to_numpy(float), (d.low * k).to_numpy(float), d.adjusted_close.to_numpy(float), d.volume.to_numpy(float))
    for s, f in (("BTC", "market_tech_exam_1118/BTC_日线_Coinbase.csv"), ("ETH", "market_tech_exam_1118/ETH_日线_Coinbase.csv")):
        d = pd.read_csv(os.path.join(ROOT, f)); d.index = pd.to_datetime(d.time).dt.tz_localize(None); d = d.sort_index()
        S[s] = ("币", d.index, *(d[x].to_numpy(float) for x in ("open", "high", "low", "close", "volume")))
    return S


def 个股():
    hold = json.load(open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8"))
    pool = pd.read_csv(os.path.join(ROOT, "probe/并池2004_1107/pool_MERGED2004_ALL_1107.csv"), usecols=["year", "symbol"])
    pool = pool[(pool.year >= 2005) & (pool.year <= 2021) & pool.symbol.isin(set(hold["研发池名单"]))]
    return pool.groupby("symbol").year.apply(set).to_dict(), set(hold["研发池名单"])


def 小时事件(dev, 日ATR):
    fs = sorted(f for f in glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_1119/全量_2015_2025/*.parquet")) if os.path.basename(f)[:4] <= "2021")
    parts = []
    for f in fs:
        t = pq.read_table(f, columns=["symbol", "time_utc", "session", "open_adj", "high_adj", "low_adj", "close_adj"]).to_pandas()
        t = t[(t.session == "regular") & (t.symbol.isin(dev | {"SPY", "QQQ"}))].drop(columns="session"); parts.append(t)
    H = pd.concat(parts, ignore_index=True); del parts
    H["et"] = H.time_utc.dt.tz_convert("America/New_York"); H["日"] = H.et.dt.tz_localize(None).dt.normalize(); H = H.sort_values(["symbol", "time_utc"])
    ev = []
    for s, g in H.groupby("symbol", sort=False):
        o, h, l, c = (g[x].to_numpy(float) for x in ("open_adj", "high_adj", "low_adj", "close_adj")); d = g.日.to_numpy(); n = len(c)
        pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0); A = np.r_[np.nan, pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()[:-1]]
        sh = (np.minimum(o, c) - l) / A; t = np.where(np.isfinite(A) & (A > 0) & (sh >= 0.5))[0]; t = t[t + 3 < n]
        f3 = (c[t + 3] - c[t]) / A[t]; m = np.isfinite(f3); ev.append(pd.DataFrame({"票": s, "知道日": d[t[m] + 3], "习惯": "小时下影后3根", "值": f3[m].astype("float32")}))
        G = g.assign(i=np.arange(n)).groupby("日").agg(o1=("open_adj", "first"), h1=("high_adj", "first"), l1=("low_adj", "first"), c1=("close_adj", "first"), cd=("close_adj", "last"), k=("i", "size"))
        G = G[G.k >= 5]; dA = 日ATR.get(s)
        same = (np.sign(G.c1 - G.o1) == np.sign(G.cd - G.o1)) & (G.c1 != G.o1)
        ev.append(pd.DataFrame({"票": s, "知道日": G.index, "习惯": "头一小时同向", "值": same.to_numpy().astype("float32")}))
        if dA is not None:
            a = dA.reindex(G.index).to_numpy(); m = np.isfinite(a) & (G.l1 <= G.o1 - 0.25 * a) & (G.c1 >= G.o1)
            ev.append(pd.DataFrame({"票": s, "知道日": G.index[m], "习惯": "头一小时探低收回", "值": (G.cd[m] > G.o1[m]).to_numpy().astype("float32")}))
    return ev


if __name__ == "__main__":
    yrs, dev = 个股(); S = 读日线(); EV = []; MM = []; 日ATR = {}
    for s, (cls, idx, o, h, l, c, v) in S.items():
        ev, M = 日线事件(s, idx, o, h, l, c, v); EV += ev; MM.append(M.assign(类=cls))
        if s in ("SPY", "QQQ"):
            pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
            日ATR[s] = pd.Series(np.r_[np.nan, pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()[:-1]], index=idx)
    f = os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet"); have = set(pq.read_schema(f).names); syms = sorted(yrs)
    for b in range(0, len(syms), 300):                                 # 分批读面板，省内存
        ss = syms[b:b + 300]; cols = [f"('{x}', '{s}')" for s in ss for x in ("open", "high", "low", "close", "volume") if f"('{x}', '{s}')" in have]
        W = pq.read_table(f, columns=cols + ["date"]).to_pandas(); W = W.set_index("date") if "date" in W.columns else W; W.index = pd.to_datetime(W.index); W = W.loc[:END]
        if not isinstance(W.columns, pd.MultiIndex): W.columns = pd.MultiIndex.from_tuples([tuple(x.strip("()' ").replace("'", "").split(", ")) for x in W.columns])
        for s in ss:
            try: o, h, l, c, v = (W[(x, s)].to_numpy(float) for x in ("open", "high", "low", "close", "volume"))
            except KeyError: continue
            ev, M = 日线事件(s, W.index, o, h, l, c, v)
            okyr = yrs[s]; EV += [e[e.知道日.dt.year.isin(okyr)] for e in ev]; MM.append(M[M.月.dt.year.isin(okyr)].assign(类="个股"))
            pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
            日ATR[s] = pd.Series(np.r_[np.nan, pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()[:-1]], index=W.index)
        print("日线", b + len(ss), sum(len(x) for x in EV), flush=True); del W
    E = pd.concat(EV, ignore_index=True); E["习惯"] = E.习惯.astype("category"); E.to_parquet(os.path.join(OUT, "事件_日线.parquet")); del EV
    pd.concat(MM).to_parquet(os.path.join(OUT, "每月_波动成交额.parquet"))
    del E; HE = 小时事件(dev & set(yrs), 日ATR); Hd = pd.concat(HE, ignore_index=True)
    Hd = Hd[Hd.知道日 <= pd.Timestamp(END)]; Hd.to_parquet(os.path.join(OUT, "事件_小时.parquet"))
    print("DONE", len(Hd), flush=True)
