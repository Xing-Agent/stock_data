# -*- coding: utf-8 -*-
"""《894》丁那一件（《807》第 1、2、3、7 条）：一个账户、整条净值曲线，四组一层层加（丁 · 2026-12-01）

大白话：以前我们一笔一笔看「每笔赚几个 R」，Gemini 说强弱和大盘该放在「一个账户的整条净值」里看。这里就照它的做法：
  账户 100 万、最多同时拿 10 只、每笔按 1% 风险下单；四组一层层加：买入持有标普 → 光突破 → 加强弱 → 再加大盘。
  进场四种并排：突破就追、等回踩（这两种用我们的出场：1.5 倍风险平一半、剩下挪到成本、最多 120 天）；
               Gemini 的「突破当天买一半、回踩到起涨线补一半、止损 1.5 倍 ATR、赚到 2 倍风险挪到成本、收盘跌破 20 日线（另试 50 日线）走」。
  强弱：老定义（126 天剔 5 天，前 20%）、新定义（6 个月和 12 个月剔 21 天，前 10% / 20% / 30%）、新前 20% 再加「站在向上的 200 日线上」。
  大盘：老的灯（绿 1 倍、黄 0.5 倍、红 0.25 倍风险）、新的「池子里站上 50 日线的占比」（> 上档满仓、上下档之间半仓、< 下档不开新仓，
        三档 50/30、40/25、60/40），另加一版「跟进日」提前解除。停的时候只停开新仓，不平老仓。
  洗盘过滤（第 7 条）：这笔的止损如果比这只票平时的正常洗盘还浅（自己的中位数和同类中位数按 k = 50 摊），就不做。只加在 Gemini 那两种进场上。
随机对照（各 1,000 次）：强弱 = 从光突破那批里随机抽一样多笔；大盘 = 把大盘状态整条往后错开一个随机天数（保留它开关的节奏）。
钱的规矩（我定的，写在报告里）：不加杠杆，钱不够就少买；单只最多占账户 20%；同一天信号多于空位，先买 60 天成交额大的；进出各扣 5 个基点。
用法：python3 账户_1201.py      （两段都跑，约 3 分钟）
一共试了：进场 4 种 × 强弱 8 版 × 大盘 6 版 = 192 组，Gemini 那两种进场再各加洗盘过滤 2 × 8 × 6 = 96 组，每段 288 组、两段 576 组；随机对照每组 1,000 次。
"""
import os, sys, io, json, time
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
FEE = 0.0005; 起始 = 1_000_000.0; 最多 = 10; 单只上限 = 0.20; NREP = 1000


# ---------- 每笔单子的路径（不管账户，只看这一只票自己怎么走） ----------
@njit(cache=True)
def 我们的出场(O, H, L, C, j, k, E, S, ed, ef, ep):
    """1.5R 平一半、剩下挪到成本、最多 120 天。事件写进 ed/ef/ep：+1 买、−0.5 卖一半、−9 全卖。"""
    n = C.shape[0]; risk = E - S; ed[0] = k; ef[0] = 1.0; ep[0] = E; m = 1
    tgt = E + 1.5 * risk; st = S; half = False; last = k
    for d in range(k + 1, min(n, k + 121)):
        if np.isnan(C[d, j]): continue
        last = d
        if L[d, j] <= st:
            px = st if np.isnan(O[d, j]) else min(O[d, j], st); ed[m] = d; ef[m] = -9.0; ep[m] = px; return m + 1
        if (not half) and H[d, j] >= tgt:
            px = tgt if np.isnan(O[d, j]) else max(O[d, j], tgt); ed[m] = d; ef[m] = -0.5; ep[m] = px; m += 1; half = True; st = E
    ed[m] = last; ef[m] = -9.0; ep[m] = C[last, j]; return m + 1


@njit(cache=True)
def 半半(O, H, L, C, MA, j, t, 线, A, ed, ef, ep):
    """Gemini：突破当天收盘买一半；20 天内回踩到起涨线补一半；止损 = 第一笔价 − 1.5 ATR；赚到 2 倍风险挪到成本；收盘跌破均线走；最多 250 天。"""
    n = C.shape[0]; E1 = C[t, j]; R1 = 1.5 * A; st = E1 - R1; ed[0] = t; ef[0] = 0.5; ep[0] = E1; m = 1
    held = 0.5; cost = 0.5 * E1; be = False; last = t
    for d in range(t + 1, min(n, t + 251)):
        if np.isnan(C[d, j]): continue
        last = d
        if held < 1.0 and d <= t + 20 and 线 < E1 and L[d, j] <= 线:
            px = 线 if np.isnan(O[d, j]) else min(O[d, j], 线); ed[m] = d; ef[m] = 0.5; ep[m] = px; m += 1; held = 1.0; cost += 0.5 * px
            if be: st = cost / held
        if L[d, j] <= st:
            px = st if np.isnan(O[d, j]) else min(O[d, j], st); ed[m] = d; ef[m] = -9.0; ep[m] = px; return m + 1
        if (not be) and H[d, j] >= E1 + 2 * R1:
            be = True; st = cost / held
        if not np.isnan(MA[d, j]) and C[d, j] < MA[d, j]:
            ed[m] = d; ef[m] = -9.0; ep[m] = C[d, j]; return m + 1
    ed[m] = last; ef[m] = -9.0; ep[m] = C[last, j]; return m + 1


def 造单(数, ev, 进法):
    """给每次突破造一笔单子：返回 事件（天、份数、价）、第一笔天、每股风险。没成交的不要。"""
    O, H, L, C, ATR = 数["O"], 数["H"], 数["L"], 数["C"], 数["ATR"]
    MA = 数["ma20"] if 进法 == "半半20" else 数["ma50"]
    N = len(ev); ED = np.full((N, 4), -1, np.int64); EF = np.zeros((N, 4)); EP = np.zeros((N, 4)); ok = np.zeros(N, bool); RPS = np.full(N, np.nan)
    for q, r in enumerate(ev.itertuples()):
        j, t = int(r.j), int(r.t); ed = np.full(4, -1, np.int64); ef = np.zeros(4); ep = np.zeros(4)
        if 进法 in ("追", "等回踩"):
            lim = -1.0
            if 进法 == "等回踩" and np.isfinite(r.合占比) and r.合占比 >= 1 / 3 and np.isfinite(r.合深度): lim = r.线 - r.合深度 * r.A
            if lim < 0:
                k, E, S = t, C[t, j], L[t, j] - 0.5 * ATR[t, j]
            else:
                k = -1
                for d in range(t + 1, min(C.shape[0], t + 21)):
                    if np.isfinite(L[d, j]) and L[d, j] <= lim:
                        k = d; E = lim if np.isnan(O[d, j]) else min(O[d, j], lim); break
                if k < 0: continue
                S = L[k, j] - 0.5 * ATR[k, j]
            if not (E - S > 0) or not np.isfinite(S): continue
            我们的出场(O, H, L, C, j, k, E, S, ed, ef, ep); RPS[q] = E - S
        else:
            A = ATR[t, j]
            if not (A > 0): continue
            半半(O, H, L, C, MA, j, t, r.线, A, ed, ef, ep); RPS[q] = 1.5 * A
        ED[q], EF[q], EP[q] = ed, ef, ep; ok[q] = True
    return ED, EF, EP, RPS, ok


# ---------- 账户 ----------
@njit(cache=True)
def 账户(C, ED, EF, EP, RPS, JJ, KEY, 用, 倍, d0, d1):
    """按天走。用[q] = 这笔候选要不要；倍[d] = 第 d 天开新仓的风险倍数（0 = 不开）；KEY 小的先买。返回每天净值。"""
    nd = C.shape[0]; N = ED.shape[0]; eq = np.full(nd, np.nan); cash = 起始
    sh = np.zeros(N); plan = np.zeros(N); open_ = np.zeros(N, np.bool_); nopen = 0; lastpx = np.zeros(N)
    order = np.argsort(KEY); first = ED[:, 0]
    # 按第一笔的天分桶
    cnt = np.zeros(nd + 1, np.int64)
    for q in range(N):
        if 用[q] and first[q] >= 0: cnt[first[q] + 1] += 1
    for d in range(nd): cnt[d + 1] += cnt[d]
    buck = np.empty(cnt[nd], np.int64); fill = cnt[:-1].copy()
    for q in order:
        if 用[q] and first[q] >= 0: buck[fill[first[q]]] = q; fill[first[q]] += 1
    act = np.empty(N, np.int64); nact = 0
    for d in range(d0, d1 + 1):
        # 1) 已有的单子：今天的加仓 / 卖出
        a2 = 0
        for u in range(nact):
            q = act[u]
            for e in range(1, 4):
                if ED[q, e] == d:
                    px = EP[q, e]; f = EF[q, e]
                    if f > 0:
                        want = plan[q] * f; cost = want * px * (1 + FEE)
                        if cost > cash: want = cash / (px * (1 + FEE)); cost = cash
                        if want > 0: sh[q] += want; cash -= cost
                    else:
                        s_ = sh[q] if f < -1 else min(sh[q], plan[q] * (-f))
                        cash += s_ * px * (1 - FEE); sh[q] -= s_
                        if f < -1: open_[q] = False
            if open_[q]: act[a2] = q; a2 += 1
        nact = a2; nopen = nact
        # 2) 今天收盘的净值（先按昨天的净值决定新仓多大）
        val = cash
        for u in range(nact):
            q = act[u]; p = C[d, JJ[q]]
            if not np.isnan(p): lastpx[q] = p
            val += sh[q] * lastpx[q]
        eqprev = eq[d - 1] if d > d0 else 起始
        # 3) 新仓（今天第一笔成交的候选）
        if 倍[d] > 0:
            for b in range(cnt[d], cnt[d + 1]):
                if nopen >= 最多: break
                q = buck[b]; px = EP[q, 0]
                if not (RPS[q] > 0): continue
                full = eqprev * 0.01 * 倍[d] / RPS[q]
                if full * px > 单只上限 * eqprev: full = 单只上限 * eqprev / px
                want = full * EF[q, 0]; cost = want * px * (1 + FEE)
                if cost > cash: want = cash / (px * (1 + FEE)); cost = cash
                if want * px < 0.002 * eqprev: continue
                plan[q] = full; sh[q] = want; cash -= cost; open_[q] = True; lastpx[q] = C[d, JJ[q]] if not np.isnan(C[d, JJ[q]]) else px
                act[nact] = q; nact += 1; nopen += 1
                # 同一天就卖出的（极少）在明天处理不到 → 当天处理
                for e in range(1, 4):
                    if ED[q, e] == d and EF[q, e] < 0:
                        cash += sh[q] * EP[q, e] * (1 - FEE); sh[q] = 0.0; open_[q] = False
        val = cash
        a2 = 0
        for u in range(nact):
            q = act[u]
            if open_[q]:
                p = C[d, JJ[q]]
                if not np.isnan(p): lastpx[q] = p
                val += sh[q] * lastpx[q]; act[a2] = q; a2 += 1
        nact = a2
        eq[d] = val
    return eq


def 量(eq, idx, spyC, d0, d1):
    e = eq[d0:d1 + 1]; dt = idx[d0:d1 + 1]; n = len(e); r = e[1:] / e[:-1] - 1
    cagr = (e[-1] / e[0]) ** (252 / n) - 1; pk = np.maximum.accumulate(e); dd = e / pk - 1; mdd = dd.min()
    # 回撤里泡了多久：最长一次从高点到收复（没收复算到最后）的交易日数
    uw = 0; cur = 0
    for x in dd:
        cur = cur + 1 if x < 0 else 0; uw = max(uw, cur)
    shp = r.mean() / r.std() * np.sqrt(252) if r.std() > 0 else np.nan
    熊 = {}
    for nm, a, b in (("2008", "2007-10-09", "2009-03-09"), ("2011", "2011-04-29", "2011-10-03"), ("2015-16", "2015-07-20", "2016-02-11"),
                     ("2018底", "2018-09-20", "2018-12-24"), ("2020", "2020-02-19", "2020-03-23")):
        ia = np.searchsorted(dt, np.datetime64(a)); ib = np.searchsorted(dt, np.datetime64(b))
        if ia < n and ib < n and ib > ia: 熊[nm] = round((e[ib] / e[ia] - 1) * 100, 1)
    return dict(年化pct=round(cagr * 100, 2), 最深回撤pct=round(mdd * 100, 1), 年化除以回撤=round(cagr / -mdd, 2) if mdd < 0 else np.nan,
                回撤里最长泡了几天=int(uw), 夏普=round(float(shp), 2), **{f"熊_{k}_pct": v for k, v in 熊.items()})


def 大盘(数, 版):
    宽, 灯 = 数["宽度"], 数["灯"]; nd = len(宽); 倍 = np.ones(nd)
    if 版 == "无": return 倍
    if 版 == "灯": return np.where(灯 == 2, 0.25, np.where(灯 == 1, 0.5, 1.0))      # 灯() 本来就是「收盘后已知、下一天起生效」，不再错一天
    上, 下 = {"宽度50/30": (.5, .3), "宽度40/25": (.4, .25), "宽度60/40": (.6, .4), "宽度50/30+跟进日": (.5, .3)}[版]
    x = np.where(宽 > 上, 1.0, np.where(宽 >= 下, 0.5, 0.0))
    if 版.endswith("跟进日"):
        s, v = 数["spyC"], 数["spyV"]; 放 = False; 低 = np.inf; 低天 = -1; 守 = np.nan
        for d in range(1, nd):
            if x[d] < 1 and not 放:
                if s[d] < 低: 低, 低天 = s[d], d
                if 低天 >= 0 and d - 低天 >= 3 and s[d] / s[d - 1] - 1 >= 0.0125 and v[d] > v[d - 1]: 放 = True; 守 = 低
            if 放:
                if x[d] >= 1 or s[d] < 守: 放 = False; 低 = np.inf; 低天 = -1
                else: x[d] = 1.0
            if x[d] >= 1 and not 放: 低 = np.inf; 低天 = -1
    return np.r_[1.0, x[:-1]]                                   # 收盘后才知道 → 下一天起生效


def 强弱选(ev, 版):
    if 版 == "无": return np.ones(len(ev), bool)
    if 版.startswith("老前"): return (ev.强_老 <= int(版[2:4]) / 100).to_numpy().copy()
    if 版.startswith("新前"):
        p = int(版[2:4]) / 100; m = (ev.强_新 <= p).to_numpy().copy()
        if 版.endswith("+200线"): m &= ev.上200.to_numpy()
        return m
    raise ValueError(版)


if __name__ == "__main__":
    t0 = time.time(); 全 = []; 随机表 = []; 篮子 = {}
    强弱们 = ["无", "老前10", "老前20", "老前30", "新前10", "新前20", "新前30", "新前20+200线"]; 大盘们 = ["无", "灯", "宽度50/30", "宽度40/25", "宽度60/40", "宽度50/30+跟进日"]
    for 段, (a, b) in (("一", ("2005-01-03", "2014-12-31")), ("二", ("2015-01-02", "2021-12-31"))):
        z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
        idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1
        C = 数["C"]; spy = 数["spyC"]
        bh = 起始 * spy / spy[d0]; 全.append(dict(段=段, 组="买入持有标普", 进法="", 强弱="", 大盘="", 洗盘过滤="", 候选笔数=0, **量(bh, idx, spy, d0, d1)))
        JJ = ev.j.to_numpy(np.int64); KEY = -ev.adv60.fillna(0).to_numpy()
        洗 = ev.正常洗盘.to_numpy(); 线距 = (C[ev.t.to_numpy(), ev.j.to_numpy()] - ev.线.to_numpy()) / ev.A.to_numpy()          # 收盘比起涨线高几个 ATR
        止损在线下 = 1.5 - 线距                                                               # 半半的止损在起涨线下几个 ATR
        for 进法 in ("追", "等回踩", "半半20", "半半50"):
            ED, EF, EP, RPS, ok = 造单(数, ev, 进法)
            for 洗过 in ((False, True) if 进法.startswith("半半") else (False,)):
                base = ok & ((止损在线下 >= 洗) | ~np.isfinite(洗) if 洗过 else True)
                for 强 in 强弱们:
                    用 = base & 强弱选(ev, 强)
                    for 盘 in 大盘们:
                        eq = 账户(C, ED, EF, EP, RPS, JJ, KEY, 用, 大盘(数, 盘), d0, d1)
                        组 = "光突破" if (强 == "无" and 盘 == "无") else ("加强弱" if 盘 == "无" else ("加大盘" if 强 == "无" else "强弱+大盘"))
                        全.append(dict(段=段, 组=组, 进法=进法, 强弱=强, 大盘=盘, 洗盘过滤="是" if 洗过 else "否", 候选笔数=int(用.sum()), **量(eq, idx, spy, d0, d1)))
                        np.save(os.path.join(OUT, f"净值_{段}_{进法}_{强}_{盘.replace('/', '-')}_{'洗' if 洗过 else ''}.npy"), eq.astype("float32"))
                # 随机对照（只在不加洗盘过滤的那一版做）
                if 洗过: continue
                rng = np.random.default_rng(8940); 光 = np.flatnonzero(base); 倍1 = 大盘(数, "无")
                eq0 = 账户(C, ED, EF, EP, RPS, JJ, KEY, base, 倍1, d0, d1); m0 = 量(eq0, idx, spy, d0, d1)
                for 强 in 强弱们[1:]:
                    k_ = int((base & 强弱选(ev, 强)).sum()); xs = []
                    for _ in range(NREP):
                        u = np.zeros(len(ev), bool); u[rng.choice(光, k_, replace=False)] = True
                        m_ = 量(账户(C, ED, EF, EP, RPS, JJ, KEY, u, 倍1, d0, d1), idx, spy, d0, d1); xs.append((m_["年化pct"], m_["夏普"]))
                    xs = np.array(xs); me = [r for r in 全 if r["段"] == 段 and r["进法"] == 进法 and r["强弱"] == 强 and r["大盘"] == "无" and r["洗盘过滤"] == "否"][0]
                    随机表.append(dict(段=段, 进法=进法, 比的是="强弱：随机抽一样多笔", 版=强, 笔数=k_, 我们年化=me["年化pct"], 随机年化中位=round(np.median(xs[:, 0]), 2),
                                    随机年化95=round(np.percentile(xs[:, 0], 95), 2), 年化排第几分位=round((xs[:, 0] < me["年化pct"]).mean() * 100, 1),
                                    我们夏普=me["夏普"], 随机夏普中位=round(np.median(xs[:, 1]), 2), 夏普排第几分位=round((xs[:, 1] < me["夏普"]).mean() * 100, 1)))
                for 盘 in 大盘们[1:]:
                    x0 = 大盘(数, 盘); xs = []
                    for _ in range(NREP):
                        sft = rng.integers(60, d1 - d0 - 60); x = x0.copy(); x[d0:] = np.roll(x0[d0:], sft)
                        m_ = 量(账户(C, ED, EF, EP, RPS, JJ, KEY, base, x, d0, d1), idx, spy, d0, d1); xs.append((m_["最深回撤pct"], m_["年化pct"]))
                    xs = np.array(xs); me = [r for r in 全 if r["段"] == 段 and r["进法"] == 进法 and r["强弱"] == "无" and r["大盘"] == 盘 and r["洗盘过滤"] == "否"][0]
                    随机表.append(dict(段=段, 进法=进法, 比的是="大盘：状态整条随机错开", 版=盘, 我们最深回撤=me["最深回撤pct"], 随机最深回撤中位=round(np.median(xs[:, 0]), 1),
                                    回撤比随机浅的分位=round((xs[:, 0] < me["最深回撤pct"]).mean() * 100, 1), 我们年化=me["年化pct"], 随机年化中位=round(np.median(xs[:, 1]), 2)))
                print(段, 进法, "完", round(time.time() - t0), "秒", flush=True)
                pd.DataFrame(全).to_csv(os.path.join(OUT, "全部组合.csv"), index=False, encoding="utf-8-sig")
                pd.DataFrame(随机表).to_csv(os.path.join(OUT, "随机对照.csv"), index=False, encoding="utf-8-sig")
        # 最强一成一篮子对普通股（每月第一个交易日调，等权，只看价格）
        M = 数["M"]; 强 = 数["强_新"]; mm = pd.PeriodIndex(pd.DatetimeIndex(idx[d0:]), freq="M")
        firsts = [d0 + i for i in range(len(mm)) if i == 0 or mm[i] != mm[i - 1]] + [d1]
        r_top = []; r_all = []; yrs = []
        for u in range(len(firsts) - 1):
            s, e = firsts[u], firsts[u + 1]; c0 = C[s - 1]; c1 = C[e - 1] if e > s else C[s]
            ok_ = M[s - 1] & np.isfinite(c0) & (c0 > 0)
            g = np.where(np.isfinite(c1), c1, np.nan) / c0 - 1
            # 中途没数（退市）的：用最后一个有数的价
            for jx in np.flatnonzero(ok_ & ~np.isfinite(g)):
                col = C[s:e, jx]; v = col[np.isfinite(col)]; g[jx] = (v[-1] / c0[jx] - 1) if len(v) else 0.0
            top = ok_ & (强[s - 1] <= 0.10)
            r_top.append(float(np.nan_to_num(np.nanmean(g[top]))) if top.any() else 0.0); r_all.append(float(np.nan_to_num(np.nanmean(g[ok_]))) if ok_.any() else 0.0); yrs.append(str(idx[s])[:4])
        df = pd.DataFrame(dict(年=yrs, 最强一成=r_top, 全池等权=r_all))
        yr = df.groupby("年").apply(lambda x: pd.Series({"最强一成pct": ((1 + x.最强一成).prod() - 1) * 100, "全池等权pct": ((1 + x.全池等权).prod() - 1) * 100})).round(1)
        yr["超额pct"] = (yr.最强一成pct - yr.全池等权pct).round(1); 篮子[段] = yr.reset_index().to_dict("records")
        n = len(r_top) / 12; 篮子[段 + "_合计"] = dict(最强一成年化pct=round(((np.prod(1 + np.array(r_top))) ** (1 / n) - 1) * 100, 2),
                                                   全池等权年化pct=round(((np.prod(1 + np.array(r_all))) ** (1 / n) - 1) * 100, 2),
                                                   超额为正的年数=int((yr.超额pct > 0).sum()), 年数=len(yr))
    json.dump(篮子, io.open(os.path.join(OUT, "最强一成篮子.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    pd.DataFrame(全).to_csv(os.path.join(OUT, "全部组合.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(随机表).to_csv(os.path.join(OUT, "随机对照.csv"), index=False, encoding="utf-8-sig")
    print("DONE", len(全), "组", round(time.time() - t0), "秒")
