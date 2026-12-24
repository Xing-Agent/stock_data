import numpy as np, pandas as pd
A = pd.DataFrame(pd.read_pickle("逐笔_先卖一部分.pkl")); rows = []
键 = [f"{g}% 卖{f}" for g in (15, 20, 30) for f in ("三分之一", "一半")]
for 段, g0 in A.groupby("段"):
    for 行 in ("合计", 1, -1, 0):
        g = g0 if 行 == "合计" else g0[g0.行情 == 行]
        big = g.现行吐回pct >= 15
        for k in 键:
            tr = g[k + "_触发"] == 1; real = g[k + "_多赚pct"].mean()
            # 随机：触发了的单子换成随便一天卖同样比例；没触发的算 0
            M = np.zeros((200, len(g)))
            for i, v in enumerate(g[k + "_随机200"].values):
                if isinstance(v, list) and len(v) == 200: M[:, i] = v
            dm = M.mean(axis=1)
            rows.append(dict(段=段, 行情={1: "涨", -1: "跌", 0: "横盘"}.get(行, 行), 笔数=len(g), 现行每笔赚pct=round(g.现行赚pct.mean(), 2), 规则=k,
                             触发占比=round(tr.mean() * 100, 1), 每笔多赚pct=round(real, 2), 只看触发的多赚pct=round(g.loc[tr, k + "_多赚pct"].mean(), 2) if tr.any() else None,
                             触发里多赚为正=round((g.loc[tr, k + "_多赚pct"] > 0).mean() * 100, 1) if tr.any() else None,
                             吐回大的单子多赚=round(g.loc[big, k + "_多赚pct"].mean(), 2), 其余单子多赚=round(g.loc[~big, k + "_多赚pct"].mean(), 2),
                             随机每笔多赚pct=round(float(dm.mean()), 2), 比随机好的分位=round(float((dm < real).mean() * 100), 1)))
pd.DataFrame(rows).to_csv("表_先卖一部分.csv", index=False)
pd.set_option("display.width", 320); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 200)
T = pd.DataFrame(rows); print(T[T.行情 == "合计"].to_string()); print(T[T.行情 != "合计"][["段", "行情", "笔数", "规则", "每笔多赚pct", "比随机好的分位"]].to_string())
B = pd.read_csv("表_等回踩加放量.csv"); print(B[B.行情 == "合计"][["段", "上法", "笔数", "一年几笔", "每笔平均R", "利润因子", "整笔赚钱占比", "随机①同一天换票_每笔R", "随机①同一天换票_分位", "随机②同一只票往后1到20天_每笔R", "随机②同一只票往后1到20天_分位"]].to_string())
print(B[B.行情 != "合计"][["段", "上法", "行情", "笔数", "每笔平均R", "随机①同一天换票_分位", "随机②同一只票往后1到20天_分位"]].to_string())
print(A.groupby("段").agg(n=("现行赚pct", "size"), 现行=("现行赚pct", "mean"), 最高浮盈中位=("现行最高浮盈pct", "median")))
