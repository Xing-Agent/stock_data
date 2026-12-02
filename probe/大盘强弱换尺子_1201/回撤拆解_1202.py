# -*- coding: utf-8 -*-
"""《955》第 ③ 条：950 套 2005–2014 最深回撤为什么《954》里从 −39% 变成 −46%（丁 · 2026-12-02）

大白话：拆成四个账户比：老止损 / 新止损（《954》的「回踩段最低」）× 不设上限 / 2.5 ATR 或 9% 上限。
再把「新止损 + 上限」那次最深回撤的区间拿出来，看那段时间里每一单在两个账户里各亏了多少（按区间开头、结尾的持仓市值算）。
用法：python3 回撤拆解_1202.py
"""
import os, sys, json, importlib
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
U = importlib.import_module("止损上限_1202"); G = U.G; A1 = U.A1
z = np.load(os.path.join(HERE, "数_一.npz"), allow_pickle=True); 数 = {k: z[k] for k in ("O", "H", "L", "C", "ATR", "tb3", "idx")}
idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(HERE, "突破_一.parquet")).reset_index(drop=True)
d0 = int(np.searchsorted(idx, np.datetime64("2005-01-03"))); d1 = len(idx) - 1
单 = {}
for 止损 in ("老", "新"):
    Q, 再, ED, EF, EP, RPS, A0, JJ, 筛 = G.造单(数, ev, "老规矩", 止损, 0)
    if 止损 == "新":    # 把「新」的上限拿掉，另算一版不设上限的
        pass
    单[止损] = (Q, ED, EF, EP, RPS, A0, JJ)
# 新止损不设上限：照 造单 的写法，只是不筛
def 新不设上限():
    O, H, L, C, ATR = 数["O"], 数["H"], 数["L"], 数["C"], 数["ATR"]; rows = []
    for q, r in enumerate(ev.itertuples()):
        j, t = int(r.j), int(r.t); lim = -1.0
        if np.isfinite(r.合占比) and r.合占比 >= 1 / 3 and np.isfinite(r.合深度): lim = r.线 - r.合深度 * r.A
        if lim < 0: k, E = t, C[t, j]
        else:
            k = -1
            for d in range(t + 1, min(C.shape[0], t + 21)):
                if np.isfinite(L[d, j]) and L[d, j] <= lim: k = d; E = lim if np.isnan(O[d, j]) else min(O[d, j], lim); break
            if k < 0: continue
        a = ATR[k, j]; S = min(np.nanmin(L[t:k + 1, j]), r.线) - 0.5 * a
        if not (E - S > 0) or not np.isfinite(S): continue
        ed, ef, ep = G.出一单(数, "老规矩", j, k, E, S); rows.append((q, ed, ef, ep, E - S, a, j))
    N = len(rows)
    return (np.array([x[0] for x in rows]), np.array([x[1] for x in rows]).reshape(N, 4), np.array([x[2] for x in rows]).reshape(N, 4),
            np.array([x[3] for x in rows]).reshape(N, 4), np.array([x[4] for x in rows]), np.array([x[5] for x in rows]), np.array([x[6] for x in rows], np.int64))
单["新不设上限"] = 新不设上限()
def 跑(key, 上限, ia=-1, ib=-1):
    Q, ED, EF, EP, RPS, A0, JJ = 单[key]; 用 = np.ones(len(Q), bool)
    if 上限: 用 = (RPS / A0 <= 2.5) & (RPS / EP[:, 0] <= 0.09)
    K = -ev.adv60.fillna(0).to_numpy()[Q]; pnl = np.zeros(len(Q)); 买 = np.zeros(len(Q), bool); sa = np.zeros(len(Q)); sb = np.zeros(len(Q))
    eq = U.账户记账(数["C"], ED, EF, EP, RPS, A0, JJ, K, 用, 数["tb3"], d0, d1, 0, pnl, 买, ia, ib, sa, sb)
    return eq, 买, sa, sb, Q
结果 = {}
for 名, key, 上限 in (("老止损·不设上限", "老", False), ("老止损·上限", "老", True), ("新止损·不设上限", "新不设上限", False), ("新止损·上限（954）", "新", False)):
    eq, *_ = 跑(key, 上限); m = A1.量(eq, idx, None, d0, d1); 段dd, ip, it = U.回撤段(eq, 数["idx"], d0, d1)
    结果[名] = dict(年化pct=m["年化pct"], 最深回撤pct=m["最深回撤pct"], 熊2008pct=m.get("熊_2008_pct"), 回撤=段dd)
# 拆「新止损·上限」那次回撤
eqC, *_ = 跑("新", False); _, ia, ib = U.回撤段(eqC, 数["idx"], d0, d1)
eqA, bA, aA, zA, QA = 跑("老", False, ia, ib); eqC, bC, aC, zC, QC = 跑("新", False, ia, ib)
cA = pd.Series(zA - aA, index=QA); cC = pd.Series(zC - aC, index=QC)
# 区间里拿过的单子：区间开头或结尾有持仓、或区间里买卖过 → 贡献非 0
inA = cA[cA.abs() > 1e-6]; inC = cC[cC.abs() > 1e-6]
同 = inA.index.intersection(inC.index); 只A = inA.index.difference(inC.index); 只C = inC.index.difference(inA.index)
QAi = pd.Series(np.arange(len(QA)), index=QA); QCi = pd.Series(np.arange(len(QC)), index=QC)
RA = 单["老"][4]; RC = 单["新"][4]
变 = lambda qs: int(sum(abs(RA[QAi[q]] - RC[QCi[q]]) > 1e-9 for q in qs if q in QAi.index and q in QCi.index))
结果["拆新止损上限那次回撤"] = dict(区间=f"{数['idx'][ia]} 到 {数['idx'][ib]}",
    老止损不设上限账户=dict(区间里净值变化pct=round(float(eqA[ib] / eqA[ia] - 1) * 100, 1), 区间开头净值=round(float(eqA[ia])), 拿过几单=len(inA)),
    新止损上限账户=dict(区间里净值变化pct=round(float(eqC[ib] / eqC[ia] - 1) * 100, 1), 区间开头净值=round(float(eqC[ia])), 拿过几单=len(inC)),
    两边都拿了=dict(笔数=len(同), 其中止损变了=变(同), 在老账户里亏pct=round(float(inA[同].sum() / eqA[ia] * 100), 1), 在新账户里亏pct=round(float(inC[同].sum() / eqC[ia] * 100), 1)),
    只有老账户拿了=dict(笔数=len(只A), 亏pct=round(float(inA[只A].sum() / eqA[ia] * 100), 1)),
    只有新账户拿了=dict(笔数=len(只C), 其中止损变了=变(只C), 其中老口径下会被筛=0, 亏pct=round(float(inC[只C].sum() / eqC[ia] * 100), 1)),
    新账户里亏最多的10单=[dict(票=ev.票[q], 突破日=str(ev.日[q])[:10], 亏pct=round(float(inC[q] / eqC[ia] * 100), 2), 老账户里拿了没=bool(q in inA.index),
                         老账户里亏pct=round(float(inA.get(q, 0) / eqA[ia] * 100), 2), 止损变了=bool(q in QAi.index and abs(RA[QAi[q]] - RC[QCi[q]]) > 1e-9)) for q in inC.sort_values().index[:10]])
json.dump(结果, open(os.path.join(HERE, "out5", "950套2005到2014回撤拆解.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(结果, ensure_ascii=False, indent=1))
