# -*- coding: utf-8 -*-
"""查偷看：把日线截到某一天，重算核心位置，截断点之前（含）每一天的列表必须和用全量算的一模一样。"""
import pickle, numpy as np
import 位置_1212 as W
data = pickle.load(open("/tmp/w/位置_备数.pkl", "rb"))
for 名 in ["QQQ", "SMH", "BTC"]:
    d = data[名]["日"]; full, _ = W.核心位置表(d)
    for cut in (len(d) // 2, len(d) - 400, len(d) - 37):
        part, _ = W.核心位置表(d.iloc[:cut].reset_index(drop=True))
        bad = sum(1 for D in range(1, cut) if [x[:5] for x in full[D]] != [x[:5] for x in part[D]])
        print(名, "截到", cut, "天，前面", cut - 1, "天里不一样的天数:", bad)
