# -*- coding: utf-8 -*-
"""《1031》取数（跑批-5 · 2026-12-11）：两段池子里全部票、每个月最后一个交易日的「没折算收盘价」和拆股系数（小时线常规时段最后一根），2008–2021。
算市值、企业价值用（研究库日线是按以后的拆股折过的价）。只读到 2021 年的文件。输出 $XING_CACHE/月末原价_1211.parquet"""
import os, glob, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); CACHE = os.environ.get("XING_CACHE", "/tmp/w")
syms = set()
for g in ("一", "二"):
    syms |= set(np.load(os.path.join(ROOT, f"probe/大盘强弱换尺子_1201/数_{g}.npz"), allow_pickle=True)["syms"])
syms = sorted(syms); print("票", len(syms), flush=True)
fs = []
for d in sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_2005_2014_*"))):
    fs += [f for f in sorted(glob.glob(d + "/20*.parquet")) if os.path.basename(f)[:4] >= "2008"]
fs += [f for f in sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_1119/全量_2015_2025/*.parquet"))) if os.path.basename(f)[:4] <= "2021"]
L = []
for f in fs:
    x = pd.read_parquet(f, columns=["symbol", "time_utc", "session", "close", "adj_factor"], filters=[("symbol", "in", syms), ("session", "==", "regular")])
    t = pd.to_datetime(x.time_utc).dt.tz_convert("America/New_York").dt.tz_localize(None)
    x = pd.DataFrame({"symbol": x.symbol.to_numpy(), "t": t.to_numpy(), "close": x.close.to_numpy(), "af": x.adj_factor.to_numpy()})
    x["m"] = x.t.dt.to_period("M")
    x = x.sort_values(["symbol", "t"]).groupby(["symbol", "m"]).last().reset_index()
    L.append(x[["symbol", "t", "close", "af"]]); print(os.path.basename(f), len(x), flush=True)
X = pd.concat(L).sort_values(["symbol", "t"]); X["m"] = X.t.dt.to_period("M"); X = X.groupby(["symbol", "m"]).last().reset_index()
X["date"] = X.t.dt.normalize(); X = X[X.date <= "2021-12-31"][["symbol", "date", "close", "af"]]
X.to_parquet(os.path.join(CACHE, "月末原价_1211.parquet")); print("存好", len(X), X.symbol.nunique())
