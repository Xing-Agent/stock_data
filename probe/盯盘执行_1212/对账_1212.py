# -*- coding: utf-8 -*-
"""先复现对照 1（默认做法 2015–2021：13.41% / −23.0% / 377 笔），再看这批单子在 5 / 15 分钟线里能覆盖多少。"""
import os, sys, importlib.util, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.argv = sys.argv[:1]
sp = importlib.util.spec_from_file_location("跑四", os.path.join(ROOT, "probe/仓位环境乙_1206/跑第四包_1206.py")); M = importlib.util.module_from_spec(sp); sp.loader.exec_module(M)
D = M.准备("二"); r = M.跑(D); print("对照1 2015-2021", M.量(D, r))
taken = r[4]; q = np.flatnonzero(taken)
syms = D["数"]["syms"]; idx = D["idx"]
t = pd.DataFrame({"q": q, "票": syms[D["JJ"][q]], "进日": idx[D["ed"][q, 0]]})
t2 = t[t.进日 >= np.datetime64("2016-01-04")]
print("做了的单子", len(t), "其中 2016 年起进场", len(t2))
对照 = pd.read_csv(os.path.join(ROOT, "probe/盯盘_1209/取数名单_研究库代码对当时代码_2016到2021_1209.csv"))
for 名 in ("五分钟取数名单_每年成交额前100_2016到2021_1209.txt", "十五分钟取数名单_每年成交额前300_2016到2021_1209.txt"):
    s = set(l.strip() for l in open(os.path.join(ROOT, "probe/盯盘_1209", 名)) if l.strip())
    print(名[:6], "覆盖", int(t2.票.isin(s).sum()), "/", len(t2))
h = np.load("/tmp/w/盯盘_二.npz", allow_pickle=True)["syms"]
print("1小时线覆盖", int(t2.票.isin(set(h)).sum()), "/", len(t2))
# 全部候选（用 & ok）2016 起
u = np.flatnonzero(D["用"]); tu = pd.DataFrame({"票": syms[D["JJ"][u]], "进日": idx[D["ed"][u, 0]]}); tu = tu[tu.进日 >= np.datetime64("2016-01-04")]
print("候选（不管账户有没有钱做）2016 起", len(tu), "1小时覆盖", int(tu.票.isin(set(h)).sum()))
