# -*- coding: utf-8 -*-
"""《965》补段：大盘规则（v1、v2、急跌熔断）拉回 1987–2004 年再验（跑批-3 · 2026-12-07）

数据（只有这些，照实写替代）：
  · 指数：FRED 的 NASDAQCOM（纳斯达克综合指数，1971 起，**只有收盘价、没有成交量、不含分红**）。仓库里没有 1986–2004 的标普开高低收量。
      → 开 = 高 = 低 = 收；ATR 用「每天收盘变动的绝对值」的 14 / 20 日均值代替；
      → v2 破位那天「量 ≥ 20 日均量 × 1.1」、跟进日「量比前一天大」两条没法看，去掉；
      → 急跌熔断原来看标普，这里只能看纳指综合。
  · VIX：FRED VIXCLS，1990 起；VIX3M 这段没有 → 照《826》用「VIX > 22」代替倒挂。1990 年以前没有 VIX，VIX 那条不看。
  · 标普站上 50 日线比例：1996 起有（只算活下来的公司，偏高），1996 年以前没有，宽度那条不看；买回 A 里的宽度冲击也用不了。
  · 利差 BAA10Y：1986 起有。
  · 空仓利息：2004 年以前用 FRED 的 TB3MS（三个月国库券，月均值，经网页取的，存在本目录），2004 起照旧 DTB3。
下单那一刻知道什么：都用当天收盘以前的数，当天收盘判断；只有收盘价，所以「第二天开盘动手」改成**第二天收盘动手**（比开盘晚半天，偏保守）。
只读到 2021-12-31；1987–2004 是新的这段，2005–2021 用同一套（只有收盘价的）口径再跑一遍，拿来和《965》里 QQQ 的数对口径。
用法：python3 往前到1987_1207.py
"""
import os, sys, importlib
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(UP))
sys.path.insert(0, UP); 试 = importlib.import_module("指数上试_1206"); 案 = importlib.import_module("案卷_1206")
FR = os.path.join(UP, "主策略_往前到1971_1206"); M5 = os.path.join(ROOT, "market_macro_1105"); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)


def rd(p, col):
    d = pd.read_csv(p, parse_dates=[0]).set_index(pd.read_csv(p, nrows=0).columns[0])[col]
    return pd.to_numeric(d, errors="coerce").dropna()


def 读数(起, 止):
    c = rd(os.path.join(FR, "NASDAQCOM.csv"), "NASDAQCOM").loc[起:止]; idx = c.index
    D = pd.DataFrame({"O": c, "H": c, "L": c, "C": c, "V": np.arange(1, len(c) + 1, dtype=float)}, index=idx)
    vix = rd(os.path.join(FR, "VIXCLS.csv"), "VIXCLS").reindex(idx).ffill(limit=3)
    baa = rd(os.path.join(FR, "BAA10Y.csv"), "BAA10Y"); baa = baa.reindex(baa.index.union(idx)).ffill()
    baa_up = (baa - baa.rolling(252, min_periods=200).min()).reindex(idx)
    b50 = pd.read_csv(os.path.join(M5, "领先信号_1128/标普500_站上50日线比例/标普500_站上50日线比例.csv"), parse_dates=["date"]).set_index("date").pct_above_50dma.reindex(idx).ffill(limit=3)
    tb_m = rd(os.path.join(HERE, "TB3MS_FRED_1986-2004.csv"), "TB3MS")
    import gzip, json
    dtb = pd.DataFrame(json.load(gzip.open(os.path.join(M5, "DTB3/daily.json.gz")))["data"]).assign(date=lambda x: pd.to_datetime(x.date)).set_index("date")["close"].astype(float)
    tb = pd.concat([tb_m[tb_m.index < "2004-01-01"], dtb]).sort_index(); tb = tb.reindex(tb.index.union(idx)).ffill().reindex(idx)
    ex = dict(vix=vix.values, v3=np.full(len(idx), np.nan), baa_up=baa_up.values, b50=b50.values, tb=tb.values)
    return D, ex


def P2形态_无量(D, b, 档):
    """和《965》的 P2形态 一样，只是去掉破位那天的量条件（没有量）。"""
    前涨, (w0, w1), (k0, k1), 摸 = {"宽": (0.20, (30, 100), (0.05, 0.14), 2), "默认": (0.25, (40, 140), (0.06, 0.16), 2), "严": (0.35, (60, 180), (0.08, 0.20), 3)}[档]
    H, L, C = D.H.values, D.L.values, D.C.values; n = len(C); A = b["ATR20"]
    C252 = pd.Series(C).rolling(252, min_periods=200).max().values; L504 = pd.Series(L).rolling(504, min_periods=300).min().values
    H504 = pd.Series(H).rolling(504, min_periods=300).max().values
    swL = np.flatnonzero(b["swL"]); swH = np.flatnonzero(b["swH"])
    brk = np.zeros(n, bool); neck = np.full(n, np.nan); top = np.full(n, np.nan)
    for d in range(400, n):
        if not (C252[d - 1] >= (1 + 前涨) * L504[d - 1]): continue
        if not (C[d] < C[d - 1]): continue
        best = None
        for W in range(w0, w1 + 1, 5):
            s = d - W; hi = H[s:d].max()
            if hi < 0.95 * H504[d - 1]: continue
            lows = swL[(swL >= s) & (swL <= d - 6)]
            if len(lows) < 2: continue
            nk = C[lows].min(); a = A[d - 1]
            if ((C[lows] >= nk) & (C[lows] <= nk + 1.5 * a)).sum() < 2: continue
            wid = (hi - nk) / hi
            if not (k0 <= wid <= k1): continue
            hs = swH[(swH >= s) & (swH <= d - 6)]; hs = hs[H[hs] >= hi - a]
            cnt = 0; last = -100
            for h in hs:
                if h - last >= 15: cnt += 1; last = h
            if cnt < 摸: continue
            best = (nk, hi); break
        if best is None: continue
        nk, hi = best
        if C[d] < nk * 0.995 and C[d - 1] >= nk * 0.995:
            brk[d] = True; neck[d] = nk; top[d] = hi
    return brk, neck, top


def P2信号_缺的不看(D, b, ex, 档, 确认):
    brk, neck, top = P2形态_无量(D, b, 档); C = D.C.values; n = len(C); vix, b50, baa = ex["vix"], ex["b50"], ex["baa_up"]
    def ok(d):
        if 确认 == "只看形态": return True
        vv = vix[d] > 22 if np.isfinite(vix[d]) else True
        bb = b50[d] < 45 if np.isfinite(b50[d]) else True
        c = vv and bb
        if 确认 == "再加利差": c = c and baa[d] >= 0.65
        return c
    sig = np.zeros(n, bool); nk = np.full(n, np.nan); tg = np.full(n, np.nan)
    for d in np.flatnonzero(brk):
        for e in range(d, min(n, d + 11)):
            if C[e] >= neck[d]: break
            if ok(e): sig[e] = True; nk[e] = neck[d]; tg[e] = neck[d] - (top[d] - neck[d]); break
    return sig, nk, tg


def K信号_缺的不看(D, b, ex, 档):
    跌, vx = {"宽": (0.035, 22), "默认": (0.045, 24), "严": (0.055, 28)}[档]
    C = D.C.values; n = len(C); vix, b50 = ex["vix"], ex["b50"]; sig = np.zeros(n, bool)
    for d in range(60, n):
        a = C[d] < b["MA50"][d] and C[d] / C[d - 5] - 1 <= -跌
        bb = vix[d] >= vx if np.isfinite(vix[d]) else True
        c = (b50[d - 5] - b50[d] > 15 and b50[d] < 40) if (np.isfinite(b50[d - 5]) and np.isfinite(b50[d])) else True
        sig[d] = a and bb and c
    return sig


def 掐头(组们, D, 信号起):
    """信号起以前的认定一律不算（前面要留够两年数给箱子、一年高点用），每一轮都从满仓开始。"""
    k = D.index < pd.Timestamp(信号起); out = []
    for 名, 触发 in 组们:
        t2 = []
        for nm, sig, nk, tg in 触发:
            sig = sig.copy(); sig[k] = False; t2.append((nm, sig, nk, tg))
        out.append((名, t2))
    return out


if __name__ == "__main__":
    轮 = sys.argv[1] if len(sys.argv) > 1 else "1987"
    起, 止, 信号起, 段们 = {"1987": ("1984-01-01", "2004-12-31", "1986-07-01", (("1987-1995", "1987-01-01", "1995-12-31"), ("1996-2004", "1996-01-01", "2004-12-31"), ("1987-2004", "1987-01-01", "2004-12-31"))),
                       "2005": ("2002-01-01", "2021-12-31", "2004-07-01", (("2005-2014", "2005-01-01", "2014-12-31"), ("2015-2021", "2015-01-01", "2021-12-31")))}[轮]
    D, ex = 读数(起, 止); b = 试.基础(D); n0 = np.full(len(D), np.nan)
    print("纳指综合", D.index[0].date(), "~", D.index[-1].date(), len(D), "天", flush=True)
    组们 = [("v1 派发顶（默认）", [("v1派发", *试.P1信号(D))])]
    for 档 in ("宽", "默认", "严"):
        for 确认 in ("只看形态", "形态+VIX+宽度", "再加利差"):
            组们.append((f"v2 派发顶（{档}，{确认}）", [("v2派发", *P2信号_缺的不看(D, b, ex, 档, 确认))]))
    K = {档: K信号_缺的不看(D, b, ex, 档) for 档 in ("宽", "默认", "严")}
    for 档 in ("宽", "默认", "严"): 组们.append((f"急跌熔断（{档}）", [("急跌", K[档], n0, n0)]))
    for 档 in ("宽", "默认", "严"):
        组们.append((f"两条轨道（v2 {档}+VIX+宽度、熔断 {档}）", [("v2派发", *P2信号_缺的不看(D, b, ex, 档, "形态+VIX+宽度")), ("急跌", K[档], n0, n0)]))
    组们 = 掐头(组们, D, 信号起)
    买法们 = ["A或B", "v1①站回颈线", "v1③站回200日线3天", "v1④更高低点再创反弹新高"]
    Dret = np.r_[0, D.C.values[1:] / D.C.values[:-1] - 1]; cashr = np.r_[0, np.nan_to_num(ex["tb"][:-1]) / 100 / 252]
    汇, 明细 = [], []
    for 名, 触发 in 组们:
        for 买法 in 买法们:
            tr, ret = 试.模拟(D, b, ex, 触发, 买法)
            off = np.zeros(len(D), bool)
            for r in tr.itertuples():
                a_ = D.index.get_loc(pd.Timestamp(r.卖出日)) if r.卖出日 else len(D); e_ = D.index.get_loc(pd.Timestamp(r.买回日)) if r.买回日 != "到2021年底没买回" else len(D)
                off[a_:e_] = True
            row = dict(规则=名, 买回=买法)
            for 段, a, bb_ in 段们:
                m = (tr.卖出日 >= a) & (tr.卖出日 <= bb_) if len(tr) else []
                x = tr[m] if len(tr) else tr
                row[f"{段}趟数"] = len(x); row[f"{段}躲掉/踏空"] = f"{int((x.这趟躲掉pct > 0).sum())}/{int((x.这趟躲掉pct <= 0).sum())}" if len(x) else "0/0"
                row[f"{段}躲掉合计pct"] = round(float(x.这趟躲掉pct.sum()), 1) if len(x) else 0.0
                mm = (D.index >= a) & (D.index <= bb_); row[f"{段}空仓天数占比pct"] = round(off[mm].mean() * 100, 1)
                y, dd = 试.成绩(ret, D.index, a, bb_); row[f"{段}每年赚pct"] = y; row[f"{段}最深亏pct"] = dd
                row[f"{段}随机分位"] = 试.随机分位(off, Dret, cashr, D.index, a, bb_, y, n=300)
            汇.append(row)
            for r in tr.itertuples(): 明细.append(dict(规则=名, 买回=买法, **{k: v for k, v in r._asdict().items() if k != "Index"}))
        print(名, flush=True)
    口径 = {}
    for 段, a, bb_ in 段们:
        y, dd = 试.成绩(Dret, D.index, a, bb_); 口径[段] = (y, dd)
    H = pd.DataFrame(汇); H.to_csv(os.path.join(OUT, f"汇总_纳指综合_{轮}起.csv"), index=False, encoding="utf-8-sig")
    T = pd.DataFrame(明细); T.to_csv(os.path.join(OUT, f"每一趟_纳指综合_{轮}起.csv"), index=False, encoding="utf-8-sig")
    print("口径核对（一直拿着，不含分红）", 口径)
    # 案卷：1987–2004 每次回撤超 10%，低点那天几条规则在不在空仓
    if 轮 != "1987": print("DONE"); sys.exit()
    eps = [e for e in 案.回撤们(D.C, 起="1986-06-01") if e["高点日"] >= pd.Timestamp("1986-10-01") and e["高点日"] <= pd.Timestamp("2004-12-31")]
    看 = [("两条轨道（v2 默认+VIX+宽度、熔断 默认）", "A或B"), ("急跌熔断（默认）", "A或B"), ("v2 派发顶（默认，形态+VIX+宽度）", "A或B"), ("v1 派发顶（默认）", "v1③站回200日线3天")]
    C = D.C; rows = []
    for k, e in enumerate(eps, 1):
        row = dict(第几次=k, 高点日=str(e["高点日"].date()), 低点日=str(e["低点日"].date()), 跌幅pct=e["跌幅pct"], 跌了几天=e["跌了几天"],
                   收复用了几天=e["收复用了几天"], 怎么结束=e["怎么结束"])
        for 名, 买 in 看:
            x = T[(T.规则 == 名) & (T.买回 == 买)] if len(T) else T; 在 = "在场"; best = 0.0
            for y in x.itertuples():
                s = pd.Timestamp(y.卖出日); ee = pd.Timestamp(y.买回日) if y.买回日 != "到2021年底没买回" else C.index[-1]
                if s <= e["低点日"] < ee:
                    在 = f"空仓（{y.卖出日} 卖）"; best = (C[C.index < s].iloc[-1] - e["低点"]) / (e["高点"] - e["低点"])
            row[名.split("（")[0] + "·" + 买] = 在 + (f"，躲掉后 {best*100:.0f}%" if 在 != "在场" else "")
        rows.append(row)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "每次回撤躲没躲_1987-2004.csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.unicode.east_asian_width", True)
    print(pd.DataFrame(rows).to_string())
    print("DONE")
