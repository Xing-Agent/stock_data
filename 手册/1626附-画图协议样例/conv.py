"""把小星现在的 chart_plan 转成技术的新画图协议（《1691》定的版本）。
用法：chart_from_plan(chart_plan, dataset="market", crypto=False)；返回 None 表示这次回答不带图。
不写 v（归平台）；basis 只有 intraday、daily_close；「等 1 小时线止跌」写在 description 里。"""
ROLE = dict(entry_zone="entry", entry="entry", stop="stop", protect="stop", exit="stop", target="target",
            reduce="target", cost="cost", strength="reference", breakout="reference")
NAME = dict(entry_zone="等待区", entry="等的价位", stop="止损", target="第一目标", cost="成本", protect="保护线",
            exit="第二道保护线", reduce="先卖一部分", breakout="突破位", strength="站上转强")
TITLE = dict(pullback="等回踩", bounce="逆势单，仓位减半", by_plan="照计划买的", holding="早就拿着",
             none="现在没有合适的位置", breakout="突破")
NOTE = "这次拿到的行情比平时少几天，价位可能略有出入"


def chart_from_plan(cp, dataset="market", crypto=False):
    if not cp or cp.get("kind") == "short":
        return None
    if cp.get("kind") == "none" or not cp.get("plans"):   # 重新算过，说现在别买：清掉旧计划
        return {"dataset": dataset, "kind": "plan", "action": "clear", "note": "重新算过，现在没有合适的买点，原计划结束"}
    out = []

    def add(l, name=None):
        t = l["type"]
        a = {"type": "line", "price": l["price"]}
        if l.get("price_high") and l["price_high"] != l["price"]:
            a = {"type": "zone", "low": l["price"], "high": l["price_high"]}
        a["role"] = ROLE[t]
        if t != "cost":
            a["basis"] = "daily_close" if l.get("basis") == "daily_close" else "intraday"
        a["label"] = name or NAME[t]
        d = l.get("text", "")
        if l.get("basis") == "h1_signal" and "1 小时" not in d:
            d += "，要等 1 小时线止跌"
        if l.get("shares") and not l.get("shares_assumed"):
            d += "，%g %s" % (l["shares"], "枚" if crypto else "股")
        a["description"] = d
        out.append(a)

    for p in cp.get("plans", []):
        for l in p["lines"]:
            add(l, "止损（暂定）" if l["type"] == "stop" and cp["kind"] in ("pullback", "bounce") else None)
    for l in cp.get("watch", []):
        add(l)
    for k, n in (("support", "支撑"), ("resistance", "压力")):
        out += [{"type": "line", "price": x, "role": k, "label": n} for x in cp.get(k, [])]
    c = {"dataset": dataset, "kind": "plan", "title": TITLE[cp["kind"]], "annotations": out}
    if cp.get("short_data"):
        c["note"] = NOTE
    return c
