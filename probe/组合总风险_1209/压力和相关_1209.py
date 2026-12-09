# -*- coding: utf-8 -*-
"""《1122》补两样：① 几次大跌里账户各掉了多少、最差的一天和一周；② 不设上限时，每开一笔新单，它和手上已有的单子（前 60 天日收益）相关多少。
用法：python3 压力和相关_1209.py     输出 out/大跌那几段.csv、out/新单和手上单子的相关.csv
"""
import os, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sp = importlib.util.spec_from_file_location("账户上限", os.path.join(HERE, "账户上限_1209.py")); M = importlib.util.module_from_spec(sp); sp.loader.exec_module(M)
窗 = {"一": [("2008 金融危机最急 08-09-01~09-03-09", "2008-09-01", "2009-03-09"), ("2010 闪崩 04-23~07-02", "2010-04-23", "2010-07-02"),
            ("2011 美债降级 07-22~10-03", "2011-07-22", "2011-10-03")],
      "二": [("2015 八月急跌 08-17~08-25", "2015-08-17", "2015-08-25"), ("2018 四季度 10-01~12-24", "2018-10-01", "2018-12-24"),
            ("2020 疫情 02-19~03-23", "2020-02-19", "2020-03-23")]}
组 = [("不设上限", dict()), ("总风险≤2%·拒", dict(上限=0.02)), ("笔数≤4", dict(笔数=4)), ("笔数≤6", dict(笔数=6)),
      ("相关60天≥0.5·总风险≤2%", dict(上限=0.02, 相关=(60, 0.5))), ("连亏3次冷却·总风险≤2%", dict(上限=0.02, 冷却=3)), ("单笔0.35%·不设上限", dict(风险=0.0035))]
rows = []; cr = []
for 段 in "一二":
    P = M.备(段); days = P["days"][P["d0"]:].reset_index(drop=True).to_numpy()
    for g, cfg in 组:
        acc = {}
        for s in range(50):
            eq, *_ = M.跑(P, 种子=s, **cfg)
            r1 = eq[1:] / eq[:-1] - 1; r5 = eq[5:] / eq[:-5] - 1
            acc.setdefault("最差一天", []).append(r1.min()); acc.setdefault("最差一周(5天)", []).append(r5.min())
            for nm, a, z in 窗[段]:
                i0 = np.searchsorted(days, np.datetime64(a)); i1 = np.searchsorted(days, np.datetime64(z), side="right") - 1
                seg = eq[i0 - 1:i1 + 1]
                acc.setdefault(nm + "·这段涨跌", []).append(seg[-1] / seg[0] - 1)
                acc.setdefault(nm + "·段内最深", []).append((seg / np.maximum.accumulate(seg) - 1).min())
        for k, v in acc.items():
            rows.append(dict(段=M.段名[段], 组=g, 项=k, 中位=np.median(v), 最差=np.min(v), 最好=np.max(v)))
    # 不设上限，排法 0：每开一笔新单时，它和手上每一笔老单子前 60 天日收益的相关
    tr = P["tr"]; Rr = P["R"]; by_e = {}
    for k in range(P["n"]): by_e.setdefault(tr["e"][k], []).append(k)
    eq, 开, *_ = M.跑(P, 种子=0)
    for k in np.where(开)[0]:
        t = tr["e"][k]; hold = [i for i in np.where(开)[0] if tr["e"][i] < t <= tr["f"][i]]
        x = Rr[t - 60:t, tr["j"][k]]
        for i in hold:
            y = Rr[t - 60:t, tr["j"][i]]; m = np.isfinite(x) & np.isfinite(y)
            if m.sum() >= 36: cr.append(dict(段=M.段名[段], 日=str(days[t - P["d0"]])[:10] if t - P["d0"] < len(days) else "", 相关=np.corrcoef(x[m], y[m])[0, 1]))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "大跌那几段.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(cr).to_csv(os.path.join(OUT, "新单和手上单子的相关.csv"), index=False, encoding="utf-8-sig")
C = pd.DataFrame(cr); print(C.groupby("段").相关.describe(percentiles=[.1, .25, .5, .75, .9]).round(3))
print(pd.DataFrame(rows).pivot_table(index=["段", "项"], columns="组", values="中位").round(3).to_string())
