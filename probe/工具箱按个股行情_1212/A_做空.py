"""A 包续：《994》做空五样（单笔结果现成），个股、指数 ETF 分开，贴行情重分。「不用这样工具」= 不做空 = 0R。持有最长 20 天为主，120 天在 csv 里。"""
import os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import 分组算 as F, 行情标签 as G
主档 = {"S1 第四阶段才空": "150日线比20天前低", "S2 熊市旗形下破": "旗杆跌≥10%", "S3 假突破诱多后空": "箱顶看63天", "S5 最后一个平台失败": "放量1.5倍", "S4 挑最弱的板块空": "63天最弱1只"}
rows = []
D = {s: F.贴(pd.read_parquet(f"{F.ROOT}/probe/工具箱进场_1206/out/空单_{s}.parquet"), s) for s in ("一", "二")}
# ETF：照《994》做空五样_1206.py 的读法重建 j/t 对应的价格矩阵
ETFS = ["SPY", "QQQ", "DIA", "IWM", "SMH", "KRE", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY"]
P = {s: pd.read_csv(f"{F.ROOT}/market_ext_1105/ETF和币_1120/日线/{s}_日线.csv", parse_dates=["date"]).set_index("date").loc[:"2021-12-31"] for s in ETFS}
idx = P["SPY"].index; H, L, C = (pd.DataFrame({s: P[s][f] for s in ETFS}).reindex(idx).to_numpy(float) for f in ("high_adj", "low_adj", "close_adj"))
X = G.全部(H, L, C, idx.astype(str)); X["大盘"] = np.repeat(G.周线30(C[:, [0]], idx.astype(str)), C.shape[1], axis=1)
E = pd.read_parquet(f"{F.ROOT}/probe/工具箱进场_1206/out/空单_ETF.parquet")
assert (np.array(ETFS)[E.j.values] == E.票.values).all() and (idx[E.t.values] == pd.to_datetime(E.信号日.values)).all()
for k, M in X.items(): E[k] = M[E.t.values, E.j.values]
ES = {"一": E[(E.信号日 >= "2005-01-01") & (E.信号日 <= "2014-12-31")], "二": E[E.信号日 >= "2015-01-01"]}
for 池, DD in (("个股", D), ("指数ETF", ES)):
    for 样 in sorted(DD["一"].样.unique()):
        for 档 in sorted(DD["一"].loc[DD["一"].样 == 样, "档"].unique()):
            for md in (20, 120):
                for 定义 in ("周线30", "日线150", "摆动", "大盘"):
                    段们 = {s: (DD[s][(DD[s].样 == 样) & (DD[s].档 == 档) & (DD[s].最长 == md)], None) for s in DD}
                    if min(len(v[0]) for v in 段们.values()) == 0: continue
                    主 = 档 == 主档.get(样) and md == 20
                    rows += [dict(r, 池=池, 最长=md) for r in F.报(样, 档 + ("（主档）" if 主 else ""), 段们, 定义, base=None, 带分位=(主 or 定义 == "周线30"))]
T = pd.DataFrame(rows); T.to_csv(os.path.join(HERE, "A_做空.csv"), index=False)
J = pd.concat([F.判(T[T.池 == p], d).assign(定义=d, 池=p) for p in ("个股", "指数ETF") for d in ("周线30", "日线150", "摆动", "大盘")]); J.to_csv(os.path.join(HERE, "A_做空_判.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(J[J.档.str.contains("主档") & (J.定义 == "周线30")].to_string())
print(T[T.档.str.contains("主档") & (T.定义 == "周线30")][["池", "工具", "段", "行情", "笔数", "胜率pct", "每笔R", "打乱分位"]].to_string())
