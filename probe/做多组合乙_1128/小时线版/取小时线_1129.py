# -*- coding: utf-8 -*-
"""《581》取数：研发池个股常规时段 1 小时线（折算价）2015-01 ~ 2021-12，存本地缓存（不入库）。
只读 2015.parquet ~ 2021_H2.parquet 这 9 个文件，2022 年以后的文件不打开。"""
import os, glob, sys
import pandas as pd, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CACHE = os.environ.get("XING_CACHE", "/tmp/w")
D = os.path.join(ROOT, "market_ext_1105/小时线_1119/全量_2015_2025")
fs = [f for f in sorted(glob.glob(D + "/*.parquet")) if int(os.path.basename(f)[:4]) <= 2021]
print([os.path.basename(f) for f in fs])
L = []
for f in fs:
    x = pd.read_parquet(f, columns=["symbol", "time_utc", "session", "open_adj", "high_adj", "low_adj", "close_adj", "volume_adj"], filters=[("session", "=", "regular")])
    t = pd.to_datetime(x.time_utc).dt.tz_convert("America/New_York").dt.tz_localize(None)
    L.append(pd.DataFrame({"symbol": x.symbol.astype("category"), "t": t, "open": x.open_adj.astype("float32"), "high": x.high_adj.astype("float32"),
                           "low": x.low_adj.astype("float32"), "close": x.close_adj.astype("float32"), "volume": x.volume_adj.astype("float32")}))
    print(os.path.basename(f), len(x), flush=True)
H = pd.concat(L, ignore_index=True); H["symbol"] = H.symbol.astype(str)
H = H[H.t <= "2021-12-31 23:59"].sort_values(["symbol", "t"]).reset_index(drop=True)
H.to_parquet(os.path.join(CACHE, "小时_个股_2015_2021.parquet"))
print("票", H.symbol.nunique(), "根", len(H), H.t.min(), H.t.max())
