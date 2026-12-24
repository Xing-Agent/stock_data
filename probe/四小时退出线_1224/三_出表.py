import numpy as np, pandas as pd
A = pd.DataFrame(pd.read_pickle("逐笔.pkl")); rows = []
keys = [f"{v} n{n} k{k}" for v in ("4小时", "日线版") for n in (2, 3, 4) for k in (0.25, 0.5, 1.0)]
for 段, g0 in A.groupby("段"):
    for 行 in ("合计", 1, -1, 0):
        g = g0 if 行 == "合计" else g0[g0.行情 == 行]
        M = np.zeros((200, len(g)))
        for i, v in enumerate(g.随机200.values):
            if isinstance(v, list) and len(v) == 200: M[:, i] = v
        big = g.现行吐回pct >= 15
        for k in keys:
            tr = (g[k + "_触发"] == 1).values; real = g[k + "_多赚pct"].mean(); dm = (M * tr).mean(axis=1)
            rows.append(dict(段=段, 行情={1: "涨", -1: "跌", 0: "横盘"}.get(行, 行), 笔数=len(g), 现行每笔赚pct=round(g.现行赚pct.mean(), 2), 现行吐回pct=round(g.现行吐回pct.mean(), 1),
                             版本=k.split(" ")[0], 左右根数=int(k.split(" ")[1][1:]), 让几个ATR=float(k.split(" ")[2][1:]),
                             卖一半的占比=round(tr.mean() * 100, 1), 每笔多赚pct=round(real, 2), 只看卖了的=round(g.loc[tr, k + "_多赚pct"].mean(), 2) if tr.any() else None,
                             吐回pct=round(g[k + "_吐回pct"].mean(), 1), 吐回少了pct点=round(g.现行吐回pct.mean() - g[k + "_吐回pct"].mean(), 1),
                             卖完60天内又创新高=round(g.loc[tr, k + "_又创新高"].mean() * 100, 1) if tr.any() else None,
                             吐回大的单子多赚=round(g.loc[big, k + "_多赚pct"].mean(), 2), 其余单子多赚=round(g.loc[~big, k + "_多赚pct"].mean(), 2),
                             用4小时线的天数占比=round(g[k + "_用4小时线的天数占比"].mean() * 100, 1),
                             随机每笔多赚pct=round(float(dm.mean()), 2), 比随机好的分位=round(float((dm < real).mean() * 100), 1)))
T = pd.DataFrame(rows); T.to_csv("表_4小时退出线.csv", index=False)
pd.set_option("display.width", 330); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 300)
print(T[T.行情 == "合计"].drop(columns=["行情"]).to_string())
x = T[(T.行情 != "合计") & (T.左右根数 == 3) & (T.让几个ATR == 0.5)]; print(x[["段", "行情", "笔数", "版本", "卖一半的占比", "每笔多赚pct", "吐回少了pct点", "卖完60天内又创新高", "比随机好的分位"]].to_string())
print(A.groupby("段").有4小时线.mean())
