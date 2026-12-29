# -*- coding: utf-8 -*-
"""新旧对照：同一批假行情、同样的问法，新脚本和上一个发布版各算一遍，看哪几种问法的答案变了、有没有报错。
只告诉你「变了多少」，变得对不对要自己看。用法：python3 新旧对照.py [旧版号，如 V0.30.72]  不给就用发布夹里最新的一版。"""
import sys, os, re, glob, json, random, zipfile, tempfile, importlib.util
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); PUB = os.path.join(R, "发布")
key = lambda v: [int(x) for x in re.findall(r"\d+", v)]
vs = sorted([v for v in os.listdir(PUB) if re.match(r"V\d+\.\d+\.\d+$", v)], key=key)
old = sys.argv[1] if len(sys.argv) > 1 else vs[-1]
tmp = tempfile.mkdtemp(); zipfile.ZipFile(glob.glob(os.path.join(PUB, old, "XING_Skills_*.zip"))[0]).extractall(tmp)
def load(p, n):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
N = {"k": load(os.path.join(R, "shared", "key_levels.py"), "kn"), "m": load(os.path.join(R, "shared", "multi_levels.py"), "mn")}
O = {"k": load(os.path.join(tmp, "xing-technical-analysis/scripts/key_levels.py"), "ko"), "m": load(os.path.join(tmp, "xing-technical-analysis/scripts/multi_levels.py"), "mo")}
import datetime, math
src = open(os.path.join(R, "工具", "_假行情.py"), encoding="utf-8").read().split("\ntry:")[0]; exec(src)
J = lambda x: json.loads(json.dumps(x)); up = series(7, .0025)
def run(m, d, p):
    try: return json.dumps(m.main(J(d), J(p)), ensure_ascii=False, default=str, sort_keys=True)
    except Exception as e: return "报错 %s: %s" % (type(e).__name__, e)
st = {}; ex = {}
def cmp_(name, which, d, p):
    a, b = run(O[which], d, p), run(N[which], d, p); s = st.setdefault(name, [0, 0, 0]); s[0] += 1
    if a != b:
        s[1] += 1
        if name not in ex:
            i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b))); ex[name] = (a[max(0, i-30):i+60], b[max(0, i-30):i+60])
    if b.startswith("报错"): s[2] += 1; ex.setdefault("报错 " + name, b[:200])
for sd in range(1, 41):
    d = series(sd, random.Random(sd).uniform(-.004, .004), 300); i = m5(d); px = d[-1]["close"]
    D = {"market": {"symbol": "N", "bars": d}, "intraday": {"symbol": "N", "bars": i}, "bench": {"symbol": "SPY", "bars": up}}
    for nd in ("buy", "stop", "add", "levels", "stage"): cmp_(nd, "k", D, {"symbol": "N", "need": nd, "lang": "zh", "news": "没有"})
    for r in (.8, 1.1): cmp_("stop 带成本", "k", D, {"symbol": "N", "need": "stop", "lang": "zh", "news": "没有", "shares": 100, "cost": round(px*r, 2)})
    cmp_("buy 英文", "k", D, {"symbol": "N", "need": "buy", "lang": "en"})
    e = series(sd+500, random.Random(sd+9).uniform(-.003, .004), 300)
    cmp_("两只比", "m", {"market_A": {"symbol": "A", "bars": d}, "market_B": {"symbol": "B", "bars": e}, "bench": {"symbol": "SPY", "bars": up}}, {"symbols": ["A", "B"], "lang": "zh"})
print("旧版", old, "｜ 问法: 试了几次 / 变了几次 / 新版报错几次")
for k_, v in st.items(): print(" ", k_, *v)
for k_, v in ex.items(): print("例", k_, v)
sys.exit(1 if any(v[2] for v in st.values()) else 0)
