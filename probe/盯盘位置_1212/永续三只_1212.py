# -*- coding: utf-8 -*-
"""盯-10、盯-11 在币安美股永续 QQQUSDT、SOXLUSDT、TQQQUSDT 上重跑（预备-盯盘，2026-12-12，北京时间）。
数据：market_ext_1105/币安美股永续_1212/（《927》），15 分钟线，24 小时连续、周末也交易。主-策略 12-12 14:10 指定用这份（2026 年的数据）。
日线 = 按 UTC 零点（北京 08:00）由 15 分钟线拼，只用永续自己的历史（不拿美股 2022 年以后的现货补，那段封存）。
规则、档位、出场、成本、随机对照全部照 位置_1212.py / 随机_1212.py。逐笔全列。
用法：python3 永续三只_1212.py
"""
import os, itertools
import numpy as np, pandas as pd
import 位置_1212 as W

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
SRC = os.path.join(ROOT, "market_ext_1105/币安美股永续_1212")
rng = np.random.default_rng(1212)


def 读(s):
    b = pd.read_csv(os.path.join(SRC, s, "15m.csv.gz"), usecols=["open_time", "open", "high", "low", "close"])
    b["t"] = pd.to_datetime(b.open_time, unit="ms", utc=True)
    b["日期"] = b.t.dt.strftime("%Y-%m-%d")
    d = b.groupby("日期").agg(O=("open", "first"), H=("high", "max"), L=("low", "min"), C=("close", "last")).reset_index()
    idx = dict(zip(d.日期, range(len(d))))
    盘 = pd.DataFrame({"t": b.t, "日序": b.日期.map(idx).astype(int), "O": b.open, "H": b.high, "L": b.low, "C": b.close})
    return dict(日=d, 盘=盘, 类="币")


def 随机(r, 盘):
    arr = (盘.O.values, 盘.H.values, 盘.L.values, 盘.C.values, 盘.日序.values)
    cand = np.arange(len(盘) - 30); rs = []
    for _ in range(10):
        i = int(rng.choice(cand)); E = arr[3][i]; s = r.方向
        S = E * (1 - s * r.风险占价); T1 = E * (r.T1 / r.E); T2 = E * (r.T2 / r.E); R = abs(E - S)
        a = W.走(arr, i, arr[4][i], s, E, S, T1, T2); b = W.走(arr, i, arr[4][i], s, E, S, E + s * 1.5 * R, E + s * 3 * R)
        if a is None or b is None: continue
        rs.append((a[0], b[0]))
    return np.mean(rs, axis=0) if rs else (np.nan, np.nan)


if __name__ == "__main__":
    out = []
    for s in ["QQQ", "SOXL", "TQQQ"]:
        D = 读(s); 核心, A = W.核心位置表(D["日"])
        for 粒, k, m, 缓 in itertools.product(["15m", "1h"], [2, 3, 4], [2, 4, 8], [0.0, 0.1, 0.25]):
            df = W.跑一个(s + "USDT", D, 粒, k, m, 核心, A, 缓)
            if len(df) == 0: continue
            if not (m == 4): df = df[df.种 == "真突破回踩"]
            out.append(df)
        A_ = pd.concat([x for x in out if x.名.iloc[0] == s + "USDT"])
        main = A_[(A_.k == 3) & (A_.m == 4)]
        rr = np.array([随机(r, D["盘"]) for r in main.itertuples()])
        A_.loc[main.index[:0], "随RA"] = np.nan
        out = [x for x in out if x.名.iloc[0] != s + "USDT"] + [A_.assign(随RA=np.nan, 随RB=np.nan)]
        out[-1].loc[(out[-1].k == 3) & (out[-1].m == 4), ["随RA", "随RB"]] = rr if len(rr) else np.nan
        print(s, "日线", len(D["日"]), D["日"].日期.iloc[0], D["日"].日期.iloc[-1], "单子", len(A_), "主档", len(main), flush=True)
    X = pd.concat(out, ignore_index=True)
    X["t"] = pd.to_datetime(X.t, utc=True)
    bj = X.t.dt.tz_convert("Asia/Shanghai"); et = X.t.dt.tz_convert("America/New_York"); em = et.dt.hour * 60 + et.dt.minute; wk = et.dt.weekday < 5
    X["北京时间"] = bj.dt.strftime("%Y-%m-%d %H:%M"); X["北京小时"] = bj.dt.hour
    X["时段"] = np.select([~wk, wk & (em >= 240) & (em < 570), wk & (em >= 570) & (em < 600), wk & (em >= 600) & (em < 960)],
                        ["周末（美东周六日）", "美股盘前 04:00-09:30", "美股开盘头30分钟", "美股盘中 10:00-16:00"], "美股收盘后和夜里")
    X["北京7到9点"] = (bj.dt.hour >= 7) & (bj.dt.hour < 9)
    X.to_parquet(os.path.join(OUT, "永续三只_逐笔全部档_1212.parquet"))
    主 = X[(X.k == 3) & (X.m == 4) & (X.粒 == "15m") & (X.缓 == 0.1)].sort_values(["名", "t"])
    cols = ["名", "北京时间", "时段", "组", "种", "方向", "E", "S", "P", "T1", "T2", "风险占价", "区间ATR", "RA", "RB", "毛A", "毛B", "随RA", "随RB"]
    主[cols].round(4).to_csv(os.path.join(OUT, "永续三只_逐笔_主档_15分钟_缓冲0.1_1212.csv"), index=False, encoding="utf-8-sig")

    def 汇(g):
        return pd.Series(dict(笔数=len(g), 胜率A=(g.RA > 0).mean() * 100, 每笔RA=g.RA.mean(), 中位RA=g.RA.median(), 胜率B=(g.RB > 0).mean() * 100, 每笔RB=g.RB.mean(),
                              不扣成本RA=g.毛A.mean(), 不扣成本RB=g.毛B.mean(), 随机RA=g.随RA.mean(), 随机RB=g.随RB.mean(), 风险占价pct=g.风险占价.median() * 100))
    M = X[(X.k == 3) & (X.m == 4)]
    t10 = M.groupby(["名", "粒", "缓", "种", "组"]).apply(汇).round(3).reset_index()
    t10.to_csv(os.path.join(OUT, "永续三只_盯10_总表_1212.csv"), index=False, encoding="utf-8-sig")
    m15 = M[M.粒 == "15m"]
    t11 = pd.concat([m15.groupby(["缓", "时段"]).apply(汇).reset_index().rename(columns={"时段": "分组"}),
                     m15.groupby(["缓", "北京7到9点"]).apply(汇).reset_index().rename(columns={"北京7到9点": "分组"}).assign(分组=lambda x: "北京7到9点=" + x.分组.astype(str))]).round(3)
    t11.to_csv(os.path.join(OUT, "永续三只_盯11_时间_1212.csv"), index=False, encoding="utf-8-sig")
    K = X[X.组 == "核心"].groupby(["粒", "缓", "种", "k", "m"]).agg(笔数=("RA", "size"), 每笔RA=("RA", "mean"), 每笔RB=("RB", "mean")).round(3).reset_index()
    K.to_csv(os.path.join(OUT, "永续三只_相邻档_核心_1212.csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 250)
    print(t10[(t10.粒 == "15m") & (t10.缓 == 0.1)].to_string()); print(t11[t11.缓 == 0.1].to_string())
