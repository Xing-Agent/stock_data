import numpy as np, pandas as pd
A = pd.DataFrame(pd.read_pickle("逐笔.pkl")); A["段"] = A.段.map({"一": "2005–2014", "二": "2015–2021"})
o = []
def p10(x): return np.nanpercentile(x, 10)
# ① 买法
r1 = []
for 段, g in A.groupby("段"):
    for 位, gg in (("全部", g), ("买时在 200 日线上", g[g.在200日线上 == 1]), ("买时在 200 日线下", g[g.在200日线上 == 0])):
        for 走 in ("不走", "卡走"):
            for 名, k in [("一次买满", "一次"), ("三次（跌 8%）", "三次8"), ("三次（跌 10%，卡里）", "三次10"), ("三次（跌 15%）", "三次15")] + ([("三次，后两次随便哪天", "随机三次")] if 走 == "不走" else []):
                r1.append(dict(段=段, 买时=位, 笔数=len(gg), 走法={"不走": "拿到期（两年或段末）", "卡走": "照卡里的走法"}[走], 买法=名, 平均盈亏pct=round(gg[f"{k}_{走}_盈亏"].mean(), 1),
                               盈亏中位=round(gg[f"{k}_{走}_盈亏"].median(), 1), 平均最深浮亏=round(gg[f"{k}_{走}_最深"].mean(), 1), 最差一成的最深浮亏=round(p10(gg[f"{k}_{走}_最深"]), 1),
                               三次都买进的占比=round((gg[f"{k}_{走}_投入"] > 0.99).mean() * 100, 1) if f"{k}_{走}_投入" in gg else None))
pd.DataFrame(r1).to_csv("表一_分三次买.csv", index=False)
# ② 营收
r2 = []
for 段, g in A.groupby("段"):
    h = g[g.有营收数据 == 1]
    for n in (1, 2, 3):
        tr = h[f"营收{n}_卖日"] > 0; t = h[tr]
        diff = (t[f"营收{n}_盈亏"] - t.不走_盈亏).mean() if len(t) else np.nan
        M = np.array([v for v in t[f"营收{n}_随机200"]]) if len(t) else np.zeros((0, 200)); dm = (M.mean(axis=0) - t.不走_盈亏.mean()) if len(t) else np.zeros(200)
        r2.append(dict(段=段, 规则=f"营收同比连 {n} 季为负就全卖", 有营收数据的笔数=len(h), 触发占比=round(tr.mean() * 100, 1), 全部摊开每笔多赚=round((h[f"营收{n}_盈亏"] - h.不走_盈亏).mean(), 2),
                       触发的每笔多赚=round(diff, 2), 随便一天卖_每笔多赚=round(float(dm.mean()), 2), 比随机好的分位=round(float((dm < diff).mean() * 100), 1),
                       卖后半年平均涨跌=round(t[f"营收{n}_卖后半年涨跌"].mean(), 1) if len(t) else None, 卖后半年还涨了的占比=round((t[f"营收{n}_卖后半年涨跌"] > 0).mean() * 100, 1) if len(t) else None,
                       卖后半年最低平均=round(t[f"营收{n}_卖后半年最低"].mean(), 1) if len(t) else None))
pd.DataFrame(r2).to_csv("表二_营收走.csv", index=False)
# ③ 跌破大低点
r3 = []
for 段, g in A.groupby("段"):
    r3.append(dict(段=段, 规则="不动（拿到期）", 低点看几天="", 触发占比=None, 平均盈亏pct=round(g.不走_盈亏.mean(), 1), 平均最深浮亏=round(g.不动_最深.mean(), 1), 最差一成的最深浮亏=round(p10(g.不动_最深), 1)))
    for N in (60, 120, 240):
        for 法 in ("留一半", "全卖"):
            tr = g[f"低{N}{法}_卖日"] > 0; d = dict(段=段, 规则=f"跌破就{法}", 低点看几天=N, 触发占比=round(tr.mean() * 100, 1), 平均盈亏pct=round(g[f"低{N}{法}_盈亏"].mean(), 1),
                                                平均最深浮亏=round(g[f"低{N}{法}_最深"].mean(), 1), 最差一成的最深浮亏=round(p10(g[f"低{N}{法}_最深"]), 1))
            if 法 == "留一半":
                t = g[tr]; M = np.array([v for v in t[f"低{N}留一半_随机200"]]); dm = M.mean(axis=0); real = t[f"低{N}留一半_盈亏"].mean()
                d.update(随便一天卖一半_平均盈亏=round(float(dm.mean()), 1), 比随机好的分位=round(float((dm < real).mean() * 100), 1), 卖后半年平均涨跌=round(t[f"低{N}_卖后半年涨跌"].mean(), 1), 卖后半年还涨了的占比=round((t[f"低{N}_卖后半年涨跌"] > 0).mean() * 100, 1))
            r3.append(d)
pd.DataFrame(r3).to_csv("表三_跌破大低点.csv", index=False)
# 卡里整套
r4 = []
for 段, g in A.groupby("段"):
    r4.append(dict(段=段, 笔数=len(g), 卡里整套_平均盈亏=round(g.卡_盈亏.mean(), 1), 卡里整套_平均最深=round(g.卡_最深浮亏.mean(), 1), 卡里整套_最差一成最深=round(p10(g.卡_最深浮亏), 1),
                   一次买满拿到期_平均盈亏=round(g.一次_不走_盈亏.mean(), 1), 一次买满拿到期_平均最深=round(g.一次_不走_最深.mean(), 1), 一次买满拿到期_最差一成最深=round(p10(g.一次_不走_最深), 1),
                   营收卖了的占比=round((g.卡_营收卖 > 0).mean() * 100, 1), 低点卖了一半的占比=round((g.卡_低卖 > 0).mean() * 100, 1), 有营收数据的占比=round(g.有营收数据.mean() * 100, 1)))
pd.DataFrame(r4).to_csv("表零_卡里整套.csv", index=False)
pd.set_option("display.width", 330); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 200)
for f in ("表零_卡里整套.csv", "表一_分三次买.csv", "表二_营收走.csv", "表三_跌破大低点.csv"): print(pd.read_csv(f).to_string())

# ---- 补：按这只票自己的行情（周线30）拆 + 跌破低点那张表把「触发的那些笔」单独和随机比 ----
import sys; sys.path.insert(0, "../工具箱按个股行情_1212"); import 行情标签 as G
B = pd.DataFrame(pd.read_pickle("逐笔.pkl")); B["行情"] = ""
for s in ("一", "二"):
    z = np.load(f"../大盘强弱换尺子_1201/数_{s}.npz", allow_pickle=True); RG = G.周线30(z["C"], z["idx"])
    m = B.段 == s; B.loc[m, "行情"] = [{1: "涨", -1: "跌", 0: "横盘"}.get(int(RG[t, j]), "不够") for t, j in zip(B.loc[m, "t0"], B.loc[m, "j"])]
B["段"] = B.段.map({"一": "2005–2014", "二": "2015–2021"})
r5 = []
for (段, 行), g in B.groupby(["段", "行情"]):
    if 行 == "不够": continue
    h = g[(g.有营收数据 == 1) & (g.营收2_卖日 > 0)]
    t = g[g.低120留一半_卖日 > 0]
    r5.append(dict(段=段, 买时行情=行, 笔数=len(g), 一次买满_盈亏=round(g.一次_不走_盈亏.mean(), 1), 一次买满_最深=round(g.一次_不走_最深.mean(), 1),
                   三次_盈亏=round(g.三次10_不走_盈亏.mean(), 1), 三次_最深=round(g.三次10_不走_最深.mean(), 1),
                   营收两季_触发笔数=len(h), 营收两季_每笔多赚=round((h.营收2_盈亏 - h.不走_盈亏).mean(), 1) if len(h) else None,
                   低点120留一半_每笔多赚=round((t.低120留一半_盈亏 - t.不走_盈亏).mean(), 1) if len(t) else None))
pd.DataFrame(r5).to_csv("表四_按个股行情.csv", index=False); print(pd.DataFrame(r5).to_string())
r6 = []
for 段, g in B.groupby("段"):
    for N in (60, 120, 240):
        t = g[g[f"低{N}留一半_卖日"] > 0]; M = np.array([v for v in t[f"低{N}留一半_随机200"]]).mean(axis=0); real = t[f"低{N}留一半_盈亏"].mean()
        r6.append(dict(段=段, 低点看几天=N, 触发笔数=len(t), 照规则卖一半_平均盈亏=round(real, 1), 同一批随便哪天卖一半_平均盈亏=round(float(M.mean()), 1), 不动_平均盈亏=round(t.不走_盈亏.mean(), 1), 比随机好的分位=round(float((M < real).mean() * 100), 1)))
pd.DataFrame(r6).to_csv("表三b_跌破低点和随机比.csv", index=False); print(pd.DataFrame(r6).to_string())
