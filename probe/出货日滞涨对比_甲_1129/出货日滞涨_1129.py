# -*- coding: utf-8 -*-
"""任务板甲第 2 件 =《803》第 5 条：「出货日 + 放量滞涨」和黄灯并排测；指数、个股分开报。引擎外（engine/ 没动）；美股只读到 2021-12-31。
定义（《801》问 5 原文 → 《803》第 5 条）：
  出货日：过去 20 个交易日里，≥ 5 天「收盘跌 > 0.2% 且成交量比前一天大」。
  放量滞涨：ATR(14) ÷ 收盘到了过去 252 天的 90 分位以上，且 10 个交易日收盘净变化 < 1 个 ATR。
     ★「净涨不到 1 ATR」怎么读：主写法 = 10 天涨跌的绝对值 < 1 ATR（真的滞住）；另试 = 涨幅 < 1 ATR（跌了也算）。
  ★ 两样合起来：主写法 = 同一天两样都满足；另试 = 过去 10 天里两样都出现过。
  亮 = 条件从不满足变成满足；解除 = 连续 20 个交易日不满足（同《552》）。
黄灯：卡上那套（十三周，13 周），在同一条日线上算。
打分（同《552》《666》）：大顶 = 从高点回落两成以上（个股另报回落四成以上）；「认出」= 在「顶 → 熊底」之间亮了，或者到顶那天正亮着；
  虚惊拆两类：不在任何大跌里、一年内再跌不到 6% / 跌 6%~10%。每一次亮都数。
指数：标普 500（1950 年起有量；1962 年以前没有高低价，ATR 用收盘变化代替）、纳斯达克综合（1985 起）、道琼斯工业（1993 起），都到 2021。
个股：2005–2014 用丁补全的池子（probe/补退市池_1129/面板_补退市_1129.parquet，本机重烤），先剔掉《875》那 5 只票的那几段；
  2015–2021 用原来的修接缝面板。两段都每年按上一年成交额取前 300 只普通股，只在它在名单里的年份打分。"""
import os, sys, json, importlib.util
import numpy as np, pandas as pd, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
def mod(n, f):
    sp = importlib.util.spec_from_file_location(n, f); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
A = mod("一", os.path.join(ROOT, "probe/领先信号对比_甲_1129/领先信号对比_1129.py")); G = A.G; T13 = A.T13
封 = pd.Timestamp("2021-12-31")
剔875 = {"WEX": ("1900-01-01", "2013-04-12"), "MS": ("1900-01-01", "2006-01-13"), "T": ("1900-01-01", "2005-11-30"), "MGM": ("1900-01-01", "2005-04-29"), "RBC": ("2005-01-01", "2014-12-31")}


def 信号(D):
    c, v = D.close, D.volume; pc = c.shift(1)
    tr = pd.concat([D.high - D.low, (D.high - pc).abs(), (D.low - pc).abs()], axis=1).max(axis=1); atr = tr.rolling(14).mean(); ap = atr / c
    出 = ((c / pc - 1 < -0.002) & (v > v.shift(1)) & (v > 0)).astype(int).rolling(20).sum() >= 5
    高 = ap >= ap.rolling(252, min_periods=200).quantile(0.9); d10 = c - c.shift(10)
    滞 = 高 & (d10.abs() < atr); 滞b = 高 & (d10 < atr)
    S = {"出货日": 出, "放量滞涨": 滞, "放量滞涨·跌了也算": 滞b, "出货日+放量滞涨·同一天": 出 & 滞,
         "出货日+放量滞涨·10天内都出现过": (出.astype(int).rolling(10).max() > 0) & (滞.astype(int).rolling(10).max() > 0)}
    return {k: x.fillna(False) for k, x in S.items()}


def 评x(c, ev, 起, 止, th=0.20):
    """同《552》评()，但大顶门槛 th、时段 [起, 止] 可调；返回汇总用的计数和每个被认出的顶。"""
    idx = c.index; tops = [(a, b) for a, b in G.L.真顶(c, th) if 起 <= idx[a] <= 止]
    全 = [e for e in ev if e["确认"] <= 止]; ev = [e for e in 全 if 起 <= e["确认"]]; 用 = set(); 认 = []
    for a, b in tops:
        ta = idx[a]; tb = G.熊底(c, a) if th == 0.20 else idx[b]
        亮着 = [e for e in 全 if e["确认"] < ta and (e["解除"] is None or e["解除"] >= ta)]
        x = 亮着[-1:] + [e for e in ev if ta <= e["确认"] <= tb]
        if x:
            用 |= {id(y) for y in x}; px = float(c.loc[:x[0]["确认"]].iloc[-1]); 认.append((str(ta.date()), x[0]["确认"], round((px / c.iloc[a] - 1) * 100, 1), len(x)))
    惊6 = 惊10 = 别 = 0
    for e in ev:
        if id(e) in 用: continue
        t = e["确认"]; px = float(c.loc[:t].iloc[-1]); fut = c.loc[t:t + pd.Timedelta(days=365)]; m = (fut.min() / px - 1) * 100
        if m > -6: 惊6 += 1
        elif m > -10: 惊10 += 1
        else: 别 += 1
    return {"顶": len(tops), "认出": len(认), "亮": len(ev), "虚惊<6": 惊6, "虚惊6~10": 惊10, "别的": 别, "认出的顶": 认}


def 一条(D, 起, 止, th):
    c = D.close; 黄 = [e for e in T13.十三周(D, 13) if e["确认"] <= 止]
    for e in 黄:
        k = c.index[c.index <= e["确认"]]
        if len(k): e["确认"] = k[-1]
    out = {"黄灯": 评x(c, 黄, 起, 止, th)}; 黄状 = A.灯状态(黄, c.index)
    for k, s in 信号(D).items():
        ev, st = A.事件(s, k); out[k] = 评x(c, ev, 起, 止, th)
    _, s1 = A.事件(信号(D)["出货日+放量滞涨·同一天"], "x"); ev, _ = A.事件(黄状 & s1, "黄灯+两样同一天"); out["黄灯+出货日放量滞涨同一天"] = 评x(c, ev, 起, 止, th)
    return out


def 汇总(rows):
    keys = list(rows[0][1]); res = {}
    for k in keys:
        a = [r[1][k] for r in rows]; y = {r[0]: {t[0]: t for t in r[1]["黄灯"]["认出的顶"]} for r in rows}
        早 = []; 离 = []
        for (nm, rr) in rows:
            for t in rr[k]["认出的顶"]:
                离.append(t[2])
                if k != "黄灯" and t[0] in y[nm]: 早.append((t[1] - y[nm][t[0]][1]).days)
        res[k] = {"顶": sum(x["顶"] for x in a), "认出": sum(x["认出"] for x in a), "一共亮几次": sum(x["亮"] for x in a), "虚惊·跌不到6%": sum(x["虚惊<6"] for x in a),
                  "虚惊·跌6%到10%": sum(x["虚惊6~10"] for x in a), "别的(之后跌了一成多)": sum(x["别的"] for x in a),
                  "认出时离顶中间值%": round(float(np.median(离)), 1) if 离 else None, "比黄灯早几天(中间值,两边都认出的顶)": float(np.median(早)) if 早 else None,
                  "比黄灯早的顶数": int(sum(d < 0 for d in 早)), "比黄灯晚的顶数": int(sum(d > 0 for d in 早)), "同一天": int(sum(d == 0 for d in 早))}
    return res


def 读面板(PAN, syms, 止):
    pf = pq.ParquetFile(PAN); names = pf.schema_arrow.names; ix = [c for c in (pf.schema_arrow.pandas_metadata or {}).get("index_columns", []) if isinstance(c, str)]
    want = [n for n in names if n.startswith("('") and eval(n)[0] in ("open", "high", "low", "close", "volume") and eval(n)[1] in syms]
    W = pd.read_parquet(PAN, columns=want + ix)
    if ix and not isinstance(W.index, pd.DatetimeIndex): W = W.set_index(ix[0])
    W.index = pd.to_datetime(W.index); W = W.loc[:止]; W.columns = pd.MultiIndex.from_tuples([eval(c) if isinstance(c, str) else c for c in W.columns]); return W


if __name__ == "__main__":
    res = {"说明": __doc__, "指数": {}, "个股": {}}
    # ---------- 指数 ----------
    for nm, s0 in (("标普500指数", "1951-01-02"), ("纳斯达克综合指数", "1986-01-02"), ("道琼斯工业指数", "1994-01-03")):
        D = G.L.读(nm).loc[:封]; D = D[D.index >= pd.Timestamp(s0) - pd.DateOffset(years=1)]
        r = 一条(D, pd.Timestamp(s0), 封, 0.20); res["指数"][nm] = {k: {q: w for q, w in v.items() if q != "认出的顶"} | {"认出的顶": [(t[0], str(t[1].date()), t[2], t[3]) for t in v["认出的顶"]]} for k, v in r.items()}
        print(nm, {k: (v["认出"], v["顶"], v["虚惊<6"] + v["虚惊6~10"]) for k, v in r.items()}, flush=True)
    # ---------- 个股 ----------
    名单 = {}
    for y in range(2005, 2022):
        u = pd.read_csv(os.path.join(ROOT, f"universe_1107/universe_{y}.csv.gz")); u = u[u.type == "CS"].sort_values("avg_dollar_volume_60d_close", ascending=False); 名单[y] = list(u.ticker)
    for 段, PAN, ys in (("2005-2014（补全的池子）", os.path.join(ROOT, "probe/补退市池_1129/面板_补退市_1129.parquet"), range(2005, 2015)),
                       ("2015-2021", os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet"), range(2015, 2022))):
        有 = {eval(n)[1] for n in pq.ParquetFile(PAN).schema_arrow.names if n.startswith("('")}
        nm_y = {y: [s for s in 名单[y] if s in 有][:300] for y in ys}; 全 = sorted(set(sum(nm_y.values(), [])))
        止 = pd.Timestamp(f"{max(ys)}-12-31"); W = 读面板(PAN, set(全), 止); rows20 = []; rows40 = []; 跳 = 0
        for s in 全:
            D = pd.DataFrame({f: W[f][s] for f in ("open", "high", "low", "close", "volume")}).dropna()
            if s in 剔875 and 段.startswith("2005"): a, b = 剔875[s]; D = D[(D.index < a) | (D.index > b)]
            if len(D) < 400: 跳 += 1; continue
            yy = [y for y in ys if s in nm_y[y]]; 起 = max(pd.Timestamp(f"{min(yy)}-01-01"), D.index[0] + pd.DateOffset(years=1)); 止s = min(pd.Timestamp(f"{max(yy)}-12-31"), D.index[-1])
            if 起 >= 止s: 跳 += 1; continue
            rows20.append((s, 一条(D, 起, 止s, 0.20))); rows40.append((s, 一条(D, 起, 止s, 0.40)))
        res["个股"][段] = {"只数": len(rows20), "跳过": 跳, "回落两成算大顶": 汇总(rows20), "回落四成算大顶": 汇总(rows40)}
        print(段, len(rows20), {k: (v["认出"], v["顶"], v["虚惊·跌不到6%"] + v["虚惊·跌6%到10%"]) for k, v in res["个股"][段]["回落两成算大顶"].items()}, flush=True)
        del W
    json.dump(res, open(os.path.join(OUT, "汇总.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str); print("DONE")
