# -*- coding: utf-8 -*-
"""《963》做多四样（《822》2.1~2.5、《823》第三节）（丁 · 2026-12-06）

底子 = 老规矩：强弱老前 20%（126 天剔 5 天）+ 箱体突破后等回踩 + 1.5R 平半挪成本 + 最多 120 天。补全池子含退市。
四样每样单独加在底子上，再全加：
  1. 离 52 周新高：突破那天收盘 ≥ 过去 252 天最高价的 80% / 85% / 90%（突破那天收盘就知道，挂单前就筛）。
  2. 第 120 天豁免：第 120 根收盘，如果浮盈 ≥ 2.5 / 3.0 / 4.0 倍风险且收盘在 20 / 50 / 100 日线上，就不强平，拿到某天收盘跌破那条线、第二天开盘全走（保本止损照旧）。
  3. 没保本的风险合计上限：还没平半的每只记 1%，平半挪成本的记 0；合计到 5% / 6% / 8% 就先不开新仓。
  4. 试探模式：标普收盘跌破 200 日线（从上往下穿的那天）或账户从最高点回撤超过 6% / 8% / 10%（从没超到超的那天）→ 每笔风险 0.5%；
     试探期间连着 1 / 2 / 3 笔做到 1.5R（平半那一下）就恢复 1%；中间有一笔没到 1.5R 就被止损，连续数清零。
账户两套：950 不偷看（1% ÷ 0.8 倍前一天 ATR，单只 ≤20%）、952（≥10 美元、日成交额 ≥2,000 万，1% ÷ 1.5 倍前一天 ATR，单只 ≤10%，空钱算利息）。最多 10 只，进出各 5bp。
随机对照：会少做单子的（1、3）和随机少做同样多的比；改仓位的（4）和随机挑同样多的单子减半比；改出场的（2）和底子比逐笔差。各 300 次。
用法：python3 做多四样_1206.py
"""
import os, sys, importlib
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out12"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); A1 = importlib.import_module("账户_1201"); B = importlib.import_module("出场进账户_1201"); G = importlib.import_module("出场Gemini_1202")
Z = importlib.import_module("中间档和ABC_1203")
起始 = 1_000_000.0; rng = np.random.default_rng(963)


@njit(cache=True)
def 出场豁免(O, H, L, C, MA, j, k, E, S, actR, ed, ef, ep):
    n = C.shape[0]; R = E - S; ed[0] = k; ef[0] = 1.0; ep[0] = E; m = 1; tgt = E + 1.5 * R; st = S; half = False; last = k; cnt = 0
    for d in range(k + 1, min(n, k + 121)):
        if np.isnan(C[d, j]): continue
        last = d
        if L[d, j] <= st:
            px = st if np.isnan(O[d, j]) else min(O[d, j], st); ed[m] = d; ef[m] = -9.0; ep[m] = px; return m + 1
        if (not half) and H[d, j] >= tgt:
            px = tgt if np.isnan(O[d, j]) else max(O[d, j], tgt); ed[m] = d; ef[m] = -0.5; ep[m] = px; m += 1; half = True; st = E
    if actR > 0 and last >= k + 120 and not np.isnan(MA[last, j]) and C[last, j] > MA[last, j] and C[last, j] >= E + actR * R:
        走 = False
        for d in range(last + 1, n):
            if np.isnan(C[d, j]): continue
            if 走 and not np.isnan(O[d, j]):
                ed[m] = d; ef[m] = -9.0; ep[m] = O[d, j]; return m + 1
            if L[d, j] <= st:
                px = st if np.isnan(O[d, j]) else min(O[d, j], st); ed[m] = d; ef[m] = -9.0; ep[m] = px; return m + 1
            last = d
            if not np.isnan(MA[d, j]) and C[d, j] < MA[d, j]: 走 = True
    ed[m] = last; ef[m] = -9.0; ep[m] = C[last, j]; return m + 1


@njit(cache=True)
def 账户四样(C, ED, EF, EP, RPS, A0, JJ, KEY, 用, M, tb, d0, d1, 套, fee, 风险顶, spy下, dd线, 恢复笔, 试探开):
    """套 2 = 950 不偷看；套 1 = 952。风险顶：没平半的每只记 1%×M，合计不超过；试探开：试探模式（见文件头）。"""
    nd = C.shape[0]; N = ED.shape[0]; eq = np.full(nd, np.nan); npos = np.zeros(nd); inv = np.zeros(nd); cash = 起始; ntr = 0; ntrial = 0
    sh = np.zeros(N); plan = np.zeros(N); open_ = np.zeros(N, np.bool_); lastpx = np.zeros(N); rk = np.zeros(N); half = np.zeros(N, np.bool_); intrial = np.zeros(N, np.bool_)
    order = np.argsort(KEY); first = ED[:, 0]; cnt = np.zeros(nd + 1, np.int64)
    for q in range(N):
        if 用[q] and first[q] >= 0: cnt[first[q] + 1] += 1
    for d in range(nd): cnt[d + 1] += cnt[d]
    buck = np.empty(cnt[nd], np.int64); fill = cnt[:-1].copy()
    for q in order:
        if 用[q] and first[q] >= 0: buck[fill[first[q]]] = q; fill[first[q]] += 1
    act = np.empty(N, np.int64); nact = 0; peak = 起始; trial = False; 连 = 0; dd_was = False; 试探天 = 0
    for d in range(d0, d1 + 1):
        if 套 == 1 and d > d0: cash *= (1 + tb[d - 1] / 252.0)
        a2 = 0
        for u in range(nact):
            q = act[u]
            for e in range(1, 4):
                if ED[q, e] == d:
                    px = EP[q, e]; f = EF[q, e]; s_ = sh[q] if f < -1 else min(sh[q], plan[q] * (-f))
                    cash += s_ * px * (1 - fee); sh[q] -= s_; rk[q] = 0.0
                    if f > -1 and not half[q]:
                        half[q] = True
                        if trial and intrial[q]: 连 += 1
                    if f < -1:
                        open_[q] = False
                        if trial and intrial[q] and not half[q]: 连 = 0
            if open_[q]: act[a2] = q; a2 += 1
        nact = a2
        if trial and 连 >= 恢复笔: trial = False; 连 = 0
        eqprev = eq[d - 1] if d > d0 else 起始
        if eqprev > peak: peak = eqprev
        if 试探开:
            ddnow = eqprev / peak - 1 < -dd线
            if (spy下[d] and d > 0 and not spy下[d - 1]) or (ddnow and not dd_was):
                if not trial: trial = True; 连 = 0
            dd_was = ddnow
        if trial: 试探天 += 1
        tot = 0.0
        for u in range(nact): tot += rk[act[u]]
        for b in range(cnt[d], cnt[d + 1]):
            if nact >= 10: break
            q = buck[b]; px = EP[q, 0]; mm = M[q] * (0.5 if trial else 1.0); r1 = 0.01 * mm
            if 套 == 2:
                if not (A0[q] > 0): continue
                full = eqprev * r1 / (0.8 * A0[q])
                if full * px > 0.20 * eqprev: full = 0.20 * eqprev / px
            else:
                if not (A0[q] > 0): continue
                full = min(0.10 * eqprev / px, r1 * eqprev / (1.5 * A0[q]))
            cost = full * px * (1 + fee)
            if cost > cash: full = cash / (px * (1 + fee)); cost = cash
            if full * px < 0.002 * eqprev: continue
            if tot + r1 > 风险顶 + 1e-12: continue
            plan[q] = full; sh[q] = full; cash -= cost; open_[q] = True; ntr += 1; rk[q] = r1; tot += r1; intrial[q] = trial
            if trial: ntrial += 1
            lastpx[q] = C[d, JJ[q]] if not np.isnan(C[d, JJ[q]]) else px; act[nact] = q; nact += 1
            for e in range(1, 4):
                if ED[q, e] == d and EF[q, e] < 0: cash += sh[q] * EP[q, e] * (1 - fee); sh[q] = 0.0; open_[q] = False; rk[q] = 0.0
        val = cash; iv = 0.0; a2 = 0
        for u in range(nact):
            q = act[u]
            if open_[q]:
                p = C[d, JJ[q]]
                if not np.isnan(p): lastpx[q] = p
                iv += sh[q] * lastpx[q]; act[a2] = q; a2 += 1
        nact = a2; val += iv; eq[d] = val; npos[d] = nact; inv[d] = iv / val if val > 0 else 0.0
    return eq, npos, inv, ntr, ntrial, 试探天


def 造单(数, ev, MA, actR):
    O, H, L, C, ATR = 数["O"], 数["H"], 数["L"], 数["C"], 数["ATR"]; nd = C.shape[0]; nE = len(ev)
    ED = np.full((nE, 4), -1, np.int64); EF = np.zeros((nE, 4)); EP = np.zeros((nE, 4)); RPS = np.full(nE, np.nan); A0 = np.full(nE, np.nan); ok = np.zeros(nE, bool)
    for q, r in enumerate(ev.itertuples()):
        j, t = int(r.j), int(r.t); lim = -1.0
        if np.isfinite(r.合占比) and r.合占比 >= 1 / 3 and np.isfinite(r.合深度): lim = r.线 - r.合深度 * r.A
        if lim < 0: k, E = t, C[t, j]
        else:
            k = -1
            for d in range(t + 1, min(nd, t + 21)):
                if np.isfinite(L[d, j]) and L[d, j] <= lim: k = d; E = lim if np.isnan(O[d, j]) else min(O[d, j], lim); break
            if k < 0: continue
        S = L[k, j] - 0.5 * ATR[k, j]
        if not (E - S > 0) or not np.isfinite(S): continue
        ed = np.full(4, -1, np.int64); ef = np.zeros(4); ep = np.zeros(4)
        出场豁免(O, H, L, C, MA, j, k, E, S, actR, ed, ef, ep)
        ED[q], EF[q], EP[q], RPS[q], ok[q] = ed, ef, ep, E - S, True; A0[q] = ATR[max(k - 1, 0), j]
    return ED, EF, EP, RPS, A0, ok


if __name__ == "__main__":
    acc = []; one = []; 随 = []
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
        idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True); nE = len(ev)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; C = 数["C"]; yrs = (d1 - d0 + 1) / 252; 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        Cs = pd.DataFrame(C); MAs = {n: Cs.rolling(n, min_periods=n).mean().to_numpy() for n in (20, 50, 100)}; del Cs
        JJ = ev.j.to_numpy(np.int64); f952 = (ev.收盘 >= 10).to_numpy() & (ev.adv20 >= 2e7).to_numpy()
        K950 = -ev.adv60.fillna(0).to_numpy(); K952 = ev.强_新.fillna(1.0).to_numpy(); 强 = (ev.强_老 <= 0.2).to_numpy()
        t = ev.t.to_numpy(); H252 = pd.DataFrame(数["H"]).rolling(252, min_periods=200).max().to_numpy(); 离 = C[t, JJ] / H252[t, JJ]
        spy = pd.read_csv(os.path.join(os.path.dirname(os.path.dirname(HERE)), "market_ext_1105/指数ETF长历史_1120/SPY_日线.csv"), parse_dates=["date"]).set_index("date")["adjusted_close"]
        spy = spy.reindex(pd.to_datetime(数["idx"])).ffill(); s200 = spy.rolling(200).mean(); spy下 = np.r_[False, (spy < s200).to_numpy()[:-1]]   # 前一天收盘
        一 = np.ones(nE)
        底 = 造单(数, ev, MAs[50], 0.0)

        def 账(组, 单, 用, 顶=1e9, 试=(False, 0.08, 2), M=None, 记=True):
            ED, EF, EP, RPS, A0, ok = 单; out = {}
            for 套名, 套, f, K in (("950不偷看", 2, np.ones(nE, bool), K950), ("952", 1, f952, K952)):
                eq, npos, inv, ntr, ntrial, tday = 账户四样(C, ED, EF, EP, RPS, A0, JJ, K, ok & 用 & f, 一 if M is None else M, 数["tb3"], d0, d1, 套, 0.0005, 顶, spy下, 试[1], 试[2], 试[0])
                m = A1.量(eq, idx, None, d0, d1); out[套名] = (m, ntr, ntrial)
                if 记:
                    acc.append(dict(段=段名, 账户=套名, 组=组, 候选笔数=int((ok & 用 & f).sum()), **m,
                                    年化除回撤=round(m["年化pct"] / -m["最深回撤pct"], 2) if m["最深回撤pct"] < 0 else np.nan,
                                    平均拿几只=round(float(npos[d0:d1 + 1].mean()), 1), 资金用了pct=round(float(inv[d0:d1 + 1].mean()) * 100, 1), 一年做几笔=round(ntr / yrs, 1),
                                    试探模式下做了几笔=int(ntrial), 试探模式天数占比pct=round(tday / (d1 - d0 + 1) * 100, 1)))
            return out

        def 笔(组, 单, 用):
            ED, EF, EP, RPS, A0, ok = 单; R, P, D = B.单笔(ED, EF, EP, RPS, ok & 用); m = ok & 用
            one.append(dict(段=段名, 组=组, **Z.统计(P[m], R[m], D[m]))); return P

        def 随机(组, 实际, 单, 用, 少做=None, 减半=None):
            for 套名 in ("950不偷看", "952"):
                xs = []; dds = []
                f = np.ones(nE, bool) if 套名 == "950不偷看" else f952; pool = np.flatnonzero(单[5] & 用 & f)
                for _ in range(300):
                    u = 用.copy(); Mx = 一.copy()
                    if 少做 is not None:
                        drop = rng.choice(pool, int(少做[套名]), replace=False); u[drop] = False
                    if 减半 is not None:
                        Mx[rng.choice(pool, int(减半[套名]), replace=False)] = 0.5
                    o = 账(组, 单, u, M=Mx, 记=False)[套名][0]; xs.append(o["年化pct"]); dds.append(o["最深回撤pct"])
                xs = np.array(xs); real = 实际[套名][0]
                随.append(dict(段=段名, 账户=套名, 组=组, 实际年化=real["年化pct"], 实际回撤=real["最深回撤pct"], 随机年化中位=round(float(np.median(xs)), 2),
                               随机95分位=round(float(np.percentile(xs, 95)), 2), 随机99分位=round(float(np.percentile(xs, 99)), 2),
                               排第几分位=round(float((xs < real["年化pct"]).mean() * 100), 1), 随机回撤中位=round(float(np.median(dds)), 1)))

        base = 账("底子（强弱前20%+等回踩+老规矩）", 底, 强); P底 = 笔("底子（强弱前20%+等回踩+老规矩）", 底, 强)
        # 1 离 52 周新高
        for x in (0.80, 0.85, 0.90):
            u = 强 & (离 >= x); o = 账(f"①离52周新高≥{int(x*100)}%", 底, u); 笔(f"①离52周新高≥{int(x*100)}%", 底, u)
            if x == 0.85:
                少 = {s: int((底[5] & 强 & (f952 if s == "952" else True)).sum() - (底[5] & u & (f952 if s == "952" else True)).sum()) for s in ("950不偷看", "952")}
                随机("①离52周新高≥85%", o, 底, 强, 少做=少)
        # 2 第 120 天豁免
        for actR in (2.5, 3.0, 4.0):
            for n in (20, 50, 100):
                单 = 造单(数, ev, MAs[n], actR); 组 = f"②第120天豁免：浮盈≥{actR}R且在{n}日线上"
                账(组, 单, 强); P = 笔(组, 单, 强)
                ED = 单[0]; 豁 = (单[5] & 强 & (ED.max(axis=1) - ED[:, 0] > 120)).sum()
                one[-1]["被豁免几笔"] = int(豁); d_ = P - P底; one[-1]["逐笔比底子多pct"] = round(float(np.nanmean(d_)), 3)
        # 3 没保本风险合计上限
        for 顶 in (0.05, 0.06, 0.08):
            o = 账(f"③没保本风险合计≤{int(顶*100)}%", 底, 强, 顶=顶)
            if 顶 == 0.06:
                少 = {s: max(0, base[s][1] - o[s][1]) for s in ("950不偷看", "952")}
                随机("③没保本风险合计≤6%", o, 底, 强, 少做=少)
        # 4 试探模式
        for dd in (0.06, 0.08, 0.10):
            for nn in (1, 2, 3):
                o = 账(f"④试探模式：回撤{int(dd*100)}%、连{nn}笔恢复", 底, 强, 试=(True, dd, nn))
                if dd == 0.08 and nn == 2:
                    半 = {s: o[s][2] for s in ("950不偷看", "952")}
                    随机("④试探模式：回撤8%、连2笔恢复", o, 底, 强, 减半=半)
        # 全加（默认档）+ 全加里去掉一样
        u85 = 强 & (离 >= 0.85); 豁单 = 造单(数, ev, MAs[50], 3.0)
        账("全加（85%、3R/50日线、6%、回撤8%连2笔）", 豁单, u85, 顶=0.06, 试=(True, 0.08, 2)); 笔("全加（85%、3R/50日线、6%、回撤8%连2笔）", 豁单, u85)
        账("全加去掉①", 豁单, 强, 顶=0.06, 试=(True, 0.08, 2)); 账("全加去掉②", 底, u85, 顶=0.06, 试=(True, 0.08, 2))
        账("全加去掉③", 豁单, u85, 试=(True, 0.08, 2)); 账("全加去掉④", 豁单, u85, 顶=0.06)
        print(段, "done", flush=True)
        pd.DataFrame(acc).to_csv(os.path.join(OUT, "账户.csv"), index=False, encoding="utf-8-sig")
        pd.DataFrame(one).to_csv(os.path.join(OUT, "单笔.csv"), index=False, encoding="utf-8-sig")
        pd.DataFrame(随).to_csv(os.path.join(OUT, "随机对照.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
