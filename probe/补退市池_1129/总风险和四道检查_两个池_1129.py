# -*- coding: utf-8 -*-
"""《858》第二步第 1、2 项的一半：34 条在 2005–2014、3R 口径下的成绩和四道检查，旧池 / 新池并排（丁 · 2026-11-29）

大白话：原封不动调用 probe/总风险和三个数_1128/总风险和三个数_1128.py（《540》，算法见《600》）里的 一组()，
只把它读的三样东西换掉：
  · 流水：旧 = probe/成绩单_1122/out_手册_修/（原来那批；我在新环境里重跑过技-3-原著，235 笔逐笔一样）；新 = 本目录 out_新/
  · 收盘价、ATR：旧 = 原面板；新 = 补了退市股的面板（只多了新票，原来的票一个数不变）
随机抽一半的次数两边一样（默认 300 次，同一颗种子、同一个次序），所以旧池这一列的抽样分位和《540》那次（1,000 次、先跑了 2015 段）对不上是正常的；
其余各列旧池应和《540》的 2005–2014 行逐格一样 —— 跑完自动比一遍写进报告。
四道检查（《596》问 4 的写法）：去掉最好 2% 的票还赚；抽一半 25% 分位还赚；去掉期末浮盈还赚；期末持仓八折卖掉还赚（甲：市值八折）。
用法：python3 总风险和四道检查_两个池_1129.py 旧|新 [抽样次数]
"""
import os, sys, importlib.util, io, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sp = importlib.util.spec_from_file_location("T540", os.path.join(ROOT, "probe/总风险和三个数_1128/总风险和三个数_1128.py"))
T = importlib.util.module_from_spec(sp); sp.loader.exec_module(T); S1 = T.S1
sys.path.insert(0, HERE)
from 跑手册全套_两个池_1129 import 三十四条

池 = sys.argv[1]; 抽 = int(sys.argv[2]) if len(sys.argv) > 2 else 300
OUT = os.path.join(HERE, "out_四道检查"); os.makedirs(OUT, exist_ok=True); T.OUT = OUT
if 池 in ("新", "新去疑似拆股"):
    S1.A = S1.B = os.path.join(HERE, "out_新" if 池 == "新" else "out_新_去疑似拆股")   # 后者：去掉 169 只疑似漏记拆股的票的单子（只在单子层面去，引擎没重跑，空出来的槽位没让别的单子补上）
    W = pd.read_parquet(os.path.join(HERE, "面板_补退市_1129.parquet"))
    C = W.xs("close", axis=1, level=0); S1._CL["二"] = C.loc["2004-06-01":"2014-12-31"].astype("float32")
    H, L = (W.xs(x, axis=1, level=0).astype("float32") for x in ("high", "low")); Cf = C.astype("float32"); pc = Cf.shift(1)
    T._HL["二"] = np.maximum(H - L, np.maximum((H - pc).abs(), (L - pc).abs())).rolling(20, min_periods=10).mean()
    del W, H, L, Cf, pc
f_out = os.path.join(OUT, f"总风险和四道检查_{池}_抽{抽}.csv")
done = set(pd.read_csv(f_out)["策略"]) if os.path.exists(f_out) else set()
rng = np.random.default_rng(5336)
for nm in 三十四条:
    if nm in done: continue          # ⚠ 续跑时抽样次序会和一次跑完不同；最后出表用的是一次跑完的那份
    if 池 == "旧":   # 技-6-行业 在 out_手册_修/ 里没有（《540》当时回退用了没修坏点的 out_手册/）；这里改用本目录 out_旧/ 里同一环境、修过坏点重跑的那份
        修 = os.path.join(ROOT, "probe/成绩单_1122/out_手册_修")
        S1.B = 修 if os.path.exists(os.path.join(修, f"流水_二_{nm}.csv")) else os.path.join(HERE, "out_旧")
    rows = T.一组(nm, "二", 抽, rng)
    for r in rows: r["池"] = 池
    pd.DataFrame(rows).to_csv(f_out, mode="a", header=not os.path.exists(f_out), index=False)
    r3 = [x for x in rows if x["总风险上限"] == "3R"][0]
    print(池, nm, r3["每年赚"], r3["最深亏损"], r3.get(f"抽一半{抽}次_每年赚_25"), flush=True)
print("DONE", 池, flush=True)
