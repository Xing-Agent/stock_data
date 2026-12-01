# -*- coding: utf-8 -*-
"""《894》第 4 件 · 看图复测结算。用法：python3 结算_复测_1201.py <出题目录> <答卷目录1> [答卷目录2 ...]
死规矩（答题前定好，不看成绩改；出场照《807》第 6 条）：
  · 进场：前 20 根里碰到才算成交，判法和 300 题那次一样（做多进场 ≥ 今收 = 突破单，< 今收 = 回踩挂单；跳空按开盘价）。没碰到 = 没成交。
  · 成交以后：
      ① 碰止损就出（开盘跳过止损按开盘价）；成交那一根也查。
      ② 最高价到过「进场 + 1 倍风险」以后，从下一根起止损挪到进场价（保本）。
      ③ 跌破 20 日线走：成交后要先有一根收盘站在 20 日线上方，之后哪一根收盘跌到 20 日线下方，就按那根收盘出。
         （加「先站上」这一条，是因为回踩挂单常常挂在 20 日线下面，不加的话成交当天就被赶出去。）
      ④ 从出题那天往后数满 60 根还没出，按第 60 根收盘出。
    做空全部反过来。同一根先查止损，再查收盘破线。
  · R = 盈亏 ÷ (进场到止损的距离)。不算手续费、滑点、借券费。目标价这次不用（让利润跑）。
三把尺：
  ① 同价位随机尺：每题用模型自己的进场和止损，方向随机（换方向 = 绕今收做镜像），同一套出场，1,000 次。
  ② 同价位全做多：模型说做空的题，换成镜像的做多单。看「判方向」比「强票一律做多」多出多少。
  ③ 机械对照：每题第 251 天开盘进，止损 1.5×ATR14，同一套出场；全做多一版、随机方向 1,000 次一版。"""
import json, os, sys
import numpy as np
D = sys.argv[1]; 钥 = {k["题"]: k for k in json.load(open(os.path.join(D, "钥匙", "钥匙.json"), encoding="utf-8"))}
FILLWIN = 20

def 结一笔(k, 方向, E, S, 市价进=False):
    sgn = 1 if 方向 == "做多" else -1
    if not (sgn * (E - S) > 0): return {"状态": "格式错", "R": None}
    c0 = k["今收"]; fwd = k["后60根"]; closes = list(k["前19收"]) + [c0]   # 用来算 20 日线
    risk = abs(E - S); stop = S; 已进 = False; px = None; 保本 = False; 站上 = False; 挪 = False
    for j, (o, h, l, c) in enumerate(fwd):
        closes.append(c); ma20 = float(np.mean(closes[-20:]))
        if not 已进:
            if j >= FILLWIN: return {"状态": "没成交", "R": 0.0}
            if 市价进: 已进, px = True, o
            elif sgn == 1:
                if E >= c0:
                    if h >= E: 已进, px = True, max(o, E)
                elif l <= E: 已进, px = True, min(o, E)
            else:
                if E <= c0:
                    if l <= E: 已进, px = True, min(o, E)
                elif h >= E: 已进, px = True, max(o, E)
            if not 已进: continue
            开 = px; 进根 = j + 1
        else:
            开 = o
        if 挪: stop = px; 保本 = True; 挪 = False
        碰损 = (l <= stop) if sgn == 1 else (h >= stop)
        if 碰损:
            out = min(开, stop) if sgn == 1 else max(开, stop)
            return {"状态": "保本出" if 保本 else "止损", "R": sgn * (out - px) / risk, "进场根": 进根, "出场根": j + 1}
        if not 保本 and ((h >= px + risk) if sgn == 1 else (l <= px - risk)): 挪 = True
        if 站上 and ((c < ma20) if sgn == 1 else (c > ma20)):
            return {"状态": "破20日线", "R": sgn * (c - px) / risk, "进场根": 进根, "出场根": j + 1}
        if (c > ma20) if sgn == 1 else (c < ma20): 站上 = True
    if not 已进: return {"状态": "没成交", "R": 0.0}
    return {"状态": "到60根", "R": sgn * (fwd[-1][3] - px) / risk, "进场根": 进根, "出场根": len(fwd)}

def 镜像(k, 方向, E, S):
    c0 = k["今收"]; 反 = "做空" if 方向 == "做多" else "做多"
    return 反, 2 * c0 - E, 2 * c0 - S

def 统计(Rs):
    Rs = np.array(Rs, float)
    if not len(Rs): return {}
    sd = Rs.std(ddof=1) if len(Rs) > 1 else np.nan
    return {"笔数": len(Rs), "每笔平均R": round(float(Rs.mean()), 3), "t": round(float(Rs.mean() / (sd / np.sqrt(len(Rs)))), 2) if sd and sd > 0 else None,
            "赚钱笔占比": round(float((Rs > 0).mean()), 3), "合计R": round(float(Rs.sum()), 2), "最好一笔R": round(float(Rs.max()), 2),
            "最差一笔R": round(float(Rs.min()), 2), "去掉最好一笔后每笔R": round(float(np.sort(Rs)[:-1].mean()), 3) if len(Rs) > 1 else None}

if __name__ == "__main__":
    rng = np.random.default_rng(894); qs = sorted(钥); 报 = {}; 逐题 = {}
    # ③ 机械对照
    机多, 机空 = [], []
    for q in qs:
        k = 钥[q]; o1 = k["后60根"][0][0]; a = k["atr14"]
        机多.append(结一笔(k, "做多", o1, o1 - 1.5 * a, 市价进=True)["R"]); 机空.append(结一笔(k, "做空", o1, o1 + 1.5 * a, 市价进=True)["R"])
    机多, 机空 = np.array(机多), np.array(机空)
    rnd = np.where(rng.integers(0, 2, (1000, len(qs))) == 0, 机多, 机空).mean(1)
    傻 = np.array([结一笔(钥[q], "做多", 钥[q]["今收"] - 0.5 * 钥[q]["atr14"], 钥[q]["今收"] - 2 * 钥[q]["atr14"])["R"] for q in qs])
    报["机械对照(每题次日开盘进,1.5ATR止损,同一套出场)"] = {"全做多": 统计(机多), "随机方向1000次每笔R中位": round(float(np.median(rnd)), 3), "95分位": round(float(np.percentile(rnd, 95)), 3)}
    报["傻办法挂回踩(每题今收-0.5ATR挂多,止损今收-2ATR,没成交记0)"] = {"每题平均R": round(float(傻.mean()), 3), "成交": int(sum(1 for q in qs if 结一笔(钥[q], "做多", 钥[q]["今收"] - 0.5 * 钥[q]["atr14"], 钥[q]["今收"] - 2 * 钥[q]["atr14"])["状态"] != "没成交"))}
    for A in sys.argv[2:]:
        名 = os.path.basename(A.rstrip("/")); 行 = []
        for q in qs:
            k = 钥[q]; f = os.path.join(A, f"{q}.json")
            if not os.path.exists(f): 行.append({"题": q, "状态": "缺卷", "R": None}); continue
            try:
                a = json.load(open(f, encoding="utf-8")); d = a["方向"]
                if d == "不做": r = {"状态": "不做", "R": None}; 镜 = None
                else:
                    E, S = float(a["进场"]), float(a["止损"]); r = 结一笔(k, d, E, S)
                    if r["状态"] != "格式错":
                        md, mE, mS = 镜像(k, d, E, S); rr = 结一笔(k, md, mE, mS)
                        r["反方向R"] = rr["R"]; r["反方向状态"] = rr["状态"]
            except Exception as e:
                a = {}; r = {"状态": "格式错", "R": None, "错": repr(e)[:80]}
            行.append({"题": q, **a, **r})
        逐题[名] = 行
        下单 = [x for x in 行 if x.get("R") is not None]; 成交 = [x for x in 下单 if x["状态"] != "没成交"]
        R下 = np.array([x["R"] for x in 下单]); R反 = np.array([x["反方向R"] for x in 下单])
        sims = np.where(rng.integers(0, 2, (1000, len(下单))) == 0, R下, R反).mean(1)
        多 = np.array([x["R"] if x["方向"] == "做多" else x["反方向R"] for x in 下单])
        方向 = [x.get("方向") for x in 行]
        报[名] = {
            "题数": len(行), "不做": 方向.count("不做"), "做多": 方向.count("做多"), "做空": 方向.count("做空"),
            "格式错或缺卷": sum(x["状态"] in ("格式错", "缺卷") for x in 行), "下单": len(下单), "没成交": len(下单) - len(成交),
            "成交的单子": 统计([x["R"] for x in 成交]),
            "按下单算(没成交记0)每笔R": round(float(R下.mean()), 3) if len(R下) else None,
            "①同价位随机尺(按下单算)": {"中位": round(float(np.median(sims)), 3), "95分位": round(float(np.percentile(sims, 95)), 3),
                                  "排第几分位": round(float((sims < R下.mean()).mean() * 100), 1)},
            "②同价位全做多(按下单算)每笔R": round(float(多.mean()), 3),
            "出场分布": {s: sum(x["状态"] == s for x in 成交) for s in ("止损", "保本出", "破20日线", "到60根")},
            "每题都算(不做和没成交记0)": (lambda m: {"模型每题R": round(float(m.mean()), 3),
                "减机械全做多": round(float((m - 机多).mean()), 3), "t": round(float((m - 机多).mean() / ((m - 机多).std(ddof=1) / np.sqrt(len(m)))), 2),
                "减傻办法挂回踩": round(float((m - 傻).mean()), 3), "t2": round(float((m - 傻).mean() / ((m - 傻).std(ddof=1) / np.sqrt(len(m)))), 2)})(
                np.array([x["R"] if x.get("R") is not None else 0.0 for x in 行])),
            "做多成交": 统计([x["R"] for x in 成交 if x["方向"] == "做多"]), "做空成交": 统计([x["R"] for x in 成交 if x["方向"] == "做空"]),
        }
    out = os.path.join(D, "结算"); os.makedirs(out, exist_ok=True)
    json.dump(逐题, open(os.path.join(out, "逐题.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    json.dump(报, open(os.path.join(out, "汇总.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(报, ensure_ascii=False, indent=1))
