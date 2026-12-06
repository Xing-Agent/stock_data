# -*- coding: utf-8 -*-
"""《965》第三步：把标普上的「空仓 / 买回」加到默认做法上（跑批-3 · 2026-12-06）

默认做法 = 强弱老前 20% + 箱体突破等回踩 + 老规矩出场，不偷看下单（《961》《963》的底子），两套账户（950 不偷看、952）。
空仓的日子用标普（SPY）上算出来的那几趟（out_指数/每一趟.csv），两版：
  不开新单：空仓期间成交的单子不做，已有的照老规矩走；
  全清：认定后第二天开盘把手上的全卖掉，空仓期间也不开新单。
用法：python3 加到默认做法_1206.py
"""
import os, sys, importlib
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); D2 = os.path.join(ROOT, "probe/大盘强弱换尺子_1201")
sys.path.insert(0, D2); A1 = importlib.import_module("账户_1201"); B = importlib.import_module("出场进账户_1201"); F = importlib.import_module("做多四样_1206")
OUT = os.path.join(HERE, "out_指数"); 起始 = 1_000_000.0


@njit(cache=True)
def 账户清(O, C, ED, EF, EP, RPS, A0, JJ, KEY, 用, tb, d0, d1, 套, fee, 清):
    nd = C.shape[0]; N = ED.shape[0]; eq = np.full(nd, np.nan); cash = 起始; ntr = 0; npos = np.zeros(nd)
    sh = np.zeros(N); plan = np.zeros(N); open_ = np.zeros(N, np.bool_); lastpx = np.zeros(N)
    order = np.argsort(KEY); first = ED[:, 0]; cnt = np.zeros(nd + 1, np.int64)
    for q in range(N):
        if 用[q] and first[q] >= 0: cnt[first[q] + 1] += 1
    for d in range(nd): cnt[d + 1] += cnt[d]
    buck = np.empty(cnt[nd], np.int64); fill = cnt[:-1].copy()
    for q in order:
        if 用[q] and first[q] >= 0: buck[fill[first[q]]] = q; fill[first[q]] += 1
    act = np.empty(N, np.int64); nact = 0
    for d in range(d0, d1 + 1):
        if 套 == 1 and d > d0: cash *= (1 + tb[d - 1] / 252.0)
        if 套 == 2 and d > d0: cash *= (1 + tb[d - 1] / 252.0)
        if 清[d]:
            for u in range(nact):
                q = act[u]
                if open_[q]:
                    px = O[d, JJ[q]]
                    if np.isnan(px): px = lastpx[q]
                    cash += sh[q] * px * (1 - fee); sh[q] = 0.0; open_[q] = False
            nact = 0
        a2 = 0
        for u in range(nact):
            q = act[u]
            for e in range(1, 4):
                if ED[q, e] == d and open_[q]:
                    px = EP[q, e]; f = EF[q, e]; s_ = sh[q] if f < -1 else min(sh[q], plan[q] * (-f))
                    cash += s_ * px * (1 - fee); sh[q] -= s_
                    if f < -1: open_[q] = False
            if open_[q]: act[a2] = q; a2 += 1
        nact = a2; eqprev = eq[d - 1] if d > d0 else 起始
        for b in range(cnt[d], cnt[d + 1]):
            if nact >= 10: break
            q = buck[b]; px = EP[q, 0]
            if not (A0[q] > 0): continue
            if 套 == 2:
                full = eqprev * 0.01 / (0.8 * A0[q])
                if full * px > 0.20 * eqprev: full = 0.20 * eqprev / px
            else:
                full = min(0.10 * eqprev / px, 0.01 * eqprev / (1.5 * A0[q]))
            cost = full * px * (1 + fee)
            if cost > cash: full = cash / (px * (1 + fee)); cost = cash
            if full * px < 0.002 * eqprev: continue
            plan[q] = full; sh[q] = full; cash -= cost; open_[q] = True; ntr += 1
            lastpx[q] = C[d, JJ[q]] if not np.isnan(C[d, JJ[q]]) else px; act[nact] = q; nact += 1
            for e in range(1, 4):
                if ED[q, e] == d and EF[q, e] < 0: cash += sh[q] * EP[q, e] * (1 - fee); sh[q] = 0.0; open_[q] = False
        val = cash; a2 = 0
        for u in range(nact):
            q = act[u]
            if open_[q]:
                p = C[d, JJ[q]]
                if not np.isnan(p): lastpx[q] = p
                val += sh[q] * lastpx[q]; act[a2] = q; a2 += 1
        nact = a2; eq[d] = val; npos[d] = nact
    return eq, ntr, npos


if __name__ == "__main__":
    趟 = pd.read_csv(os.path.join(OUT, "每一趟.csv")); 趟 = 趟[(趟.指数 == "SPY") & (趟.加对冲 == False)]
    规则们 = [("两条轨道（v2 默认+VIX+宽度、熔断 默认）", "A或B"), ("急跌熔断（默认）", "A或B"), ("v2 派发顶（默认，形态+VIX+宽度）", "A或B"),
              ("两条轨道（v2 默认+VIX+宽度、熔断 默认）", "v1③站回200日线3天"), ("急跌熔断（默认）", "v1③站回200日线3天")]
    rows = []
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(D2, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
        idx = pd.to_datetime(数["idx"]); ev = pd.read_parquet(os.path.join(D2, f"突破_{段}.parquet")).reset_index(drop=True); nE = len(ev)
        d0 = int(np.searchsorted(idx.values, np.datetime64(a))); d1 = len(idx) - 1; 段名 = "2005-2014" if 段 == "一" else "2015-2021"; yrs = (d1 - d0 + 1) / 252
        Cs = pd.DataFrame(数["C"]); MA50 = Cs.rolling(50, min_periods=50).mean().to_numpy(); del Cs
        JJ = ev.j.to_numpy(np.int64); 强 = (ev.强_老 <= 0.2).to_numpy(); f952 = (ev.收盘 >= 10).to_numpy() & (ev.adv20 >= 2e7).to_numpy()
        K950 = -ev.adv60.fillna(0).to_numpy(); K952 = ev.强_新.fillna(1.0).to_numpy()
        底 = F.造单(数, ev, MA50, 0.0); ED, EF, EP, RPS, A0, ok = 底
        for 名, 买 in [("（不加）", "")] + 规则们:
            off = np.zeros(len(idx), bool); 清 = np.zeros(len(idx), bool)
            if 名 != "（不加）":
                for r in 趟[(趟.规则 == 名) & (趟.买回 == 买)].itertuples():
                    s = idx.searchsorted(pd.Timestamp(r.卖出日)); e = idx.searchsorted(pd.Timestamp(r.买回日)) if r.买回日 != "到2021年底没买回" else len(idx)
                    if s < len(idx): off[s:e] = True; 清[s] = True
            k = np.where(ok, ED[:, 0], 0); 空 = ok & off[k]
            for 版, 用0, 清x in (("不开新单", 强 & ~空, np.zeros(len(idx), bool)), ("全清", 强 & ~空, 清)):
                if 名 == "（不加）" and 版 == "全清": continue
                for 套名, 套, f, K in (("950不偷看", 2, np.ones(nE, bool), K950), ("952", 1, f952, K952)):
                    eq, ntr, npos = 账户清(数["O"], 数["C"], ED, EF, EP, RPS, A0, JJ, K, ok & 用0 & f, 数["tb3"], d0, d1, 套, 0.0005, 清x)
                    m = A1.量(eq, idx.values.astype("datetime64[D]"), None, d0, d1)
                    rows.append(dict(段=段名, 账户=套名, 规则=名, 买回=买, 版=版 if 名 != "（不加）" else "", 每年赚pct=m["年化pct"], 最深亏pct=m["最深回撤pct"], 夏普=m.get("夏普"),
                                     熊2008pct=m.get("熊_2008_pct"), 熊2020pct=m.get("熊_2020_pct"), 一年做几笔=round(ntr / yrs, 1), 空仓天数占比pct=round(off[d0:d1 + 1].mean() * 100, 1),
                                     少做的单=int((强 & ok & 空 & f).sum())))
        print(段, "done", flush=True)
    T = pd.DataFrame(rows); T.to_csv(os.path.join(OUT, "加到默认做法.csv"), index=False, encoding="utf-8-sig"); pd.set_option("display.width", 250); print(T.to_string())
