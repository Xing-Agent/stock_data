"""本地试 key_levels.py。只读到 2021-12-31（封存期不读）。"""
import csv, json, sys, importlib.util, random, copy
spec = importlib.util.spec_from_file_location("kl", "key_levels.py"); kl = importlib.util.module_from_spec(spec); spec.loader.exec_module(kl)
rows = [r for r in csv.DictReader(open(sys.argv[1], encoding="utf-8-sig")) if "2019-01-01" <= r["date"] <= "2021-12-31"]
bars = [{"date": r["date"], "open": float(r["open"]), "high": float(r["high"]), "low": float(r["low"]), "close": float(r["close"]), "volume": float(r["volume"])} for r in rows]
data = {"market": {"bars": bars, "actions": []}}
for asof in sys.argv[2:]:
    o = kl.main(copy.deepcopy(data), {"as_of": asof})
    # 同一份数据：打乱输入顺序再算一次、原样再算一次，三次必须一模一样
    sh = copy.deepcopy(data); random.shuffle(sh["market"]["bars"])
    assert kl.main(sh, {"as_of": asof}) == o == kl.main(copy.deepcopy(data), {"as_of": asof}), "不稳定"
    print(json.dumps(o, ensure_ascii=False, indent=1))
# 拆股：造一个 1 拆 10，结果里的价位应该和不拆的一样（除以 10）
sp = copy.deepcopy(data)
for b in sp["market"]["bars"]:
    if b["date"] < "2021-06-01":
        for k in ("open", "high", "low", "close"): b[k] *= 10
        b["volume"] /= 10
sp["market"]["actions"] = [{"action_type": "split", "effective_date": "2021-06-01", "split_coefficient": 10}]
a, b = kl.main(copy.deepcopy(data), {"as_of": "2021-10-01"}), kl.main(sp, {"as_of": "2021-10-01"})
assert a["计划"] == b["计划"] and a["箱体"] == b["箱体"], "拆股没调好"
# 5 分钟线：用日线造假的 5 分钟线（每天 78 根），只验能合成、能出结果、结果稳定
m5 = []
for d in bars[-200:]:
    for q in range(78):
        f = q / 77
        px = d["open"] + (d["close"] - d["open"]) * f
        m5.append({"date": f'{d["date"]} {9 + (30 + 5 * q) // 60:02d}:{(30 + 5 * q) % 60:02d}', "open": px, "high": max(px, d["high"] if q == 30 else px), "low": min(px, d["low"] if q == 50 else px), "close": px, "volume": d["volume"] / 78})
di = copy.deepcopy(data); di["intraday"] = {"bars": m5}
o1 = kl.main(copy.deepcopy(di), {"as_of": "2021-10-01"}); assert o1 == kl.main(copy.deepcopy(di), {"as_of": "2021-10-01"})
print("4小时路:", o1["结构用的周期"], o1["结构周期最后一根"], list(o1["计划"].values())[0].get("等待区"))
print("全部通过")
