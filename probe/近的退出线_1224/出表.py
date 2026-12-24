import numpy as np, pandas as pd
ROOT = "/home/claude/stock_data"; FEE = 0.0005
D = pd.read_csv("逐笔_退出线.csv"); 规则 = ["A 跌破最近支撑", "B 跌破 20 日线", "C 回落 2ATR", "C 回落 3ATR", "C 回落 4ATR"]; rows = []
# 重新取出场价，算每次随机抽样的整体平均（为了分位）
for 段, 段码 in (("2005–2014", "一"), ("2015–2021", "二")):
    C = np.load(f"{ROOT}/probe/大盘强弱换尺子_1201/数_{段码}.npz", allow_pickle=True)["C"].astype(float)
    d0 = D[D.段 == 段].reset_index(drop=True); rng = np.random.default_rng(16021)
    # 每笔 200 个随机日
    RD = np.zeros((200, len(d0)))
    for i, r in d0.iterrows():
        days = np.arange(r.起点 + 1, r.现行出场); days = days[np.isfinite(C[days, r.j])] if len(days) else days
        if len(days) == 0: continue
        p0 = C[r.起点, r.j]; po = C[r.现行出场, r.j]; base = (po * (1 - FEE) - p0) / p0 * 100
        ph = C[rng.choice(days, 200), r.j]; RD[:, i] = (0.5 * ph * (1 - FEE) + 0.5 * po * (1 - FEE) - p0) / p0 * 100 - base
    for 行 in ("合计", 1, -1, 0):
        mk = np.ones(len(d0), bool) if 行 == "合计" else (d0.行情.values == 行)
        g = d0[mk]
        if len(g) == 0: continue
        base = dict(段=段, 行情={1: "涨", -1: "跌", 0: "横盘"}.get(行, 行), 笔数=len(g), 一年几笔=round(len(g) / (10 if 段码 == "一" else 7), 0),
                    现行_每笔赚pct=round(g.现行赚pct.mean(), 2), 现行_吐回pct=round(g.现行吐回pct.mean(), 1))
        for k in 规则:
            tr = g[k + "_触发"] == 1
            rm = RD[:, mk]; per = np.where(g[k + "_触发"].values == 1, 1, 0)
            dm = (rm * per).mean(axis=1)                       # 随机：只在规则真的先走一半的那些单子上，换成随便一天
            real = g[k + "_多赚pct"].mean()
            rows.append(dict(**base, 规则=k, 先走一半的占比=round(tr.mean() * 100, 1), 每笔多赚pct_全部摊开=round(real, 2),
                             每笔多赚pct_只看走了一半的=round(g.loc[tr, k + "_多赚pct"].mean(), 2) if tr.any() else None,
                             吐回pct=round(g[k + "_吐回pct"].mean(), 1), 少吐回pct点=round(g.现行吐回pct.mean() - g[k + "_吐回pct"].mean(), 1),
                             洗掉后60天内又创新高的占比=round(g.loc[tr, k + "_洗掉又涨回"].mean() * 100, 1) if tr.any() else None,
                             多赚为正的占比=round((g.loc[tr, k + "_多赚pct"] > 0).mean() * 100, 1) if tr.any() else None,
                             随机同样走一半_每笔多赚pct=round(float(dm.mean()), 2), 比随机好的分位=round(float((dm < real).mean() * 100), 1)))
pd.DataFrame(rows).to_csv("表_退出线.csv", index=False)
pd.set_option("display.width", 320); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 200)
print(pd.DataFrame(rows).to_string())
