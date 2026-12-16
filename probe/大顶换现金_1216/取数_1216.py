# -*- coding: utf-8 -*-
"""SPY / QQQ 复权日线（1993 起，接 Polygon），3 个月国债利率，流动性池「站上 50 日线占比」。全部只到 2021-12-31。"""
import pandas as pd, numpy as np
R = "/home/claude/stock_data/"
END = "2021-12-31"
def etf(sym):
    a = pd.read_csv(R + f"market_ext_1105/指数ETF_1993起_1122/{sym}_日线_1993起.csv", usecols=["date", "adjusted_close"])
    b = pd.read_csv(R + f"market_ext_1105/ETF和币_1120/日线/{sym}_日线.csv", usecols=["date", "adjusted_close"])
    a = a[a.date < "2003-09-10"]; b = b[(b.date >= "2003-09-10") & (b.date <= END)]
    k = b.adjusted_close.iloc[0] / pd.read_csv(R + f"market_ext_1105/指数ETF_1993起_1122/{sym}_日线_1993起.csv").set_index("date").adjusted_close.get("2003-09-10", np.nan) if False else None
    s = pd.concat([a, b]).set_index("date").adjusted_close
    # 接缝：用 2003-09-09 → 2003-09-10 两边各自的日涨跌把 Yahoo 段缩放到 Polygon 段
    ya = pd.read_csv(R + f"market_ext_1105/指数ETF_1993起_1122/{sym}_日线_1993起.csv").set_index("date").adjusted_close
    po = pd.read_csv(R + f"market_ext_1105/ETF和币_1120/日线/{sym}_日线.csv").set_index("date").adjusted_close
    ratio = po.loc["2003-09-10"] / ya.loc["2003-09-09"] if "2003-09-10" in ya.index else None
    scale = po.loc["2003-09-10"] / (ya.loc["2003-09-09"] * (1 + 0))  # 先按 9-09 收盘对齐，再看接缝那天涨跌是否离谱
    s.loc[:"2003-09-09"] = s.loc[:"2003-09-09"] * (po.loc["2003-09-10"] / po.loc["2003-09-10"])  # 占位，下面重算
    return ya[ya.index < "2003-09-10"], po[(po.index >= "2003-09-10") & (po.index <= END)]
out = {}
for sym in ["SPY", "QQQ"]:
    ya, po = etf(sym)
    # Yahoo 和 Polygon 在重叠段（2003-09-10~）比值近似常数（README：SPY 0.99997），用重叠第一天的比值接
    yfull = pd.read_csv(R + f"market_ext_1105/指数ETF_1993起_1122/{sym}_日线_1993起.csv").set_index("date").adjusted_close
    pfull = pd.read_csv(R + f"market_ext_1105/ETF和币_1120/日线/{sym}_日线.csv").set_index("date").adjusted_close
    ov = sorted(set(yfull.index) & set(pfull.index))
    k = pfull.loc[ov[0]] / yfull.loc[ov[0]] if ov else 1.0
    s = pd.concat([ya * k, po]); s.index = pd.to_datetime(s.index); out[sym] = s.sort_index()
    print(sym, s.index[0].date(), s.index[-1].date(), len(s), "接缝系数", round(k, 5), "重叠天数", len(ov))
px = pd.DataFrame(out)
tb = pd.read_csv(R + "market_ext_1105/FRED_1125/DGS3MO.csv"); tb = tb[tb.DGS3MO != "."]
tb["date"] = pd.to_datetime(tb.observation_date); tb = tb[tb.date <= END].set_index("date").DGS3MO.astype(float)
px["利率"] = tb.reindex(px.index).ffill()
# 宽度：流动性池里收盘价 ≥ $5 的票，站上自己 50 日线的占比
parts = []
for seg, lo, hi in [("一", "2005-01-01", "2013-03-31"), ("二", "2013-04-01", END)]:
    d = pd.read_parquet(f"/tmp/w2/日线_{seg}.parquet", columns=["symbol", "date", "close", "close_raw"])
    d = d[d.date <= END].sort_values(["symbol", "date"])
    d["ma50"] = d.groupby("symbol").close.transform(lambda x: x.rolling(50).mean())
    d = d[d.ma50.notna() & (d.close_raw >= 5) & (d.date >= lo) & (d.date <= hi)]
    g = d.groupby("date").apply(lambda x: pd.Series({"宽度": (x.close > x.ma50).mean() * 100, "票数": len(x)}))
    parts.append(g)
w = pd.concat(parts); w.index = pd.to_datetime(w.index)
px = px.join(w, how="left")
px.to_parquet("out/行情_1993_2021.parquet")
print(px.loc["2005":].宽度.describe().round(1).to_dict(), px.票数.min(), px.票数.max())
print(px.tail(2))
