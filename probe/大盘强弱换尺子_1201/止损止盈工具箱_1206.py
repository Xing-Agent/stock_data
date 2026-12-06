# -*- coding: utf-8 -*-
"""《964》工具箱第一包：止损和止盈里没试过的，每样放在它自己的适用条件里验（《784》）（丁 · 2026-12-06）

底子：强弱老前 20% + 箱体突破后等回踩 + 结构止损（成交那天最低 − 0.5 ATR，收盘后挂）+ 1.5R 平半挪成本 + 最多 120 天。补全池子含退市。
每次只换一样（换止损、或换止盈），其他不动。11 样，各三档：
  止损：S1 固定百分比 6/7/8%；S2 收盘跌破 20/50/100 日线第二天开盘走；S3 吊灯（进场以来最高 − 2.5/3/4 倍 ATR，只上移）；S4 抛物线（加速 0.01/0.02/0.03，上限 0.2）。
  止盈：T1 固定 1.5/2/3 倍风险全平；T2 涨 20/25/30% 全平；T3 进场 15 天内收盘涨过 15/20/25% 就至少拿满 40 天（这期间不平半）；
        T4 跟着前低走（左右各 2/3/5 根确认的低点 − 0.2 ATR，只上移）；T5 形态目标（箱顶 + 0.75/1/1.5 倍箱高）全平；
        T6 斐波那契扩展分批（1.0/1.272、1.272/1.618、1.618/2.0 倍前一段，先平一半再平剩下）；T7 高潮式上涨就卖（进场满 20/40/60 天后，跳空高开 + 进场以来最大单日涨幅 + 最大量 → 第二天开盘全走）。
每样的「适用 / 不适用」（小条件，突破那天收盘就能算）：
  S1 适用 = 稳的、标准的票；不适用 = 妖的（《816》的类别）
  S2、S3 适用 = 沿均线走（过去 60 天收盘在 20 日线上 ≥80%）；不适用 = 来回穿（<60%）
  S4 适用 = 单边走远（过去 60 天涨 ≥30%）；不适用 = 震荡（60 天涨跌在 ±10% 内）
  T1 适用 = 不在大趋势里（60 天里在 20 日线上 <60%）；不适用 = 大趋势（≥80%）
  T2 适用 = 一般强（强弱排 5%~20%）；不适用 = 最强龙头（前 5%）
  T3 适用 = 最强龙头（前 5%）且标普在 200 日线上；不适用 = 标普在 200 日线下
  T4 适用 = 台阶式上涨（60 天里在 20 日线上 ≥70%，且最近 10 天没直线拉升）；不适用 = 直线拉升（10 天涨了 ≥4 倍 ATR）
  T5 书上没给适用条件，只报总的和标普 200 日线上 / 下
  T6 适用 = 创新高（离一年最高 2% 以内，头上没前高）；不适用 = 头上有前高
  T7 适用 = 涨了很久的龙头（强弱前 5%）；不适用 = 刚启动的（强弱 10%~20%）
大条件统一用「标普在 200 日线上 / 下」。
随机对照：把这样工具只用在「和适用那批一样多的随机单子」上，跑 200 次账户，看「只用在适用那批」排第几分位。
用法：python3 止损止盈工具箱_1206.py
"""
import os, sys, importlib
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out13"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); A1 = importlib.import_module("账户_1201"); B = importlib.import_module("出场进账户_1201"); Z = importlib.import_module("中间档和ABC_1203")
rng = np.random.default_rng(964)


@njit(cache=True)
def 出场通用(O, H, L, C, V, ATR, MA, j, k, E, S, 止式, 止参, 出式, 出参, x1, x2, ed, ef, ep):
    n = C.shape[0]; R = E - S; ed[0] = k; ef[0] = 1.0; ep[0] = E; m = 1; last = k
    st = S
    if 止式 == 1: st = E * (1 - 止参); R = E - st
    if 止式 == 2: st = -1.0
    tgt = E + 1.5 * R; half = False; 走 = False; hh = H[k, j]
    sar = S; sep = H[k, j]; af = 止参
    hold8 = False; maxret = -1.0; maxv = 0.0; t2 = 0.0
    if 出式 == 1: tgt = E + 出参 * R
    if 出式 == 2: tgt = E * (1 + 出参)
    if 出式 == 5: tgt = x1
    if 出式 == 6: tgt = x1; t2 = x2
    天 = 120
    for d in range(k + 1, min(n, k + 天 + 1)):
        if np.isnan(C[d, j]): continue
        last = d
        if 走 and not np.isnan(O[d, j]):
            ed[m] = d; ef[m] = -9.0; ep[m] = O[d, j]; return m + 1
        if L[d, j] <= st:
            px = st if np.isnan(O[d, j]) else min(O[d, j], st); ed[m] = d; ef[m] = -9.0; ep[m] = px; return m + 1
        if 出式 in (1, 2, 5):
            if H[d, j] >= tgt:
                px = tgt if np.isnan(O[d, j]) else max(O[d, j], tgt); ed[m] = d; ef[m] = -9.0; ep[m] = px; return m + 1
        elif 出式 == 6:
            if (not half) and H[d, j] >= tgt:
                px = tgt if np.isnan(O[d, j]) else max(O[d, j], tgt); ed[m] = d; ef[m] = -0.5; ep[m] = px; m += 1; half = True
                if E > st: st = E
            if half and H[d, j] >= t2:
                px = t2 if np.isnan(O[d, j]) else max(O[d, j], t2); ed[m] = d; ef[m] = -9.0; ep[m] = px; return m + 1
        else:
            if (not half) and (not hold8 or d >= k + 40) and H[d, j] >= tgt:
                px = tgt if np.isnan(O[d, j]) else max(O[d, j], tgt); ed[m] = d; ef[m] = -0.5; ep[m] = px; m += 1; half = True
                if E > st: st = E
        # 收盘以后更新（第二天起作用）
        if H[d, j] > hh: hh = H[d, j]
        a = ATR[d, j]
        if 止式 == 2 and not np.isnan(MA[d, j]) and C[d, j] < MA[d, j]: 走 = True
        if 止式 == 3 and not np.isnan(a):
            c = hh - 止参 * a
            if c > st: st = c
        if 止式 == 4:
            lo = L[d, j]
            if d - 1 > k and L[d - 1, j] < lo: lo = L[d - 1, j]
            sar = sar + af * (sep - sar)
            if sar > lo: sar = lo
            if H[d, j] > sep: sep = H[d, j]; af = min(af + 止参, 0.2)
            if sar > st: st = sar
        if 出式 == 3 and (not hold8) and d <= k + 15 and C[d, j] >= E * (1 + 出参): hold8 = True
        if 出式 == 4 and not np.isnan(a):
            w = int(出参); i = d - w
            if i >= k:
                x = L[i, j]; okk = not np.isnan(x)
                for u in range(1, w + 1):
                    if i - u < 0 or not (L[i - u, j] > x and L[i + u, j] > x): okk = False; break
                if okk:
                    c = x - 0.2 * a
                    if c > st: st = c
        if 出式 == 7:
            r = C[d, j] / C[d - 1, j] - 1 if C[d - 1, j] > 0 else 0.0
            vv = V[d, j] if not np.isnan(V[d, j]) else 0.0
            newr = r > maxret; newv = vv > maxv
            if d >= k + 出参 and newr and newv and O[d, j] > H[d - 1, j]: 走 = True
            if newr: maxret = r
            if newv: maxv = vv
    ed[m] = last; ef[m] = -9.0; ep[m] = C[last, j]; return m + 1


工具们 = [  # 名字, 止式, 出式, 三档参数, 档名
    ("S1 固定百分比止损", 1, 0, (0.06, 0.07, 0.08), ("6%", "7%", "8%")),
    ("S2 收盘跌破均线就走", 2, 0, (20, 50, 100), ("20日线", "50日线", "100日线")),
    ("S3 吊灯止损", 3, 0, (2.5, 3.0, 4.0), ("2.5ATR", "3ATR", "4ATR")),
    ("S4 抛物线止损", 4, 0, (0.01, 0.02, 0.03), ("0.01", "0.02", "0.03")),
    ("T1 固定盈亏比全平", 0, 1, (1.5, 2.0, 3.0), ("1.5R", "2R", "3R")),
    ("T2 涨两成就卖", 0, 2, (0.20, 0.25, 0.30), ("20%", "25%", "30%")),
    ("T3 三周涨两成就拿满八周", 0, 3, (0.15, 0.20, 0.25), ("15%", "20%", "25%")),
    ("T4 跟着前低走", 0, 4, (2, 3, 5), ("左右2根", "左右3根", "左右5根")),
    ("T5 形态量出来的目标", 0, 5, (0.75, 1.0, 1.5), ("0.75倍箱高", "1倍", "1.5倍")),
    ("T6 斐波那契扩展分批", 0, 6, ((1.0, 1.272), (1.272, 1.618), (1.618, 2.0)), ("1.0/1.272", "1.272/1.618", "1.618/2.0")),
    ("T7 高潮式上涨就卖", 0, 7, (20, 40, 60), ("满20天后", "满40天后", "满60天后")),
]


def 造单(数, ev, MAs, 止式, 止参, 出式, 出参):
    O, H, L, C, V, ATR = 数["O"], 数["H"], 数["L"], 数["C"], 数["V"], 数["ATR"]; nd = C.shape[0]; nE = len(ev)
    ED = np.full((nE, 4), -1, np.int64); EF = np.zeros((nE, 4)); EP = np.zeros((nE, 4)); RPS = np.full(nE, np.nan); A0 = np.full(nE, np.nan); ok = np.zeros(nE, bool)
    MA = MAs.get(止参 if 止式 == 2 else 50)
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
        x1 = x2 = 0.0; p = 出参
        if 出式 == 5:
            箱低 = np.nanmin(L[max(0, t - 20):t, j]); x1 = r.线 + 出参 * (r.线 - 箱低)
        if 出式 == 6:
            lo = np.nanmin(L[max(0, t - 60):t, j]); hi = np.nanmax(H[max(0, t - 60):t + 1, j]); x1 = lo + 出参[0] * (hi - lo); x2 = lo + 出参[1] * (hi - lo); p = 0.0
        ed = np.full(4, -1, np.int64); ef = np.zeros(4); ep = np.zeros(4)
        出场通用(O, H, L, C, V, ATR, MA, j, k, E, S, 止式, float(止参) if 止式 else 0.0, 出式, float(p), x1, x2, ed, ef, ep)
        ED[q], EF[q], EP[q], RPS[q], ok[q] = ed, ef, ep, E - S, True; A0[q] = ATR[max(k - 1, 0), j]
    return ED, EF, EP, RPS, A0, ok


if __name__ == "__main__":
    acc = []; one = []; 随 = []
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(HERE, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
        数["V"] = np.load(os.path.join(HERE, f"量_{段}.npz"))["V"].astype(float)
        idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(HERE, f"突破_{段}.parquet")).reset_index(drop=True); nE = len(ev)
        cd = pd.read_parquet(os.path.join(HERE, f"条件_{段}.parquet")).reset_index(drop=True)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; C = 数["C"]; yrs = (d1 - d0 + 1) / 252; 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        Cs = pd.DataFrame(C); MAs = {n: Cs.rolling(n, min_periods=n).mean().to_numpy() for n in (20, 50, 100)}; del Cs
        JJ = ev.j.to_numpy(np.int64); t = ev.t.to_numpy(); f952 = (ev.收盘 >= 10).to_numpy() & (ev.adv20 >= 2e7).to_numpy()
        K950 = -ev.adv60.fillna(0).to_numpy(); K952 = ev.强_新.fillna(1.0).to_numpy(); 强值 = ev.强_老.to_numpy(); 强 = 强值 <= 0.2
        # 小条件（突破那天收盘就知道）
        上20 = (C > MAs[20]).astype(float); 上20[np.isnan(MAs[20])] = np.nan; 上20_60 = pd.DataFrame(上20).rolling(60, min_periods=40).mean().to_numpy()[t, JJ]
        ret60 = C[t, JJ] / C[np.maximum(t - 60, 0), JJ] - 1; 拉 = (C[t, JJ] - C[np.maximum(t - 10, 0), JJ]) / 数["ATR"][t, JJ]
        H252 = pd.DataFrame(数["H"]).rolling(252, min_periods=200).max().to_numpy()[t, JJ]; 新高 = C[t, JJ] >= 0.98 * H252
        类 = cd.类别.to_numpy(); 标上 = (cd.标普200 == "标普在200日线上").to_numpy(); 标下 = (cd.标普200 == "标普在200日线下").to_numpy()
        条件 = {
            "S1 固定百分比止损": (np.isin(类, ["稳的", "标准的"]), 类 == "妖的"),
            "S2 收盘跌破均线就走": (上20_60 >= 0.8, 上20_60 < 0.6), "S3 吊灯止损": (上20_60 >= 0.8, 上20_60 < 0.6),
            "S4 抛物线止损": (ret60 >= 0.30, np.abs(ret60) < 0.10),
            "T1 固定盈亏比全平": (上20_60 < 0.6, 上20_60 >= 0.8),
            "T2 涨两成就卖": ((强值 > 0.05) & (强值 <= 0.2), 强值 <= 0.05),
            "T3 三周涨两成就拿满八周": ((强值 <= 0.05) & 标上, 标下),
            "T4 跟着前低走": ((上20_60 >= 0.7) & (拉 < 4), 拉 >= 4),
            "T5 形态量出来的目标": (标上, 标下),
            "T6 斐波那契扩展分批": (新高, ~新高),
            "T7 高潮式上涨就卖": (强值 <= 0.05, (强值 > 0.10) & (强值 <= 0.2)),
        }
        底 = 造单(数, ev, MAs, 0, 0, 0, 0.0); R0, P0, D0 = B.单笔(*底[:4], 底[5] & 强)

        def 账(组, 单, 用, 记=True):
            out = {}
            for 套名, 套, f, K in (("950不偷看", 2, np.ones(nE, bool), K950), ("952", 1, f952, K952)):
                ED, EF, EP, RPS, A0, ok = 单
                eq, npos, inv, ntr = Z.账户全(C, ED, EF, EP, RPS, A0, JJ, K, ok & 用 & f, np.ones(nE), 数["tb3"], d0, d1, 套, 0.0005, 1e9)
                m = A1.量(eq, idx, None, d0, d1); out[套名] = m
                if 记:
                    acc.append(dict(段=段名, 账户=套名, 组=组, **m, 年化除回撤=round(m["年化pct"] / -m["最深回撤pct"], 2) if m["最深回撤pct"] < 0 else np.nan,
                                    平均拿几只=round(float(npos[d0:d1 + 1].mean()), 1), 一年做几笔=round(ntr / yrs, 1)))
            return out

        def 混(单A, 单B, m):
            """m 为 True 的事件用 单B（换了工具的），其余用 单A（底子）。"""
            return tuple(np.where(m[:, None], b, a) if a.ndim == 2 else np.where(m, b, a) for a, b in zip(单A, 单B))

        base = 账("底子", 底, 强); one.append(dict(段=段名, 工具="底子", 档="", 条件="全部", **Z.统计(P0[底[5] & 强], R0[底[5] & 强], D0[底[5] & 强])))
        for 名, 止式, 出式, 参们, 档名们 in 工具们:
            适, 不适 = 条件[名]; 适 = 适 & 强; 不适 = 不适 & 强
            for p, 档 in zip(参们, 档名们):
                单 = 造单(数, ev, MAs, 止式, p if 止式 else 0, 出式, p if 出式 else 0.0)
                R, P, D = B.单笔(*单[:4], 单[5] & 强); dP = P - P0
                for 条名, m in (("全部", 强), ("适用", 适), ("不适用", 不适), ("标普在200日线上", 强 & 标上), ("标普在200日线下", 强 & 标下), ("标普上且适用", 适 & 标上)):
                    mm = m & 单[5]
                    one.append(dict(段=段名, 工具=名, 档=档, 条件=条名, **Z.统计(P[mm], R[mm], D[mm]), 底子每笔pct=round(float(np.nanmean(P0[mm])), 2) if mm.sum() else np.nan,
                                    换了比不换多pct=round(float(np.nanmean(dP[mm])), 3) if mm.sum() else np.nan))
                全 = 账(f"{名}|{档}|全部都换", 单, 强)
                只适 = 账(f"{名}|{档}|只换适用的", 混(底, 单, 适), 强)
                只不适 = 账(f"{名}|{档}|只换不适用的", 混(底, 单, 不适), 强)
                if 档 == 档名们[1]:
                    for 套名 in ("950不偷看", "952"):
                        xs = []
                        f = np.ones(nE, bool) if 套名 == "950不偷看" else f952; pool = np.flatnonzero(底[5] & 强 & f); na = int((适 & 底[5] & f).sum())
                        for _ in range(200):
                            rm = np.zeros(nE, bool); rm[rng.choice(pool, na, replace=False)] = True
                            xs.append(账("", 混(底, 单, rm), 强, 记=False)[套名]["年化pct"])
                        xs = np.array(xs); real = 只适[套名]["年化pct"]
                        随.append(dict(段=段名, 账户=套名, 工具=名, 档=档, 适用几笔=na, 底子年化=base[套名]["年化pct"], 只换适用的年化=real, 只换不适用的年化=只不适[套名]["年化pct"],
                                       全部都换年化=全[套名]["年化pct"], 随机换同样多中位=round(float(np.median(xs)), 2), 随机95分位=round(float(np.percentile(xs, 95)), 2),
                                       随机99分位=round(float(np.percentile(xs, 99)), 2), 排第几分位=round(float((xs < real).mean() * 100), 1)))
            print(段, 名, flush=True)
            pd.DataFrame(acc).to_csv(os.path.join(OUT, "账户.csv"), index=False, encoding="utf-8-sig")
            pd.DataFrame(one).to_csv(os.path.join(OUT, "单笔.csv"), index=False, encoding="utf-8-sig")
            pd.DataFrame(随).to_csv(os.path.join(OUT, "随机对照.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
