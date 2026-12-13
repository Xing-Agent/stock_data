# -*- coding: utf-8 -*-
"""tools_short.py 自测（跑批-4）：① 假数据 30 组 × 7 样 × 4 种传参 × 有没有大盘，不报错、中文里没有 None/nan/代号；
② 3 只真票（只读到 2021-12-31）各打印一遍全部 7 样；③ 在真票上扫一段日子，每样至少找出一天「条件满足」的，打印出来核对。"""
import sys, os, json, random, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); ROOT = os.path.dirname(os.path.dirname(HERE))
import tool_calc as T
import functools
KS = [k for k in T.TOOLS if k.startswith("short_")]

def fake(seed, n=400):
    r = random.Random(seed); p = 50 + r.random() * 100; out = []; drift = r.choice([-0.002, 0, 0.002, -0.004]); d = dt.date(2019, 1, 1)
    for i in range(n):
        d += dt.timedelta(days=1)
        while d.weekday() > 4: d += dt.timedelta(days=1)
        o = p * (1 + r.gauss(0, 0.01)); c = o * (1 + drift + r.gauss(0, 0.02)); h = max(o, c) * (1 + abs(r.gauss(0, 0.01))); l = min(o, c) * (1 - abs(r.gauss(0, 0.01)))
        out.append(dict(date=d.isoformat(), open=o, high=h, low=l, close=c, volume=int(1e6 * (1 + r.random() * 3)))); p = c
    return out

@functools.lru_cache(None)
def 真票(sym, 段序=("一", "二")):
    for 段 in 段序:
        z = np.load(os.path.join(ROOT, f"probe/大盘强弱换尺子_1201/数_{段}.npz"), allow_pickle=True); syms = [str(s) for s in z["syms"]]
        if sym in syms:
            j = syms.index(sym); V = np.load(os.path.join(ROOT, f"probe/大盘强弱换尺子_1201/量_{段}.npz"))["V"][:, j]; idx = pd.DatetimeIndex(z["idx"])
            out = []; A = {k: z[k][:, j] for k in ("O", "H", "L", "C")}
            for i, t in enumerate(idx):
                if t > pd.Timestamp("2021-12-31"): break
                o, h, l, c = (float(A[k][i]) for k in ("O", "H", "L", "C"))
                if np.isfinite(c): out.append(dict(date=str(t.date()), open=o, high=h, low=l, close=c, volume=float(V[i]) if np.isfinite(V[i]) else 0.0))
            return out
    raise KeyError(sym)

def spy():
    d = pd.read_csv(os.path.join(ROOT, "market_ext_1105/指数ETF长历史_1120/SPY_日线.csv")); d = d[d.date <= "2021-12-31"]
    return [dict(date=r.date, open=r.open_adj, high=r.high_adj, low=r.low_adj, close=r.close_adj, volume=r.volume) for r in d.itertuples()]

def etf(s):
    d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv")); d = d[d.date <= "2021-12-31"]
    cols = {c: (c + "_adj" if c + "_adj" in d.columns else c) for c in ("open", "high", "low", "close")}
    return [dict(date=r["date"], open=r[cols["open"]], high=r[cols["high"]], low=r[cols["low"]], close=r[cols["close"]], volume=r["volume"]) for _, r in d.iterrows()]

if __name__ == "__main__":
    log = []
    def P(*a):
        s = " ".join(str(x) for x in a); print(s); log.append(s)
    err = 0
    for s in range(30):
        bars = fake(s); idx = fake(s + 1000)
        for k in KS:
            for params in ({"tool": k}, {"tool": k, "capital": 100000}, {"tool": k, "capital": 50000, "entry": bars[-1]["close"]}, {"tool": k, "sector_returns": {"XLE": -10, "XLF": 3}}):
                for data in ({"market": {"bars": bars}}, {"market": {"bars": bars}, "index": {"bars": idx}}):
                    r = T.main(data, params)
                    if "error" in r or any(x in r["中文"] for x in ("None", "nan", "short_")): err += 1
    P("## ① 假数据 30 组 × 7 样 × 4 种传参 × 有没有大盘 = %d 次，出错 %d 次" % (30 * 7 * 4 * 2, err))
    S = spy()
    cases = [("C", "2008-06-30", "花旗 2008 年中（大熊市里）", ("一",)), ("NVDA", "2021-12-31", "英伟达 2021 年底（大涨里）", ("二",)), ("ZM", "2021-12-31", "Zoom 2021 年底（一路跌）", ("二",))]
    P("\n## ② 3 只真票各打印一遍（本金 10 万，一笔最多亏 0.5%，带大盘 SPY）")
    for sym, asof, nm, sg in cases:
        bars = 真票(sym, sg); P("\n### %s · %s · 数据到 %s" % (sym, nm, asof))
        for k in KS:
            r = T.main({"market": {"bars": bars}, "index": {"bars": S}}, {"tool": k, "capital": 100000, "as_of": asof, "symbol": sym})
            P("- **%s**：%s\n  （我们试的结果：%s）" % (r.get("工具"), r.get("中文", r), r.get("我们试的结果（回答里必须带这一句）")))
    # 板块：XLF 2008 带各板块三个月涨跌
    P("\n### XLF · 2008-07-15 · 挑最弱的板块空（自己算好十只板块 ETF 三个月涨跌传进去）")
    secs = {}
    for s in ("XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLB", "XLU"):
        try:
            b = [x for x in etf(s) if x["date"] <= "2008-07-15"]; secs[s] = (b[-1]["close"] / b[-64]["close"] - 1) * 100
        except Exception as e:
            pass
    xlf = etf("XLF"); r = T.main({"market": {"bars": xlf}, "index": {"bars": S}}, {"tool": "short_weakest_sector", "capital": 100000, "as_of": "2008-07-15", "symbol": "XLF", "sector_returns": {k: v for k, v in secs.items() if k != "XLF"}})
    P("- " + r["中文"])
    # ③ 扫日子，每样找条件满足的一天
    P("\n## ③ 在真票上扫日子：每样找出条件满足（给了进场价）的日子，挑一天打印出来核对")
    scan = [("C", "2007-06-01", "2009-03-31", ("一",)), ("AAPL", "2012-09-01", "2013-06-30", ("一",)), ("XOM", "2015-01-02", "2016-02-29", ("二",)), ("ZM", "2021-02-01", "2021-12-31", ("二",)), ("NVDA", "2018-08-01", "2019-01-31", ("二",)), ("GMCR", "2011-08-01", "2011-12-30", ("一",)), ("BIDU", "2011-06-01", "2011-10-31", ("一",))]
    found = {k: [] for k in KS}
    for sym, a, b_, sg in scan:
        bars = 真票(sym, sg); days = [x["date"] for x in bars if a <= x["date"] <= b_]
        for day in days:
            for k in KS:
                r = T.main({"market": {"bars": bars}, "index": {"bars": S}}, {"tool": k, "capital": 100000, "as_of": day, "symbol": sym})
                num = r.get("算出来的", {})
                if any(x in num for x in ("进场价", "进场价（最后收盘）", "等反弹空的区间")) or (k == "short_hs_retest" and "反抽空的区间" in num and num.get("今天算不算反抽到颈线没过去")) or (k == "short_bear_flag" and "挂单价（下沿下方 0.1 个 ATR）" in num):
                    found[k].append((sym, day, r))
    for k in KS:
        hits = found[k]
        P("\n### %s：扫出 %d 天" % (T.TOOLS[k][1], len(hits)) + ("（%s）" % "、".join(sorted({"%s %s" % (s, d[:7]) for s, d, _ in hits})[:12]) if hits else ""))
        if hits:
            s, d, r = hits[len(hits) // 2]
            P("- %s %s：%s" % (s, d, r["中文"])); P("  算出来的：" + json.dumps(r["算出来的"], ensure_ascii=False)[:900])
    open(os.path.join(HERE, "自测_做空_1213.md"), "w", encoding="utf-8").write("# tools_short.py 自测打印（跑批-4 · 2026-12-13）\n\n" + "\n".join(log) + "\n")
