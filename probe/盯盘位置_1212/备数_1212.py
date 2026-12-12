# -*- coding: utf-8 -*-
"""盯-10/11 备数（预备-盯盘，2026-12-12，北京时间）。

美股 ETF：QQQ、SPY、SMH、IWM。
  - 日线：market_ext_1105/ETF和币_1120/日线/*.csv，原始价，只读到 2021-12-31（读进来立刻截掉，2022 起不碰）。从 2006 年起（IWM 2005-06 拆过股，避开）。
  - 15 分钟线：盘中线_2016_2021_1209，常规时段。每天乘「日线收盘 ÷ 当天最后一根收盘」折回日线口径（SMH 那段 REST 价被后来的拆股折过，这样折回来）。
币：BTC、ETH。
  - 15 分钟线：Binance 永续（BTC 2019-09-08 起、ETH 2019-11-27 起）。
  - 日线：按 UTC 日（北京 08:00 收线）由 15 分钟线拼；永续上线前用 Coinbase 现货 15 分钟线拼（只当预热，算核心位置用）。
输出 /tmp/w/位置_备数.pkl：{名字: dict(日=DataFrame(日期,O,H,L,C), 盘=DataFrame(t, 日序, 开高低收, 标签))}
"""
import glob, os, pickle
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXT = os.path.join(ROOT, "market_ext_1105")
封存 = "2021-12-31"


def etf(t, x15):
    d = pd.read_csv(os.path.join(EXT, "ETF和币_1120/日线/%s_日线.csv" % t), usecols=["date", "open", "high", "low", "close"])
    d["date"] = d["date"].astype(str).str[:10]
    d = d[(d.date >= "2006-01-01") & (d.date <= 封存)].reset_index(drop=True)
    d.columns = ["日期", "O", "H", "L", "C"]
    b = x15[x15.ticker == t].copy()
    b = b[b.date <= 封存]
    last = b.groupby("date").close.transform("last")
    m = b.date.map(dict(zip(d.日期, d.C)))
    f = (m / last).values
    for c in ["open", "high", "low", "close"]:
        b[c] = b[c].values * f
    idx = dict(zip(d.日期, range(len(d))))
    b["日序"] = b.date.map(idx)
    b = b.dropna(subset=["日序"])
    b["日序"] = b.日序.astype(int)
    # 美东时间
    b["t"] = pd.to_datetime(b.date + " " + b.time_et).dt.tz_localize("America/New_York")
    b = b.sort_values("t")
    盘 = pd.DataFrame({"t": b.t.values, "日序": b.日序.values, "O": b.open.values, "H": b.high.values, "L": b.low.values, "C": b.close.values})
    盘["t"] = pd.to_datetime(盘.t, utc=True)
    return dict(日=d, 盘=盘, 类="美股")


def coin(s):
    fs = sorted(glob.glob(os.path.join(EXT, "币_15分钟线和资金费_1122/永续15分钟_Binance/%s_*.parquet" % s)))
    p = pd.concat([pd.read_parquet(f) for f in fs])
    p["t"] = pd.to_datetime(p.time_utc, utc=True)
    p = p.sort_values("t").drop_duplicates("t")
    p0 = p.t.iloc[0]
    sp = pd.concat([pd.read_parquet(os.path.join(EXT, "币_15分钟线和资金费_1122/现货15分钟_Coinbase/%s_%d.parquet" % (s, y))) for y in (2018, 2019)])
    sp["t"] = pd.to_datetime(sp.time_utc, utc=True)
    sp = sp[sp.t < p0]
    allb = pd.concat([sp[["t", "open", "high", "low", "close"]], p[["t", "open", "high", "low", "close"]]]).sort_values("t")
    allb["日期"] = allb.t.dt.strftime("%Y-%m-%d")
    d = allb.groupby("日期").agg(O=("open", "first"), H=("high", "max"), L=("low", "min"), C=("close", "last")).reset_index()
    idx = dict(zip(d.日期, range(len(d))))
    盘 = pd.DataFrame({"t": p.t.values, "O": p.open.values, "H": p.high.values, "L": p.low.values, "C": p.close.values})
    盘["t"] = pd.to_datetime(盘.t, utc=True)
    盘["日序"] = 盘.t.dt.strftime("%Y-%m-%d").map(idx).astype(int)
    return dict(日=d, 盘=盘[["t", "日序", "O", "H", "L", "C"]], 类="币")


if __name__ == "__main__":
    fs = sorted(glob.glob(os.path.join(EXT, "盘中线_2016_2021_1209/十五分钟_*.parquet")))
    T = ["QQQ", "SPY", "SMH", "IWM"]
    x15 = pd.concat([pd.read_parquet(f, filters=[("ticker", "in", T)]) for f in fs])
    out = {t: etf(t, x15) for t in T}
    for s in ["BTC", "ETH"]:
        out[s] = coin(s)
    os.makedirs("/tmp/w", exist_ok=True)
    pickle.dump(out, open("/tmp/w/位置_备数.pkl", "wb"))
    for k, v in out.items():
        print(k, len(v["日"]), v["日"].日期.iloc[0], v["日"].日期.iloc[-1], len(v["盘"]), v["盘"].t.iloc[0], v["盘"].t.iloc[-1])
