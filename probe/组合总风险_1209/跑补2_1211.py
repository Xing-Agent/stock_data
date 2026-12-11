# -*- coding: utf-8 -*-
"""《1127》照 Gemini《1126》改口后的新数补跑（预备-组合 · 2026-12-11）
用法：python3 跑补2_1211.py     输出 out/补2_汇总.csv、out/补2_排序.csv、out/补2_大跌.csv
主要几组排 200 种「同一天先开哪笔」，其余 50 种；随机拦 500 次；排序那几组和同一组的 200 种随机排法比。
"""
import os, importlib.util, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sp = importlib.util.spec_from_file_location("v2", os.path.join(HERE, "账户上限v2_1210.py")); M = importlib.util.module_from_spec(sp); sp.loader.exec_module(M)
N6 = dict(笔数=6, 速率=(5, 2))
组 = [("不设上限", dict(), 200, False),
      ("笔数≤5", dict(笔数=5), 50, True), ("笔数≤6", dict(笔数=6), 200, True), ("笔数≤8", dict(笔数=8), 50, True),
      ("不设上限·5天最多开2笔", dict(速率=(5, 2)), 50, True),
      ("笔数≤6·5天最多开1笔", dict(笔数=6, 速率=(5, 1)), 50, True), ("笔数≤6·5天最多开2笔", N6, 200, True), ("笔数≤6·5天最多开3笔", dict(笔数=6, 速率=(5, 3)), 50, True),
      ("笔数≤6·回撤10%半仓6%恢复", dict(笔数=6, 回撤半仓=(0.10, 0.06)), 50, False),
      ("笔数≤6·开2笔·回撤8%半仓5%恢复", dict(N6, 回撤半仓=(0.08, 0.05)), 50, False),
      ("笔数≤6·开2笔·回撤10%半仓6%恢复", dict(N6, 回撤半仓=(0.10, 0.06)), 200, True),
      ("笔数≤6·开2笔·回撤12%半仓8%恢复", dict(N6, 回撤半仓=(0.12, 0.08)), 50, False)]
窗 = {"一": [("2008-09-01", "2009-03-09"), ("2011-07-22", "2011-10-03")], "二": [("2015-08-17", "2015-08-25"), ("2018-10-01", "2018-12-24"), ("2020-02-19", "2020-03-23")]}
rows, srt, crash = [], [], []
for 段 in "一二":
    P = M.备(段); 名 = M.段名[段]; t0 = time.time(); days = P["days"][P["d0"]:].to_numpy(); base = None; 随排 = {}
    for 组名, cfg, n排, 比随机 in 组:
        xs = []; 拦次 = np.zeros(P["n"]); 开次 = np.zeros(P["n"]); infos = []; cw = {}
        for s in range(n排):
            eq, 开, 拦, info = M.跑(P, 种子=s, **cfg); xs.append(M.指标(eq, P, 开)); 拦次 += 拦; 开次 += 开; infos.append(info)
            cw.setdefault("最差一周", []).append((eq[5:] / eq[:-5] - 1).min())
            for a, z in 窗[段]:
                i0 = np.searchsorted(days, np.datetime64(a)); i1 = np.searchsorted(days, np.datetime64(z), side="right") - 1; sg = eq[i0 - 1:i1 + 1]
                cw.setdefault(f"{a}~{z} 段内最深", []).append((sg / np.maximum.accumulate(sg) - 1).min())
        for k, v in cw.items(): crash.append(dict(段=名, 组=组名, 项=k, 中位=np.median(v)))
        X = pd.DataFrame(xs); I = pd.DataFrame(infos); med = X.median(); R = P["tr"]["R"]
        if 组名 in ("笔数≤6", "笔数≤6·5天最多开2笔"): 随排[组名] = X
        b = 拦次 / n排 >= 0.5; o = 开次 / n排 >= 0.5
        row = dict(段=名, 组=组名, 排法数=n排, **{k: med[k] for k in X.columns}, 年化_第10分位排法=X.年化.quantile(0.1), 最深亏损_第10分位排法=X.最深亏损.quantile(0.1),
                   平均投入=I.平均投入.median(), 半仓触发次=I.触发次.median(), 半仓天占比=I.防守天占比.median())
        if base is None: base = dict(med=med, o=o)
        else:
            多拦 = base["o"] & b
            row.update(多拦笔数=int(多拦.sum()), 多拦_平均R=R[多拦].mean() if 多拦.any() else np.nan, 开了_平均R=R[o].mean(),
                       Calmar提升=med.年化除回撤 / base["med"].年化除回撤 - 1, 最差单月缩小=1 - med.最差单月 / base["med"].最差单月)
            if 比随机 and 多拦.sum() > 0:
                rng = np.random.default_rng(3000); cand = np.where(base["o"])[0]; kk = int(多拦.sum()); rs = []
                for r in range(500):
                    去 = np.zeros(P["n"], bool); 去[rng.choice(cand, kk, replace=False)] = True
                    eq, 开, 拦, _ = M.跑(P, 去掉=去, 种子=r); rs.append(M.指标(eq, P, 开))
                RS = pd.DataFrame(rs)
                row.update(夏普在随机里的分位=(RS.夏普 < med.夏普).mean() * 100, 年化除回撤在随机里的分位=(RS.年化除回撤 < med.年化除回撤).mean() * 100,
                           最差单月在随机里的分位=(RS.最差单月 < med.最差单月).mean() * 100)
        rows.append(row); print(名, 组名, f"{med.年化:.4f} {med.最深亏损:.4f} 夏普{med.夏普:.2f}", round(time.time() - t0), "秒", flush=True)
    # 同一天先开哪笔：按半年强弱排，和同一组 200 种随机排法比
    for 底名 in ("笔数≤6", "笔数≤6·5天最多开2笔"):
        底 = dict(笔数=6) if 底名 == "笔数≤6" else N6; RX = 随排[底名]
        for 向, w in (("高", 126), ("高", 63), ("高", 189), ("低", 126)):
            xs = [M.指标(*(lambda r: (r[0], P, r[1]))(M.跑(P, 种子=s, 排序=(向, w), **底))) for s in range(20)]
            med = pd.DataFrame(xs).median()
            srt.append(dict(段=名, 底=底名, 排法=f"按过去{w}天涨幅从{向}到{'低' if 向 == '高' else '高'}", 年化=med.年化, 最深亏损=med.最深亏损, 夏普=med.夏普, 年化除回撤=med.年化除回撤,
                            年化在随机排法里的分位=(RX.年化 < med.年化).mean() * 100, 夏普在随机排法里的分位=(RX.夏普 < med.夏普).mean() * 100,
                            随机排法_年化中位=RX.年化.median(), 随机排法_夏普中位=RX.夏普.median()))
        print(名, 底名, "排序完", flush=True)
pd.DataFrame(rows).to_csv(os.path.join(OUT, "补2_汇总.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(srt).to_csv(os.path.join(OUT, "补2_排序.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(crash).to_csv(os.path.join(OUT, "补2_大跌.csv"), index=False, encoding="utf-8-sig")
print("完")
