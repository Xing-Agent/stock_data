# -*- coding: utf-8 -*-
"""把 QQQ、SPY、SOXX、BTC 的 4 小时线和日线拼好，存成 parquet（跑批-3 · 2026-12-07）

· 美股只读到 2021-12-31（2022 起封存：读原始数据时按日期丢掉，不打印、不存）。BTC 用到现在。
· 美股 4 小时线 = 常规时段合成，每天 2 根：09:30–13:30、13:30–16:00（和 market_tech_exam_1117 的口径一样）；半日交易日 13:00 以后不要。
  QQQ、SPY 用 Polygon 原生 30 分钟线拼（probe/ETF和币_1120 的 raw，QQQ 2004-12~2011-03 那段代码是 QQQQ，接成一条），原始价（这段两只都没拆股）。
  SOXX 用 market_ext_1105/SOXX_1123 的 1 小时线（常规时段，*_adj 折过拆股）拼。
· BTC 4 小时线 = Coinbase 1 小时线按 UTC 0/4/8/12/16/20 点拼；日线 = Coinbase 日线（UTC）。
· 坏点：一根 30 分钟 / 1 小时线的最低价低于开收较小者的 85%（或最高价高于较大者的 115%），改成开收较小（较大）者。
· 美股日线：SPY、QQQ 用 market_ext_1105/指数ETF长历史_1120（开高低按复权系数折）；SOXX 用 *_adj 列。
"""
import os, gzip, json
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "K线"); os.makedirs(OUT, exist_ok=True)
ET = ZoneInfo("America/New_York"); 止 = "2021-12-31"
EARLY = {'2004-11-26', '2005-11-25', '2006-07-03', '2006-11-24', '2007-07-03', '2007-11-23', '2007-12-24', '2008-07-03', '2008-11-28',
         '2008-12-24', '2009-11-27', '2009-12-24', '2010-11-26', '2011-11-25', '2012-07-03', '2012-11-23', '2012-12-24', '2013-07-03',
         '2013-11-29', '2013-12-24', '2014-07-03', '2014-11-28', '2014-12-24', '2015-11-27', '2015-12-24', '2016-11-25', '2017-07-03',
         '2017-11-24', '2018-07-03', '2018-11-23', '2018-12-24', '2019-07-03', '2019-11-29', '2019-12-24', '2020-11-27', '2020-12-24', '2021-11-26'}


def 清(df):
    lo = np.minimum(df.o, df.c); hi = np.maximum(df.o, df.c)
    df.loc[df.l < 0.85 * lo, "l"] = lo; df.loc[df.h > 1.15 * hi, "h"] = hi
    return df


def 合四小时_美股(df):
    """df: 列 t(ET datetime), o,h,l,c,v；每根是 30 分钟或 1 小时、常规时段内"""
    df = df.copy(); df["d"] = df.t.dt.strftime("%Y-%m-%d"); hm = df.t.dt.hour * 60 + df.t.dt.minute
    df = df[(hm >= 570) & (hm < 960) & ~(df.d.isin(EARLY) & (hm >= 780))]
    hm = df.t.dt.hour * 60 + df.t.dt.minute; df["k"] = np.where(hm < 810, 0, 1)
    g = df.groupby(["d", "k"], sort=True).agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"), v=("v", "sum")).reset_index()
    g["时间"] = pd.to_datetime(g.d) + pd.to_timedelta(np.where(g.k == 0, 9.5, 13.5), unit="h")
    return g[["时间", "o", "h", "l", "c", "v"]].set_index("时间")


def 美股30分钟(t):
    rows = []
    for f, years in (("raw_343_2004_2014_1120.json.gz", range(2004, 2022)), ("raw_343_1120.json.gz", range(2004, 2022))):
        r = json.load(gzip.open(os.path.join(ROOT, "probe/ETF和币_1120", f)))
        for y in years:
            for tk in ((t, "QQQQ") if t == "QQQ" else (t,)):
                for x in r.get(f"m30|{tk}|{y}", []):
                    rows.append(x[:6])
        del r
    df = pd.DataFrame(rows, columns=["ts", "o", "h", "l", "c", "v"]).drop_duplicates("ts").sort_values("ts")
    df["t"] = pd.to_datetime(df.ts, unit="ms", utc=True).dt.tz_convert(ET).dt.tz_localize(None)
    df = df[df.t <= 止 + " 23:59"]
    return 清(df)


def 美股日线(t):
    if t == "SOXX":
        d = pd.read_csv(os.path.join(ROOT, "market_ext_1105/SOXX_1123/日线/SOXX_日线.csv"), parse_dates=["date"]).set_index("date")
        d = d[d.index <= 止]; x = pd.DataFrame({"o": d.open_adj, "h": d.high_adj, "l": d.low_adj, "c": d.close_adj, "v": d.volume_adj})
    else:
        d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/指数ETF长历史_1120/{t}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index()
        d = d[d.index <= 止]; k = d.adjusted_close / d.close
        x = pd.DataFrame({"o": d.open * k, "h": d.high * k, "l": d.low * k, "c": d.adjusted_close, "v": d.volume})
    lo = np.minimum(x.o, x.c); hi = np.maximum(x.o, x.c); x.loc[x.l < 0.7 * lo, "l"] = lo; x.loc[x.h > 1.3 * hi, "h"] = hi
    x.index.name = "时间"; return x


if __name__ == "__main__":
    for t in ("QQQ", "SPY"):
        h4 = 合四小时_美股(美股30分钟(t)); h4.to_parquet(os.path.join(OUT, f"{t}_4h.parquet")); print(t, "4h", h4.index[0], h4.index[-1], len(h4))
        dd = 美股日线(t); dd.to_parquet(os.path.join(OUT, f"{t}_1d.parquet")); print(t, "1d", dd.index[0].date(), dd.index[-1].date(), len(dd))
    ps = []
    for y in range(2003, 2022):
        p = pd.read_parquet(os.path.join(ROOT, f"market_ext_1105/SOXX_1123/小时线/SOXX_{y}.parquet")); ps.append(p[p.session == "regular"])
    p = pd.concat(ps).reset_index(drop=True); p["t"] = p.time_utc.dt.tz_convert(ET).dt.tz_localize(None)
    s = 清(pd.DataFrame({"t": p.t, "o": p.open_adj, "h": p.high_adj, "l": p.low_adj, "c": p.close_adj, "v": p.volume_adj}))
    s = s[s.t <= 止 + " 23:59"]
    h4 = 合四小时_美股(s); h4.to_parquet(os.path.join(OUT, "SOXX_4h.parquet")); print("SOXX 4h", h4.index[0], h4.index[-1], len(h4))
    dd = 美股日线("SOXX"); dd.to_parquet(os.path.join(OUT, "SOXX_1d.parquet")); print("SOXX 1d", dd.index[0].date(), dd.index[-1].date(), len(dd))
    r = json.load(gzip.open(os.path.join(ROOT, "probe/ETF和币_1120/raw_345_币1小时线_Coinbase_1121.json.gz")))["BTC-USD"]
    b = pd.DataFrame(r, columns=["ts", "l", "h", "o", "c", "v"]).drop_duplicates("ts").sort_values("ts")   # Coinbase：时间、低、高、开、收、量
    b["t"] = pd.to_datetime(b.ts, unit="s"); b = 清(b)
    b["k"] = b.t.dt.floor("4h")
    h4 = b.groupby("k").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"), v=("v", "sum"), n=("o", "size"))
    h4 = h4[h4.n >= 3].drop(columns="n"); h4.index.name = "时间"; h4.to_parquet(os.path.join(OUT, "BTC_4h.parquet")); print("BTC 4h", h4.index[0], h4.index[-1], len(h4))
    d = pd.read_csv(os.path.join(ROOT, "probe/Lin复盘对照_1122/BTC日线_Coinbase.csv"), parse_dates=["t"]).set_index("t")
    d = d.rename(columns={"open": "o", "high": "h", "low": "l", "close": "c", "volume": "v"}); d.index.name = "时间"
    d.to_parquet(os.path.join(OUT, "BTC_1d.parquet")); print("BTC 1d", d.index[0].date(), d.index[-1].date(), len(d))
