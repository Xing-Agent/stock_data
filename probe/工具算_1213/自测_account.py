# -*- coding: utf-8 -*-
"""tools_account.py 自测：假数据 30 组不报错 + 3 只真票（只读到 2021-12-31）打印「中文」。"""
import random, json, re, sys, os
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tool_calc as T

KEYS = ["acct_slots", "acct_total_risk", "acct_grade", "acct_losing_streak", "acct_sector_cap"]
BAD = re.compile(r"None|nan|acct_|risk_pct|positions|capital|\bp\[")

def fake_bars(rng, n=300):
    px = rng.uniform(5, 500); out = []
    for i in range(n):
        o = px; px = max(1.0, px * (1 + rng.gauss(0, 0.02))); h = max(o, px) * (1 + rng.random() * 0.01); l = min(o, px) * (1 - rng.random() * 0.01)
        out.append({"date": str(pd.Timestamp("2019-01-01") + pd.Timedelta(days=i))[:10], "open": o, "high": h, "low": l, "close": px, "volume": 1e6})
    return out

def fake_params(rng, last, key):
    syms = ["AAPL", "MSFT", "TQQQ", "BTC", "XOM", "JPM", "NVDA", "SOXL", "ETH", "KO"]; secs = ["科技", "能源", "金融", "消费", None]
    p = {"tool": key, "symbol": rng.choice(syms)}
    if rng.random() < 0.8:
        pos = []
        for _ in range(rng.randint(0, 8)):
            e = rng.uniform(5, 500); d = {"symbol": rng.choice(syms), "shares": rng.choice([0, 10, 100, 250]), "entry": e, "sector": rng.choice(secs)}
            r = rng.random(); d["stop"] = None if r < 0.2 else (e * 1.02 if r < 0.35 else e * rng.uniform(0.85, 0.98))
            if rng.random() < 0.1: d["side"] = "short"
            pos.append(d)
        p["positions"] = pos
    if rng.random() < 0.7: p["capital"] = rng.choice([10000, 50000, 200000, 1e6])
    if rng.random() < 0.6: p["sector"] = rng.choice(secs[:-1])
    if rng.random() < 0.6: p["grade"] = rng.choice(["好", "一般", "差", "超好"])
    if rng.random() < 0.6: p["recent_results"] = [rng.choice([-1, 1, -0.5, 2]) for _ in range(rng.randint(0, 8))]
    if rng.random() < 0.4 and p.get("capital"): p["equity_peak"] = p["capital"] * rng.uniform(1, 1.2)
    if rng.random() < 0.3: p["stop"] = last * 0.95
    return p

rng = random.Random(1213); errs = 0; bad = 0
for i in range(30):
    bars = fake_bars(rng)
    for k in KEYS:
        p = fake_params(rng, bars[-1]["close"], k)
        r = T.main({"market": {"bars": bars}}, p)
        if "error" in r: errs += 1; print("报错", i, k, r); continue
        if BAD.search(r["中文"]): bad += 1; print("中文里有内部字样", i, k, r["中文"])
print("假数据：30 组 × 5 样 = 150 次，报错 %d 次，中文里有内部字样 %d 次" % (errs, bad))

# 三只真票：只用 ≤2021-12-31 的日线
d = pd.read_parquet("/tmp/w2/日线_二.parquet"); d = d[d["date"] <= "2021-12-31"]
POS = [{"symbol": "MSFT", "shares": 50, "entry": 300, "stop": 285, "sector": "科技"},
       {"symbol": "NVDA", "shares": 40, "entry": 280, "stop": 300, "sector": "科技"},
       {"symbol": "CVX", "shares": 100, "entry": 110, "stop": 104, "sector": "能源"},
       {"symbol": "TQQQ", "shares": 100, "entry": 150, "stop": 140, "sector": "科技"},
       {"symbol": "JPM", "shares": 60, "entry": 160}]
lines = []
for sym, sec in [("GOOG", "科技"), ("XOM", "能源"), ("WMT", "消费")]:
    s = d[d["symbol"] == sym].sort_values("date")
    bars = [{"date": str(x.date)[:10], "open": x.open, "high": x.high, "low": x.low, "close": x.close, "volume": x.volume} for x in s.itertuples()]
    lines.append("=" * 20 + " %s（数据到 %s）" % (sym, bars[-1]["date"]))
    base = {"symbol": sym, "positions": POS, "capital": 100000, "sector": sec, "grade": "好", "recent_results": [1, -1, -1, -1, -1], "equity_peak": 109000}
    for k in KEYS:
        r = T.main({"market": {"bars": bars}}, dict(base, tool=k))
        lines.append("【%s】%s" % (r.get("工具", k), r.get("中文", r)))
    r = T.main({"market": {"bars": bars}}, {"tool": "总风险上限", "symbol": sym})
    lines.append("【没给持仓时】" + r["中文"])
txt = "\n".join(lines); print(txt)
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "自测_account_三只真票.txt"), "w").write(txt + "\n")
