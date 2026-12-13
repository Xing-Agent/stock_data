# -*- coding: utf-8 -*-
"""《1064》跑批-5 自测：假数据 30 组 × 12 样不报错；3 只真票（NVDA、XOM、QQQ）在三个日子各打印一遍「中文」。只读到 2021-12-31。"""
import os, sys, json, gzip, csv, random, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sp = importlib.util.spec_from_file_location("tc", os.path.join(HERE, "..", "tool_calc.py")); T = importlib.util.module_from_spec(sp); sp.loader.exec_module(T)
MY = [k for k, v in T.TOOLS.items() if v[3] in ("看大环境",) or k in ("sel_rs_line", "sel_first_two", "sel_earnings_gap", "sel_contraction")]
assert len(MY) == 12, MY


def 复权(rows):
    f = 1.0; out = []
    rows = [r for r in rows if r["date"] <= "2021-12-31"]     # 先砍掉 2022 以后的（拆股也不看）
    for r in reversed(rows):
        out.append(dict(date=r["date"], open=r["open"] / f, high=r["high"] / f, low=r["low"] / f, close=r["close"] / f, volume=r["volume"] * f))
        sc = float(r.get("split_coefficient") or 1.0)
        if sc and sc != 1.0: f *= sc
    return [x for x in reversed(out) if x["date"] <= "2021-12-31"]


def 读json(p):
    d = json.load(gzip.open(p)); rows = d.get("bars") or d.get("data") or d.get("values")
    return 复权([dict(r, open=float(r["open"]), high=float(r["high"]), low=float(r["low"]), close=float(r["close"]), volume=float(r["volume"] or 0)) for r in rows])


def 读csv(p):
    rows = list(csv.DictReader(open(p)))
    return [dict(date=r["date"], open=float(r["open_adj"]), high=float(r["high_adj"]), low=float(r["low_adj"]), close=float(r["close_adj"]), volume=float(r["volume_adj"] or 0)) for r in rows if r["date"] <= "2021-12-31"]


def 假(n, seed):
    rnd = random.Random(seed); px = 50 + rnd.random() * 100; out = []; d = 0
    import datetime as dt
    day = dt.date(2015, 1, 5)
    for i in range(n):
        while day.weekday() > 4: day += dt.timedelta(1)
        r = rnd.gauss(0.0004, 0.02 if seed % 3 else 0.04); o = px * (1 + rnd.gauss(0, 0.01) + (0.06 if rnd.random() < 0.01 else 0)); c = o * (1 + r)
        out.append(dict(date=day.isoformat(), open=o, high=max(o, c) * (1 + abs(rnd.gauss(0, 0.008))), low=min(o, c) * (1 - abs(rnd.gauss(0, 0.008))), close=c, volume=rnd.randint(1, 9) * 1e6 * (0 if seed == 7 else 1)))
        px = c; day += dt.timedelta(1)
    return out


bad = 0
for s in range(30):
    n = random.Random(s).choice([70, 150, 300, 600, 900]); bars = 假(n, s); ix = 假(n if s % 4 else n // 2, 1000 + s) if s % 5 else []
    for k in MY:
        for prm in ({}, {"capital": 100000}, {"vix": 35, "pct_above_50ma": 40, "new_highs": 30, "new_lows": 120, "credit_spread": [3.1, 3.4, 4.2]}, {"earnings_date": bars[-10]["date"]}):
            r = T.main({"market": {"bars": bars}, "index": {"bars": ix}}, dict(prm, tool=k))
            if "error" in r and r.get("原因"):
                bad += 1; print("报错", s, k, prm, r["原因"])
            txt = r.get("中文", "")
            for w in ("None", "nan", "mkt_", "sel_"):
                if w in txt: bad += 1; print("中文里有", w, s, k, txt[:120])
print("假数据 30 组 × 12 样 × 4 种传参：出问题", bad, "处")

def 接(a, b):
    A = 读csv(os.path.join(ROOT, a)); B = 读csv(os.path.join(ROOT, b)); return [x for x in A if x["date"] < B[0]["date"]] + B
SPY = 接("market_ext_1105/指数ETF_1993起_1122/SPY_日线_1993起.csv", "market_ext_1105/指数ETF长历史_1120/SPY_日线.csv")
票 = {"NVDA": 读json(os.path.join(ROOT, "market_ext_1105/NVDA/daily.json.gz")), "XOM": 读json(os.path.join(ROOT, "market_ext_1105/XOM/daily.json.gz")),
      "QQQ": 接("market_ext_1105/指数ETF_1993起_1122/QQQ_日线_1993起.csv", "market_ext_1105/指数ETF长历史_1120/QQQ_日线.csv")}
for asof in ("2020-03-20", "2020-04-15", "2021-12-31"):
    for sym, b in 票.items():
        print("\n==========", sym, "数据到", asof, "（SPY 数据到", [x for x in SPY if x["date"] <= asof][-1]["date"], "）==========")
        for k in MY:
            r = T.main({"market": {"bars": b}, "index": {"bars": SPY}}, {"tool": k, "as_of": asof, "symbol": sym, "capital": 100000})
            print("【%s】%s" % (r.get("工具", k), r.get("中文") or r))
