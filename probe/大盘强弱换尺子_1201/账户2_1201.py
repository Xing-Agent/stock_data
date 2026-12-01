# -*- coding: utf-8 -*-
"""《810》第四节第 1、2、3 条（主 chat 12-01 12:10 定、照做）：改「同一天先买谁」、宽度加一版、账户细节照 Gemini 的改，重跑（丁 · 2026-12-01）

大白话：《950》里同一天信号比空位多时先买成交额大的，Gemini 说这样会挤成超级大盘股。这次：
  · 先买谁：按强弱排名先买（主口径）；另跑「随机先买」1,000 次、「成交额先买」各一版对照。
  · 进场只留「等回踩」（Gemini 的「买一半补一半」封存，《810》第 4 条）；出场照旧：1.5 倍风险平一半、剩下挪到成本、最多 120 天。
  · 票：流动性池里、且突破那天收盘 ≥ 10 美元、20 日均成交额 ≥ 2,000 万美元。
  · 仓位：取「10% 净值」和「1% 风险 ÷ 1.5 倍 ATR」里小的那个；不加杠杆；空着的钱按 3 个月国债利率算利息；进出各扣 5 个基点。
  · 强弱：老定义（126 天剔 5 天）、新定义（6 个月和 12 个月剔 21 天）各三档（前 10% / 20% / 30%），加「不筛」，共 7 版。
  · 大盘：不加；宽度 50/30（池子里算）；宽度 50/30（成交额最大的 500 只里算）。三版都带新的跟进日：
        只在宽度 < 30%（停开新仓）时记标普的低点；低点后第 4~15 天，标普涨 ≥ 1.25% 或纳指涨 ≥ 1.5%，且标普量比前一天大，就恢复到半仓；
        宽度自己回到 30% 以上就照常；标普收盘跌破那个低点就作废。另加老的灯 3 组作参照。
  · 一共 7 × 3 + 3 = 24 组，每组三种先买各跑一遍，随机先买各 1,000 次。另外「强弱：随机抽一样多笔」1,000 次（同《950》）。
  · 不再和「随机错开大盘」比，直接比加了和没加的回撤和熊市亏损（《810》第 3 条）。
  · 「次日开盘高开超过 1 倍 ATR 不追」：等回踩是挂限价单，成交价 = min(开盘, 挂单价)，碰不到这一条，所以没加。
用法：python3 账户2_1201.py
"""
import os, sys, io, json, time
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out2"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE)
import importlib; A1 = importlib.import_module("账户_1201")
FEE = 0.0005; 起始 = 1_000_000.0; 最多 = 10; NREP = 1000


@njit(cache=True)
def 账户(C, ED, EF, EP, ATRs, JJ, KEY, 用, 倍, tb, d0, d1):
    nd = C.shape[0]; N = ED.shape[0]; eq = np.full(nd, np.nan); npos = np.zeros(nd); inv = np.zeros(nd); cash = 起始; nopen_tr = 0
    sh = np.zeros(N); plan = np.zeros(N); open_ = np.zeros(N, np.bool_); lastpx = np.zeros(N)
    order = np.argsort(KEY); first = ED[:, 0]
    cnt = np.zeros(nd + 1, np.int64)
    for q in range(N):
        if 用[q] and first[q] >= 0: cnt[first[q] + 1] += 1
    for d in range(nd): cnt[d + 1] += cnt[d]
    buck = np.empty(cnt[nd], np.int64); fill = cnt[:-1].copy()
    for q in order:
        if 用[q] and first[q] >= 0: buck[fill[first[q]]] = q; fill[first[q]] += 1
    act = np.empty(N, np.int64); nact = 0
    for d in range(d0, d1 + 1):
        if d > d0: cash *= (1 + tb[d - 1] / 252.0)                     # 空着的钱吃国债利息
        a2 = 0
        for u in range(nact):
            q = act[u]
            for e in range(1, 4):
                if ED[q, e] == d:
                    px = EP[q, e]; f = EF[q, e]
                    s_ = sh[q] if f < -1 else min(sh[q], plan[q] * (-f))
                    cash += s_ * px * (1 - FEE); sh[q] -= s_
                    if f < -1: open_[q] = False
            if open_[q]: act[a2] = q; a2 += 1
        nact = a2
        eqprev = eq[d - 1] if d > d0 else 起始
        if 倍[d] > 0:
            for b in range(cnt[d], cnt[d + 1]):
                if nact >= 最多: break
                q = buck[b]; px = EP[q, 0]
                if not (ATRs[q] > 0): continue
                full = min(0.10 * eqprev / px, 0.01 * 倍[d] * eqprev / (1.5 * ATRs[q]))
                cost = full * px * (1 + FEE)
                if cost > cash: full = cash / (px * (1 + FEE)); cost = cash
                if full * px < 0.002 * eqprev: continue
                plan[q] = full; sh[q] = full; cash -= cost; open_[q] = True; nopen_tr += 1
                lastpx[q] = C[d, JJ[q]] if not np.isnan(C[d, JJ[q]]) else px
                act[nact] = q; nact += 1
                for e in range(1, 4):
                    if ED[q, e] == d and EF[q, e] < 0:
                        cash += sh[q] * EP[q, e] * (1 - FEE); sh[q] = 0.0; open_[q] = False
        val = cash; iv = 0.0; a2 = 0
        for u in range(nact):
            q = act[u]
            if open_[q]:
                p = C[d, JJ[q]]
                if not np.isnan(p): lastpx[q] = p
                iv += sh[q] * lastpx[q]; act[a2] = q; a2 += 1
        nact = a2; val += iv; eq[d] = val; npos[d] = nact; inv[d] = iv / val if val > 0 else 0.0
    return eq, npos, inv, nopen_tr


def 大盘(数, 版):
    nd = len(数["宽度"])
    if 版 == "无": return np.ones(nd)
    if 版 == "灯": g = 数["灯"]; return np.where(g == 2, 0.25, np.where(g == 1, 0.5, 1.0))
    宽 = 数["宽度"] if 版 == "宽度池" else 数["宽度500"]
    x = np.where(宽 > 0.5, 1.0, np.where(宽 >= 0.3, 0.5, 0.0))
    s, v, qq = 数["spyC"], 数["spyV"], 数["qqqC"]; 低 = np.inf; 低天 = -1; 放 = False
    for d in range(1, nd):
        if x[d] == 0.0:
            if not 放:
                if s[d] < 低: 低, 低天 = s[d], d
                k = d - 低天
                if 低天 >= 0 and 3 <= k <= 14 and (s[d] / s[d - 1] - 1 >= 0.0125 or qq[d] / qq[d - 1] - 1 >= 0.015) and v[d] > v[d - 1]: 放 = True
            if 放:
                if s[d] < 低: 放 = False; 低 = s[d]; 低天 = d
                else: x[d] = 0.5
        else:
            放 = False; 低 = np.inf; 低天 = -1
    return np.r_[1.0, x[:-1]]


def 量(eq, npos, inv, idx, d0, d1):
    m = A1.量(eq, idx, None, d0, d1); m["平均持仓只数"] = round(float(npos[d0:d1 + 1].mean()), 1); m["平均资金用了pct"] = round(float(inv[d0:d1 + 1].mean()) * 100, 1); return m


if __name__ == "__main__":
    t0 = time.time(); 全 = []; 随 = []
    强弱们 = ["无", "老前10", "老前20", "老前30", "新前10", "新前20", "新前30"]; 组们 = [(s, m) for s in 强弱们 for m in ("无", "宽度池", "宽度500")] + [(s, "灯") for s in ("无", "老前20", "新前20")]
    for 段, (a, b) in (("一", ("2005-01-03", "2014-12-31")), ("二", ("2015-01-02", "2021-12-31"))):
        z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
        idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; C = 数["C"]; tb = 数["tb3"]
        spy = 数["spyC"]; bh = 起始 * spy / spy[d0]
        全.append(dict(段=段, 强弱="买入持有标普", 大盘="", 先买="", **A1.量(bh, idx, spy, d0, d1)))
        ED, EF, EP, RPS, ok = A1.造单(数, ev, "等回踩")
        ATRs = np.array([数["ATR"][ED[q, 0], ev.j[q]] if ED[q, 0] >= 0 else np.nan for q in range(len(ev))])
        base = ok & (ev.收盘 >= 10).to_numpy() & (ev.adv20 >= 2e7).to_numpy()
        JJ = ev.j.to_numpy(np.int64)
        键 = {"成交额": -ev.adv60.fillna(0).to_numpy()}
        rng = np.random.default_rng(8100)
        for s_, m_ in 组们:
            用 = base & A1.强弱选(ev, s_); 倍 = 大盘(数, m_)
            键["强弱"] = (ev.强_老 if s_.startswith("老") else ev.强_新).fillna(1.0).to_numpy()      # 「不筛」那组按新定义的排名先买
            for 先买 in ("强弱", "成交额"):
                eq, npos, inv, n_ = 账户(C, ED, EF, EP, ATRs, JJ, 键[先买], 用, 倍, tb, d0, d1)
                全.append(dict(段=段, 强弱=s_, 大盘=m_, 先买=先买, 候选笔数=int(用.sum()), 实际进场笔数=int(n_), **量(eq, npos, inv, idx, d0, d1)))
            xs = []
            for _ in range(NREP):
                eq, npos, inv, n_ = 账户(C, ED, EF, EP, ATRs, JJ, rng.random(len(ev)), 用, 倍, tb, d0, d1); mm = A1.量(eq, idx, None, d0, d1); xs.append((mm["年化pct"], mm["最深回撤pct"], mm["夏普"]))
            xs = np.array(xs)
            全.append(dict(段=段, 强弱=s_, 大盘=m_, 先买="随机（1,000 次中位）", 候选笔数=int(用.sum()), 年化pct=round(np.median(xs[:, 0]), 2), 最深回撤pct=round(np.median(xs[:, 1]), 1),
                          夏普=round(np.median(xs[:, 2]), 2), 年化_5到95分位=f"{np.percentile(xs[:, 0], 5):.1f} ~ {np.percentile(xs[:, 0], 95):.1f}"))
            # 强弱有没有用：随机抽一样多笔（不看强弱，按新定义排名先买）
            if s_ != "无" and m_ == "无":
                me = [r for r in 全 if r["段"] == 段 and r["强弱"] == s_ and r["大盘"] == "无" and r["先买"] == "强弱"][0]
                光 = np.flatnonzero(base); k_ = int(用.sum()); ys = []; kk = ev.强_新.fillna(1.0).to_numpy()
                for _ in range(NREP):
                    u = np.zeros(len(ev), bool); u[rng.choice(光, k_, replace=False)] = True
                    eq, npos, inv, n_ = 账户(C, ED, EF, EP, ATRs, JJ, kk, u, 倍, tb, d0, d1); mm = A1.量(eq, idx, None, d0, d1); ys.append((mm["年化pct"], mm["夏普"]))
                ys = np.array(ys)
                随.append(dict(段=段, 版=s_, 笔数=k_, 我们年化=me["年化pct"], 随机年化中位=round(np.median(ys[:, 0]), 2), 随机年化95=round(np.percentile(ys[:, 0], 95), 2),
                              年化排第几分位=round((ys[:, 0] < me["年化pct"]).mean() * 100, 1), 我们夏普=me["夏普"], 夏普排第几分位=round((ys[:, 1] < me["夏普"]).mean() * 100, 1)))
            print(段, s_, m_, round(time.time() - t0), "秒", flush=True)
        pd.DataFrame(全).to_csv(os.path.join(OUT, "24组.csv"), index=False, encoding="utf-8-sig"); pd.DataFrame(随).to_csv(os.path.join(OUT, "强弱随机对照.csv"), index=False, encoding="utf-8-sig")
    print("DONE", round(time.time() - t0))
