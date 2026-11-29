# -*- coding: utf-8 -*-
"""《876》第 2、3 条出表：把 AB两套_876_1129.py 抽出来的每个信号配上信号那个月的参数（A / BG / BP / 同十分位别的票的 BG、BP 抽 20 次），算每年的每笔 R 和每笔夏普。"""
import os, glob, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); rng = np.random.default_rng(876)
垫格 = np.round(np.arange(0.3, 1.81, 0.05), 2); 习 = {"S1": "跳空当天补", "S2": "跌破21日线的穿刺深度", "S3": "假突破当天跌回"}; 抽次 = 20

rows = sum((pd.read_pickle(f) for f in sorted(glob.glob(os.path.join(OUT, "AB", "块*.pkl")))), [])
T = pd.DataFrame(rows, columns=["打法", "票", "日", "月", "x1", "x2", "Rg"])
P = pd.read_parquet(os.path.join(OUT, "参数表.parquet")); M = pd.read_parquet(os.path.join(OUT, "每月.parquet"))
M["月"] = (M.月.astype("period[M]") + 1).astype(str); M["组"] = np.where(M.类 == "ETF", "ETF", np.where(M.成交额 > 5e7, "大票", "小票"))
T = T.merge(M[["票", "月", "组"]], on=["票", "月"], how="left")
T["习惯"] = T.打法.map(习); n0 = len(T); T = T.merge(P[["票", "月", "习惯", "A", "BG", "BP", "波动十分位"]], on=["票", "月", "习惯"], how="inner").reset_index(drop=True)
print("信号", n0, "配上参数的", len(T))
# 同十分位别的票：按 (习惯, 月, 十分位) 排好，随机抽位置
P = P.sort_values(["习惯", "月", "波动十分位"]).reset_index(drop=True); key = P.习惯 + "|" + P.月 + "|" + P.波动十分位.astype(str)
起 = key.drop_duplicates(); 起 = pd.Series(起.index, index=起.values); 大小 = key.value_counts()
tk = T.习惯 + "|" + T.月 + "|" + T.波动十分位.astype(str); s0 = 起.reindex(tk).to_numpy(); sz = 大小.reindex(tk).to_numpy()
Pt = P.票.to_numpy(); 抽 = {}
for 写法 in ("BG", "BP"):
    pv = P[写法].to_numpy(); 抽[写法] = np.empty((抽次, len(T)))
    for r in range(抽次):
        j = s0 + (rng.random(len(T)) * sz).astype(int); same = Pt[j] == T.票.to_numpy(); j[same] = s0[same] + (j[same] - s0[same] + 1) % sz[same]   # 别抽到自己
        抽[写法][r] = pv[j]

x1, x2 = T.x1.to_numpy(float), T.x2.to_numpy(float); 打 = T.打法.to_numpy()
i2 = np.where(打 == "S2")[0]; G2 = np.vstack(T.Rg.to_numpy()[i2]) if len(i2) else None
def R(p):
    """给一组参数（每个信号一个数），按规则算出每个信号这笔的 R；NaN = 这一笔没成交。"""
    out = np.full(len(T), np.nan)
    m = 打 == "S1"; out[m] = np.where(p[m] >= 0.5, x2[m], x1[m])
    m = 打 == "S3"; out[m] = np.where(p[m] > 0.65, x2[m], x1[m])
    k = np.clip(np.rint((np.clip(p[i2], 0.3, 1.8) - 0.3) / 0.05).astype(int), 0, len(垫格) - 1); out[i2] = G2[np.arange(len(i2)), k]
    return out
yr = T.日.dt.year.to_numpy(); grp = T.组.fillna("小票").to_numpy(); 序 = np.argsort(T.日.to_numpy(), kind="stable")
def 年表(r, mask):
    d = pd.DataFrame({"年": yr[mask], "R": r[mask]}).dropna(); g = d.groupby("年").R; return pd.DataFrame({"笔": g.size(), "均": g.mean(), "夏": g.mean() / g.std()})
月号 = T.日.dt.to_period("M").to_numpy()
def 最深(r, mask):
    """每个月把这个月成交的单子 R 取平均（等于每月平均分一份钱给每笔），一个月一个数叠起来，看从高点往下最深掉多少 R。"""
    d = pd.DataFrame({"月": 月号[mask], "R": r[mask]}).dropna().groupby("月").R.mean().sort_index(); cs = d.cumsum().to_numpy()
    return float((np.maximum.accumulate(np.r_[0, cs])[1:] - cs).max()) if len(cs) else np.nan
def 比(rA, rB, mask):
    a, b = 年表(rA, mask), 年表(rB, mask); j = a.index.intersection(b.index); 好 = (b.均[j] > a.均[j]) & (b.夏[j] > a.夏[j])
    return dict(年数=len(j), B两样都好的年份比例=float(好.mean()) if len(j) else np.nan, 均好比例=float((b.均[j] > a.均[j]).mean()), A每笔R=np.nanmean(rA[mask]), B每笔R=np.nanmean(rB[mask]),
                A笔数=int(np.isfinite(rA[mask]).sum()), B笔数=int(np.isfinite(rB[mask]).sum()), A最深亏损R=最深(rA, mask), B最深亏损R=最深(rB, mask))

rA = R(T.A.to_numpy()); res = []; 控 = []
for 写法 in ("BG", "BP"):
    pB = T[写法].to_numpy(); rB = R(pB)
    rC = [R(抽[写法][r]) for r in range(抽次)]
    for 打法 in ("S1", "S2", "S3", "全部"):
        for 段, lo, hi in (("2005-2021", 2005, 2021), ("2005-2014", 2005, 2014), ("2015-2021", 2015, 2021)):
            for G in ("全部", "大票", "小票", "ETF"):
                m = ((打 == 打法) if 打法 != "全部" else np.ones(len(T), bool)) & (yr >= lo) & (yr <= hi) & ((grp == G) if G != "全部" else True)
                if m.sum() < 30: continue
                if 打法 == "S1": 变 = ((pB >= 0.5) != (T.A.to_numpy() >= 0.5))[m].mean()
                elif 打法 == "S3": 变 = ((pB > 0.65) != (T.A.to_numpy() > 0.65))[m].mean()
                else: 变 = np.nan
                d = 比(rA, rB, m); d.update(写法=写法, 打法=打法, 段=段, 组=G, 信号数=int(m.sum()), B和A用法不同的信号比例=变)
                c = [比(rA, x, m) for x in rC]; cb = np.array([q["B两样都好的年份比例"] for q in c]); cr = np.array([q["B每笔R"] for q in c])
                d.update(对照_两样都好比例_中位=float(np.median(cb)), 对照_两样都好比例_最高=float(cb.max()), 对照_每笔R_中位=float(np.median(cr)), 自己的每笔R在对照里排第几分位=float((cr < d["B每笔R"]).mean()))
                res.append(d)
out = pd.DataFrame(res); cols = ["写法", "打法", "段", "组", "信号数", "B和A用法不同的信号比例", "年数", "B两样都好的年份比例", "均好比例", "A笔数", "B笔数", "A每笔R", "B每笔R", "A最深亏损R", "B最深亏损R",
                                  "对照_两样都好比例_中位", "对照_两样都好比例_最高", "对照_每笔R_中位", "自己的每笔R在对照里排第几分位"]
out[cols].to_csv(os.path.join(OUT, "表_AB两套.csv"), index=False, encoding="utf-8-sig")
# 逐年（全部票、全段）
yy = []
for 写法 in ("BG", "BP"):
    rB = R(T[写法].to_numpy())
    for 打法 in ("S1", "S2", "S3"):
        m = 打 == 打法; a, b = 年表(rA, m), 年表(rB, m); yy.append(pd.concat({"A": a, 写法: b}, axis=1).assign(打法=打法, 写法=写法))
pd.concat(yy).to_csv(os.path.join(OUT, "表_AB逐年.csv"), encoding="utf-8-sig")
pd.set_option("display.width", 250); print(out[out.组.eq("全部")][cols[:16]].round(3).to_string())
