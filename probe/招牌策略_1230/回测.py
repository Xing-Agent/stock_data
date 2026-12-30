"""招牌菜单第 8 套候选（12-30）。只用 2005-01-01～2021-12-31；2022 年起封存，读进来就丢，不打印。
甲：标普收盘在 N 个月均价上面就拿，下面就换现金。N=8/10/12
乙：9 个老行业基金，看过去 M 个月谁涨得多，拿前三个；标普在 10 个月均价下面就全换现金。M=3/6/12
丙：同乙，不加大盘开关。
月底收盘看信号，下一个交易日开盘成交；换手单边 0.05%；现金收益按 0 算（往低了算）。"""
import gzip, json, statistics as st
END, R = "2021-12-31", "market_etf_1106/%s/daily.json.gz"
S9 = "XLB XLE XLF XLI XLK XLP XLU XLV XLY".split()
def load(s):
    d = json.load(gzip.open(R % s))["data"]
    return {x["date"]: x for x in d if x["date"] <= END}
D = {s: load(s) for s in S9 + ["SPY"]}
DAYS = sorted(D["SPY"])
assert DAYS[-1] <= END and all(len(D[s]) == len(DAYS) for s in D)
def fac(s, i, a, b):          # 前收→今开(on)，或今开→今收(id)
    x = D[s][DAYS[i]]
    return x["close"] / x["open"] if a == "id" else (x["open"] * (x["split_coefficient"] or 1) + (x["dividend_amount"] or 0)) / D[s][DAYS[i-1]]["close"]
TR = {}
for s in D:                   # 含分红的净值，只用来算信号
    v = [1.0]
    for i in range(1, len(DAYS)): v.append(v[-1] * fac(s, i, "on", 0) * fac(s, i, "id", 0))
    TR[s] = v
ME = [i for i in range(len(DAYS) - 1) if DAYS[i][:7] != DAYS[i+1][:7]]
def run(kind, n, sw, a, b, delay=0):
    eq, w, out, sig, trades = 1.0, {}, [], None, 0
    due = {}
    for k, i in enumerate(ME):
        on = k >= sw - 1 and TR["SPY"][i] > st.mean(TR["SPY"][j] for j in ME[k-sw+1:k+1]) if sw else True
        if kind == "spy": t = {"SPY": 1.0} if on else {}
        elif k < n: continue
        else:
            r = sorted(S9, key=lambda s: -TR[s][i] / TR[s][ME[k-n]])[:3]
            t = {s: 1/3 for s in r} if on else {}
        due[i + 1 + delay] = t
    for i in range(1, len(DAYS)):
        if DAYS[i] < a: 
            if i in due: w = dict(due[i])
            continue
        if DAYS[i] > b: break
        g = 1 - sum(w.values()); v = {s: x * fac(s, i, "on", 0) for s, x in w.items()}; tot = g + sum(v.values())
        eq *= tot; w = {s: x / tot for s, x in v.items()}
        if i in due:
            t = due[i]; turn = sum(abs(t.get(s, 0) - w.get(s, 0)) for s in set(t) | set(w)); eq *= 1 - .0005 * turn
            trades += set(t) != set(w); w = dict(t)
        g = 1 - sum(w.values()); v = {s: x * fac(s, i, "id", 0) for s, x in w.items()}; tot = g + sum(v.values())
        eq *= tot; w = {s: x / tot for s, x in v.items()}; out.append((DAYS[i], eq))
    pk = dd = 0
    for _, e in out: pk = max(pk, e, 1); dd = min(dd, e / pk - 1)
    y = {}
    for d, e in out: y[d[:4]] = e
    ys, p = [], 1
    for k in sorted(y): ys.append((y[k] / p - 1, k)); p = y[k]
    yrs = len(out) / 252
    return "每年 %+.1f%%  最深 %.0f%%  最差一年 %+.0f%%(%s)  换手 %d 次" % ((out[-1][1] ** (1 / yrs) - 1) * 100, dd * 100, min(ys)[0] * 100, min(ys)[1], trades)
if __name__ == "__main__":
    for a, b in (("2005-01-01", "2014-12-31"), ("2015-01-01", END)):
        print("==", a[:4], b[:4])
        for n in (8, 10, 12): print("甲 标普+%d月线 " % n, run("spy", 0, n, a, b), "| 晚一天:", run("spy", 0, n, a, b, 1))
        for sw in (10, 0):
            for n in (3, 6, 12): print("乙 " if sw else "丙 ", "前三行业 看%d月" % n, run("sec", n, sw, a, b), "| 晚一天:", run("sec", n, sw, a, b, 1))

    # 丁（12-30 Lin：标普、纳指都行）：只拿 QQQ，信号看标普的线 / 看它自己的线，两种都跑都报
    D["QQQ"] = load("QQQ"); v = [1.0]
    for i in range(1, len(DAYS)): v.append(v[-1] * fac("QQQ", i, "on", 0) * fac("QQQ", i, "id", 0))
    S, Ds = TR["SPY"], D["SPY"]
    for lab, own in (("看标普的线", False), ("看纳指自己的线", True)):
        D["SPY"], TR["SPY"] = D["QQQ"], v if own else S
        for a, b in (("2005-01-01", "2014-12-31"), ("2015-01-01", END)):
            for n in (8, 10, 12): print("丁 QQQ", lab, a[:4], n, run("spy", 0, n, a, b))
        D["SPY"], TR["SPY"] = Ds, S
