# -*- coding: utf-8 -*-
"""把我独立重写的单子和跑批-3 / 跑批-5 交的单子对：第 1 层、第 2 层 × 两段 × 时间止损 15 天 / 不加；逐笔看重合多少、R 差多少。"""
import os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(HERE)
名 = sys.argv[1] if len(sys.argv) > 1 else "主"
段名 = {"一": "2005–2014", "二": "2015–2021"}
idx = {s: np.array([str(x)[:10] for x in np.load(os.path.join(UP, "..", "大盘强弱换尺子_1201", f"数_{s}.npz"), allow_pickle=True)["idx"]]) for s in 段名}
他2 = pd.read_parquet(os.path.join(UP, "第2层全加_出场甲_全部池子_单笔.parquet"))
他2["进场日d"] = [idx[s][i] for s, i in zip(他2.段, 他2.进场日)]
他5 = pd.read_parquet(os.path.join(UP, "第2层全加_出场甲乙_全部池子_时间止损15_单笔_跑批5.parquet"))
他5 = 他5[他5.出场 == "甲"].copy(); 他5["进场日d"] = [idx[s][i] for s, i in zip(他5.段, 他5.进场日)]
行 = []; 例 = []
for s in 段名:
    我 = pd.read_parquet(os.path.join(HERE, f"我的单_{名}_{s}.parquet"))
    我2 = 我[~(我.f1 | 我.f2 | 我.f3 | 我.f4)]
    for 层, mine in (("第1层", 我), ("第2层", 我2)):
        for ts in (15, 0):
            r = mine[f"R_{ts}"]
            row = dict(段=段名[s], 层=层, 时间止损=ts or "不加", 我_笔数=len(mine), 我_每笔R=round(r.mean(), 4))
            if 层 == "第2层":
                th = 他2[(他2.段 == s) & (他2.时间止损 == ts)]
                row.update(跑批3_笔数=len(th), 跑批3_每笔R=round(th.R.mean(), 4))
                if ts == 15:
                    t5 = 他5[他5.段 == s]; row.update(跑批5_笔数=len(t5), 跑批5_每笔R=round(t5.R.mean(), 4))
                k_m = set(zip(mine.j, mine.进场日)); k_t = set(zip(th.j, th.进场日d))
                both = k_m & k_t
                mm = mine.set_index(["j", "进场日"]); tt = th.set_index(["j", "进场日d"])
                diffs = [abs(mm.loc[k, f"R_{ts}"] - tt.loc[k, "R"]) for k in both if not isinstance(mm.loc[k, f"R_{ts}"], pd.Series)]
                row.update(两边都有=len(both), 只我有=len(k_m - k_t), 只他有=len(k_t - k_m), 都有的R差超过0点01=int(sum(x > 0.01 for x in diffs)),
                           都有的每笔R_我=round(np.mean([mm.loc[k, f"R_{ts}"] for k in both]), 4) if both else None,
                           都有的每笔R_他=round(tt.loc[list(both), "R"].mean(), 4) if both else None)
                if ts == 15:
                    for k in sorted(k_m - k_t)[:5]: 例.append(dict(段名_=段名[s], 哪边有="只我有", **mm.loc[k].to_dict(), jj=k[0], 进场日_=k[1]) if not isinstance(mm.loc[k], pd.DataFrame) else {})
                    for k in sorted(k_t - k_m)[:5]: 例.append(dict(段=段名[s], 哪边有="只他有", j=k[0], 进场日=k[1], R=tt.loc[k, "R"] if not isinstance(tt.loc[k], pd.DataFrame) else None))
            行.append(row)
T = pd.DataFrame(行); T.to_csv(os.path.join(HERE, f"对数_{名}.csv"), index=False, encoding="utf-8-sig"); print(T.to_string())
pd.DataFrame(例).to_csv(os.path.join(HERE, f"对不上的例子_{名}.csv"), index=False, encoding="utf-8-sig")
