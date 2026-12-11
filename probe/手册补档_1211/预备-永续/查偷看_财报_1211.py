#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""查偷看 · 财报两条：日历砍在三个日子重算，砍点以前一格都不许变。
整批票一起算会撑爆内存，这里抽 120 只有财报的票（名单里每隔 28 只取一只）来查，不载行情面板。"""
import io, json, os, sys, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sp = importlib.util.spec_from_file_location("P", os.path.join(HERE, "预算财报_1211.py")); P = importlib.util.module_from_spec(sp); sp.loader.exec_module(P)
R = P.R


def main():
    sys.path.insert(0, R.ROOT); sys.path.insert(0, os.path.join(R.ROOT, "probe/基本面跑批_1106"))
    import 跑基本面_1106 as B
    B.装层()
    syms = json.load(io.open(os.path.join(HERE, "out", "财报_票名单.json"), encoding="utf-8"))[::28]
    idx = pd.DatetimeIndex(pd.to_datetime(json.load(io.open(os.path.join(HERE, "out", "财报_日历.json"), encoding="utf-8"))))
    res = {"抽查票数": len(syms)}
    for 名, 只季 in (("季度", True), ("季度加三年", False)):
        m = P.假(); m.index = idx; m.symbols = syms
        全 = R.财报增长(m, 只要季度=只季); res[名] = {"全段为真的格子": int(全.sum())}
        for d in ("2015-06-30", "2017-06-30", "2020-03-20"):
            n = int(idx.searchsorted(pd.Timestamp(d), side="right"))
            h = P.假(); h.index = idx[:n]; h.symbols = syms
            半 = R.财报增长(h, 只要季度=只季)
            res[名][d] = {"砍点前格子数": int(全[:n].size), "不一样的格子": int((全[:n] != 半).sum())}
        print(名, res[名], flush=True)
    json.dump(res, io.open(os.path.join(HERE, "out", "查偷看_财报_1211.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
