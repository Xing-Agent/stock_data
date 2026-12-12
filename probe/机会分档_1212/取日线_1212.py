# -*- coding: utf-8 -*-
"""《1129》取数（预备-组合 · 2026-12-12）：全市场日线（开高低收量），从 1 小时线的常规时段拼出来，存本地缓存，不入库。

只打开这些文件：2005–2014 两个小时线目录（池子、退市补的），2015–2021 的 9 个文件。2022 年起的文件不打开。
  段一（2005–2014）：2005–2014 两个目录。
  段二（2015–2021）：2013、2014 两年（给均线、半年涨幅备历史）+ 2015–2021。
  两份数据各自折拆股，接缝处折算基准可能不一样：2014 最后一天收盘和 2015 第一天开盘差出 30% 以上的，把 2013–2014 那段按这个比例整体折过去，
  并在报告里数一共折了几只（会吞掉这一天真实的跳空，这一只票这一天的涨跌记 0）。
另存一列没折拆股的收盘价 close_raw（只用来做「股价 ≥ 5 美元」这种看当时真实价格的筛选）。
用法：python3 取日线_1212.py     输出：$XING_CACHE2/日线_{一,二}.parquet
"""
import os, glob, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
CACHE = os.environ.get("XING_CACHE2", "/tmp/w2"); os.makedirs(CACHE, exist_ok=True)
COLS = ["symbol", "time_utc", "session", "open_adj", "high_adj", "low_adj", "close_adj", "volume_adj", "close"]
def 读(fs, 止):
    L = []
    for f in fs:
        x = pd.read_parquet(f, columns=COLS, filters=[("session", "=", "regular")])
        t = pd.to_datetime(x.time_utc).dt.tz_convert("America/New_York").dt.tz_localize(None)
        x = pd.DataFrame({"symbol": x.symbol.to_numpy(), "t": t.to_numpy(), "o": x.open_adj.to_numpy(), "h": x.high_adj.to_numpy(),
                          "l": x.low_adj.to_numpy(), "c": x.close_adj.to_numpy(), "v": x.volume_adj.to_numpy(), "cr": x["close"].to_numpy()})
        x = x[(x.t <= 止) & np.isfinite(x.c) & (x.c > 0)].sort_values(["symbol", "t"])
        x["date"] = x.t.dt.normalize()
        g = x.groupby(["symbol", "date"]).agg(open=("o", "first"), high=("h", "max"), low=("l", "min"), close=("c", "last"), volume=("v", "sum"), close_raw=("cr", "last")).reset_index()
        L.append(g); print(os.path.basename(f), len(g), flush=True)
    D = pd.concat(L, ignore_index=True)
    return D.drop_duplicates(["symbol", "date"], keep="last").sort_values(["symbol", "date"]).reset_index(drop=True)
老 = sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_2005_2014_*/20*.parquet")))
新 = [f for f in sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_1119/全量_2015_2025/20*.parquet"))) if int(os.path.basename(f)[:4]) <= 2021]
D1 = 读(老, "2014-12-31 23:59"); D1.to_parquet(os.path.join(CACHE, "日线_一.parquet")); 报 = {"段一": dict(票=int(D1.symbol.nunique()), 行=len(D1))}
A = D1[D1.date >= "2013-01-01"]; B = 读(新, "2021-12-31 23:59")
la = A.groupby("symbol").last(); fb = B.groupby("symbol").first()
k = (fb.open / la.close).dropna(); 折 = k[(k > 1.3) | (k < 1 / 1.3)]
A = A[A.symbol.isin(B.symbol.unique())].copy()
m = A.symbol.map(折).fillna(1.0).to_numpy()
for c in ("open", "high", "low", "close"): A[c] = A[c].to_numpy() * m
A["volume"] = A["volume"].to_numpy() / m
D2 = pd.concat([A, B], ignore_index=True).sort_values(["symbol", "date"]).reset_index(drop=True)
D2.to_parquet(os.path.join(CACHE, "日线_二.parquet"))
报["段二"] = dict(票=int(D2.symbol.nunique()), 行=len(D2), 接缝折算只数=int(len(折)), 两边都有的只数=int(len(k)))
json.dump(报, open(os.path.join(HERE, "out_取日线报告.json"), "w"), ensure_ascii=False, indent=1); print(报)
