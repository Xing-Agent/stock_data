# -*- coding: utf-8 -*-
"""盯-12 第二问：大周期共振的大型突破，逐笔比三种拿法：
原样（1.5R 平一半挪成本）/ 只挪成本（到 1.5R 不卖，只把止损挪到成本）/ 不平不挪（拿到原止损或 120 天）。
「大型突破」（突破那天收完就知道）：
  ① 区间够老：前 300 个交易日（约 60 周）里的最高价，是至少 G 天以前创的（G = 200，相邻档 150 / 250；任务单只说「60 周以上的区间」，没说顶要多老，三档全报），
     而且突破那天收盘高过它 —— 意思是一个顶压了很久，今天才收上去；
  ② 周线向上：收盘在 150 日均线上面、150 日均线比 20 天前高（30 周线用 150 日线近似）；
  ③ 日线向上：收盘在 50 日线上面、50 日线比 10 天前高。
全部单子也跑一遍同样三样，账户也跑（100 万、最多 10 只、每笔 1%）。"""
import os, sys, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import 止盈核心_1212 as Z
C, H, ev = Z.C, Z.H, Z.ev


def 大型(q, G):
    r = ev.iloc[q]; j = int(r.j); t = int(r.t)
    if t < 320: return False
    w = H[t - 300:t, j]
    if np.isfinite(w).sum() < 250: return False
    a = int(np.nanargmax(w)); P = w[a]; 多久 = 300 - a
    c = C[:t + 1, j]
    ma150 = np.nanmean(c[t - 149:t + 1]); ma150b = np.nanmean(c[t - 169:t - 19])
    ma50 = np.nanmean(c[t - 49:t + 1]); ma50b = np.nanmean(c[t - 59:t - 9])
    return bool(多久 >= G and c[t] > P and c[t] > ma150 and ma150 > ma150b and c[t] > ma50 and ma50 > ma50b)


rows = []; 腿 = {"原样": [], "只挪成本": [], "不平不挪": []}
for q in Z.Q:
    a = Z.一笔(q)
    if a is None: continue
    r = ev.iloc[q]
    b = Z.一笔(q, P核=a["E"] + 1.5 * a["risk"], f=0.0)
    c = Z.一笔(q, P核=1e18, f=0.5)
    for nm, x in (("原样", a), ("只挪成本", b), ("不平不挪", c)):
        y = dict(x); y["成交"] = True; 腿[nm].append(y)
    rows.append(dict(q=q, 票=a["票"], 突破日=str(Z.idx[int(r.t)])[:10], 成交日=str(Z.idx[a["k"]])[:10],
                     原样出场=str(Z.idx[a["出日"]])[:10], 不平不挪出场=str(Z.idx[c["出日"]])[:10],
                     大型150=大型(q, 150), 大型200=大型(q, 200), 大型250=大型(q, 250),
                     原样R=a["R"], 只挪成本R=b["R"], 不平不挪R=c["R"], 原样pct=a["pct"], 只挪成本pct=b["pct"], 不平不挪pct=c["pct"], 年=a["年"]))
df = pd.DataFrame(rows)
df.to_csv(os.path.join(HERE, "out", "盯12_大型突破逐笔_1212.csv"), index=False, encoding="utf-8-sig")
账 = []
for nm, L in 腿.items():
    m = Z.X.账户(pd.DataFrame(L), nm); 账.append(m)
json.dump(账, open(os.path.join(HERE, "out", "盯12_三种拿法账户_1212.json"), "w"), ensure_ascii=False, default=float, indent=1)
cols = ["原样R", "只挪成本R", "不平不挪R"]
for nm, x in (("大型150", df[df.大型150]), ("大型200", df[df.大型200]), ("大型250", df[df.大型250]), ("全部", df)):
    print(nm, len(x), x[cols].mean().round(3).to_dict(), "胜率", ((x[cols] > 0).mean() * 100).round(1).to_dict())
for m in 账: print(m["组"], m["年化pct"], m["最深亏损pct"], m["利润因子"], m["做了几笔"], m["分年pct"])
print(df[df.大型200].round(2).to_string())
