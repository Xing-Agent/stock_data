# -*- coding: utf-8 -*-
"""补跑 2 的补充：把方向固定住再比（只看做多：涨里做 vs 跌里做；只看做空：跌里做 vs 涨里做），打乱 200 次也只在同方向里打乱。
因为「顺 − 逆」混着「做多 − 做空」：大涨那几年做多本来就比做空好，标签打乱了也一样。"""
import os, numpy as np, pandas as pd
import importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sp = importlib.util.spec_from_file_location("分", os.path.join(HERE, "分行情_1212.py"))
src = open(os.path.join(HERE, "分行情_1212.py"), encoding="utf-8").read().split("rows = []; 打乱 = []")[0]
g_ = {"__file__": os.path.join(HERE, "分行情_1212.py")}; exec(src, g_)
A, TAG = g_["A"], g_["TAG"]; rng = np.random.default_rng(1551)
rows = []
for (看谁, 档) in [("标普", "200日线"), ("标普", "150日线"), ("标普", "30周线"), ("自己", "200日线"), ("自己", "150日线"), ("自己", "30周线")]:
    X = A[A.名.map(lambda n: (看谁, 档) in TAG[n])].copy()
    X["周期"] = [TAG[n][(看谁, 档)][d] for n, d in zip(X.名, X.日序)]
    for (市, 粒, 缓, 组, 方向), g in X.groupby(["市", "粒", "缓", "组", "方向"]):
        for 列 in ("RA", "RB"):
            顺 = g[g.周期 == 方向][列]; 逆 = g[g.周期 == -方向][列]; 震 = g[g.周期 == 0][列]
            真 = 顺.mean() - 逆.mean() if len(顺) and len(逆) else np.nan
            p = np.nan
            if 粒 == "15m" and np.isfinite(真):
                lab = g.周期.to_numpy(); nm = g.名.to_numpy(); r = g[列].to_numpy(); ds = []
                for _ in range(200):
                    q = lab.copy()
                    for n in np.unique(nm):
                        ix = np.flatnonzero(nm == n); q[ix] = rng.permutation(q[ix])
                    a, b = r[q == 方向], r[q == -方向]
                    if len(a) and len(b): ds.append(a.mean() - b.mean())
                p = (np.array(ds) >= 真).mean()
            rows.append(dict(大周期看=看谁, 档=档, 市=市, 粒=粒, 缓=缓, 组=组, 方向="做多(刺破底收回)" if 方向 > 0 else "做空(刺破顶收回)", 出场=列,
                             顺_笔=len(顺), 顺_R=顺.mean(), 顺_胜率=(顺 > 0).mean() * 100, 逆_笔=len(逆), 逆_R=逆.mean(), 逆_胜率=(逆 > 0).mean() * 100,
                             震荡_笔=len(震), 震荡_R=震.mean(), 顺减逆=真, 打乱后不小于真值的比例=p))
T = pd.DataFrame(rows).round(3); T.to_csv(os.path.join(OUT, "补跑2_同方向分大周期_1212.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250)
print(T[(T.粒 == "15m") & (T.缓 == 0.1) & (T.出场 == "RB")].drop(columns=["粒", "缓", "出场"]).to_string())
