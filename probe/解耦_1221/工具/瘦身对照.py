# -*- coding: utf-8 -*-
"""瘦身用：理顺程序前后，同一批假行情、各种问法，两份要一个字不差。用法：python3 瘦身对照.py V0.32.14 [几组行情]
和《新旧对照》的差别：问法多得多（宽基、币、做空、长期、怕亏、养老、重仓、组合、配钱、大盘），只要有一处不同就算不过。"""
import sys, os, re, glob, json, random, zipfile, tempfile, importlib.util, datetime, math, collections
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); old = sys.argv[1]; NS = int(sys.argv[2]) if len(sys.argv) > 2 else 30
tmp = tempfile.mkdtemp(); zipfile.ZipFile(glob.glob(os.path.join(R, "发布", old, "XING_Skills_*.zip"))[0]).extractall(tmp)
def load(p, n):
    sys.path.insert(0, os.path.dirname(p)); s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); sys.path.pop(0); return m
F = lambda b, n: load(os.path.join(b, n), n[:3] + str(abs(hash(b)) % 999))
A = os.path.join(tmp, "xing-technical-analysis/scripts"); B = os.path.join(R, "shared")
O = {k: F(A, k + ".py") for k in ("key_levels", "multi_levels", "tool_calc")}; N = {k: F(B, k + ".py") for k in O}
exec(open(os.path.join(R, "工具", "_假行情.py"), encoding="utf-8").read().split("\ntry:")[0])
J = lambda x: json.loads(json.dumps(x))
def run(m, d, p):
    try: return json.dumps(m.main(J(d), json.dumps(p)), ensure_ascii=False, default=str)
    except Exception as e: return "报错 %s: %s" % (type(e).__name__, e)
C = collections.OrderedDict(); bad = []
def go(name, w, d, p):
    a, b = run(O[w], d, p), run(N[w], d, p); c = C.setdefault(name, [0, 0, 0]); c[0] += 1; c[2] += b.startswith("报错")
    if a != b:
        c[1] += 1
        if len(bad) < 5:
            i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), 0); bad.append((name, p, a[max(0, i - 40):i + 80], b[max(0, i - 40):i + 80]))
S1 = [{}, {"need": "buy"}, {"need": "buy", "news": "12月9日10-Q披露内控重大缺陷", "earn": "2020-03-05"}, {"need": "stop"}, {"need": "add"}, {"need": "short"}, {"need": "levels"}, {"need": "price"}, {"need": "stage"},
      {"need": "buy", "horizon": "long"}, {"need": "buy", "horizon": "short"}, {"need": "buy", "side": "short"}, {"need": "buy", "daily_only": True}] + [{"need": "buy", "who": w, "capital": 30000} for w in ("retire", "busy", "fear")] + \
     [{"need": "buy", "lang": l} for l in ("en", "both")] + [{"need": "stop", "lang": "en"}, {"need": "buy", "_raw": 1}, {"need": "add", "in_profit": True}, {"need": "add", "add_shares": 5, "cash": 40000}, {"need": "buy", "weight_pct": 50}, {"need": "stop", "short_cost": 100}]
S2 = [{"need": "stop"}, {"need": "stop", "lang": "en"}, {"need": "stop", "who": "scared"}, {"need": "add", "cash": 20000}, {"need": "add", "cash": 20000, "add_shares": 10}, {"need": "stop", "weight_pct": 40}, {"need": "stop", "horizon": "long"}, {"need": "stop", "by_plan": True}, {"need": "buy"}]
up = series(7, .0025); dn = series(9, -.002, 700); mix = series(7, .0006, 700)
for sd in range(1, NS + 1):
    r = random.Random(sd); d = series(sd, r.uniform(-.004, .004), r.choice((300, 300, 700))); px = d[-1]["close"]; bn = {"symbol": "SPY", "bars": r.choice((up, dn, mix))}
    for sym in ("NVDA", "SPY", "BTC", "TQQQ"):
        D = {"market": {"symbol": sym, "bars": d, "actions": []}, "intraday": {"symbol": sym, "bars": m5(d)}, "bench": bn}
        if sym == "BTC": D["market"]["asset_type"] = "crypto"
        for p in S1: go(sym + " " + str(p.get("need", "")), "key_levels", D, dict({"symbol": sym, "lang": "zh", "checked": True}, **p))
        for q in (.75, .985, 1.3):
            for p in S2: go(sym + " 有持仓", "key_levels", D, dict({"symbol": sym, "lang": "zh", "checked": True, "shares": 40, "cost": round(px * q, 2)}, **p))
        if sd % 5 == 0: go(sym + " 缺5分钟", "key_levels", {k: v for k, v in D.items() if k != "intraday"}, {"symbol": sym, "need": "buy", "lang": "zh", "news": "没有"})
    e = series(sd + 500, r.uniform(-.003, .004), 300); M = {"market_A": {"symbol": "A", "bars": d}, "intraday_A": {"symbol": "A", "bars": m5(d)}, "market_B": {"symbol": "B", "bars": e}, "bench": bn, "market_VTI": {"symbol": "VTI", "bars": e}, "market_SGOV": {"symbol": "SGOV", "bars": series(5, 0, 30)}}
    for l in ("zh", "en"):
        go("两只比", "multi_levels", M, {"symbols": ["A", "B"], "lang": l}); go("挑几只", "multi_levels", M, {"symbols": ["A", "B"], "pick": 1, "lang": l})
        for cs in (None, 30000): go("组合", "multi_levels", M, dict({"positions": [{"symbol": "A", "shares": 100, "cost": 90}, {"symbol": "B", "shares": 10}], "lang": l}, **({"cash": cs} if cs else {})))
        for t in ("starter", "mid", "retire", "tech5", "dca"): go("配钱", "multi_levels", M, {"template": t, "capital": 50000, "lang": l})
    go("配钱", "multi_levels", M, {"template": "starter", "max_loss_pct": 10, "capital": 50000})
    for h in ("", "new", "none"): go("大盘", "tool_calc", {"market": {"symbol": "SPY", "bars": series(sd, r.uniform(-.001, .001), 700), "actions": []}}, {"tool": "mkt_lights", "symbol": "SPY", "capital": 80000, "holding": h})
print("旧", old, "共", sum(v[0] for v in C.values()), "问，不一样", sum(v[1] for v in C.values()), "，报错", sum(v[2] for v in C.values()))
for k, v in C.items():
    if v[1] or v[2]: print(" ", k, *v)
for b in bad: print("例", b)
sys.exit(1 if bad else 0)
