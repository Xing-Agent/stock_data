# -*- coding: utf-8 -*-
"""《855》看图盲测 · 结算。用法：python3 结算_1129.py <出题目录> <答卷目录1> [答卷目录2 ...]
死规矩（答题前就定好，不看成绩改）：
  · 只看后面 20 根日线（第 251~270 天）。
  · 进场：做多进场价 ≥ 今收 = 突破单（最高价碰到就成交；开盘就跳过去了按开盘价，更差）；进场价 < 今收 = 回踩挂单（最低价碰到就成交；开盘就跳下去了按开盘价，更好）。做空反过来。20 根里没碰到 = 没成交，R 记 0、单独报。
  · 成交以后：碰止损 → 按止损价出（开盘就跳过止损按开盘价，更差）；碰目标 → 按目标价出（跳过目标也只按目标价，保守）；同一根止损和目标都碰到算止损；成交那一根也照这条查。
  · 20 根走完没结果 → 按第 20 根收盘出。R = 盈亏 ÷ (进场价到止损的距离)。不算手续费、滑点、借券费。
  · 价格关系不对（做多不是 止损 < 进场 < 目标，做空反过来）记「格式错」，不算成绩、单独报。
随机对照：每题方向随机，第 251 天开盘进场，止损 1.5×ATR14、目标 3×ATR14（2R），同一套结算，1,000 次。"""
import json, os, sys, glob
import numpy as np
D = sys.argv[1]; 钥 = {k["题"]: k for k in json.load(open(os.path.join(D, "钥匙", "钥匙.json"), encoding="utf-8"))}

def 结一笔(fwd, 方向, E, S, T, 市价进=False):
    sgn = 1 if 方向 == "做多" else -1
    if not (sgn * (E - S) > 0 and sgn * (T - E) > 0): return {"状态": "格式错", "R": None}
    risk = abs(E - S); 已进 = False; px = None
    for j, (o, h, l, c) in enumerate(fwd):
        if not 已进:
            if 市价进: 已进, px = True, o
            elif sgn == 1:
                if E >= 今收[0]:
                    if h >= E: 已进, px = True, max(o, E)
                else:
                    if l <= E: 已进, px = True, min(o, E)
            else:
                if E <= 今收[0]:
                    if l <= E: 已进, px = True, min(o, E)
                else:
                    if h >= E: 已进, px = True, max(o, E)
            if not 已进: continue
            开 = px  # 成交那一根：从成交价开始查
        else:
            开 = o
        碰损 = (l <= S) if sgn == 1 else (h >= S)
        碰标 = (h >= T) if sgn == 1 else (l <= T)
        if 碰损:
            out = min(开, S) if sgn == 1 else max(开, S)
            return {"状态": "止损", "R": sgn * (out - px) / risk, "成交根": None, "出场根": j + 1}
        if 碰标:
            return {"状态": "目标", "R": sgn * (T - px) / risk, "出场根": j + 1}
    if not 已进: return {"状态": "没成交", "R": 0.0}
    return {"状态": "到期", "R": sgn * (fwd[-1][3] - px) / risk, "出场根": 20}

今收 = [None]
def 结(q, 方向, E=None, S=None, T=None, 市价进=False):
    k = 钥[q]; 今收[0] = k["今收"]; fwd = k["后20根"]
    if 方向 == "不做": return {"状态": "不做", "R": None}
    return 结一笔(fwd, 方向, E, S, T, 市价进)

def 随机(n=1000, seed=855):
    rng = np.random.default_rng(seed); qs = sorted(钥); R = np.zeros((n, len(qs)))
    pre = {}
    for q in qs:
        k = 钥[q]; a = k["atr14"]; o1 = k["后20根"][0][0]
        for d in ("做多", "做空"):
            sg = 1 if d == "做多" else -1
            pre[(q, d)] = 结(q, d, o1, o1 - sg * 1.5 * a, o1 + sg * 3 * a, 市价进=True)["R"]
    dirs = rng.integers(0, 2, size=(n, len(qs)))
    for j, q in enumerate(qs):
        R[:, j] = np.where(dirs[:, j] == 0, pre[(q, "做多")], pre[(q, "做空")])
    return qs, R

if __name__ == "__main__":
    qs, RR = 随机()
    qi = {q: j for j, q in enumerate(qs)}
    总 = {}
    for A in sys.argv[2:]:
        名 = os.path.basename(A.rstrip("/")); 行 = []
        for q in qs:
            f = os.path.join(A, f"{q}.json")
            if not os.path.exists(f): 行.append({"题": q, "状态": "缺卷"}); continue
            try:
                a = json.load(open(f, encoding="utf-8"))
                r = 结(q, a["方向"], *(float(a[x]) if a["方向"] != "不做" else None for x in ("进场", "止损", "目标")))
            except Exception as e:
                r = {"状态": "格式错", "R": None, "错": repr(e)[:80]}; a = {}
            行.append({"题": q, "颠倒": 钥[q]["颠倒"], **a, **r})
        总[名] = 行
    def 汇(行, 筛):
        x = [r for r in 行 if 筛(r)]; 出手 = [r for r in x if r.get("R") is not None]
        成交 = [r for r in 出手 if r["状态"] != "没成交"]; Rs = np.array([r["R"] for r in 成交]) if 成交 else np.array([])
        # 随机对照：同一批「成交了的题」上随机方向的平均 R 分布
        if len(成交):
            js = [qi[r["题"]] for r in 成交]; rnd = RR[:, js].mean(1); 分位 = float((rnd < Rs.mean()).mean() * 100)
        else: rnd, 分位 = np.array([np.nan]), None
        return {"题数": len(x), "不做": sum(r["状态"] == "不做" for r in x), "格式错或缺卷": sum(r["状态"] in ("格式错", "缺卷") for r in x),
                "下单": len(出手), "没成交": len(出手) - len(成交), "成交": len(成交),
                "每笔平均R": None if not len(Rs) else round(float(Rs.mean()), 3),
                "赚钱笔占比": None if not len(Rs) else round(float((Rs > 0).mean()), 3),
                "合计R": None if not len(Rs) else round(float(Rs.sum()), 2),
                "最差一笔R": None if not len(Rs) else round(float(Rs.min()), 2),
                "随机同题平均R(中位)": None if not len(Rs) else round(float(np.median(rnd)), 3),
                "随机95分位": None if not len(Rs) else round(float(np.percentile(rnd, 95)), 3),
                "排在随机第几分位": 分位,
                "出场分布": {s: sum(r["状态"] == s for r in 成交) for s in ("目标", "止损", "到期")}}
    报 = {"随机全题(每题都下)": {"每笔平均R中位": round(float(np.median(RR.mean(1))), 3), "95分位": round(float(np.percentile(RR.mean(1), 95)), 3)}}
    for 名, 行 in 总.items():
        报[名] = {"全部": 汇(行, lambda r: True), "原样": 汇(行, lambda r: r.get("颠倒") is False), "颠倒": 汇(行, lambda r: r.get("颠倒") is True)}
    out = os.path.join(D, "结算"); os.makedirs(out, exist_ok=True)
    json.dump(总, open(os.path.join(out, "逐题.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    json.dump(报, open(os.path.join(out, "汇总.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(报, ensure_ascii=False, indent=1))
