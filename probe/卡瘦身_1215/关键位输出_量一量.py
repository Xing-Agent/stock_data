# -*- coding: utf-8 -*-
"""跑批-6（主-策略 12-15 10:15 第 4 件 ②）：量 key_levels.py 每次输出里每一项多少字、哪类问题用得上，给「输出只留用得上的那几项」出方案。
不改 skills_v2/，只读。数据只用到 2021-12-31（5 分钟线 2021 年才有，所以几个例子都放在 2021 年里）。
用法：python3 关键位输出_量一量.py  → 写 关键位输出_字数表.md
"""
import csv, gzip, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(R, "skills_v2", "xing-ta-master", "scripts"))
import key_levels as K


def daily(sym):
    p = os.path.join(R, "market_ext_1105", sym, "daily.json.gz")
    if os.path.exists(p):
        d = sorted([r for r in json.load(gzip.open(p, "rt"))["data"] if r.get("close")], key=lambda r: r["date"])
        return ([{"date": r["date"][:10], "open": float(r["open"]), "high": float(r["high"]), "low": float(r["low"]), "close": float(r["close"]), "volume": float(r["volume"])} for r in d],
                [{"action_type": "split", "effective_date": r["date"][:10], "split_coefficient": float(r["split_coefficient"])} for r in d if float(r.get("split_coefficient") or 1) != 1])
    rows = list(csv.DictReader(open(os.path.join(R, "market_ext_1105", "指数ETF长历史_1120", "%s_日线.csv" % sym))))
    return [{"date": r["date"], "open": float(r["open_adj"]), "high": float(r["high_adj"]), "low": float(r["low_adj"]), "close": float(r["close_adj"]), "volume": float(r["volume"])} for r in rows], []


def m5(sym):
    for p in (os.path.join(R, sym, "5min.json"), os.path.join(R, "pilot_50", sym, "5min.json")):
        if os.path.exists(p):
            return [{"date": b["time"].replace("T", " ")[:19], "open": b["open"], "high": b["high"], "low": b["low"], "close": b["close"], "volume": b["volume"]} for b in json.load(open(p))["data"]]
    return []


def call(sym, asof, extra=None):
    dd, acts = daily(sym)
    data = {"market": {"bars": [b for b in dd if b["date"] <= asof], "actions": acts}, "intraday": {"bars": [b for b in m5(sym) if b["date"][:10] <= asof]}}
    return K.main(data, dict({"symbol": sym, "as_of": asof}, **(extra or {})))


def L(x):
    return len(json.dumps(x, ensure_ascii=False))


def strip_en(x):
    if isinstance(x, dict):
        return {k: strip_en(v) for k, v in x.items() if k != "English"}
    if isinstance(x, list):
        return [strip_en(v) for v in x]
    return x


def english(x):
    """输出里所有 English 字段加起来多少字。"""
    if isinstance(x, dict):
        return sum((L(v) + len("English") + 4) if k == "English" else english(v) for k, v in x.items())
    if isinstance(x, list):
        return sum(english(v) for v in x)
    return 0


# 每一项归哪一块、哪类问题用得上（A 能不能买 / 做多；B 能不能空；C 拿着多单问止损；D 只问价格涨跌；E 问支撑压力在哪）
def 分块(k):
    if k.startswith("现价这一句"): return "现价那一句", "ABCDE"
    if k in ("数据到", "结构用的周期", "结构周期最后一根", "最新收盘", "ATR14"): return "现价、ATR 等几个数", "ABCDE"
    if k.startswith("涨跌"): return "涨跌（1 天 / 5 天 / 20 天 / 60 天 / 离一年高低）", "D"
    if k in ("日线行情", "主做"): return "日线方向、主做哪边", "ABCE"
    if k == "箱体": return "箱体（上下沿、三分线）", "E"
    if k.startswith("上方阻力") or k.startswith("下方支撑"): return "上方阻力、下方支撑列表", "CE"
    if k.startswith("大周期体检"): return "大周期体检（周线、日线两句）", "AB"
    if k.startswith("回答照这个顺序写"): return "「回答照这个顺序写」（固定的写法说明）", "AB"
    if k.startswith("下跌行情里用户问"): return "下跌行情里问能不能买那一项", "A"
    if k.startswith("用户拿着多单问"): return "拿着多单问止损放哪那一项", "C"
    if k in ("拆股", "复权后仍离谱的单日涨跌", "品种（脚本认的）", "参数", "数据指纹"): return "拆股、参数、数据指纹（查问题用，不写进回答）", ""
    if k.startswith("数据提醒"): return "数据提醒（数据不全时才有）", "ABCDE"
    return "其他：" + k[:20], "ABCDE"


CASES = [("NVDA", "2021-11-22", "上涨中"), ("GOOG", "2021-06-30", "上涨中"), ("IWM", "2021-08-20", "横盘"), ("PLTR", "2021-12-20", "下跌中"),
         ("NVDA", "2021-03-08", "回调中"), ("PLTR", "2021-05-12", "下跌后")]
简 = {"A": "买", "B": "空", "C": "拿着问止损", "D": "问价格涨跌", "E": "问支撑压力"}
QT = {"A": "能不能买 / 做多计划", "B": "能不能空", "C": "拿着多单问止损放哪", "D": "只问现在多少钱、涨跌多少", "E": "问支撑压力在哪"}


def main():
    rows = []; plan_parts = {}; per_q = {q: [] for q in QT}; totals = []; en_tot = []; fixed = []; outs = {}
    for sym, asof, tag in CASES:
        o = call(sym, asof)
        if "error" in o:
            print("跑不出：", sym, asof, o["error"]); continue
        outs[(sym, asof)] = o
        tot = L(o); totals.append(tot); en_tot.append(english(o))
        blocks = {}
        for k, v in o.items():
            if k == "计划":
                for side, pv in v.items():
                    nm = "计划·做多那份" if side == "long" else "计划·做空那份"
                    b = blocks.setdefault(nm, [0, "A" if side == "long" else "B", 0]); b[0] += L(pv) + len(side) + 4; b[2] += L(strip_en(pv)) + len(side) + 4
                    for sk, sv in (pv.items() if isinstance(pv, dict) else []):
                        part = ("写进回答的整句（中文）" if (isinstance(sv, dict) and ("中文" in sv)) or sk.startswith("照这六行排") else
                                "先看这一句（固定说明）" if sk == "先看这一句" else "数字和档位（算数那部分）")
                        plan_parts.setdefault((side, part), []).append(L(strip_en(sv)) + len(sk) + 4)
                        if isinstance(sv, dict) and "English" in sv:
                            plan_parts.setdefault((side, "英文那一份"), []).append(L(sv["English"]) + 11)
                continue
            nm, q = 分块(k)
            b = blocks.setdefault(nm, [0, q, 0]); b[0] += L(v) + len(k) + 4; b[2] += L(strip_en(v)) + len(k) + 4
        # 固定不变的说明（每次都一样，可以写进卡里一次）
        fx = 0
        for k, v in o.items():
            if k.startswith("回答照这个顺序写"): fx += L(v) + len(k)
        for pv in (o.get("计划") or {}).values():
            if isinstance(pv, dict) and "先看这一句" in pv: fx += L(pv["先看这一句"]) + 6
        dt = [v for k, v in o.items() if k.startswith("下跌行情里用户问")]
        if dt and "怎么写" in dt[0]: fx += L(dt[0]["怎么写"]) + 4
        fixed.append(fx)
        rows.append((sym, asof, tag, tot, blocks))
        for q in QT:
            need = sum(c for nm, (c, qq, z) in blocks.items() if q in qq)
            need_zh = sum(z for nm, (c, qq, z) in blocks.items() if q in qq)
            per_q[q].append((need, tot, need_zh))
    # 汇总表：每一块平均多少字
    names = []
    for _, _, _, _, b in rows:
        for nm in b:
            if nm not in names: names.append(nm)
    md = ["# key_levels.py 每次输出的字数，和哪类问题用得上（跑批-6 · 12-15）\n",
          "**一句话：每次输出平均 %s 字（%s 到 %s）。按问题类型只留用得上的那几项，可以少一半到九成；再去掉英文那一份，又少三到四成。**\n" % (
              "{:,}".format(round(sum(totals) / len(totals))), "{:,}".format(min(totals)), "{:,}".format(max(totals))),
          "例子：%s。默认参数（side 自动），都带 5 分钟线，数据只到 2021 年（5 分钟线 2021 年才有）。字数 = 输出转成文字以后的长度（中文一个字算 1）。\n" % "、".join("%s %s（%s）" % (s, a, t) for s, a, t, _, _ in rows),
          "## 一、每一块多少字\n", "| 哪一块 | " + " | ".join("%s %s" % (s, a[5:]) for s, a, _, _, _ in rows) + " | 平均 | 哪类问题用得上 |", "|---|" + "---|" * (len(rows) + 2)]
    for nm in names:
        vals = [b.get(nm, [0, ""])[0] for _, _, _, _, b in rows]
        q = next(b[nm][1] for _, _, _, _, b in rows if nm in b)
        md.append("| %s | %s | %s | %s |" % (nm, " | ".join("{:,}".format(v) if v else "—" for v in vals), "{:,}".format(round(sum(vals) / len(vals))),
                                            ("五类都用" if q == "ABCDE" else "、".join(简[c] for c in q)) if q else "都用不上"))
    md.append("| **合计** | %s | **%s** | |" % (" | ".join("{:,}".format(t) for _, _, _, t, _ in rows), "{:,}".format(round(sum(totals) / len(totals)))))
    md.append("| 其中英文那一份（English 字段） | %s | %s | 用户用英文问时才要 |" % (" | ".join("{:,}".format(e) for e in en_tot), "{:,}".format(round(sum(en_tot) / len(en_tot)))))
    md.append("| 其中每次都一样的写法说明（「回答照这个顺序写」「先看这一句」「怎么写」） | %s | %s | 写进卡里一次就够 |" % (" | ".join("{:,}".format(f) for f in fixed), "{:,}".format(round(sum(fixed) / len(fixed)))))
    md.append("\n## 二、按问题类型，只留用得上的那几项能少多少\n")
    md.append("| 问题类型 | 现在平均读多少字 | 只留用得上的 | 再去掉英文 | 少了 |")
    md.append("|---|---|---|---|---|")
    for q, name in QT.items():
        n = len(per_q[q]); tot = sum(t for _, t, _ in per_q[q]) / n; need = sum(x for x, _, _ in per_q[q]) / n; zh = sum(z for _, _, z in per_q[q]) / n
        md.append("| %s | %s | %s | %s | %.0f%% |" % (name, "{:,}".format(round(tot)), "{:,}".format(round(need)), "{:,}".format(round(zh)), (1 - zh / tot) * 100))
    md.append("\n「能不能买」把做多计划和下跌行情那一项都算上了（两样只会用一样），是往多里算的。\n")
    md.append("## 三、计划那一份里面：整句、数字、英文各多少（%d 个例子平均）\n" % len(rows))
    md.append("| 计划 | 写进回答的整句（中文） | 数字和档位（算数那部分） | 英文那一份 | 先看这一句（固定说明） |")
    md.append("|---|---|---|---|---|")
    for side, nm in (("long", "做多那份"), ("short", "做空那份")):
        cells = []
        for part in ("写进回答的整句（中文）", "数字和档位（算数那部分）", "英文那一份", "先看这一句（固定说明）"):
            v = plan_parts.get((side, part), [])
            cells.append("{:,}".format(round(sum(v) / len(rows))) if v else "—")
        md.append("| %s | %s |" % (nm, " | ".join(cells)))
    open(os.path.join(HERE, "关键位输出_字数表.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))
    return outs


if __name__ == "__main__":
    main()
