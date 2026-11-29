# -*- coding: utf-8 -*-
"""《855》看图盲测 · 结算补两样（不改 结算_1129.py 的死规矩，只加报告项）。用法：python3 结算加尺_1129.py <出题目录> <组目录...>
① 同价位随机尺：每笔成交的单子，方向随机翻（以今天收盘为镜面把进场、止损、目标翻到另一边，距离不变），同一套结算，1,000 次。
   → 两边只差「方向看没看对」，进场方式、止损宽窄、目标远近都一样。
② 一致性：同一题的 r1 / r2 / r3 三份答卷，方向三次一样的占比；进场价三次相差在 1×ATR 以内的占比。
③ 带卡减不带卡：两组都在同一题成交的，逐题 R 之差的平均和 t。"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = [sys.argv[0], sys.argv[1]] + sys.argv[2:]
D, 组 = sys.argv[1], sys.argv[2:]
import 结算_1129 as S
def 读(A):
    out = {}
    for q in S.钥:
        f = os.path.join(A, f"{q}.json")
        if os.path.exists(f):
            try: out[q] = json.load(open(f, encoding="utf-8"))
            except Exception: pass
    return out
def 翻(q, a):
    c = S.钥[q]["今收"]; m = lambda x: 2 * c - float(x)
    return {"方向": "做空" if a["方向"] == "做多" else "做多", "进场": m(a["进场"]), "止损": m(a["止损"]), "目标": m(a["目标"])}
def R(q, a):
    if a.get("方向") not in ("做多", "做空"): return None
    r = S.结(q, a["方向"], float(a["进场"]), float(a["止损"]), float(a["目标"]))
    return r["R"] if r["状态"] in ("目标", "止损", "到期") else ("没成交" if r["状态"] == "没成交" else None)
报 = {}; 各组R = {}
for A in 组:
    名 = os.path.basename(A.rstrip("/")); ans = 读(A); rng = np.random.default_rng(855)
    原, 翻R = {}, {}
    for q, a in ans.items():
        r0 = R(q, a)
        if isinstance(r0, float):
            原[q] = r0; r1 = R(q, 翻(q, a)); 翻R[q] = r1 if isinstance(r1, float) else 0.0
    各组R[名] = 原
    for 半, 筛 in (("全部", lambda q: True), ("原样", lambda q: not S.钥[q]["颠倒"]), ("颠倒", lambda q: S.钥[q]["颠倒"])):
        qs = [q for q in 原 if 筛(q)]
        if not qs: continue
        a0 = np.array([原[q] for q in qs]); a1 = np.array([翻R[q] for q in qs])
        pick = rng.integers(0, 2, size=(1000, len(qs)))
        rnd = np.where(pick == 0, a0, a1).mean(1)
        报.setdefault(名, {})[半] = {"成交笔数": len(qs), "每笔平均R": round(float(a0.mean()), 3),
            "方向全翻过来的每笔平均R": round(float(a1.mean()), 3),
            "同价位随机尺·中位": round(float(np.median(rnd)), 3), "95分位": round(float(np.percentile(rnd, 95)), 3),
            "排在第几分位": round(float((rnd < a0.mean()).mean() * 100), 1)}
# ③ 带卡减不带卡
ks = [n for n in 各组R if "不带卡" not in n and "带卡" in n and "_r" not in n]; ns = [n for n in 各组R if "不带卡" in n and "_r" not in n]
if ks and ns:
    a, b = 各组R[ks[0]], 各组R[ns[0]]; common = [q for q in a if q in b]
    if len(common) > 2:
        d = np.array([a[q] - b[q] for q in common])
        报["带卡减不带卡(两边都成交的同一题)"] = {"题数": len(common), "平均差R": round(float(d.mean()), 3), "t": round(float(d.mean() / (d.std(ddof=1) / np.sqrt(len(d)))), 2)}
# ② 一致性
for g in ("带卡", "不带卡"):
    base = [A for A in 组 if os.path.basename(A.rstrip("/")) == f"答_{g}"]
    if not base: continue
    r1 = 读(base[0]); r2 = 读(base[0] + "_r2"); r3 = 读(base[0] + "_r3")
    qs = [q for q in r1 if q in r2 and q in r3]
    if not qs: continue
    同向 = [len({r1[q]["方向"], r2[q]["方向"], r3[q]["方向"]}) == 1 for q in qs]
    近 = []
    for q in qs:
        xs = [x.get("进场") for x in (r1[q], r2[q], r3[q])]
        if all(isinstance(v, (int, float)) for v in xs) and len({r1[q]["方向"], r2[q]["方向"], r3[q]["方向"]}) == 1:
            近.append((max(xs) - min(xs)) <= S.钥[q]["atr14"])
    报[f"一致性_{g}"] = {"题数": len(qs), "三次方向一样": f"{sum(同向)}/{len(qs)}", "方向一样且进场价差在1个ATR内": f"{sum(近)}/{len(qs)}"}
os.makedirs(os.path.join(D, "结算"), exist_ok=True)
json.dump(报, open(os.path.join(D, "结算", "加尺汇总.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(报, ensure_ascii=False, indent=1))
