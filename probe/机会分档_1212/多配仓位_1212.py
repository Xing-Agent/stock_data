# -*- coding: utf-8 -*-
"""《1129》第 2 步（只当示意）：按标签 c（这只票有多强）分档下注，账户会怎样（预备-组合 · 2026-12-12）

第 1 步没有一个标签两段都过，照任务单这一步本可以不做。这里只拿 c（三组相邻档方向都对、但没进前 10%）跑一遍，给「多配仓位」的代价一个量级，不当结论。
档：前 5% = 好，5~10% = 中，10~20% = 差（信号日已知的「强_老」）。
下注法：平着 0.5% / 两档（好 1%，其余 0.5%）/ 三档（1.5 / 1 / 0.5%）/ 只砍不加（0.5 / 0.5 / 0.25%）/ 平着但每笔调到三档法的平均下注 / 三档但档随机打乱（200 次，各档笔数不变）。
账户照《1127》：同时最多 6 笔（推保本也算），不加杠杆，单只 ≤ 净值 20%，进出各 5 个基点，同一天先开哪笔随机排 50 次取中位。
用法：python3 多配仓位_1212.py     输出 out/多配仓位.csv、out/多配仓位_随机.csv
"""
import os, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
sp = importlib.util.spec_from_file_location("v2", os.path.join(ROOT, "probe/组合总风险_1209/账户上限v2_1210.py")); M = importlib.util.module_from_spec(sp); sp.loader.exec_module(M)
L = pd.read_parquet(os.path.join(OUT, "标签.parquet"))
窗 = {"一": [("2008 秋", "2008-09-01", "2009-03-09"), ("2011 夏", "2011-07-22", "2011-10-03")], "二": [("2020 年 3 月", "2020-02-19", "2020-03-23")]}
rows, rnd = [], []
for 段 in "一二":
    P = M.备(段); T = P["T"]; 名 = M.段名[段]; days = P["days"][P["d0"]:].to_numpy()
    s = T.merge(L[["票", "信号日", "强"]], on=["票", "信号日"], how="left")["强"].to_numpy()
    档 = np.where(s <= 0.05, "好", np.where(s <= 0.10, "中", "差"))
    法 = {"平着 0.5%": {"好": 1, "中": 1, "差": 1}, "两档 1% / 0.5%": {"好": 2, "中": 1, "差": 1},
          "三档 1.5 / 1 / 0.5%": {"好": 3, "中": 2, "差": 1}, "只砍不加 0.5 / 0.5 / 0.25%": {"好": 1, "中": 1, "差": 0.5}}
    平均三档 = np.mean([法["三档 1.5 / 1 / 0.5%"][x] for x in 档]); 法[f"平着但调到三档的平均（{0.5 * 平均三档:.2f}%）"] = {"好": 平均三档, "中": 平均三档, "差": 平均三档}
    R = P["tr"]["R"]; ex = P["tr"]["f"]
    for nm, mp in 法.items():
        mult = np.array([mp[x] for x in 档], float); xs = []
        for sd in range(50):
            eq, 开, 拦, info = M.跑(P, 笔数=6, 倍数=mult, 种子=sd)
            x = M.指标(eq, P, 开); ser = pd.Series(eq, index=days)
            x["最差一年"] = ser.resample("YE").last().pct_change().fillna(ser.resample("YE").last().iloc[0] - 1).min()
            # 连亏：按平仓先后，开了的单子
            o = np.where(开)[0]; o = o[np.argsort(ex[o], kind="stable")]; los = R[o] < 0
            best = cur = 0; bi = (0, 0); st = 0
            for i, b in enumerate(los):
                if b:
                    if cur == 0: st = i
                    cur += 1
                    if cur > best: best = cur; bi = (st, i)
                else: cur = 0
            x["最长连亏几笔"] = best
            # 这一段连亏期间账户掉了多少（从连亏第一笔开仓前一天到最后一笔平仓那天）
            ks = o[bi[0]:bi[1] + 1]
            a0 = max(0, P["tr"]["e"][ks].min() - P["d0"] - 1); a1 = min(len(eq) - 1, ex[ks].max() - P["d0"])
            x["那段连亏账户掉了"] = eq[a1] / eq[a0] - 1 if a1 > a0 else np.nan
            og = o[档[o] == "好"]; lg = R[og] < 0; b2 = c2 = 0
            for b in lg: c2 = c2 + 1 if b else 0; b2 = max(b2, c2)
            x["好档最长连亏几笔"] = b2
            for wn, a, z in 窗[段]:
                i0 = np.searchsorted(days, np.datetime64(a)); i1 = np.searchsorted(days, np.datetime64(z), side="right") - 1; sg = eq[i0 - 1:i1 + 1]
                x[f"{wn}段内最深"] = (sg / np.maximum.accumulate(sg) - 1).min()
            xs.append(x)
        X = pd.DataFrame(xs); rows.append(dict(段=名, 下注法=nm, 好档笔数=int((档 == "好").sum()), 中档笔数=int((档 == "中").sum()), 差档笔数=int((档 == "差").sum()), **X.median().to_dict()))
        print(名, nm, round(X.年化.median(), 4), round(X.最深亏损.median(), 4), flush=True)
    rng = np.random.default_rng(99); mp = 法["三档 1.5 / 1 / 0.5%"]
    for r in range(200):
        mult = np.array([mp[x] for x in rng.permutation(档)], float)
        eq, 开, 拦, info = M.跑(P, 笔数=6, 倍数=mult, 种子=r); x = M.指标(eq, P, 开); x["段"] = 名; rnd.append(x)
Rw = pd.DataFrame(rows); RN = pd.DataFrame(rnd)
for i, r in Rw.iterrows():
    if r.下注法.startswith("三档"):
        g = RN[RN.段 == r.段]
        Rw.loc[i, "三档在随机打乱里：年化分位"] = (g.年化 < r.年化).mean() * 100; Rw.loc[i, "年化÷回撤分位"] = (g.年化除回撤 < r.年化除回撤).mean() * 100
Rw.to_csv(os.path.join(OUT, "多配仓位.csv"), index=False, encoding="utf-8-sig"); RN.to_csv(os.path.join(OUT, "多配仓位_随机.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); print(Rw.round(3).to_string())
