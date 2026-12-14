# -*- coding: utf-8 -*-
"""跑批-2：三份单文件成品放在只有它们三个的空目录里（python3 -I）跑，和原四份逐字比。参数我自己挑，不用跑批-6 的自测。"""
import sys, os, json, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 共用 import 载, 原始, 票
BC = 载("backtest_core"); CR = 载("calc_returns"); CV = 载("calc_valuation")
cases = []
规则们 = ["down_streak", "turtle_20", "turtle_55", "faber_10m", "weinstein_stage2", "weinstein_xing", "oneil_cup", "darvas_box", "darvas_xing", "turtle_soup", "connors_rsi2", "td_setup9",
        "rsi_below", "gap_down", "pullback_ma", "海龟", "连跌"]
for s in 票:
    d = 原始(s)
    for r in 规则们: cases.append(("backtest", d, {"rule": r}))
    for p in [{"rule": "down_streak", "hold_days": 5, "start": "2012-01-01"}, {"rule": "turtle_20", "stop_atr": 2, "max_days": 60}, {"rule": "rsi_below", "exit_below_ma": 20, "stop_atr": 2, "years": 5},
              {"rule": "gap_down", "rule_args": {"pct": 3}, "hold_days": 10, "allow_overlap": True}, {"rule": "down_streak", "n": 3, "hold": 5}, {"rule": "乱写"}, {"rule": "connors_rsi2", "original_exit": "false"},
              {"signals": ["2019-03-04", "2020-03-23", "2021-05-03"], "hold_days": 10}, {"rule": "td_setup9", "start": "2005-01-01", "end": "2014-12-31"}]:
        cases.append(("backtest", d, p))
    for p in [{"calc": "change", "period": x} for x in ("ytd", "1y", "5y", "max", "6m")] + [{"calc": "hold", "buy_date": "2020-03-23", "n": 20}, {"calc": "dca", "period": "5y", "amount": 1000},
              {"calc": "change", "perid": "5y"}, {"calc": "trade", "entry": 100, "exit": 90, "side": "short", "shares": 10, "stop": 105, "fee_pct": 0.1}]:
        cases.append(("calc_returns", d, p))
    cases.append(("calc_returns", {"market": d["market"], "compare": 原始("SPY")["market"]}, {"calc": "compare", "period": "5y", "symbol": s, "symbol2": "SPY"}))
for p in [dict(price=59.21, shares=4340, eps=2.25, revenue=38655, net_income=9771, ebitda=12620, book_value=22999, debt=42761, cash=12625, fcf=11258, dps=1.68, growth_pct=6, unit="百万美元", shares_unit="百万股", tool=t)
          for t in ("ratios", "dcf")] + [dict(price=74.59, shares=75, ebitda=10, debt=0, cash=15, unit="百万美元", shares_unit="百万股", tool="multiples", metric="ebitda", peers=[3, 5, 9]),
          dict(price=10, shares=1000, debt=5000, cash=0, unit="百万美元", shares_unit="百万股", tool="sotp", segments=[dict(name="甲", metric="ebitda", value=1000, low=10, mid=10, high=10), dict(name="乙", metric="net_income", value=500, low=10, mid=10, high=10, net_debt=2000)]),
          dict(price=10, shares=1000, tool="multiples", peer=[1, 2])]:
    cases.append(("calc_valuation", None, p))
json.dump(cases, open("/tmp/跑批2_比对/cases.json", "w"), ensure_ascii=False)
r = subprocess.run([sys.executable, "-I", "/tmp/跑批2_比对/跑成品.py", "/tmp/空目录_1214", "/tmp/跑批2_比对/cases.json", "/tmp/跑批2_比对/成品输出.json"], cwd="/tmp/空目录_1214", capture_output=True, text=True)
print(r.stderr[-2000:])
theirs = json.load(open("/tmp/跑批2_比对/成品输出.json"))
M = {"backtest": BC, "calc_returns": CR, "calc_valuation": CV}
bad = [(i, c[0], c[2]) for i, (c, t) in enumerate(zip(cases, theirs)) if json.dumps(M[c[0]].main(c[1], c[2]), ensure_ascii=False, sort_keys=True) != t]
print("一共", len(cases), "组，对不上", len(bad)); [print(b) for b in bad[:10]]
import collections; print(collections.Counter(c[0] for c in cases))
print("报错的组（两边一样）:", sum(1 for t in theirs if '"error"' in t))
