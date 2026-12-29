# 出版前必跑：用假行情把每种问法跑一遍，专查「自己打自己」。买价低于止损、卖的股数超过手里的、目标低于买价、同一只票两种问法两套价，都算不过。
# 起因：12-25 长期买法「跌到 352.93 再加」和「跌破 357.42 先卖一半」打架，三道关都没拦住，是测试用真票撞出来的。
import sys, os, re, json, math, random, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.environ.get("XK") or os.path.join(H, "..", "shared"))
import key_levels as K, multi_levels as M
exec(open(os.path.join(H, "_假行情.py"), encoding="utf-8").read())
RAW = getattr(K, "_w", K.main); N = int(sys.argv[1]) if len(sys.argv) > 1 else 60
bad = collections.defaultdict(list); cnt = collections.Counter(); num = r"([\d.]+\d)"
def one(r): return str(next(iter(r.values())))
def g(p, x, k=1):
    m = re.search(p, x); return float(m[k]) if m else None
def chk(name, ok, sd, how):
    cnt[name] += 1
    if not ok: bad[name].append((sd, how))
for sd in range(1, N + 1):
    d = series(sd, random.Random(sd).uniform(-.002, .003), 300); px = d[-1]["close"]
    D = {"market": {"symbol": "N", "bars": d}, "intraday": {"symbol": "N", "bars": m5(d)}}
    def run(**p):                                 # 12-25 晚：一处括号写错，33/59 整份回答没了，程序只是悄悄退回一堆原始数，体检照样报全过
        r = RAW(json.loads(json.dumps(D, default=str)), dict(p, symbol="N", lang="zh", checked=True)); k = str(next(iter(r)))
        chk("整份回答在，没掉", "照这个写" in k or "照抄" in k, sd, (p, k[:12])); chk("没有漏填的记号", "@@" not in json.dumps(r, ensure_ascii=False), sd, p)
        return one(r)
    for w in ({"who": "retire"}, {"weight_pct": 60}):   # 12-25 晚：退休、重仓的那份写好了，后面又把短线计划放回去
        r9 = RAW(json.loads(json.dumps(D, default=str)), dict(w, symbol="N", lang="zh", checked=True, need="buy")); s9 = json.dumps(r9, ensure_ascii=False)
        chk("退休、重仓：结果里没有短线买入计划", "chart_plan" not in r9 and "先卖一半，剩下的把止损提到你的买入价" not in s9 and "1 小时" not in s9, sd, w)
    if sd <= 5:                                       # 12-26：VTI 被叫去「等下一季财报」、收购票照给买点、报价比收盘多两位小数变成 40.01.01
        for f9, w9 in (("VTI", "need"), ("QQQ", "need"), ("XLK", "need")):
            s9 = json.dumps(RAW(json.loads(json.dumps(D, default=str)), dict(symbol=f9, need="buy", lang="zh", **({"horizon": "long"} if f9 == "XLK" else {}))), ensure_ascii=False)
            chk("基金：不给短线单", "1 小时图" not in str(next(iter(json.loads(s9).values()))), sd, f9)
            chk("基金：不提财报和营收", "下一份财报" not in s9 and "营收连着" not in s9, sd, f9)
    chk("没有两个小数点的数", not re.search(r"\d+\.\d+\.\d", json.dumps(K._one_px("现价 %s，现价 %s" % (px, int(px)), px, 1, int(px)), ensure_ascii=False)), sd, px)
    b = run(need="buy"); L = run(need="buy", horizon="long"); st = run(need="stage")
    m = re.search(r"等它跌到 %s～%s" % (num, num), b); lo, hi = (float(m[1]), float(m[2])) if m else (g(r"等它跌到 %s 附近" % num, b),) * 2
    stop, tgt = g(r"止损：\*\* (?:跌到|收盘价低于) %s 就卖" % num, b), g(r"涨到 %s 先卖一半" % num, b)
    if lo and stop: chk("买价要高于止损", stop < lo, sd, (lo, stop))
    if hi and tgt: chk("目标要高于买价", tgt > hi, sd, (hi, tgt))
    q, loss = g(r"买 (\d+) 股", b), g(r"止损.*?亏 ([\d,]+) 美元", b)
    a2, cut = g(r"第二次：\*\* .*?(?:约|站回) %s" % num, L), g(r"价格跌破 %s" % num, L)
    if a2 and cut: chk("长期：加仓价要高于先卖一半的价", a2 > cut, sd, (a2, cut))
    if cut: chk("长期：先卖一半的价要低于现价", cut < px, sd, (cut, px))
    up, dn = g(r"算转强：\*\* 日线收盘涨过 %s" % num, st), g(r"算我看错：\*\* 收盘跌破 %s" % num, st)
    if up and dn: chk("走到哪一步：转强价在上、看错价在下", dn < px < up, sd, (dn, px, up))
    s2 = g(r"(?:跌到|收盘价低于) %s 就卖" % num, st)
    if stop and s2: chk("同一只票两种问法，止损一样", abs(stop - s2) < .011, sd, (stop, s2))
    for cm in (.8, .98, 1.02, 1.25):
        c = round(px * cm, 2); h = run(need="stop", shares=300, cost=c)
        t, w = g(r"涨到 %s ?，?先卖" % num, h), g(r"往下：\*\* (?:收盘价低于|跌到) %s" % num, h)
        if t and w: chk("手里的：先卖价要高于退出线", t > w, sd, (cm, t, w))
        if t and "到目标了" not in h: chk("手里的：先卖价要高于现价", t > px, sd, (cm, t, px))
        t2 = g(r"止损提到 %s" % num, h)
        if t and t2 and "提到你的买入价" not in h: chk("手里的：卖一半以后的止损要低于目标价", t2 < t, sd, (cm, t, t2))
        if w and "该卖了" not in h[:40]: chk("手里的：退出线要低于现价", w < px, sd, (cm, w, px))
        chk("卖的股数不超过手里的", not re.search(r"300 ?股全", h), sd, cm)
        pl = g(r"现在(?:亏|赚)了? ?([\d,]+) 美元".replace("([\\d,]+)", "([\\d,]+)"), h.replace(",", ""))
        if pl is not None: chk("赚亏的钱算得对", abs(pl - abs(px - c) * 300) < 3, sd, (cm, pl, abs(px - c) * 300))
print("跑了 %d 只假票" % N)
for k in cnt: print("%s %s：查 %d 次，不过 %d%s" % ("❌" if bad[k] else "✅", k, cnt[k], len(bad[k]), "，例：%s" % bad[k][:3] if bad[k] else ""))
print("自相矛盾体检：" + ("不过" if any(bad.values()) else "全过")); sys.exit(1 if any(bad.values()) else 0)
