# -*- coding: utf-8 -*-
"""跑批-2 验《1073》：回测底座的结果和策略库存的成绩对一下（技-1 海龟、技-12 康纳斯、技-13 TD 9）。
30 只票（market_ext 按字母每 25 只取 1 只、2005 年前上市、2021 年后还在），两段 2005–2014、2015–2021，逐笔汇总胜率、利润因子。
A = 底座现在能做的（照 backtest_rules.STRATEGY_EXIT 给的出场）；B = 我自己照原著卖法写的模拟（底座还做不了的那部分我补上）。"""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 共用 import 载, 原始, 复权表
BC = 载("backtest_core"); BR = 载("backtest_rules")
HERE = os.path.dirname(os.path.abspath(__file__)); 样本 = open(os.path.join(HERE, "样本票.txt")).read().split()
COST = 0.0005


def 原著跑(df, sig, kind, i0, i1):
    d = df.index.to_numpy(); O, H, L, C = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    pc = np.r_[C[0], C[:-1]]; tr = np.maximum(H - L, np.maximum(abs(H - pc), abs(L - pc)))
    atr20 = pd.Series(tr).ewm(alpha=1 / 20, adjust=False).mean().to_numpy()
    low10 = pd.Series(L).shift(1).rolling(10).min().to_numpy(); ma5 = pd.Series(C).rolling(5).mean().to_numpy()
    out = []; free = i0
    for s in [i for i in np.flatnonzero(sig) if i0 <= i < i1]:
        e = s + 1
        if e < free: continue
        px = O[e]; stop = None
        if kind == "turtle_20": stop = px - 2 * atr20[s]
        if kind == "td_setup9": stop = L[s - 8:s + 1].min()
        x = None
        for k in range(e, i1 + 1):
            if stop is not None and k > e and O[k] <= stop: x = (k, O[k]); break
            if stop is not None and L[k] <= stop: x = (k, stop); break
            ex = (kind == "turtle_20" and C[k] < low10[k]) or (kind == "connors_rsi2" and C[k] > ma5[k])
            if ex and k + 1 <= i1: x = (k + 1, O[k + 1]); break
        if x is None: x = (i1, C[i1])
        out.append(x[1] * (1 - COST) / (px * (1 + COST)) - 1); free = x[0] + 1
    return out


def 汇总(r):
    r = np.array(r); return dict(笔数=len(r), 胜率=round((r > 0).mean() * 100, 1) if len(r) else None,
                                利润因子=round(r[r > 0].sum() / -r[r < 0].sum(), 2) if (r < 0).any() else None, 每笔平均=round(r.mean() * 100, 2) if len(r) else None)


段 = [("2005-01-01", "2014-12-31"), ("2015-01-01", "2021-12-31")]; 行 = []
for rule in ("turtle_20", "connors_rsi2", "td_setup9"):
    ex = BR.strategy_exit(rule)["exit_rule"]
    for a, b in 段:
        RA, RB, 拿到底, 主笔 = [], [], 0, 0
        for s in 样本:
            data = 原始(s); df = 复权表(s)
            bars = [dict(date=i, **{k: float(r[k]) for k in ("open", "high", "low", "close", "volume")}) for i, r in df.iterrows()]
            sig = np.array(BR.signals(bars, rule), bool)
            i0 = int(np.searchsorted(df.index.to_numpy(), a)); i1 = int(np.searchsorted(df.index.to_numpy(), b, side="right")) - 1
            xs = BR.exit_signals(bars, rule); xs = [bool(x) for x in xs] if xs is not None else None
            res = BC.run(bars, [bool(x) for x in sig], ex, start=a, end=b, with_random=False, exit_signal=xs, exit_name="原著")
            o = BC.main(data, dict(rule=rule, start=a, end=b)); 主笔 += o["算出来的"]["成绩"]["笔数"] if "算出来的" in o else 0
            # 逐笔全量（run 返回的逐笔不截断）
            RA += [float(t["这笔赚亏"].rstrip("%")) / 100 for t in res["逐笔"]]; 拿到底 += sum(1 for t in res["逐笔"] if t["怎么卖的"].startswith("还没卖"))
            RB += 原著跑(df, sig, rule, i0, i1)
        行.append(dict(策略=rule, 段=f"{a[:4]}–{b[:4]}", 底座能做的出场=json.dumps(ex, ensure_ascii=False), **{"A_" + k: v for k, v in 汇总(RA).items()},
                      A_拿到段尾都没卖=拿到底, main不传出场的笔数=主笔, **{"B原著卖法_" + k: v for k, v in 汇总(RB).items()}))
T = pd.DataFrame(行); T.to_csv(os.path.join(HERE, "out", "对库.csv"), index=False, encoding="utf-8-sig"); print(T.to_string())
