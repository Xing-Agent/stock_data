# -*- coding: utf-8 -*-
"""SPY、QQQ（复权，1993/1999 起）、3 个月国债利率、BTC（2015 起）、ETH（2016-05 起）日线，全部只到 2021-12-31。
币的「日收盘」= 当天 UTC 20:45 那根 15 分钟线的收盘（约美股收盘时刻），只留美股交易日。"""
import pandas as pd, glob
P = pd.read_parquet("../大顶换现金_1216/out/行情_1993_2021.parquet")[["SPY", "QQQ", "利率"]]
for c in ["BTC", "ETH"]:
    fs = sorted(glob.glob("../../market_ext_1105/币_15分钟线和资金费_1122/现货15分钟_Coinbase/%s_20*.parquet" % c))
    d = pd.concat([pd.read_parquet(f, columns=["time_utc", "close"]) for f in fs if int(f[-12:-8]) <= 2021])
    d["t"] = pd.to_datetime(d.time_utc, utc=True); d = d[d.t <= "2021-12-31 23:59:59+00:00"]
    d = d[(d.t.dt.hour < 21)]; d["date"] = d.t.dt.tz_localize(None).dt.normalize()
    s = d.sort_values("t").groupby("date").close.last()
    P[c] = s.reindex(P.index)
    print(c, s.index.min().date(), s.index.max().date(), "缺的美股交易日", int(P[c].loc[s.index.min():].isna().sum()))
P[["BTC", "ETH"]] = P[["BTC", "ETH"]].ffill(limit=3)
P.to_parquet("out/日线.parquet"); print(P.tail(2)); print(P.loc["2015-01-02":"2015-01-06"])
