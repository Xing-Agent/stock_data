# -*- coding: utf-8 -*-
"""盯-10 随机对照（预备-盯盘，2026-12-12）。
每一笔真单子换成：同一个品种、在它所在那一年里随便挑一根 15 分钟线收盘进，方向一样，止损离进场价的百分比一样，
两个目标离进场价的百分比也一样（出场 A、出场 B 都照抄），出场规则一样。每笔抽 10 次取平均。
只跑主档：k = 3、m = 4，15 分钟 / 1 小时 × 缓冲 0 / 0.1 / 0.25。
"""
import os, pickle, glob
import numpy as np, pandas as pd
import 位置_1212 as W

HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(1212)
data = pickle.load(open("/tmp/w/位置_备数.pkl", "rb"))
A = pd.concat([pd.read_parquet(f) for f in glob.glob(os.path.join(HERE, "out/逐笔_*_1212.parquet"))])
A = A[(A.k == 3) & (A.m == 4)].reset_index(drop=True)
out = []
for 名, g in A.groupby("名"):
    盘 = data[名]["盘"]
    arr = (盘.O.values, 盘.H.values, 盘.L.values, 盘.C.values, 盘.日序.values)
    yr = 盘.t.dt.year.values
    pos = {y: np.flatnonzero(yr == y) for y in np.unique(yr)}
    for r in g.itertuples():
        y = pd.Timestamp(r.t).year
        cand = pos[y][:-30]
        rs = []
        for _ in range(10):
            i = int(rng.choice(cand))
            E = arr[3][i]; s = r.方向
            S = E * (1 - s * r.风险占价)
            T1 = E * (r.T1 / r.E); T2 = E * (r.T2 / r.E)
            a = W.走(arr, i, arr[4][i], s, E, S, T1, T2)
            R = abs(E - S)
            b = W.走(arr, i, arr[4][i], s, E, S, E + s * 1.5 * R, E + s * 3 * R)
            if a is None or b is None: continue
            rs.append((a[0], b[0], a[1], b[1], a[0] > 0, b[0] > 0))
        if rs:
            m = np.mean(rs, axis=0)
            out.append(dict(idx=r.Index, 随RA=m[0], 随RB=m[1], 随赚A=m[2], 随赚B=m[3], 随胜A=m[4], 随胜B=m[5]))
    print(名, len(out), flush=True)
R_ = pd.DataFrame(out).set_index("idx")
A.join(R_).to_parquet(os.path.join(HERE, "out", "主档带随机_1212.parquet"))
print("DONE")
