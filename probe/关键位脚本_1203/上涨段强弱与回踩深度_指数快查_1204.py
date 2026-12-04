"""快查（只有 4 只指数 ETF，样本小，只当参考；大样本等丁《962》）：上涨段越强，之后的回踩是不是越浅。只读到 2021-12-31。"""
import csv, importlib.util, statistics as st
spec = importlib.util.spec_from_file_location("kl", "key_levels.py"); kl = importlib.util.module_from_spec(spec); spec.loader.exec_module(kl)
rows_all = []
for sym in ("QQQ", "SPY", "IWM", "RSP"):
    rows = [r for r in csv.DictReader(open(f"../../market_ext_1105/指数ETF长历史_1120/{sym}_日线.csv", encoding="utf-8-sig")) if r["date"] <= "2021-12-31"]
    bars = [{"date": r["date"], **{k: float(r[k]) for k in ("open", "high", "low", "close", "volume")}} for r in rows]
    c = [b["close"] for b in bars]
    # ATR 用滚动的：每个拐点处用当时的 ATR14
    def atr_at(i): return kl.atr(bars[max(0, i - 30):i + 1])
    hs, ls = kl.swings(bars, 5)
    pts = sorted([(i, "H", bars[i]["high"]) for i in hs] + [(i, "L", bars[i]["low"]) for i in ls])
    piv = []
    for i, t, v in pts:
        if not piv: piv.append((i, t, v)); continue
        pi, pt, pv = piv[-1]
        if t == pt:
            if (t == "H" and v > pv) or (t == "L" and v < pv): piv[-1] = (i, t, v)
        elif abs(v - pv) >= 3 * atr_at(i): piv.append((i, t, v))
    for a, b, n in zip(piv, piv[1:], piv[2:]):
        if not (a[1] == "L" and b[1] == "H" and n[1] == "L"): continue
        si, ei, sv, ev = a[0], b[0], a[2], b[2]; rng = ev - sv
        if rng <= 0 or ei - si < 10: continue
        # 尺子1：上涨途中最大的一次回撤 ÷ 当时已有的涨幅
        run, worst = sv, 0.0
        for q in range(si, ei + 1):
            run = max(run, bars[q]["high"])
            if run - sv > 0.3 * rng: worst = max(worst, (run - bars[q]["low"]) / (run - sv))
        # 尺子2：涨幅是几倍 ATR；尺子3：收盘在 20 日线上方的天数占比
        up20 = [c[q] > kl.sma(c, 20, q) for q in range(si, ei + 1) if kl.sma(c, 20, q)]
        depth = (ev - n[2]) / rng
        rows_all.append({"sym": sym, "end": bars[ei]["date"], "worst": worst, "atrx": rng / atr_at(ei), "up20": sum(up20) / max(1, len(up20)), "depth": depth, "per": "2005前" if bars[ei]["date"] < "2005" else "2005–2014" if bars[ei]["date"] < "2015" else "2015–2021"})
print("一共", len(rows_all), "段上涨（4 只指数 ETF，到 2021 年底）")
def show(key, name, hi_is_strong):
    xs = sorted(r[key] for r in rows_all); a, b = xs[len(xs) // 3], xs[2 * len(xs) // 3]
    print(f"\n尺子：{name}（分界 {a:.2f} / {b:.2f}）")
    print("| 档 | 段数 | 回踩深度中位 | 没到 0.382 | 到过 0.5 | 到过 0.618 | 跌破起点 |"); print("|---|---|---|---|---|---|---|")
    groups = [("低", lambda v: v <= a), ("中", lambda v: a < v <= b), ("高", lambda v: v > b)]
    for g, f in groups:
        d = [r["depth"] for r in rows_all if f(r[key])]
        tag = {"低": "强" if not hi_is_strong else "弱", "中": "中", "高": "强" if hi_is_strong else "弱"}[g]
        print(f"| {g}（{tag}） | {len(d)} | {st.median(d):.2f} | {sum(x < .382 for x in d)/len(d):.0%} | {sum(x >= .5 for x in d)/len(d):.0%} | {sum(x >= .618 for x in d)/len(d):.0%} | {sum(x >= 1 for x in d)/len(d):.0%} |")
show("worst", "上涨途中最大一次回撤 ÷ 当时涨幅（越小越强）", False)
show("up20", "收盘在 20 日线上方的天数占比（越大越强）", True)
show("atrx", "涨幅是几倍 ATR（越大越强）", True)
d = [r["depth"] for r in rows_all]
print(f"\n全部：回踩深度中位 {st.median(d):.2f}；没到 0.382 的 {sum(x<.382 for x in d)/len(d):.0%}；0.382~0.5 的 {sum(.382<=x<.5 for x in d)/len(d):.0%}；0.5~0.618 的 {sum(.5<=x<.618 for x in d)/len(d):.0%}；0.618~0.786 的 {sum(.618<=x<.786 for x in d)/len(d):.0%}；0.786~1 的 {sum(.786<=x<1 for x in d)/len(d):.0%}；跌破起点 {sum(x>=1 for x in d)/len(d):.0%}")
for per in ("2005–2014", "2015–2021"):
    dd = [r for r in rows_all if r["per"] == per]; xs = sorted(r["up20"] for r in rows_all); a, b = xs[len(xs)//3], xs[2*len(xs)//3]
    print(per, "段数", len(dd), "· 20 日线上方占比高的那档 回踩中位", round(st.median([r["depth"] for r in dd if r["up20"] > b] or [0]), 2), "· 低的那档", round(st.median([r["depth"] for r in dd if r["up20"] <= a] or [0]), 2))
