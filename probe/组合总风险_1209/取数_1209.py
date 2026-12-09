# -*- coding: utf-8 -*-
"""《1122》取数（预备-组合 · 2026-12-09）：默认做法（《682》对照 B，1 小时线出场）那批历史交易里用到的票，
从它们自己的 1 小时线（折过拆股）拼日线，存本地缓存，不入库。

只打开 2005–2014 的两个小时线目录、2015–2021 的 9 个文件；2022 年起的文件不打开。
用法：python3 取数_1209.py      输出：$XING_CACHE/组合_日线_{一,二}.parquet、组合_交易.parquet
"""
import os, glob
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
CACHE = os.environ.get("XING_CACHE", "/tmp/w"); os.makedirs(CACHE, exist_ok=True)
d = pd.read_parquet(os.path.join(ROOT, "probe/小挂件_1208/out/逐笔.parquet"))
b = d[d["样"].str.contains("对照B") & (d["周期"] == "1小时")].copy()
b.to_parquet(os.path.join(CACHE, "组合_交易.parquet"))
for 段, 名, 止 in (("一", "2005-2014", "2014-12-31 23:59"), ("二", "2015-2021", "2021-12-31 23:59")):
    need = sorted(b[b["段"] == 名]["票"].unique())
    if 段 == "一":
        fs = sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_2005_2014_*/20*.parquet")))
    else:
        fs = [f for f in sorted(glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_1119/全量_2015_2025/*.parquet"))) if int(os.path.basename(f)[:4]) <= 2021]
    L = []
    for f in fs:
        x = pd.read_parquet(f, columns=["symbol", "time_utc", "session", "open_adj", "high_adj", "low_adj", "close_adj"],
                            filters=[("symbol", "in", need), ("session", "=", "regular")])
        t = pd.to_datetime(x.time_utc).dt.tz_convert("America/New_York").dt.tz_localize(None)
        L.append(pd.DataFrame({"symbol": x.symbol.to_numpy(), "t": t.to_numpy(), "open": x.open_adj.to_numpy(), "high": x.high_adj.to_numpy(),
                               "low": x.low_adj.to_numpy(), "close": x.close_adj.to_numpy()}))
    H = pd.concat(L, ignore_index=True); H = H[H.t <= 止]
    H = H[np.isfinite(H.close) & (H.close > 0)].drop_duplicates(["symbol", "t"]).sort_values(["symbol", "t"])
    H["date"] = H.t.dt.normalize()
    D = H.groupby(["symbol", "date"]).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last")).reset_index()
    D.to_parquet(os.path.join(CACHE, f"组合_日线_{段}.parquet"))
    print(段, "票", D.symbol.nunique(), "/", len(need), "行", len(D), flush=True)
