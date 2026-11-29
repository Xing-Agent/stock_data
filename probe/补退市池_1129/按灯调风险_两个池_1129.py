# -*- coding: utf-8 -*-
"""《858》第二步第 2 项之三：按大周期的灯调每笔风险（绿 1R、黄 0.5R、红 0.25R），2005–2014，旧池 / 新池并排（丁 · 2026-11-29）

大白话：原封不动用 probe/财报大周期_1128/大周期两级_1128.py（《561》二节 2）的 灯()，和它主程序里那段「按灯调风险」的算法
（按进场那天的灯乘这一笔的 R；每年合计 R、按同样风险累计的最深亏损 R）。只换单子：
  旧 = probe/成绩单_1122/out_手册_修/流水_二_*（套了 11-23 坏点修正的那批；《561》当时用的是没修的 out_手册/，所以旧池这列和《561》会有一点差）
  新 = 本目录 out_新/流水_二_*
用法：python3 按灯调风险_两个池_1129.py
"""
import os, sys, io, json, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sp = importlib.util.spec_from_file_location("DZQ", os.path.join(ROOT, "probe/财报大周期_1128/大周期两级_1128.py")); Q = importlib.util.module_from_spec(sp); sp.loader.exec_module(Q)
sys.path.insert(0, HERE)
from 跑手册全套_两个池_1129 import 三十四条
D = Q.G.L.读("标普500指数").loc[:Q.封]
灯 = Q.灯(D)
def 最深(r):
    cum = np.concatenate([[0], np.cumsum(r)]); return float((np.maximum.accumulate(cum) - cum).max())
目录 = {"旧": os.path.join(ROOT, "probe/成绩单_1122/out_手册_修"), "新": os.path.join(HERE, "out_新"), "新去疑似拆股": os.path.join(HERE, "out_新_去疑似拆股")}
a, b = "2005-01-01", "2014-12-31"; yrs = (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25
rows = []; 汇 = {}
for 池, d in 目录.items():
    X = []
    for nm in 三十四条:
        f_ = os.path.join(d, f"流水_二_{nm}.csv")
        if not os.path.exists(f_): f_ = os.path.join(HERE, "out_旧", f"流水_二_{nm}.csv")     # 技-6-行业：同环境修过坏点重跑的
        t = pd.read_csv(f_, parse_dates=["entry_date", "exit_date"])
        t = t[(t.exit_date <= Q.封) & (t.entry_date >= a) & (t.entry_date <= b)].sort_values("exit_date")
        r = t.r_multiple_net.to_numpy(float); 坏 = int(np.isnan(r).sum()); r = np.nan_to_num(r)     # NaN 的几笔按 0 计（《585》错号 #142：原来整条变 NaN 掉出表）
        L_ = 灯.reindex(t.entry_date, method="ffill").to_numpy()
        row = dict(池=池, 策略=nm, 笔数=len(t), 净R是空值的笔数=坏, 原每年R=r.sum() / yrs, 原最深R=最深(r))
        for 红名, 红 in (("红0.25", 0.25), ("红空仓", 0.0)):
            rr = r * np.where(L_ == 2, 红, np.where(L_ == 1, 0.5, 1.0))
            row[f"{红名}·每年R"] = rr.sum() / yrs; row[f"{红名}·最深R"] = 最深(rr)
        rows.append(row); X.append(t.assign(灯=L_, 策略=nm))
    X = pd.concat(X); P = pd.DataFrame([r for r in rows if r["池"] == 池])
    o = {"策略数": len(P), "单子数": int(len(X)),
         "按进场时的灯分": {k: dict(笔数=int((X.灯 == v).sum()), 每笔R=round(float(X.r_multiple_net[X.灯 == v].mean()), 3)) for k, v in (("绿", 0), ("黄", 1), ("红", 2))},
         "原_每年R中位": round(float(P.原每年R.median()), 2), "原_最深R中位": round(float(P.原最深R.median()), 1)}
    for k in ("红0.25", "红空仓"):
        o[k] = dict(每年R中位=round(float(P[f"{k}·每年R"].median()), 2), 最深R中位=round(float(P[f"{k}·最深R"].median()), 1),
                    每年R变化中位=round(float((P[f"{k}·每年R"] - P.原每年R).median()), 2), 最深R变化中位=round(float((P[f"{k}·最深R"] - P.原最深R).median()), 1),
                    最深变浅的策略数=int((P[f"{k}·最深R"] < P.原最深R).sum()), 每年R变少的策略数=int((P[f"{k}·每年R"] < P.原每年R).sum()))
    汇[池] = o; print(池, json.dumps(o, ensure_ascii=False), flush=True)
os.makedirs(os.path.join(HERE, "out_三条规矩"), exist_ok=True)
pd.DataFrame(rows).round(3).to_csv(os.path.join(HERE, "out_三条规矩", "按灯调风险_每个策略_新旧.csv"), index=False, encoding="utf-8-sig")
json.dump(汇, io.open(os.path.join(HERE, "out_三条规矩", "按灯调风险_汇总_新旧.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
