# -*- coding: utf-8 -*-
"""34 条：旧池 / 新池并排出表。两块：
  甲、引擎原样（不挂件、引擎自己的仓位）：每年赚、最深亏损、利润因子、赚钱笔占比、笔数、同样仓位的标普、随机进场 5 次中位
  乙、《540》口径（每笔 1R = 1%、最多 8 只、没保本风险合计 ≤ 3R）：每年赚、最深亏损、四道检查
四道检查过 = 每年赚 > 0，且 去掉最好 2% 的票、抽一半 25% 分位、去掉期末浮盈、八折甲 四个都 > 0。"""
import io, json, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
from 跑手册全套_两个池_1129 import 三十四条
抽 = int(sys.argv[1]) if len(sys.argv) > 1 else 300
目录 = {"旧": os.path.join(ROOT, "probe/成绩单_1122/out_手册_修"), "新": os.path.join(HERE, "out_新")}
rows = []
for nm in 三十四条:
    r = {"策略": nm}
    for 池, d in 目录.items():
        f_ = os.path.join(d, f"成绩单_二_{nm}.json")
        if not os.path.exists(f_): f_ = os.path.join(HERE, "out_旧", f"成绩单_二_{nm}.json")     # 技-6-行业：out_手册_修 里没有，用本目录同环境重跑的
        j = json.load(io.open(f_, encoding="utf-8"))["结果"]
        s = j["策略"]; b = j["同样仓位的标普"]; rnd = j.get("随机进场_5次中位", {})
        r.update({f"{池}_每年赚": s["每年赚pct"], f"{池}_最深亏损": s["最深亏损pct"], f"{池}_利润因子": s["利润因子"], f"{池}_赚钱笔pct": s["赚钱的笔pct"],
                  f"{池}_笔数": s["笔数"], f"{池}_同样仓位标普_每年赚": b["每年赚pct"], f"{池}_随机进场_每年赚": rnd.get("每年赚pct")})
    rows.append(r)
A = pd.DataFrame(rows)
for k in ("每年赚", "最深亏损", "利润因子"):
    A[f"变化_{k}"] = (A[f"新_{k}"] - A[f"旧_{k}"]).round(2)
A["每年赚_正负变了"] = np.sign(A["新_每年赚"]) != np.sign(A["旧_每年赚"])
A["比随机进场好_旧"] = A["旧_每年赚"] > A["旧_随机进场_每年赚"]; A["比随机进场好_新"] = A["新_每年赚"] > A["新_随机进场_每年赚"]
A.to_csv(os.path.join(HERE, "out_四道检查", "34条_引擎原样_新旧.csv"), index=False, encoding="utf-8-sig")

B = []
for 池 in ("旧", "新", "新去疑似拆股"):
    f = os.path.join(HERE, "out_四道检查", f"总风险和四道检查_{池}_抽{抽}.csv")
    if os.path.exists(f):
        d = pd.read_csv(f); B.append(d[d["总风险上限"] == "3R"])
if len(B) == 3:
    o, n, q = B
    c25 = f"抽一半{抽}次_每年赚_25"
    def 四道(d):
        return pd.DataFrame({"策略": d.策略, "每年赚": d.每年赚, "最深亏损": d.最深亏损, "去掉最好2pct": d["去掉最好2pct的票_每年赚"], "抽一半25分位": d[c25],
                             "去掉期末浮盈": d["不含浮盈_每年赚"], "八折甲": d["八折甲_每年赚"], "在场资金pct": d["平均在场资金pct"], "笔数": d.笔数, "利润因子": d.利润因子,
                             "四道都过": (d.每年赚 > 0) & (d["去掉最好2pct的票_每年赚"] > 0) & (d[c25] > 0) & (d["不含浮盈_每年赚"] > 0) & (d["八折甲_每年赚"] > 0)}).set_index("策略")
    O, N, Q = 四道(o), 四道(n), 四道(q)
    C = O.add_prefix("旧_").join(N.add_prefix("新_"), how="outer").join(Q.add_prefix("新去疑似拆股_"), how="outer").reindex(三十四条)
    C["过没过变了"] = C["旧_四道都过"] != C["新_四道都过"]
    C["每年赚_正负变了"] = np.sign(C["旧_每年赚"]) != np.sign(C["新_每年赚"])
    C.to_csv(os.path.join(HERE, "out_四道检查", "34条_3R和四道检查_新旧.csv"), encoding="utf-8-sig")
    print("四道都过 旧", list(C.index[C["旧_四道都过"] == True]), "新", list(C.index[C["新_四道都过"] == True]), "新去疑似", list(C.index[C["新去疑似拆股_四道都过"] == True]))
    print("3R 每年赚变好", int((C.新_每年赚 > C.旧_每年赚).sum()), "最深变浅", int((C.新_最深亏损 > C.旧_最深亏损).sum()), "正负变了", int(C.每年赚_正负变了.sum()),
          "| 去疑似: 每年赚变好", int((C.新去疑似拆股_每年赚 > C.旧_每年赚).sum()), "中位", C.新去疑似拆股_每年赚.median())
    print("3R 每年赚 中位 旧/新", C["旧_每年赚"].median(), C["新_每年赚"].median(), "最深 中位", C["旧_最深亏损"].median(), C["新_最深亏损"].median())
print(A[["策略", "旧_每年赚", "新_每年赚", "旧_最深亏损", "新_最深亏损", "旧_利润因子", "新_利润因子", "旧_随机进场_每年赚", "新_随机进场_每年赚", "每年赚_正负变了"]].to_string(index=False))
print("引擎原样：每年赚变好", int((A.变化_每年赚 > 0).sum()), "/ 34；中位变化", A.变化_每年赚.median(), "；最深变浅", int((A.变化_最深亏损 > 0).sum()), "；正负变了", int(A.每年赚_正负变了.sum()))
