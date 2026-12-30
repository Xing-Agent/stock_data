# -*- coding: utf-8 -*-
"""XING 判断对照程序。不联网、不用 AI、只用 Python 自带的库（3.9 以上）。
用法：
  python3 对照.py                 把「数据」里每只票算一遍，写出 结果.csv 和 全文/
  python3 对照.py 你们的结果.csv    再和你们页面的结果逐格对，写出 对不上的.csv
"""
import copy, csv, hashlib, json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import key_levels as K
VER = "V0.33.68"
COL = ["代码", "行情到哪天", "只有日线", "还没买_结论", "还没买_等收盘站上", "还没买_买入价", "还没买_股数", "还没买_止损", "还没买_止损看", "还没买_目标",
       "拿着_先卖价", "拿着_先卖股数", "拿着_止损"]
NUM = COL[4:]


def run(data, p):
    if not (data.get("intraday") or {}).get("bars"):
        p = dict(p, daily_only=True)
    o = K.main(copy.deepcopy(data), json.dumps(dict({"lang": "zh", "checked": True, "acct": "没说"}, **p), ensure_ascii=False))
    k = next(iter(o)); t = o[k]
    t = t if isinstance(t, str) else (t.get("中文") or json.dumps(t, ensure_ascii=False)) if isinstance(t, dict) else str(t)
    return t, (o.get("chart_plan") or {}), str(k).startswith(("回答就照这个写", "计划一句话"))


def line(cp, typ):
    ls = [l for l in ((cp.get("plans") or [{}])[0].get("lines") or []) if str(l.get("type")).startswith(typ)]
    return ls[0] if ls else {}


def price(l):
    if l.get("price") is None:
        return ""
    return "%s～%s" % (l["price"], l["price_high"]) if l.get("price_high") and l["price_high"] != l["price"] else l["price"]      # 回踩买法给的是一段区间


def one(code, data):
    data = {k: v for k, v in data.items() if not k.startswith("hist_bench")}
    tb, cb, ok1 = run(data, {"symbol": code, "need": "buy"})
    th, ch, ok2 = run(data, {"symbol": code, "need": "stop"})
    if not ok1: tb = "【没算出来】" + tb
    if not ok2: th = "【没算出来】" + th
    g = lambda pat: (re.search(pat, tb) or [None, ""])[1]
    m = re.search(r"买多少：\*\*[^\n]*?([\d,]+) 股", tb)
    r = {"代码": code, "行情到哪天": cb.get("bar_date") or ch.get("bar_date") or "", "只有日线": "" if (data.get("intraday") or {}).get("bars") else "是",
         "还没买_结论": re.sub(r"\*", "", tb.split("\n")[0]), "还没买_等收盘站上": next((w.get("price") for w in cb.get("watch") or [] if w.get("type") == "strength"), "") if not line(cb, "entry") else "",
         "还没买_买入价": price(line(cb, "entry")) or g(r"等它从上面跌回 ([\d.]+)"), "还没买_股数": m.group(1).replace(",", "") if m else "",
         "还没买_止损": price(line(cb, "stop")) or g(r"\*\*止损：\*\* 收盘(?:价)?低于 ([\d.]+)"), "还没买_止损看": {"daily_close": "收盘", "intraday": "盘中"}.get(line(cb, "stop").get("basis"), "收盘" if "**止损：** 收盘" in tb else ""),
         "还没买_目标": price(line(cb, "target")) or g(r"赚了怎么办：\*\* 涨到 ([\d.]+)"),
         "拿着_先卖价": price(line(ch, "reduce")), "拿着_先卖股数": line(ch, "reduce").get("shares", ""), "拿着_止损": price(line(ch, "protect"))}
    return r, tb, th


def rd(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return {x["代码"]: x for x in csv.DictReader(f)}


def wr(p, rows, cols):
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)


def same(a, b):
    a, b = str(a or "").strip(), str(b or "").strip()
    if a == b: return True
    try: return abs(float(a) - float(b)) < 0.005
    except ValueError: return False


def main():
    os.makedirs(os.path.join(H, "全文"), exist_ok=True)
    rows = []
    for fn in sorted(os.listdir(os.path.join(H, "数据"))):
        if not fn.endswith(".json"): continue
        code = fn[:-5]
        try:
            r, tb, th = one(code, json.load(open(os.path.join(H, "数据", fn), encoding="utf-8")))
        except Exception as e:
            r, tb, th = {"代码": code, "还没买_结论": "【报错】%s: %s" % (type(e).__name__, e)}, "报错", "报错"
        rows.append(r)
        open(os.path.join(H, "全文", code + ".md"), "w", encoding="utf-8").write("# %s（规则 %s）\n\n## 还没买\n\n%s\n\n## 已经拿着\n\n%s\n" % (code, VER, tb, th))
    wr(os.path.join(H, "结果.csv"), rows, COL)
    fp = hashlib.sha256(open(os.path.join(H, "key_levels.py"), "rb").read()).hexdigest()[:12]
    print("规则 %s，程序指纹 %s，算了 %d 只，写在 结果.csv" % (VER, fp, len(rows)))
    if len(sys.argv) > 1:
        th, bad = rd(sys.argv[1]), []
        for r in rows:
            o = th.get(r["代码"])
            if not o: bad.append({"代码": r["代码"], "哪一格": "整只", "小星": "有", "页面": "没有"}); continue
            for c in ["行情到哪天"] + NUM:
                if not same(r.get(c), o.get(c)): bad.append({"代码": r["代码"], "哪一格": c, "小星": r.get(c), "页面": o.get(c)})
        wr(os.path.join(H, "对不上的.csv"), bad, ["代码", "哪一格", "小星", "页面"])
        print("全对上了" if not bad else "有 %d 格对不上，看 对不上的.csv" % len(bad))


if __name__ == "__main__":
    main()
