# -*- coding: utf-8 -*-
"""《1124》按 Gemini《1123》给的数补跑（预备-组合 · 2026-12-10）
用法：python3 跑补_1210.py      输出 out/补_汇总.csv、out/补_随机.csv、out/补_大跌前后被拦.csv
每组 50 种「同一天先开哪笔」排法（Gemini 点名要看「最倒霉的排法」，几组主要的排 200 种、报第 10 分位）。
随机对照照 Gemini 的说法做 500 次：从「不设上限」会开的单子里随机多拦同样多笔，看夏普排第几。
"""
import os, importlib.util, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sp = importlib.util.spec_from_file_location("v2", os.path.join(HERE, "账户上限v2_1210.py")); M = importlib.util.module_from_spec(sp); sp.loader.exec_module(M)
G = dict(分桶="三桶", 合并门槛=0.6, 桶上限=0.02, 全上限=0.04, 残余=0.001, 模式="减", 最小=0.0025, 回撤触发=0.04, 止损触发=4, 冷却天=5)
def g(**kw): d = dict(G); d.update(kw); return d
组 = [
 ("不设上限", dict(), 200, False),
 ("不设上限·闲钱计息", dict(计息=True), 50, False),
 ("总风险≤2%·拒（《1122》那组）", dict(桶上限=0.02), 200, True),
 ("≤2%·拒·推保本留0.05%", dict(桶上限=0.02, 残余=0.0005), 50, True),
 ("≤2%·拒·推保本留0.10%", dict(桶上限=0.02, 残余=0.001), 200, True),
 ("≤2%·拒·推保本留0.15%", dict(桶上限=0.02, 残余=0.0015), 50, True),
 ("≤2%·留0.10%·剩≥0.20%就减", dict(桶上限=0.02, 残余=0.001, 模式="减", 最小=0.002), 50, True),
 ("≤2%·留0.10%·剩≥0.25%就减", dict(桶上限=0.02, 残余=0.001, 模式="减", 最小=0.0025), 50, True),
 ("≤2%·留0.10%·剩≥0.30%就减", dict(桶上限=0.02, 残余=0.001, 模式="减", 最小=0.003), 50, True),
 ("三桶·相关≥0.6合并·每桶≤2%（不加别的）", dict(分桶="三桶", 合并门槛=0.6, 桶上限=0.02), 50, True),
 ("回撤3%防守·不设上限", dict(回撤触发=0.03), 50, False),
 ("回撤4%防守·不设上限", dict(回撤触发=0.04), 50, False),
 ("回撤5%防守·不设上限", dict(回撤触发=0.05), 50, False),
 ("回撤4%·冷却3天·不设上限", dict(回撤触发=0.04, 冷却天=3), 50, False),
 ("回撤4%·冷却10天·不设上限", dict(回撤触发=0.04, 冷却天=10), 50, False),
 ("10天内止损3笔防守·不设上限", dict(止损触发=3), 50, False),
 ("10天内止损4笔防守·不设上限", dict(止损触发=4), 50, False),
 ("10天内止损5笔防守·不设上限", dict(止损触发=5), 50, False),
 ("Gemini全套", G, 200, True),
 ("Gemini全套·闲钱计息", g(计息=True), 50, True),
 ("全套·每桶1.5%", g(桶上限=0.015), 50, True),
 ("全套·每桶2.5%", g(桶上限=0.025), 50, True),
 ("全套·全账户3.5%", g(全上限=0.035), 50, True),
 ("全套·合并门槛0.5", g(合并门槛=0.5), 50, True),
 ("全套·合并门槛0.7", g(合并门槛=0.7), 50, True),
 ("全套·回撤3%", g(回撤触发=0.03), 50, True),
 ("全套·回撤5%", g(回撤触发=0.05), 50, True),
 ("全套·所有多单一堆", g(分桶="一堆"), 50, True),
 ("全套·去掉防守", g(回撤触发=None, 止损触发=None), 50, True),
 ("笔数≤6（《1122》参照）", dict(笔数=6), 200, True),
 ("笔数≤6·回撤4%防守", dict(笔数=6, 回撤触发=0.04, 止损触发=4), 50, True),
]
随机组 = {"总风险≤2%·拒（《1122》那组）", "≤2%·拒·推保本留0.10%", "Gemini全套", "笔数≤6（《1122》参照）", "全套·所有多单一堆"}
窗 = {"一": [("2008-09-01", "2009-03-09"), ("2010-04-23", "2010-07-02"), ("2011-07-22", "2011-10-03")],
      "二": [("2015-08-17", "2015-08-25"), ("2018-10-01", "2018-12-24"), ("2020-02-19", "2020-03-23")]}
rows, rnd, tail = [], [], []
for 段 in "一二":
    P = M.备(段); 名 = M.段名[段]; t0 = time.time(); days = P["days"].to_numpy()
    base = None
    for 组名, cfg, n排, 比随机 in 组:
        xs = []; 拦次 = np.zeros(P["n"]); 开次 = np.zeros(P["n"]); infos = []
        for s in range(n排):
            eq, 开, 拦, info = M.跑(P, 种子=s, **cfg); x = M.指标(eq, P, 开); xs.append(x); 拦次 += 拦; 开次 += 开; infos.append(info)
        X = pd.DataFrame(xs); I = pd.DataFrame(infos); med = X.median(); R = P["tr"]["R"]
        b = 拦次 / n排 >= 0.5; o = 开次 / n排 >= 0.5
        row = dict(段=名, 组=组名, 排法数=n排, **{k: med[k] for k in X.columns},
                   年化_第10分位排法=X.年化.quantile(0.1), 最深亏损_第10分位排法=X.最深亏损.quantile(0.1),
                   平均投入=I.平均投入.median(), 防守触发次=I.触发次.median(), 防守天占比=I.防守天占比.median())
        if 组名 == "不设上限": base = dict(med=med, o=o)
        else:
            多拦 = base["o"] & b
            row.update(多拦笔数=int(多拦.sum()), 多拦_平均R=R[多拦].mean() if 多拦.any() else np.nan, 开了_平均R=R[o].mean(),
                       Calmar提升=(med.年化除回撤 / base["med"].年化除回撤 - 1), 最差单月缩小=(1 - med.最差单月 / base["med"].最差单月))
            # 大跌前一周到大跌结束，被拦的单子后来怎么走
            for a, z in 窗[段]:
                i0 = np.searchsorted(days, np.datetime64(a)) - 5; i1 = np.searchsorted(days, np.datetime64(z), side="right") - 1
                inw = (P["tr"]["e"] >= i0) & (P["tr"]["e"] <= i1)
                m1 = 多拦 & inw; m2 = o & inw
                tail.append(dict(段=名, 组=组名, 窗=f"{a}前5天~{z}", 被拦笔数=int(m1.sum()), 被拦里亏的=int((R[m1] < 0).sum()),
                                 被拦平均R=R[m1].mean() if m1.any() else np.nan, 开了笔数=int(m2.sum()), 开了平均R=R[m2].mean() if m2.any() else np.nan))
            if 比随机 and 组名 in 随机组 and 多拦.sum() > 0:
                rng = np.random.default_rng(2000); cand = np.where(base["o"])[0]; kk = int(多拦.sum()); rs = []
                for r in range(500):
                    去 = np.zeros(P["n"], bool); 去[rng.choice(cand, kk, replace=False)] = True
                    eq, 开, 拦, _ = M.跑(P, 去掉=去, 种子=r, 计息=cfg.get("计息", False)); rs.append(M.指标(eq, P, 开))
                RS = pd.DataFrame(rs)
                row.update(随机500_夏普中位=RS.夏普.median(), 夏普在随机里的分位=(RS.夏普 < med.夏普).mean() * 100,
                           年化除回撤在随机里的分位=(RS.年化除回撤 < med.年化除回撤).mean() * 100,
                           最差单月在随机里的分位=(RS.最差单月 < med.最差单月).mean() * 100)
                RS.insert(0, "组", 组名); RS.insert(0, "段", 名); rnd.append(RS)
        rows.append(row); print(名, 组名, f"{med.年化:.4f} {med.最深亏损:.4f} 夏普{med.夏普:.2f} 单月{med.最差单月:.4f}", round(time.time() - t0), "秒", flush=True)
pd.DataFrame(rows).to_csv(os.path.join(OUT, "补_汇总.csv"), index=False, encoding="utf-8-sig")
pd.concat(rnd).to_csv(os.path.join(OUT, "补_随机.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(tail).to_csv(os.path.join(OUT, "补_大跌前后被拦.csv"), index=False, encoding="utf-8-sig")
print("完")
