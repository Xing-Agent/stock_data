# -*- coding: utf-8 -*-
"""《869》第四样（二）：把脾性当加分项，加在乙的「小时线 V 形只打第一枪」上（逐笔直接读乙的，《658》）。引擎外。
只能当「做 / 不做」的筛子用：乙的进场、止损、出场规则不在逐笔里，挂深一点、止损放宽一档这类改法重跑不了（写明）。
脾性：信号那个月的参数表（参数表_876_1129.py，只用那个月以前的事件）。主用跑批写法 BP（12 个月、k=50），并排给 Gemini 写法 BG。全体 = A（所有票一个数）。
一种一种加：每种习惯把单子按「自己的数比全体高 / 低」分两半，看两半每笔 R 差多少。方向事先不定，两边都报。
分数（事先定好的方向，看图之前写下）：V 形是跌下来接，越「爱回头」的票越该好。4 条 0/1 习惯里，自己比全体高的记 1 分：跳空当天补、跳空3天内补、假突破当天跌回、假突破3天内跌回。0~4 分。
对照：换别的票 = 同一个月、同一波动十分位里随机一只别的票的参数（200 次），算同样的「高一半减低一半」/「高分减低分」，看照自己的排在第几分位。95 分位 = 过，75 分位 = 有苗头。
两段分开：2005–2014（乙的补全池子，先剔掉《875》那 5 只的那几段）、2015–2021（研发池）。"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out", "第四样V形"); os.makedirs(OUT, exist_ok=True)
RNG = np.random.default_rng(8692); NREP = 200
习惯们 = ["跳空当天补", "跳空3天内补", "回调离21日指数线", "跌破21日线的穿刺深度", "假突破当天跌回", "假突破3天内跌回"]; 分数用 = ["跳空当天补", "跳空3天内补", "假突破当天跌回", "假突破3天内跌回"]
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}

d = "probe/做多组合乙_1128/第几枪/out/"
T = pd.concat([pd.read_parquet(os.path.join(ROOT, d, "第一枪_逐笔_默认档_2005到2014.parquet")).assign(期="2005-2014"), pd.read_parquet(os.path.join(ROOT, d, "第一枪_逐笔_默认档.parquet")).assign(期="2015-2021")], ignore_index=True)
n0 = len(T); 剔 = np.zeros(len(T), bool)
for s, dd in 剔875.items(): 剔 |= (T.票 == s) & (T.进场时间 <= pd.Timestamp(dd) + pd.Timedelta(days=1)) & (T.期 == "2005-2014")
T = T[~剔].reset_index(drop=True); T["月"] = T.进场时间.dt.to_period("M").astype(str)
P = pd.read_parquet(os.path.join(HERE, "out", "参数表.parquet")); W = P.pivot_table(index=["票", "月"], columns="习惯", values=["A", "BG", "BP"]).reset_index()
W.columns = ["票", "月"] + [f"{a}|{b}" for a, b in W.columns[2:]]; 档 = P[P.习惯 == 习惯们[0]][["票", "月", "波动十分位"]]
T = T.merge(W, on=["票", "月"], how="inner").merge(档, on=["票", "月"], how="left").reset_index(drop=True)
print(f"逐笔 {n0}，剔 875 {int(剔.sum())}，配上脾性 {len(T)}")
# 换票用：同月同十分位的别的票（从参数表的宽表里抽）
W = W.merge(档, on=["票", "月"], how="left"); 组 = W.groupby(["月", "波动十分位"]).indices; Wv = {c: W[c].to_numpy() for c in W.columns if "|" in c}; Wt = W.票.to_numpy()
key = list(zip(T.月, T.波动十分位)); 池 = [组.get(k, np.array([], int)) for k in key]


def 借(rep):
    j = np.array([(p[RNG.integers(len(p))] if len(p) else -1) for p in 池])
    for i in np.where(j >= 0)[0]:                                       # 抽到自己就换一个
        if Wt[j[i]] == T.票.iat[i] and len(池[i]) > 1: j[i] = 池[i][(np.searchsorted(池[i], j[i]) + 1) % len(池[i])]
    return j


def 两半(own, uni, R):
    hi = (own > uni) & np.isfinite(R); lo = (own < uni) & np.isfinite(R); return (np.nanmean(R[hi]) - np.nanmean(R[lo]), hi.sum(), lo.sum(), np.nanmean(R[hi]), np.nanmean(R[lo]))


def 分(get):
    return sum((get(h) > T[f"A|{h}"].to_numpy()).astype(int) for h in 分数用)


R = T.R.to_numpy(); rows = []; 借们 = [借(q) for q in range(NREP)]
for 期 in ("2005-2014", "2015-2021"):
    m = (T.期 == 期).to_numpy(); Rm = np.where(m, R, np.nan)
    base = np.nanmean(Rm); rows.append(dict(期=期, 加哪一条="原样（不加脾性，= 照全体）", 笔数=int(m.sum()), 每笔R=round(base, 3)))
    for 写法 in ("BP", "BG"):
        for h in 习惯们:
            own = T[f"{写法}|{h}"].to_numpy(); uni = T[f"A|{h}"].to_numpy(); d0, nh, nl, rh, rl = 两半(own, uni, Rm)
            rep = []
            for j in 借们:
                o2 = np.where(j >= 0, Wv[f"{写法}|{h}"][np.maximum(j, 0)], np.nan); rep.append(两半(o2, uni, Rm)[0])
            rep = np.array(rep); pct = (rep < d0).mean() * 100; 两边 = max(pct, 100 - pct)
            rows.append(dict(期=期, 写法=写法, 加哪一条=f"{h}：自己比全体高的一半 − 低的一半", 高一半笔数=int(nh), 高一半每笔R=round(rh, 3), 低一半笔数=int(nl), 低一半每笔R=round(rl, 3), 差=round(d0, 3),
                             换票的差_5到95=f"{np.nanpercentile(rep, 5):.3f}~{np.nanpercentile(rep, 95):.3f}", 照自己排在换票第几分位=round(pct, 1),
                             判定=("过（95 分位以上）" if 两边 >= 95 else ("有苗头（75 分位以上）" if 两边 >= 75 else "")) + ("，方向是低的一半好" if pct < 50 and 两边 >= 75 else "")))
        s = 分(lambda h: T[f"{写法}|{h}"].to_numpy())
        for sc in range(5):
            z = m & (s == sc); rows.append(dict(期=期, 写法=写法, 加哪一条=f"分数 {sc} 分（爱回头的条数）", 笔数=int(z.sum()), 每笔R=round(np.nanmean(R[z]), 3) if z.any() else np.nan, 样本="样本不够" if z.sum() < 30 else ""))
        hi = np.nanmean(Rm[s >= 3]) - np.nanmean(Rm[s <= 1]); rep = []
        for j in 借们:
            s2 = 分(lambda h: np.where(j >= 0, Wv[f"{写法}|{h}"][np.maximum(j, 0)], np.nan)); rep.append(np.nanmean(Rm[s2 >= 3]) - np.nanmean(Rm[s2 <= 1]))
        rep = np.array(rep); pct = (rep < hi).mean() * 100
        rows.append(dict(期=期, 写法=写法, 加哪一条="分数 ≥3 分 − ≤1 分，和换票打分比", 差=round(hi, 3), 换票的差_5到95=f"{np.nanpercentile(rep, 5):.3f}~{np.nanpercentile(rep, 95):.3f}", 照自己排在换票第几分位=round(pct, 1),
                         判定="过（95 分位以上）" if pct >= 95 else ("有苗头（75 分位以上）" if pct >= 75 else "")))
    print(期, flush=True)
A = pd.DataFrame(rows); A.to_csv(os.path.join(OUT, "表_V形第一枪加脾性.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 300); pd.set_option("display.max_rows", 200); pd.set_option("display.max_columns", 20); print(A.to_string(index=False))
