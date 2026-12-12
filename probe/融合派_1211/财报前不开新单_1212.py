# -*- coding: utf-8 -*-
"""任务板 12-12 14:10 主-策略派的一件（跑批-5）：默认做法两段，加一条「快到下一次财报就不开新单」，和不加并排。

下单那一刻只知道「上一次财报是哪天」，所以用「距上一次财报申报已经满 N 个交易日」当「快到财报了」的替身：
  成交那天（挂单成交日）距上一次 10-Q / 10-K 的申报日（accepted_at，早于成交日）满 N 个交易日、且不超过 70 个交易日 → 这单不做。
  N = 55 / 58 / 61。超过 70 天还没见下一份的（漏报、改财年、退市前），当作看不出来，照做。
  没有财报数据的单子照做（报告里写出各段占多少）。
另外报：相邻两份财报之间隔几个交易日（看替身准不准）；随机剔掉同样多的单子 300 次。
第一段只比 2009 年起（SEC 结构化财报 2009 年才开始有）。
默认做法 = 《685》那一版（《681》底子 = 《961》950 不偷看）。用法：python3 财报前不开新单_1212.py [随机次数=300]
"""
import os, sys, gzip, json, importlib.util, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
NREP = int(sys.argv[1]) if len(sys.argv) > 1 else 300; sys.argv = sys.argv[:1]
spec = importlib.util.spec_from_file_location("跑四", os.path.join(ROOT, "probe/仓位环境乙_1206/跑第四包_1206.py")); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
FORMS = {"10-Q", "10-K", "10-KT", "10-K405", "10-QT"}


def 申报日(sym):
    ds = set()
    for base in ("fundamentals_ext", "fundamentals_ext_退市补_1211"):
        p = os.path.join(ROOT, base, sym, "fundamentals.json.gz")
        if not os.path.exists(p): continue
        try: d = json.load(gzip.open(p))
        except Exception: continue
        for recs in d.get("financial_versions", {}).values():
            for r in recs:
                if r.get("form") in FORMS and r.get("accepted_at"):
                    a = r["accepted_at"][:10]
                    if a <= "2021-12-31": ds.add(a)
    return sorted(ds)


def 量(D, r):
    m = M.量(D, r); eq = r[0]; d0, d1 = D["d0"], D["d1"]
    e = pd.Series(eq[d0:d1 + 1], index=pd.DatetimeIndex(D["idx"][d0:d1 + 1]))
    yr = pd.concat([pd.Series([1e6]), e.resample("YE").last()]).pct_change().dropna()
    ret = ((r[6] - r[5]) / np.where(r[5] > 0, r[5], 1))[r[4]] * 100
    return dict(每笔平均赚pct=round(float(ret.mean()), 2), 利润因子=m["利润因子"], 每年赚pct=m["年化pct"], 最深亏pct=m["最深亏损pct"], 最差一年pct=round(yr.min() * 100, 1),
                胜率pct=m["胜率pct"], 笔数=m["做了几笔"], 平均用钱pct=m["资金用了pct"])


if __name__ == "__main__":
    rows, 间隔 = [], []
    for 段 in ("一", "二"):
        D = M.准备(段); idx = D["idx"]; 段名 = "2009-2014" if 段 == "一" else "2015-2021"
        if 段 == "一": D["d0"] = int(np.searchsorted(idx, np.datetime64("2009-01-02")))
        rng = np.random.default_rng(1212 if 段 == "一" else 1213)
        fill = np.maximum(D["ed"][:, 0], 0); cand = np.flatnonzero(D["用"] & (fill >= D["d0"]))
        syms = D["数"]["syms"]; JJ = D["JJ"]; n = D["nE"]
        距 = np.full(n, -1, np.int64); 缓 = {}
        for i in cand:
            s = syms[JJ[i]]
            if s not in 缓:
                ds = 申报日(s); dd = np.searchsorted(idx, np.array(ds, dtype="datetime64[D]")) if ds else np.array([], np.int64)
                缓[s] = np.unique(dd)
                if len(缓[s]) > 1: 间隔.extend(np.diff(缓[s]).tolist())
            dd = 缓[s]; k = np.searchsorted(dd, fill[i], side="left") - 1   # 严格早于成交日申报的最后一份
            if k >= 0: 距[i] = fill[i] - dd[k]
        有 = 距 >= 0
        r0 = M.跑(D); base = 量(D, r0)
        rows.append(dict(段=段名, 写法="不加（默认做法原样）", 剔掉几单=0, **base, 候选单子=len(cand), 有财报日的单子占pct=round(float(有[cand].mean() * 100), 1)))
        for N in (55, 58, 61):
            留 = ~((距 >= N) & (距 <= 70)); u = D["用"] & 留; 剔 = int((D["用"] & ~留)[cand].sum())
            m = 量(D, M.跑(D, 用=u)); xs = []
            for _ in range(NREP):
                u2 = D["用"].copy(); u2[rng.choice(cand, 剔, replace=False)] = False; xs.append(量(D, M.跑(D, 用=u2)))
            ya = np.array([x["每年赚pct"] for x in xs]); pa = np.array([x["每笔平均赚pct"] for x in xs])
            # 被剔掉的那批，单算（每笔按默认做法的出场算，不进账户排队）
            rows.append(dict(段=段名, 写法=f"距上次财报满 {N}~70 个交易日不开新单", 剔掉几单=剔, **m,
                             随机剔同样多_每年赚中位pct=round(float(np.median(ya)), 2), 每年赚排在随机第几分位=round(float((ya < m["每年赚pct"]).mean() * 100), 1),
                             随机剔同样多_每笔平均中位pct=round(float(np.median(pa)), 2), 每笔平均排在随机第几分位=round(float((pa < m["每笔平均赚pct"]).mean() * 100), 1)))
            print(段名, N, rows[-1], flush=True)
        # 被剔那批在不加版本账户里实际成交了的，它们的成绩
        t = r0[4]; ret = ((r0[6] - r0[5]) / np.where(r0[5] > 0, r0[5], 1)) * 100
        for N in (55, 58, 61):
            sel = (距 >= N) & (距 <= 70)
            for nm, mk in (("落在窗口里的", t & sel), ("不在窗口里的", t & ~sel)):
                x = ret[mk]; g = x[x > 0].sum(); l = -x[x < 0].sum()
                rows.append(dict(段=段名, 写法=f"（不加版本里实际做了的单子）N={N}·{nm}", 笔数=int(mk.sum()), 每笔平均赚pct=round(float(x.mean()), 2) if len(x) else np.nan,
                                 利润因子=round(g / l, 2) if l > 0 else np.nan, 胜率pct=round(float((x > 0).mean() * 100), 1) if len(x) else np.nan,
                                 最惨一笔pct=round(float(x.min()), 1) if len(x) else np.nan))
        pd.DataFrame(rows).to_csv(os.path.join(OUT, "财报前不开新单.csv"), index=False, encoding="utf-8-sig")
    g = pd.Series(间隔); g = g[(g > 20) & (g < 150)]
    pd.DataFrame([dict(相邻两份财报隔几个交易日_中位=g.median(), 一成分位=g.quantile(0.1), 九成分位=g.quantile(0.9), 在55到70之间的占pct=round(((g >= 55) & (g <= 70)).mean() * 100, 1),
                       在61到70之间的占pct=round(((g >= 61) & (g <= 70)).mean() * 100, 1), 小于55的占pct=round((g < 55).mean() * 100, 1), 样本=len(g))]).to_csv(os.path.join(OUT, "财报间隔.csv"), index=False, encoding="utf-8-sig")
    print(pd.read_csv(os.path.join(OUT, "财报间隔.csv")).to_string()); print("DONE")
