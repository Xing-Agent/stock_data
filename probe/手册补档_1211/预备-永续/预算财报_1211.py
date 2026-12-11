#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""先把 CAN SLIM 两条财报条件算成一张「哪天、哪只票满足」的表存盘，跑账户时直接读（边跑边算会把内存撑爆）。
口径和 跑_1211.财报增长 完全一样（就是调用它），只是换成单独一个进程、不载行情面板。
交易日历用 SPY 的日子（截到 2021-12-31）；票的名单 = 两段研发池的并集。"""
import io, json, os, sys, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sp = importlib.util.spec_from_file_location("R", os.path.join(HERE, "跑_1211.py")); R = importlib.util.module_from_spec(sp); sp.loader.exec_module(R)


class 假:
    pass


def 一块(名, 只季, 起, 止):
    """子进程里算一块票（引擎的财报缓存不放内存，整批算会撑爆内存）。"""
    sys.path.insert(0, R.ROOT); sys.path.insert(0, os.path.join(R.ROOT, "probe/基本面跑批_1106"))
    import 跑基本面_1106 as B
    B.装层()
    from engine import data
    syms = json.load(io.open(os.path.join(HERE, "out", "财报_票名单.json"), encoding="utf-8"))[起:止]
    idx = pd.to_datetime(json.load(io.open(os.path.join(HERE, "out", "财报_日历.json"), encoding="utf-8")))
    m = 假(); m.index = pd.DatetimeIndex(idx); m.symbols = syms
    a = R.财报增长(m, 只要季度=只季)
    df = pd.DataFrame(a, index=m.index, columns=syms); df = df.loc[:, df.any(axis=0)]
    df.to_parquet(os.path.join(HERE, "out", f"_财报块_{名}_{起}.parquet"))
    print(名, 起, "有每股收益", R.财报增长.有数, "满足过", df.shape[1], flush=True)


def main():
    import subprocess, glob
    sys.path.insert(0, R.ROOT); sys.path.insert(0, os.path.join(R.ROOT, "probe/基本面跑批_1106"))
    import 跑基本面_1106 as B
    B.装层()
    from engine import data
    spy = data.load_benchmark("SPY")["close"].dropna().loc["2004-01-01":R.END1]
    hold = json.load(io.open(B.HOLD, encoding="utf-8")); syms = set(hold["研发池名单"])
    名单2 = pd.read_csv(os.path.join(R.W2D, "排名表_补退市_1129.csv"), usecols=["symbol"])["symbol"].astype(str).unique().tolist()
    有文件 = set(os.listdir(os.path.join(R.ROOT, "fundamentals_ext")))
    syms = sorted(s for s in (syms | set(名单2)) if s in 有文件)
    json.dump(syms, io.open(os.path.join(HERE, "out", "财报_票名单.json"), "w", encoding="utf-8"))
    json.dump([str(d.date()) for d in spy.index], io.open(os.path.join(HERE, "out", "财报_日历.json"), "w", encoding="utf-8"))
    print("有财报文件的票", len(syms), flush=True)
    for 名, 只季 in (("季度", True), ("季度加三年", False)):
        for 起 in range(0, len(syms), 120):
            subprocess.run([sys.executable, os.path.abspath(__file__), "--块", 名, "1" if 只季 else "0", str(起), str(起 + 120)], check=True)
        fs = sorted(glob.glob(os.path.join(HERE, "out", f"_财报块_{名}_*.parquet")))
        df = pd.concat([pd.read_parquet(f) for f in fs], axis=1)
        df.to_parquet(os.path.join(HERE, "out", f"财报条件_{名}_1211.parquet"))
        for f in fs: os.remove(f)
        print(名, "满足过的票", df.shape[1], "最早满足的一天", df.any(axis=1).idxmax().date() if df.values.any() else None, flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--块":
        一块(sys.argv[2], sys.argv[3] == "1", int(sys.argv[4]), int(sys.argv[5]))
    else:
        main()
