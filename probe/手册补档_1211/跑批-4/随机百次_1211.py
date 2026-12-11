# -*- coding: utf-8 -*-
"""技-7、技-9 中间档：随机挑票 100 次，看真实成绩排第几分位。"""
import os, sys, json, numpy as np, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import 共用_1211 as U
T7 = importlib.import_module("技7财报跳空_1211"); T9 = importlib.import_module("技9次新股_1211")
rng = np.random.default_rng(11); S = U.提交记录(); out = {}
for 段 in ("一", "二"):
    d = U.载入(段); 名 = U.段表[段][1]; ciks, _ = U.票cik(d["syms"])
    ev, _ = U.财报事件(d, ciks, S); p = dict(T7.中); sig = [s for s in T7.信号(d, ev, p) if d["d0"] <= s[1] <= d["d1"]]
    单 = [t for t in (T7.出场(d, j, k, p) for j, k in sig) if t]; eq, 成, inv = U.账户(d, 单); real = U.成绩(d, eq, 成, inv)["每年赚pct"]
    by = {}
    for t in 单: by.setdefault(t["sd"], []).append((t["rps"]) / t["px"])
    xs = []
    for _ in range(100):
        R = []
        for k, ds in by.items():
            pool = np.flatnonzero(d["M"][k] & np.isfinite(d["O"][min(k + 1, d["d1"])]))
            for dist, j in zip(ds, rng.choice(pool, len(ds), replace=len(pool) < len(ds))):
                t = T7.出场(d, int(j), k, p, 止损比=dist)
                if t: R.append(t)
        e2, c2, i2 = U.账户(d, R); xs.append(U.成绩(d, e2, c2, i2)["每年赚pct"])
    out[f"技7·{名}"] = dict(真实=real, 随机中位=float(np.median(xs)), 分位=float((np.array(xs) < real).mean() * 100))
    新 = T9.新票(d, 段); p = dict(T9.中); sig = [s for s in T9.信号(d, 新, p) if d["d0"] <= s[1] <= d["d1"]]
    单 = [t for t in (T9.出场(d, j, k, p) for j, k in sig) if t]; eq, 成, inv = U.账户(d, 单); real = U.成绩(d, eq, 成, inv)["每年赚pct"]
    xs = []
    by = {}
    for t in 单: by[t["sd"]] = by.get(t["sd"], 0) + 1
    for _ in range(100):
        R = []
        for k, m in by.items():
            pool = np.flatnonzero(d["M"][k] & np.isfinite(d["O"][min(k + 1, d["d1"])]))
            for j in rng.choice(pool, m, replace=len(pool) < m):
                t = T9.出场(d, int(j), k, p)
                if t: R.append(t)
        e2, c2, i2 = U.账户(d, R); xs.append(U.成绩(d, e2, c2, i2)["每年赚pct"])
    out[f"技9·{名}"] = dict(真实=real, 随机中位=float(np.median(xs)), 分位=float((np.array(xs) < real).mean() * 100))
    print(out, flush=True)
json.dump(out, open(os.path.join(HERE, "out", "随机百次.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
