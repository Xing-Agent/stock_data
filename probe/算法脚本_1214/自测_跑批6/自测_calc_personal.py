# -*- coding: utf-8 -*-
"""calc_personal 自测：手算对数、同输入三遍相同、写错名字报错、真行情（2021-12-31 为止）。用法：python3 自测_calc_personal.py"""
import json, os, sys, gzip
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import calc_personal as C
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

def load(sym, asof="2021-12-31"):
    d = sorted([r for r in json.load(gzip.open(os.path.join(ROOT, "market_ext_1105", sym, "daily.json.gz"), "rt"))["data"] if r.get("close") and r["date"][:10] <= asof], key=lambda r: r["date"])
    return {"bars": [{"date": r["date"][:10], "open": r["open"], "high": r["high"], "low": r["low"], "close": r["close"], "volume": r["volume"]} for r in d],
            "actions": [{"action_type": "split", "effective_date": r["date"][:10], "split_coefficient": float(r["split_coefficient"])} for r in d if float(r.get("split_coefficient") or 1) != 1]}

bad = 0
def eq(name, got, want):
    global bad
    ok = got == want
    bad += not ok
    print(("对 " if ok else "错 ") + name, got, "" if ok else "（应为 %s）" % want)

# —— 手算：三只，现价直接给
P = [{"symbol": "AAA", "shares": 100, "cost": 50, "price": 100, "sector": "科技"},     # 10,000
     {"symbol": "BBB", "shares": 200, "cost": 20, "price": 30, "sector": "科技"},      # 6,000
     {"symbol": "CCC", "shares": 50, "cost": 80, "price": 40}]                          # 2,000，没给板块
r = C.main({}, {"calc": "concentration", "positions": P, "cash": 2000})["算出来的"]       # 账户 20,000
eq("账户总额", r["账户总额"], 20000.0); eq("AAA 占比", r["每只"][0]["占比"], "50.0%"); eq("前三合计", r["前三只合计占"], "90.0%")
eq("科技板块", [s for s in r["按板块"] if s["板块"] == "科技"][0]["占比"], "80.0%")
r = C.main({}, {"calc": "scenario", "positions": P, "cash": 2000, "move_pct": -10})["算出来的"]
eq("全部跌 10%", (r["账户变多少钱"], r["账户变百分之几"]), (-1800.0, "-9.00%"))
r = C.main({}, {"calc": "scenario", "positions": P, "cash": 2000, "move_pct": -20, "symbol": "aaa"})["算出来的"]
eq("AAA 跌 20%", (r["账户变多少钱"], r["账户变百分之几"]), (-2000.0, "-10.00%"))
r = C.main({}, {"calc": "size", "symbol": "DDD", "account_value": 100000, "entry": 50, "stop": 45, "risk_pct": 1, "max_single_pct": 20})["算出来的"]
eq("股数（亏 1% → 200 股；占 20% → 400 股）", (r["取更小的"], r["卡住的是哪条"].startswith("每笔")), (200, True))
r = C.main({}, {"calc": "size", "symbol": "DDD", "account_value": 100000, "entry": 50, "stop": 49, "risk_pct": 1, "max_single_pct": 20})["算出来的"]
eq("股数（亏 1% → 1000 股；占 20% → 400 股）", (r["取更小的"], r["卡住的是哪条"].startswith("单只")), (400, True))
r = C.main({}, {"calc": "size", "symbol": "AAA", "positions": P, "cash": 2000, "entry": 100, "stop": 90, "max_single_pct": 60})["算出来的"]
eq("已有 AAA 1 万，上限 60% = 1.2 万，还能加 20 股", r["取更小的"], 20)
r = C.main({}, {"calc": "over_limit", "positions": P, "cash": 2000, "max_single_pct": 25, "max_sector_pct": 50})["算出来的"]
o = r["超了单只上限的"]
eq("超单只上限：AAA 减 50 股、BBB（占 30%）减 34 股", [(x["代码"], x["要减几股才回到上限内"]) for x in o], [("AAA", 50), ("BBB", 34)])
eq("科技超 30%", [(s["板块"], s["超出"]) for s in r["超了同板块上限的"]], [("科技", "30.0%")])
# —— 报错
for prm, want in (({"calc": "concentration", "positons": P}, "不认识的参数名"), ({"calc": "乱写"}, "不认识的算法"),
                  ({"calc": "concentration", "positions": [{"symbol": "A", "shares": 1, "costt": 3}]}, "不认识的名字"),
                  ({"calc": "size", "symbol": "X", "account_value": 1e5, "entry": 10}, "没给你的规则"),
                  ({"calc": "size", "symbol": "X", "account_value": 1e5, "entry": 10, "risk_pct": 1}, "没给止损")):
    e = C.main({}, prm).get("error", ""); eq("报错：" + want, want in e, True)
# —— 真行情：NVDA、TSLA、KO，到 2021-12-31；止损不给按 2 倍 ATR 估
data = {"NVDA": load("NVDA"), "TSLA": load("TSLA"), "KO": load("KO")}
PR = [{"symbol": "NVDA", "shares": 50, "cost": 200, "sector": "半导体"}, {"symbol": "TSLA", "shares": 20, "cost": 700, "sector": "汽车"}, {"symbol": "KO", "shares": 100, "cost": 55}]
outs = []
for prm in ({"calc": "concentration", "positions": PR, "cash": 5000}, {"calc": "scenario", "positions": PR, "cash": 5000, "move_pct": -25},
            {"calc": "size", "symbol": "NVDA", "positions": PR, "cash": 5000, "risk_pct": 0.5, "max_single_pct": 30},
            {"calc": "size", "symbol": "KO", "account_value": 50000, "risk_pct": 1, "max_single_pct": 20},
            {"calc": "over_limit", "positions": PR, "cash": 5000, "max_single_pct": 30, "max_sector_pct": 40}):
    three = [json.dumps(C.main(json.loads(json.dumps(data)), dict(prm)), ensure_ascii=False, sort_keys=True) for _ in range(3)]
    eq("三遍相同：" + prm["calc"], three[0] == three[1] == three[2], True)
    outs.append("## %s\n参数：`%s`\n\n%s\n" % (prm["calc"], json.dumps({k: v for k, v in prm.items() if k != "positions"}, ensure_ascii=False), json.loads(three[0]).get("中文") or three[0]))
# ATR 手核：KO 最后 15 根
b = data["KO"]["bars"][-15:]; tr = [max(b[i]["high"] - b[i]["low"], abs(b[i]["high"] - b[i - 1]["close"]), abs(b[i]["low"] - b[i - 1]["close"])) for i in range(1, 15)]
r = C.main(data, {"calc": "size", "symbol": "KO", "account_value": 50000, "risk_pct": 1, "max_single_pct": 20})["算出来的"]
eq("KO 止损 = 收盘 − 2 × ATR", r["止损"], round(b[-1]["close"] - 2 * sum(tr) / 14, 2))
open(os.path.join(HERE, "自测打印_calc_personal_1215.md"), "w", encoding="utf-8").write("# calc_personal 自测打印（NVDA、TSLA、KO 到 2021-12-31；持仓是编的）\n\n" + "\n".join(outs))
print("\n出问题：", bad)
