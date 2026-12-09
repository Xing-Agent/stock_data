# -*- coding: utf-8 -*-
"""《1122》跑全部：每组同一天成交的先后随机排 50 次取中位；每组再和「随机拦掉同样多的单子」比 200 次。
用法：python3 跑全部_1209.py      输出 out/汇总.csv、out/被拦.csv、out/随机.csv、out/背着多少风险.csv、out/实际一笔风险.csv
"""
import os, importlib.util, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sp = importlib.util.spec_from_file_location("账户上限", os.path.join(HERE, "账户上限_1209.py")); M = importlib.util.module_from_spec(sp); sp.loader.exec_module(M)
N排 = 50; N随 = 200

组 = [("不设上限", dict()),
      ("单笔0.35%·不设上限", dict(风险=0.0035)), ("单笔0.25%·不设上限", dict(风险=0.0025)),
      ("总风险≤1.5%·拒", dict(上限=0.015)), ("总风险≤2%·拒", dict(上限=0.02)), ("总风险≤3%·拒", dict(上限=0.03)),
      ("总风险≤1.5%·减", dict(上限=0.015, 模式="减")), ("总风险≤2%·减", dict(上限=0.02, 模式="减")), ("总风险≤3%·减", dict(上限=0.03, 模式="减")),
      ("笔数≤3", dict(笔数=3)), ("笔数≤4", dict(笔数=4)), ("笔数≤6", dict(笔数=6)),
      ("相关60天≥0.3·总风险≤2%", dict(上限=0.02, 相关=(60, 0.3))), ("相关60天≥0.5·总风险≤2%", dict(上限=0.02, 相关=(60, 0.5))),
      ("相关60天≥0.7·总风险≤2%", dict(上限=0.02, 相关=(60, 0.7))),
      ("相关20天≥0.5·总风险≤2%", dict(上限=0.02, 相关=(20, 0.5))), ("相关120天≥0.5·总风险≤2%", dict(上限=0.02, 相关=(120, 0.5))),
      ("连亏2次冷却·不设上限", dict(冷却=2)), ("连亏3次冷却·不设上限", dict(冷却=3)), ("连亏4次冷却·不设上限", dict(冷却=4)),
      ("连亏2次冷却·总风险≤2%", dict(上限=0.02, 冷却=2)), ("连亏3次冷却·总风险≤2%", dict(上限=0.02, 冷却=3)), ("连亏4次冷却·总风险≤2%", dict(上限=0.02, 冷却=4))]

rows, 拦行, 随行, 热行, 险行 = [], [], [], [], []
for 段 in "一二":
    P = M.备(段); 名 = M.段名[段]; t0 = time.time()
    base_taken = None
    for g, cfg in 组:
        xs = []; 拦次 = np.zeros(P["n"]); 开次 = np.zeros(P["n"])
        for s in range(N排):
            eq, 开, 拦, 份, 热, 实险 = M.跑(P, 种子=s, **cfg)
            x = M.指标(eq, P, 开, 份); xs.append(x); 拦次 += 拦; 开次 += 开
            if g == "不设上限" and s == 0:
                热行.append(pd.DataFrame(dict(段=名, 背着的风险=热[:, 0], 手上几笔=热[:, 1])))
                险行.append(pd.DataFrame(dict(段=名, 实际一笔风险=实险[开])))
        X = pd.DataFrame(xs); med = X.median()
        R = P["tr"]["R"]; b = 拦次 / N排 >= 0.5; o = 开次 / N排 >= 0.5        # 一半以上的排法里被拦 / 被开
        row = dict(段=名, 组=g, **{k: med[k] for k in X.columns}, 年化_最低=X.年化.min(), 年化_最高=X.年化.max(),
                   最深亏损_最低=X.最深亏损.min(), 最深亏损_最高=X.最深亏损.max(),
                   被拦笔数=int(b.sum()), 被拦_胜率=(R[b] > 0).mean() if b.any() else np.nan, 被拦_平均R=R[b].mean() if b.any() else np.nan,
                   开了_胜率=(R[o] > 0).mean(), 开了_平均R=R[o].mean())
        if g == "不设上限": base_taken = o; base_med = med
        else:
            多拦 = base_taken & b                                            # 不设上限会开、这组拦了的
            row.update(多拦笔数=int(多拦.sum()), 多拦_胜率=(R[多拦] > 0).mean() if 多拦.any() else np.nan,
                       多拦_平均R=R[多拦].mean() if 多拦.any() else np.nan, 多拦_R合计=R[多拦].sum() if 多拦.any() else np.nan)
            for k in np.where(多拦)[0]:
                拦行.append(dict(段=名, 组=g, 票=P["T"]["票"][k], 信号日=P["T"]["信号日"][k], R=R[k]))
            # 随机对照：在「不设上限」里随机多拦掉同样多的单子（用 1 种排法），200 次
            if cfg.get("风险") is None and cfg.get("冷却") is None and 多拦.sum() > 0:
                rng = np.random.default_rng(1000); cand = np.where(base_taken)[0]; kk = int(多拦.sum()); rs = []
                for r in range(N随):
                    去 = np.zeros(P["n"], bool); 去[rng.choice(cand, kk, replace=False)] = True
                    eq, 开, 拦, 份, 热, _ = M.跑(P, 去掉=去, 种子=r)
                    rs.append(M.指标(eq, P, 开, 份))
                RS = pd.DataFrame(rs)
                row.update(随机_年化中位=RS.年化.median(), 随机_最深亏损中位=RS.最深亏损.median(),
                           年化在随机里的分位=(RS.年化 < med.年化).mean() * 100,
                           回撤浅于随机的分位=(RS.最深亏损 < med.最深亏损).mean() * 100,
                           年化除回撤在随机里的分位=(RS.年化除回撤 < med.年化除回撤).mean() * 100)
                RS.insert(0, "组", g); RS.insert(0, "段", 名); 随行.append(RS)
        rows.append(row); print(名, g, round(med.年化, 4), round(med.最深亏损, 4), int(med.笔数), round(time.time() - t0), "秒", flush=True)

pd.DataFrame(rows).to_csv(os.path.join(OUT, "汇总.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(拦行).to_csv(os.path.join(OUT, "被拦.csv"), index=False, encoding="utf-8-sig")
pd.concat(随行).to_csv(os.path.join(OUT, "随机.csv"), index=False, encoding="utf-8-sig")
pd.concat(热行).to_csv(os.path.join(OUT, "背着多少风险.csv"), index=False, encoding="utf-8-sig")
pd.concat(险行).to_csv(os.path.join(OUT, "实际一笔风险.csv"), index=False, encoding="utf-8-sig")
print("完")
