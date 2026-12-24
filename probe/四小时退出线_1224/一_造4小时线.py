"""把《1602》那批单子用到的票的 1 小时线（复权价，常规交易时段）拼成 4 小时线：每天两根，9:30~13:30 一根、13:30~16:00 一根（美东时间）。
复权价和 probe/大盘强弱换尺子_1201/数_*.npz 对得上（抽过 AAL 2018-03-01、AAPL 2010-03-01）。只读到 2021-12-31。"""
import os, glob, numpy as np, pandas as pd
ROOT = "/home/claude/stock_data"; HERE = os.path.dirname(os.path.abspath(__file__))
D = pd.read_csv(f"{ROOT}/probe/近的退出线_1224/逐笔_退出线.csv")
for 段, 码, 文件 in (("2005–2014", "一", sorted(glob.glob(f"{ROOT}/market_ext_1105/小时线_2005_2014_池子_1129/*.parquet")) + sorted(glob.glob(f"{ROOT}/market_ext_1105/小时线_2005_2014_退市补的_1129/*.parquet"))),
                     ("2015–2021", "二", [f for f in sorted(glob.glob(f"{ROOT}/market_ext_1105/小时线_1119/全量_2015_2025/20*.parquet")) if os.path.basename(f)[:4] <= "2021"])):
    z = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{码}.npz", allow_pickle=True); syms = z["syms"]
    want = set(syms[D[D.段 == 段].j.unique()])
    out = []
    for f in 文件:
        h = pd.read_parquet(f, columns=["symbol", "time_utc", "session", "open_adj", "high_adj", "low_adj", "close_adj"])
        h = h[(h.session == "regular") & h.symbol.isin(want)]
        if h.empty: continue
        t = h.time_utc.dt.tz_convert("America/New_York"); h = h.assign(日=t.dt.normalize().dt.tz_localize(None), 根=np.where(t.dt.hour * 60 + t.dt.minute < 13 * 60 + 30, 0, 1))
        h = h.sort_values(["symbol", "time_utc"])
        g = h.groupby(["symbol", "日", "根"]).agg(开=("open_adj", "first"), 高=("high_adj", "max"), 低=("low_adj", "min"), 收=("close_adj", "last")).reset_index()
        out.append(g); print(段, os.path.basename(f), len(g), flush=True)
    G = pd.concat(out).drop_duplicates(["symbol", "日", "根"]).sort_values(["symbol", "日", "根"])
    G.to_parquet(os.path.join(HERE, f"四小时线_{码}.parquet"), index=False)
    print(段, "要的票", len(want), "有 4 小时线的", G.symbol.nunique(), G.日.min(), G.日.max())
