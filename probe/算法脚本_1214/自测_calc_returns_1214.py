# -*- coding: utf-8 -*-
"""calc_returns.py 自测（跑批-4 · 12-14）：① 假数据 30 组 × 各种算法和传参，不报错、中文里没有 None / nan / 变量名；
② 同一组输入连跑 3 遍，输出逐字相同；③ 3 只真票（平台同款原始日线 + 拆股分红，只读到 2021-12-31）打印「中文」，并手算核对几个数。"""
import os, sys, json, random, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); ROOT = os.path.dirname(os.path.dirname(HERE))
import calc_returns as C

def fake(seed, n=1400, div=False, split=False):
    r = random.Random(seed); p = 20 + r.random() * 200; out = []; acts = []; d = dt.date(2016, 1, 4); drift = r.choice([-0.0005, 0, 0.0005, 0.001])
    for i in range(n):
        while d.weekday() > 4: d += dt.timedelta(days=1)
        o = p * (1 + r.gauss(0, 0.005)); c = o * (1 + drift + r.gauss(0, 0.015)); h = max(o, c) * 1.005; l = min(o, c) * 0.995
        out.append(dict(date=d.isoformat(), open=o, high=h, low=l, close=c, volume=1e6)); p = c; d += dt.timedelta(days=1)
        if div and i % 63 == 30: acts.append(dict(action_type="dividend", effective_date=out[-1]["date"], cash_amount=round(c * 0.005, 2)))
    if split:
        k = n // 2; ratio = 4.0
        for b in out[k:]:
            for f in ("open", "high", "low", "close"): b[f] /= ratio
        acts.append(dict(action_type="split", effective_date=out[k]["date"], split_coefficient=ratio))
    return {"bars": out, "actions": acts}

PARAMS = [
    {"calc": "涨跌", "period": "5y"}, {"calc": "change", "period": "过去五年"}, {"calc": "涨跌", "period": "ytd"}, {"calc": "涨跌", "period": "半年"}, {"calc": "涨跌", "period": "max"},
    {"calc": "涨跌", "start": "2017-02-29", "end": "2018-06-30"}, {"calc": "涨跌", "start": "2010-01-01"}, {"calc": "年化", "period": "3y"}, {"calc": "最深回撤", "period": "1y"},
    {"calc": "拿N天", "buy_date": "2018-03-10", "n": 5}, {"calc": "hold", "buy_date": "2019-07-01", "n": 1, "buy_at": "open"}, {"calc": "拿N天", "buy_date": "2030-01-01", "n": 5}, {"calc": "拿N天", "buy_date": "2021-07-01", "n": 999},
    {"calc": "定投", "amount": 500, "period": "3y"}, {"calc": "dca", "start": "2016-01-04"}, {"calc": "定投", "amount": 1000, "start": "2021-01-15"},
    {"calc": "对比", "period": "2y", "symbol": "甲", "symbol2": "乙"}, {"calc": "一笔", "entry": 100, "exit": 112, "shares": 50, "stop": 95, "target": 120},
    {"calc": "一笔", "entry": 100, "stop": 104, "target": 90, "side": "short", "shares": 10, "fee_pct": 0.05}, {"calc": "一笔", "entry": 100, "stop": 110}, {"calc": "一笔"},
    {"calc": "list"}, {"calc": "瞎写"}, {"calc": "涨跌", "period": "abc年"}, {"calc": "涨跌", "period": "5y", "hold": 5}, {"calc": "拿N天", "buy_date": "2018-03-10", "n": 5, "buy_at": "mid"},
]

def bad(r):
    s = json.dumps(r, ensure_ascii=False); z = r.get("中文", "")
    return any(x in z for x in ("None", "nan", "calc", "period", "_r", "{", "}"))

def 真(sym):
    d = json.load(open(os.path.join(ROOT, "pilot_300", sym, "daily.json")))
    bars = [dict(date=x["date"], open=x["open"], high=x["high"], low=x["low"], close=x["close"], volume=x["volume"]) for x in d["data"] if x["date"] <= "2021-12-31"]
    acts = []
    for x in d["data"]:
        if x["date"] > "2021-12-31": continue
        if float(x.get("dividend_amount") or 0) > 0: acts.append(dict(action_type="dividend", effective_date=x["date"], cash_amount=float(x["dividend_amount"])))
        if float(x.get("split_coefficient") or 1) != 1: acts.append(dict(action_type="split", effective_date=x["date"], split_coefficient=float(x["split_coefficient"])))
    return {"bars": bars, "actions": acts}

if __name__ == "__main__":
    out = []; P = lambda *a: (print(*a), out.append(" ".join(str(x) for x in a)))
    err = 0; n = 0; same = 0; errs = []
    for s in range(30):
        m = fake(s, div=s % 2 == 0, split=s % 3 == 0); m2 = fake(s + 500, div=s % 2 == 1)
        for prm in PARAMS:
            data = {"market": m, "compare": m2}
            rs = [json.dumps(C.main(json.loads(json.dumps(data)), dict(prm)), ensure_ascii=False, sort_keys=True) for _ in range(3)]
            n += 1; same += rs[0] == rs[1] == rs[2]
            r = json.loads(rs[0])
            if ("error" in r and r.get("error") == "脚本没算成") or ("中文" in r and bad(r)): err += 1; errs.append((s, prm, rs[0][:300]))
    P("## ① 假数据 30 组 × %d 种传参 = %d 次：脚本出错或中文里有 None / nan / 变量名 %d 次；连跑 3 遍逐字相同 %d / %d 次" % (len(PARAMS), n, err, same, n))
    for e in errs[:5]: P("   出错：", e)
    P("   （其中故意传错的：买入日在数据之后、拿 999 天、没给进场价、算法名瞎写、时间段看不懂——都应该回 error 加「怎么办」，不算出错。）")
    W, T_, M = 真("WMT"), 真("TSLA"), 真("MCD")
    P("\n## ② 3 只真票（pilot_300 原始日线 + 拆股分红，只读到 2021-12-31）")
    cases = [("WMT", W, None, {"calc": "涨跌", "period": "5y", "symbol": "WMT"}), ("WMT", W, None, {"calc": "定投", "amount": 1000, "period": "5y", "symbol": "WMT"}),
             ("TSLA", T_, None, {"calc": "涨跌", "period": "3y", "symbol": "TSLA"}), ("TSLA", T_, None, {"calc": "拿N天", "buy_date": "2020-03-18", "n": 30, "symbol": "TSLA"}),
             ("TSLA", T_, W, {"calc": "对比", "period": "5y", "symbol": "TSLA", "symbol2": "WMT"}), ("MCD", M, None, {"calc": "涨跌", "start": "2020-02-19", "end": "2021-12-31", "symbol": "MCD"}),
             ("MCD", M, None, {"calc": "定投", "amount": 500, "start": "2018-01-01", "symbol": "MCD"}), ("MCD", M, None, {"calc": "一笔", "entry": 210, "shares": 100, "stop": 200, "target": 240, "symbol": "MCD"}),
             ("WMT", W, None, {"calc": "涨跌", "period": "ytd", "symbol": "WMT"}), ("MCD", M, None, {"calc": "涨跌", "period": "5y", "hold": 5})]
    for nm, m, o, prm in cases:
        data = {"market": m}
        if o: data["compare"] = o
        r = C.main(data, prm); P("\n### %s · %s" % (nm, json.dumps(prm, ensure_ascii=False))); P(r.get("中文", r))
    # ③ 手算核对
    P("\n## ③ 手算核对")
    wb = W["bars"]; last = wb[-1]
    import bisect
    ds = [b["date"] for b in wb]; i0 = bisect.bisect_left(ds, "2016-12-31")
    pr = last["close"] / wb[i0]["close"] - 1
    r = C.main({"market": W}, {"calc": "涨跌", "period": "5y"})["算出来的"]
    P("- WMT 过去五年：最后一根 %s，往前整五年 = 2016-12-31（星期六），之后第一个交易日 %s；价格 %s → %s，手算 %.2f%%，脚本 %s。" % (last["date"], wb[i0]["date"], wb[i0]["close"], last["close"], pr * 100, r["价格涨跌"]))
    # 含分红手算：逐日 (收盘 + 当天分红) / 前一天收盘 连乘
    g = 1.0; divs = {a["effective_date"]: a["cash_amount"] for a in W["actions"] if a["action_type"] == "dividend"}
    for a, b in zip(wb[i0:], wb[i0 + 1:]): g *= (b["close"] + divs.get(b["date"], 0)) / a["close"]
    P("- WMT 过去五年含分红：逐日「（收盘 + 当天分红）÷ 前一天收盘」连乘，手算 %.2f%%，脚本 %s。" % ((g - 1) * 100, r["含分红涨跌"]))
    tb = T_["bars"]; k = [b["date"] for b in tb].index("2020-03-18"); 
    sp = [a for a in T_["actions"] if a["action_type"] == "split"]
    r = C.main({"market": T_}, {"calc": "拿N天", "buy_date": "2020-03-18", "n": 30})["算出来的"]
    ratio = 1.0
    for a in sp:
        if a["effective_date"] > "2020-03-18": ratio *= a["split_coefficient"]
    P("- TSLA 2020-03-18 买、拿 30 天：拆股 %s；买入那天是第 1 天，第 30 个交易日是 %s；原始收盘 %s ÷ %s = %.2f 买、%s 卖，手算 %.2f%%，脚本 %s。" % (
        [(a["effective_date"], a["split_coefficient"]) for a in sp], tb[k + 29]["date"], tb[k]["close"], ratio, tb[k]["close"] / ratio, tb[k + 29]["close"], (tb[k + 29]["close"] / (tb[k]["close"])  - 1) * 100, r["收益"]))
    r = C.main({"market": M}, {"calc": "一笔", "entry": 210, "shares": 100, "stop": 200, "target": 240})["算出来的"]
    P("- MCD 一笔：进场 210、止损 200、目标 240 → 盈亏比 (240−210)÷(210−200) = 3.0，脚本 %s；最后收盘 %s，100 股盈亏 (%.2f − 210) × 100 = %.2f，脚本 %s。" % (r["盈亏比"], r["出场价"], M["bars"][-1]["close"], (M["bars"][-1]["close"] - 210) * 100, r["总盈亏"]))
    r = C.main({"market": W}, {"calc": "涨跌", "period": "ytd"})["算出来的"]
    P("- WMT 今年以来（《644》第 2 条改过）：起点 = 去年最后一个交易日 %s 收盘 %s，终点 %s 收盘 %s，脚本价格涨跌 %s（行情网站 WMT 2021 全年约 +0.4%%）。" % (r["起点"]["日期"], r["起点"]["收盘"], r["终点"]["日期"], r["终点"]["收盘"], r["价格涨跌"]))
    open(os.path.join(HERE, "自测_calc_returns_1214.md"), "w", encoding="utf-8").write("# calc_returns.py 自测打印（跑批-4 · 2026-12-14）\n\n" + "\n".join(out) + "\n")
