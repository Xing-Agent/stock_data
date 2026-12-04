"""把脚本在几个时间点挑的那一段、等待区、止损、目标打成一张表，给 Lin 看挑得对不对。只读到 2021-12-31。"""
import csv, sys, copy, importlib.util
spec = importlib.util.spec_from_file_location("kl", "key_levels.py"); kl = importlib.util.module_from_spec(spec); spec.loader.exec_module(kl)
rows = [r for r in csv.DictReader(open(sys.argv[1], encoding="utf-8-sig")) if "2018-01-01" <= r["date"] <= "2021-12-31"]
bars = [{"date": r["date"], **{k: float(r[k]) for k in ("open", "high", "low", "close", "volume")}} for r in rows]
print("| 假设今天是 | 收盘 | 日线行情 | 主做 | 用的那一段（起点 → 终点） | 已回撤 | 强弱 | 等待区 | 暂定止损 | 第一目标 | 状态 |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for d in sys.argv[2:]:
    o = kl.main({"market": {"bars": copy.deepcopy(bars), "actions": []}}, {"as_of": d})
    side = {"做多": "long", "做空": "short"}.get(o["主做"])
    for s in ([side] if side else ["long", "short"]):
        p = o["计划"][s]
        if "error" in p:
            print(f'| {d} | {o["最新收盘"]} | {o["日线行情"]} | {o["主做"]} | {p["error"]} | | | | | | |'); continue
        a, b = p["用的这一段"]["起点"], p["用的这一段"]["终点"]
        z = p["等待区"]
        print(f'| {d} | {o["最新收盘"]} | {o["日线行情"]} | {"多" if s=="long" else "空"} | {a["日期"]} {a["价位"]} → {b["日期"]} {b["价位"]} | {p["已经回撤到"]:.0%} | {p["这一段走得强不强"]}，从 {p["从哪一档起等"]} 起 | {z["近的一头"]} ~ {z["远的一头（0.618，底线）"]} | {p["暂定止损"]} | {p["第一目标（这一段的终点）"]} | {p["这一段的状态"][:14]} |')
