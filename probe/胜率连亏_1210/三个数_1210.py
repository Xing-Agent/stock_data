# -*- coding: utf-8 -*-
"""主-策略 12-09 20:05 要的三个数（跑批-5 · 2026-12-10）：默认做法（等回踩挂单，《682》《683》的对照 B）的历史交易，两段分开：
① 胜率；② 最长连着亏了几笔；③ 任意连着 20 笔里，出现过连亏 4 笔以上的占多少（按平仓先后排，一笔一笔往后挪的每个 20 笔窗口都算）。
两个口径：A = 全部单子（每个信号挂单成交了就算一笔，不管账户有没有钱，《683》逐笔，小时线走出场）；
          B = 账户里真做了的（100 万、最多 10 只，《681》底子 = 《961》950 不偷看，日线走出场）。赚 = 这笔最后算下来钱是正的。
用法：python3 三个数_1210.py"""
import os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
def 三个数(win):
    win = np.asarray(win, bool); n = len(win); 最长 = 0; c = 0; run = np.zeros(n, int)
    for i, w in enumerate(win):
        c = 0 if w else c + 1; run[i] = c; 最长 = max(最长, c)
    k = 0; 有 = 0
    for s in range(0, n - 19):
        k += 1; x = ~win[s:s + 20]; cc = 0; hit = False
        for v in x:
            cc = cc + 1 if v else 0
            if cc >= 4: hit = True; break
        有 += hit
    return dict(笔数=n, 胜率pct=round(win.mean() * 100, 1), 最长连亏几笔=最长, 二十笔窗口数=k, 出现过连亏4笔以上的窗口pct=round(有 / k * 100, 1) if k else np.nan,
                连亏4笔以上出现过几次=int(((run[1:] == 4)).sum() + (run[0] == 4)))
rows = []
z = pd.read_parquet(os.path.join(ROOT, "probe/小挂件_1208/out2/逐笔.parquet")); z = z[(z.样 == "对照·默认做法原样") & z.进成]
for 段, g in z.groupby("段"):
    g = g.sort_values(["进场日"]); rows.append(dict(口径="A 全部单子（小时线走出场）", 段=段, **三个数(g.R倍数.to_numpy() > 0)))
sys.path.insert(0, os.path.join(ROOT, "probe/仓位环境乙_1206")); sys.argv = ["x"]; __file__0 = __file__
import importlib.util
spec = importlib.util.spec_from_file_location("跑四", os.path.join(ROOT, "probe/仓位环境乙_1206/跑第四包_1206.py")); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
for 段 in ("一", "二"):
    D = M.准备(段); r = M.跑(D); taken, spent, got = r[4], r[5], r[6]
    q = np.flatnonzero(taken & (D["X"] <= D["d1"])); q = q[np.lexsort((D["ed"][q, 0], D["X"][q]))]
    rows.append(dict(口径="B 账户里真做了的（日线走出场，年化 16.9% / 13.4% 那个账户）", 段="2005-2014" if 段 == "一" else "2015-2021", **三个数((got - spent)[q] > 0)))
x = pd.DataFrame(rows); print(x.to_string()); x.to_csv(os.path.join(HERE, "三个数.csv"), index=False, encoding="utf-8-sig")
