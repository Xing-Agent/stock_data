# -*- coding: utf-8 -*-
"""跑批-6 自测：假数据 30 组、连跑 3 遍逐字相同、3 只真票（只读到 2021-12-31）打印。用法：python3 自测_backtest_core.py"""
import sys, os, json, gzip, random, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import backtest_core as B
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

def load(sym, asof="2021-12-31"):
    for root in ("market_ext_1105", "exam_1042", "exam_pre2016_1107"):
        for fn in ("daily.json.gz", "daily.json"):
            p = os.path.join(ROOT, root, sym, fn)
            if os.path.exists(p):
                op = gzip.open if p.endswith("gz") else open
                d = sorted([r for r in json.load(op(p, "rt"))["data"] if r.get("close")], key=lambda r: r["date"])
                acts = [{"action_type": "split", "effective_date": r["date"][:10], "split_coefficient": float(r["split_coefficient"])}
                        for r in d if float(r.get("split_coefficient") or 1) != 1 and r["date"][:10] <= asof]
                bars = [{"date": r["date"][:10], "open": r["open"], "high": r["high"], "low": r["low"], "close": r["close"], "volume": r["volume"]} for r in d if r["date"][:10] <= asof]
                return bars, acts

def down3(bars):   # 测试用的进场信号：连跌 3 天（收盘一天比一天低）
    c = [b["close"] for b in bars]
    return [b["date"][:10] for i, b in enumerate(bars) if i >= 3 and c[i] < c[i-1] < c[i-2] < c[i-3]]

def cross50(bars):  # 收盘上穿 50 日线
    c = [b["close"] for b in bars]; out = []
    for i in range(51, len(c)):
        m, m1 = sum(c[i-49:i+1]) / 50, sum(c[i-50:i]) / 50
        if c[i] > m and c[i-1] <= m1: out.append(bars[i]["date"][:10])
    return out

if __name__ == "__main__":
    bad = 0
    for s in range(30):
        rnd = random.Random(s); px = 20 + rnd.random() * 200; bars = []; d0 = datetime.date(2015, 1, 1)
        for i in range(400 + s * 20):
            o = px * (1 + rnd.gauss(0, 0.01)); c = o * (1 + rnd.gauss(0.0003, 0.02))
            bars.append({"date": str(d0 + datetime.timedelta(days=i)), "open": o, "high": max(o, c) * 1.01, "low": min(o, c) * 0.99, "close": c, "volume": 1e6}); px = c
        for prm in ({"signals": down3(bars), "hold_days": 5}, {"signals": cross50(bars), "stop_pct": 8, "target_pct": 15, "max_days": 30},
                    {"signals": down3(bars), "stop_atr": 2, "exit_below_ma": 20, "allow_overlap": True}, {"signals": []}, {"signals": down3(bars)[:3]}):
            r = B.main({"market": {"bars": bars}}, prm)
            z = r.get("中文", "")
            if ("error" in r and prm["signals"]) or "None" in z or "nan" in z: bad += 1; print("BAD", s, prm.keys(), r.get("error"), r.get("原因"), z[:150])
    print("假数据 30 组 × 5 种参数：出问题", bad)
    out = ["# 跑批-6 · backtest_core.py 自测打印（真票只读到 2021-12-31）\n"]
    same = True
    for sym, prm, title in (("AAPL", {"start": "2015-01-01", "hold_days": 5}, "连跌 3 天买，拿 5 天"),
                            ("XOM", {"start": "2012-01-01", "stop_pct": 8, "target_pct": 15, "max_days": 40}, "收盘上穿 50 日线买；跌 8% 止损、涨 15% 止盈、最多拿 40 天"),
                            ("NVDA", {"start": "2017-01-01", "stop_atr": 2, "exit_below_ma": 20}, "连跌 3 天买；跌 2 个 ATR 止损、收盘跌破 20 日线第二天卖"),
                            ("NVDA", {"start": "2017-01-01", "stop_atr": 2, "exit_below_ma": 20, "allow_overlap": True}, "同上，允许同时拿几笔")):
        bars, acts = load(sym)
        sig = cross50 if "上穿" in title else down3
        prm = dict(prm, signals=sig(B.K.adjust_for_splits(bars, acts)[0]))
        rs = [json.dumps(B.main({"market": {"bars": bars, "actions": acts}}, prm), ensure_ascii=False, sort_keys=True) for _ in range(3)]
        same &= rs[0] == rs[1] == rs[2]
        r = json.loads(rs[0])
        out.append("## %s · %s\n\n%s\n\n逐笔（最近 5 笔）：`%s`\n" % (sym, title, r.get("中文") or r, json.dumps(r["算出来的"]["逐笔_最近30笔"][-5:], ensure_ascii=False)))
    # 12-14 第二版加的：照原著卖、参数名写错要报错、规则名用中文、不到 20 笔不做随机对照
    for sym, prm, title in (("KO", {"rule": "海龟"}, "海龟（20 日突破），卖法照原著，默认最近 10 年"),
                            ("NVDA", {"rule": "康纳斯"}, "康纳斯两日 RSI，卖法照原著"),
                            ("AAPL", {"rule": "海龟汤"}, "海龟汤（原著卖法算不了的那种）"),
                            ("KO", {"rule": "down_streak", "n": 3, "hold": 5}, "参数名写错（hold）"),
                            ("KO", {"rule": "乱写的规则"}, "规则名写错")):
        bars, acts = load(sym)
        rs = [json.dumps(B.main({"market": {"bars": bars, "actions": acts}}, prm), ensure_ascii=False, sort_keys=True) for _ in range(3)]
        same &= rs[0] == rs[1] == rs[2]
        r = json.loads(rs[0])
        out.append("## %s · %s · 参数 `%s`\n\n%s\n" % (sym, title, json.dumps(prm, ensure_ascii=False), r.get("中文") or ("报错：" + r.get("error", ""))))
    print("同一组连跑 3 遍逐字相同：", same)
    open(os.path.join(HERE, "自测打印_backtest_core_1214.md"), "w", encoding="utf-8").write("\n".join(out))
