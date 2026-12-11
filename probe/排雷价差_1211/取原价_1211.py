# -*- coding: utf-8 -*-
"""《685》取数（跑批-5 · 2026-12-11）：默认做法候选票每天的「没折算的收盘价」和拆股系数（小时线常规时段最后一根），2008–2021。
研究库日线是按以后的拆股折过的价，算市值、股本增发要用没折算的价和拆股系数（没折算价 = 折算价 × 系数；系数只管拆股，不管分红）。
只读到 2021 年的文件。输出 $XING_CACHE/原价系数_1211.parquet（票、日期、收盘、系数）。"""
import os, sys, glob, importlib.util, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); CACHE = os.environ.get("XING_CACHE", "/tmp/w")
syms = set()
for g in ("一", "二"):
    z = np.load(os.path.join(ROOT, f"probe/大盘强弱换尺子_1201/数_{g}.npz"), allow_pickle=True); ev = pd.read_parquet(os.path.join(ROOT, f"probe/大盘强弱换尺子_1201/突破_{g}.parquet"))
    syms |= set(z["syms"][ev.j[ev.强_老 <= 0.2].to_numpy()])
syms = sorted(syms); print("票", len(syms), flush=True)
fs = []
for d in sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_2005_2014_*"))):
    fs += [f for f in sorted(glob.glob(d + "/20*.parquet")) if os.path.basename(f)[:4] >= "2008"]
fs += [f for f in sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_1119/全量_2015_2025/*.parquet"))) if os.path.basename(f)[:4] <= "2021"]
L = []
for f in fs:
    x = pd.read_parquet(f, columns=["symbol", "time_utc", "session", "close", "adj_factor"], filters=[("symbol", "in", syms)])
    x = x[x.session == "regular"]; t = pd.to_datetime(x.time_utc).dt.tz_convert("America/New_York")
    x = pd.DataFrame({"symbol": x.symbol.to_numpy(), "t": t.dt.tz_localize(None).to_numpy(), "close": x.close.to_numpy(), "af": x.adj_factor.to_numpy()})
    x["date"] = x.t.dt.normalize(); x = x.sort_values(["symbol", "t"]).groupby(["symbol", "date"]).last()[["close", "af"]].reset_index()
    L.append(x); print(os.path.basename(f), len(x), flush=True)
X = pd.concat(L).drop_duplicates(["symbol", "date"], keep="last"); X = X[X.date <= "2021-12-31"]
X.to_parquet(os.path.join(CACHE, "原价系数_1211.parquet")); print("存好", len(X), X.symbol.nunique())
