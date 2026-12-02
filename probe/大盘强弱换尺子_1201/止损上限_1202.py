# -*- coding: utf-8 -*-
"""《955》查《954》里那个「止损太宽不做」的上限是不是让数字变好看的假象（丁 · 2026-12-02）

大白话：进场、止损、出场全用老规矩（和《953》同一批单子），只加一个上限：止损宽过 X 倍 ATR 或 Y% 就不做。
  ① 三档并排：2 ATR / 7%、2.5 ATR / 9%、3 ATR / 11%，再加「不设上限」当对照；两套账户、两段。
  ② 2.5 ATR / 9% 那档筛掉的单子是什么票：价格、成交额、行业、哪几年、后来退没退市、单笔赚多少。
  ③ 950 套 2005–2014 最深回撤为什么从 −39% 变成 −46%：两边的回撤各在哪一段，那段时间账户里拿的单子差在哪。
用法：python3 止损上限_1202.py
"""
import os, sys, importlib, json
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out5"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); A1 = importlib.import_module("账户_1201"); G = importlib.import_module("出场Gemini_1202"); B = G.B
FEE = 0.0005; 起始 = 1_000_000.0; 最多 = 10


@njit(cache=True)
def 账户记账(C, ED, EF, EP, RPS, A0, JJ, KEY, 用, tb, d0, d1, 套, pnl, 买了, ia, ib, 快照a, 快照b):
    """和 出场进账户_1201.账户 一模一样，多记每一单买没买、赚了多少钱（含没卖完那部分按最后一天收盘算）。"""
    nd = C.shape[0]; N = ED.shape[0]; eq = np.full(nd, np.nan); cash = 起始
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
        a2 = 0
        for u in range(nact):
            q = act[u]
            for e in range(1, 4):
                if ED[q, e] == d:
                    px = EP[q, e]; f = EF[q, e]; s_ = sh[q] if f < -1 else min(sh[q], plan[q] * (-f))
                    cash += s_ * px * (1 - FEE); pnl[q] += s_ * px * (1 - FEE); sh[q] -= s_
                    if f < -1: open_[q] = False
            if open_[q]: act[a2] = q; a2 += 1
        nact = a2; eqprev = eq[d - 1] if d > d0 else 起始
        for b in range(cnt[d], cnt[d + 1]):
            if nact >= 最多: break
            q = buck[b]; px = EP[q, 0]
            if 套 == 0:
                if not (RPS[q] > 0): continue
                full = eqprev * 0.01 / RPS[q]
                if full * px > 0.20 * eqprev: full = 0.20 * eqprev / px
            else:
                if not (A0[q] > 0): continue
                full = min(0.10 * eqprev / px, 0.01 * eqprev / (1.5 * A0[q]))
            cost = full * px * (1 + FEE)
            if cost > cash: full = cash / (px * (1 + FEE)); cost = cash
            if full * px < 0.002 * eqprev: continue
            plan[q] = full; sh[q] = full; cash -= cost; pnl[q] -= cost; 买了[q] = True; open_[q] = True
            lastpx[q] = C[d, JJ[q]] if not np.isnan(C[d, JJ[q]]) else px; act[nact] = q; nact += 1
            for e in range(1, 4):
                if ED[q, e] == d and EF[q, e] < 0: cash += sh[q] * EP[q, e] * (1 - FEE); pnl[q] += sh[q] * EP[q, e] * (1 - FEE); sh[q] = 0.0; open_[q] = False
        val = cash; iv = 0.0; a2 = 0
        for u in range(nact):
            q = act[u]
            if open_[q]:
                p = C[d, JJ[q]]
                if not np.isnan(p): lastpx[q] = p
                iv += sh[q] * lastpx[q]; act[a2] = q; a2 += 1
        nact = a2; val += iv; eq[d] = val
        if d == ia or d == ib:
            for q in range(N):
                v_ = pnl[q] + (sh[q] * lastpx[q] if open_[q] else 0.0)
                if d == ia: 快照a[q] = v_
                else: 快照b[q] = v_
    for u in range(nact):
        q = act[u]; pnl[q] += sh[q] * lastpx[q]
    return eq


def SIC大类(x):
    s = str(x).strip()
    if not s or s == "nan": return "不知道"
    if not s.isdigit(): return s
    c = int(s[:2]) if len(s) >= 3 else int(s)
    for lo, hi, nm in ((1, 9, "Agriculture"), (10, 14, "Mining"), (15, 17, "Construction"), (20, 39, "Manufacturing"), (40, 49, "Transportation, Communications & Utilities"),
                       (50, 51, "Wholesale Trade"), (52, 59, "Retail Trade"), (60, 67, "Finance, Insurance & Real Estate"), (70, 89, "Services"), (90, 99, "Public Administration")):
        if lo <= c <= hi: return nm
    return "不知道"


def 回撤段(eq, idx, d0, d1):
    e = eq[d0:d1 + 1]; pk = np.maximum.accumulate(e); dd = e / pk - 1; t = int(np.argmin(dd)); p = int(np.argmax(e[:t + 1]))
    r = np.flatnonzero(e[t:] >= e[p]); r = t + int(r[0]) if len(r) else None
    return dict(高点=str(idx[d0 + p]), 低点=str(idx[d0 + t]), 收复=str(idx[d0 + r]) if r is not None else "没收复", 最深pct=round(float(dd[t]) * 100, 1)), d0 + p, d0 + t


if __name__ == "__main__":
    meta = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/面板元数据_补退市_1129.parquet"))
    档们 = [("不设上限", 1e9, 1e9), ("2ATR或7%", 2.0, 0.07), ("2.5ATR或9%", 2.5, 0.09), ("3ATR或11%", 3.0, 0.11)]
    acc = []; 画像 = []; 年 = []; 行 = []; 单 = []; 查 = {}
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in ("O", "H", "L", "C", "ATR", "tb3", "idx", "syms")}
        idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; yrs = (d1 - d0 + 1) / 252; 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        Q, 再, ED, EF, EP, RPS, A0, JJ, _ = G.造单(数, ev, "老规矩", "老", 0)
        E = EP[:, 0]; 宽ATR = RPS / A0; 宽pct = RPS / E
        R, P, D = B.单笔(ED, EF, EP, RPS, np.ones(len(Q), bool))
        e_ = ev.iloc[Q].reset_index(drop=True); flt = (e_.收盘 >= 10).to_numpy() & (e_.adv20 >= 2e7).to_numpy()
        K950 = -e_.adv60.fillna(0).to_numpy(); K952 = e_.强_新.fillna(1.0).to_numpy()
        票 = e_.票.to_numpy(); 年份 = pd.to_datetime(e_.日).dt.year.to_numpy()
        退 = meta.reindex(票).delisted.fillna(False).to_numpy(bool); 行业 = np.array([SIC大类(x) for x in meta.reindex(票).sector.to_numpy()])
        for 档, xa, xp in 档们:
            留 = (宽ATR <= xa) & (宽pct <= xp)
            for 套, base, KEY in (("950套", np.ones(len(Q), bool), K950), ("952套", flt, K952)):
                用 = base & 留; pnl = np.zeros(len(Q)); 买 = np.zeros(len(Q), bool)
                eq = 账户记账(数["C"], ED, EF, EP, RPS, A0, JJ, KEY, 用, 数["tb3"], d0, d1, 0 if 套 == "950套" else 1, pnl, 买, -1, -1, np.zeros(1), np.zeros(1))
                m = A1.量(eq, idx, None, d0, d1); 段dd, ip, it = 回撤段(eq, 数["idx"], d0, d1)
                acc.append(dict(段=段名, 账户=套, 上限=档, 候选笔数=int(用.sum()), 筛掉=int((base & ~留).sum()), 实际买了几笔=int(买.sum()), 一年做几笔=round(买.sum() / yrs, 1), **m,
                                最深回撤从=段dd["高点"], 到=段dd["低点"], 收复=段dd["收复"]))
                查[(段, 套, 档)] = (eq, pnl.copy(), 买.copy(), ip, it)
            if 档 != "不设上限":
                掉 = ~留; 宽因 = np.where((宽ATR > xa) & (宽pct > xp), "两样都超", np.where(宽ATR > xa, "只超ATR", "只超百分比"))
                for 组, m_ in (("被筛掉", 掉), ("留下", 留)):
                    s = G.统计(R[m_], P[m_], D[m_])
                    画像.append(dict(段=段名, 上限=档, 组=组, **s, 止损宽中位ATR=round(float(np.median(宽ATR[m_])), 2), 止损宽中位pct=round(float(np.median(宽pct[m_])) * 100, 1),
                                     价格中位=round(float(np.median(e_.收盘[m_])), 2), 价格低于10美元占比pct=round(float((e_.收盘[m_] < 10).mean() * 100), 1),
                                     日成交额中位百万=round(float(np.nanmedian(e_.adv60[m_])) / 1e6, 1), 后来退市占比pct=round(float(退[m_].mean() * 100), 1),
                                     进得了952套占比pct=round(float(flt[m_].mean() * 100), 1),
                                     为什么筛=json.dumps(pd.Series(宽因[m_]).value_counts().to_dict(), ensure_ascii=False) if 组 == "被筛掉" else ""))
                if 档 == "2.5ATR或9%":
                    for y in sorted(set(年份)):
                        my = 年份 == y; 年.append(dict(段=段名, 年=int(y), 全部笔数=int(my.sum()), 被筛笔数=int((掉 & my).sum()), 被筛占比pct=round(float((掉 & my).sum() / my.sum() * 100), 1),
                                                     被筛的每笔pct=round(float(np.mean(P[掉 & my])), 2) if (掉 & my).any() else np.nan, 留下的每笔pct=round(float(np.mean(P[留 & my])), 2)))
                    for h in sorted(set(行业)):
                        mh = 行业 == h; 行.append(dict(段=段名, 行业=h, 全部笔数=int(mh.sum()), 被筛笔数=int((掉 & mh).sum()), 被筛占比pct=round(float((掉 & mh).sum() / mh.sum() * 100), 1)))
                    for q in np.flatnonzero(掉):
                        单.append(dict(段=段名, 票=票[q], 日=str(e_.日.iloc[q])[:10], 进场价=round(float(E[q]), 2), 止损宽ATR=round(float(宽ATR[q]), 2), 止损宽pct=round(float(宽pct[q]) * 100, 1),
                                      每笔pct=round(float(P[q]), 2), 每笔R=round(float(R[q]), 2), 拿几天=int(D[q]), 日成交额百万=round(float(e_.adv60.iloc[q]) / 1e6, 1), 后来退市=bool(退[q]), 行业=行业[q]))
        print(段, "done", flush=True)
    pd.DataFrame(acc).to_csv(os.path.join(OUT, "账户.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(画像).to_csv(os.path.join(OUT, "被筛掉的和留下的.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(年).to_csv(os.path.join(OUT, "按年.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(行).to_csv(os.path.join(OUT, "按行业.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(单).to_csv(os.path.join(OUT, "被筛掉的每一笔_2.5ATR或9%.csv"), index=False, encoding="utf-8-sig"); print("DONE")
