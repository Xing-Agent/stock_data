# -*- coding: utf-8 -*-
"""《1031》补取（跑批-5 · 2026-12-11）：小时线全量 2015 年起只有一千五百来只（没有 MSFT、AAPL 这类大票），市值算不出来。
改从三处没折算的日线取月末收盘和拆股：exam_pre2016_1107（2004–2015）、exam_1042（2016 起）、market_ext_1105（各票各自的区间）。
一读进来就把 2022 年以后的行删掉。拆股系数 af(t) = t 以后到 2021-12-31 之间各次拆股比例的乘积（两天之间的比值 = 中间拆了多少）。
输出 $XING_CACHE/月末原价_合_1211.parquet：有日线的用日线，没有的用小时线那份。"""
import os, json, gzip, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); CACHE = os.environ.get("XING_CACHE", "/tmp/w")
syms = set()
for g in ("一", "二"):
    syms |= set(np.load(os.path.join(ROOT, f"probe/大盘强弱换尺子_1201/数_{g}.npz"), allow_pickle=True)["syms"])
def 读日线(s):
    rows = []
    for d in ("exam_pre2016_1107", "exam_1042", "market_ext_1105"):
        for fn in ("daily.json.gz", "daily.json"):
            p = os.path.join(ROOT, d, s, fn)
            if os.path.exists(p):
                J = json.load(gzip.open(p) if fn.endswith("gz") else open(p)); x = J["data"] if isinstance(J, dict) else J
                rows += [(r["date"], r["close"], r.get("split_coefficient") or 1.0) for r in x if r["date"] <= "2021-12-31" and r["date"] >= "2008-01-01"]
    if not rows: return None
    X = pd.DataFrame(rows, columns=["date", "close", "sc"]).drop_duplicates("date", keep="last").sort_values("date")
    X["date"] = pd.to_datetime(X.date); sc = np.array(X.sc.to_numpy(float), copy=True); sc[~(sc > 0)] = 1.0
    fut = np.r_[np.cumprod(sc[::-1])[::-1][1:], 1.0]          # t 以后（不含 t 当天）的拆股乘积
    X["af"] = fut; X["m"] = X.date.dt.to_period("M")
    return X.groupby("m").last().reset_index()[["date", "close", "af"]].assign(symbol=s)
L = [x for x in (读日线(s) for s in sorted(syms)) if x is not None]
D = pd.concat(L); print("日线有的票", D.symbol.nunique())
H = pd.read_parquet(os.path.join(CACHE, "月末原价_1211.parquet")); H = H[~H.symbol.isin(set(D.symbol))]
X = pd.concat([D, H])[["symbol", "date", "close", "af"]]; X.to_parquet(os.path.join(CACHE, "月末原价_合_1211.parquet")); print("合起来", X.symbol.nunique(), len(X))
