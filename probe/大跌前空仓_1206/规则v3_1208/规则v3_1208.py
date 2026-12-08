# -*- coding: utf-8 -*-
"""规则 v3（《797》末尾「12-07 补：规则 v3」，照 Lin 的四步）回测，和 v1、v2 并排（跑批-3 · 2026-12-08）
任务板：12-07 14:55（三版并排）、12-07 21:45 ①（顶横多久加 20 周；加一种进法「破了以后 N 天最高价都没站回颈线」）、12-08 13:15 ④（加 Gemini 两条前提再跑）。

四步，每一步都只用当天收盘以前的数：
 ① 有没有顶：往回看 189 个交易日（9 个月）的最高收盘 P（阶段高点；要右边 5 天走完、确认是个摆动高点才算）。
    摸高 = 确认了的摆动高点（左右各 5 天里收盘最高），收盘在 P 的 X% 以内；相邻两次之间收盘回落 ≥ K×ATR20，不够的并成一次（留高的）。
    摸高 ≥ N 次，且第一次摸高到今天 ≥ T 周 → 有顶。N 跑 2/3/4，X 跑 2%/3%/5%，K 跑 2/3/4，T 跑 4/8/12/20 周。中心档 N=3、X=3%、K=3、T=8 周。
 ② 颈线：第一次到最后一次摸高之间的最低收盘（水平线）。
 ③ 哪一刻算破（前一天还在颈线上，今天收盘跌破 = 「跌破那天」）：
    A0 收盘破就算；A1 收盘破 1%（5 天内）；A2 连着 2 天收在下面；
    B 等反抽不过：跌破后 W 天内，收盘反抽到离颈线 band 以内、没站回，之后收盘再创跌破以来新低（W 5/10/20，band 0.5%/1%/2%，中心 10 天、1%）；
    C（Gemini《833》）：跌破后 n 天最高价都没站回颈线（只有收盘价的用收盘），第 n 天收盘算（n 跑 2/3/4）。
 ④ 回来：甲 二次确认——创了新低以后反弹，再回落时收盘没破前低（确认了的摆动低点，左右各 3 天），然后收盘站上两次低点之间的最高收盘；
          乙 V 回——收盘站回 20 日线且量 > 20 日均量（纳指综合没有量，只看站回 20 日线）；要先在 20 日线下面待过。
 前提（Gemini《837》，12-08 13:15 ①，待核）：阶段高点 P 离过去 252 天最高收盘不超过 3%；高点那天 200 日线比 20 天前不低于 −0.5%，且高点前 60 天至少 2/3 收在 200 日线上方。不过前提的顶不算。
 动作：③ 成立那天收盘 → 下一个交易日开盘降到空仓（另报只降一半）；④ 成立那天收盘 → 下一个交易日开盘回满仓。纳指综合只有收盘价，动手都改成下一个交易日收盘。
 空仓拿国库券利息（2004 年前 TB3MS，之后 DTB3），进出各 5 个基点。
数据：SPY、QQQ（2003-09 起，有开高低收量）；纳指综合（FRED，只有收盘价，用 1984 起，报 1987–2004 和 2005–2021）。美股只读到 2021-12-31。
用法：python3 规则v3_1208.py
"""
import os, sys, importlib, gzip, json, itertools
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(UP))
sys.path.insert(0, UP); 试 = importlib.import_module("指数上试_1206"); 案 = importlib.import_module("案卷_1206")
sys.path.insert(0, os.path.join(UP, "往前到1987_1207")); 往 = importlib.import_module("往前到1987_1207")
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)


def 准备(D, 有开盘):
    C = D.C.values.astype(float); n = len(C)
    if 有开盘:
        pc = np.r_[np.nan, C[:-1]]; TR = np.fmax(D.H.values - D.L.values, np.fmax(np.abs(D.H.values - pc), np.abs(D.L.values - pc)))
    else:
        TR = np.r_[np.nan, np.abs(np.diff(C))]
    A20 = pd.Series(TR).rolling(20, min_periods=20).mean().values
    MA20 = pd.Series(C).rolling(20).mean().values; MA200 = pd.Series(C).rolling(200).mean().values
    V = D.V.values.astype(float) if 有开盘 else None; V20 = pd.Series(V).rolling(20).mean().values if 有开盘 else None
    swH = np.zeros(n, bool); swL3 = np.zeros(n, bool)
    for i in range(5, n - 5): swH[i] = C[i] == C[i - 5:i + 6].max()
    for i in range(3, n - 3): swL3[i] = C[i] == C[i - 3:i + 4].min()
    H = D.H.values if 有开盘 else C
    return dict(C=C, H=H, O=D.O.values if 有开盘 else C, A20=A20, MA20=MA20, MA200=MA200, V=V, V20=V20, swH=swH, swL3=swL3, n=n, idx=D.index, 有开盘=有开盘)


def 顶结构(S, N, X, K, T, 前提):
    """对每一天 d，用到 d-1 为止的数：有顶就给颈线和阶段高点位置，没有给 nan。"""
    C, A, sw, n = S["C"], S["A20"], S["swH"], S["n"]; MA200 = S["MA200"]
    nk = np.full(n, np.nan); pidx = np.full(n, -1)
    swi = np.flatnonzero(sw)
    for d in range(260, n):
        s = d - 189; e = d - 1
        p = s + int(np.argmax(C[s:e + 1])); P = C[p]
        if p + 5 > e or not sw[p]: continue                       # 高点还没确认
        cand = swi[(swi >= s) & (swi + 5 <= e)]; cand = cand[C[cand] >= P * (1 - X)]
        ch = []
        for i in cand:
            if ch and (C[ch[-1]] - C[ch[-1]:i + 1].min()) < K * A[i]:
                if C[i] > C[ch[-1]]: ch[-1] = i
                continue
            ch.append(i)
        if len(ch) < N or d - ch[0] < 5 * T: continue
        if 前提:
            if P < 0.97 * C[max(0, p - 252):p + 1].max(): continue
            if not (MA200[p] / MA200[p - 20] - 1 >= -0.005 and np.mean(C[p - 60:p + 1] > MA200[p - 60:p + 1]) >= 2 / 3): continue
        nk[d] = C[ch[0]:ch[-1] + 1].min(); pidx[d] = p
    return nk, pidx


def 出场信号(S, nk, pidx, 破法, 参):
    """返回 sig[d]=True 表示 d 收盘成立（降仓），以及每个信号对应的颈线。"""
    C, H, n = S["C"], S["H"], S["n"]; sig = np.zeros(n, bool); 用过 = set(); 线 = np.full(n, np.nan)
    d = 261
    while d < n:
        if np.isfinite(nk[d]) and pidx[d] not in 用过 and C[d] < nk[d] and C[d - 1] >= nk[d]:
            b = d; L = nk[d]; 用过.add(pidx[d]); hit = None
            if 破法 == "A0": hit = b
            elif 破法 == "A1":
                for j in range(b, min(n, b + 5)):
                    if C[j] > L: break
                    if C[j] < 0.99 * L: hit = j; break
            elif 破法 == "A2":
                if b + 1 < n and C[b + 1] < L: hit = b + 1
            elif 破法 == "B":
                W, band = 参; r = None; lo = C[b]
                for j in range(b + 1, min(n, b + 1 + W)):
                    if C[j] > L: break
                    if C[j] >= L * (1 - band): r = j; break
                    lo = min(lo, C[j])
                if r is not None:
                    lo = C[b:r + 1].min()
                    for j in range(r + 1, min(n, r + 1 + W)):
                        if C[j] > L: break
                        if C[j] < lo: hit = j; break
            elif 破法 == "C":
                m = 参
                if b + m < n and (H[b + 1:b + m + 1] < L).all() and (C[b + 1:b + m + 1] < L).all(): hit = b + m
            if hit is not None: sig[hit] = True; 线[hit] = L
        d += 1
    return sig, 线


def 模拟(S, sig, 回法, 半=False, tb=None, cost=0.0005):
    C, O, n = S["C"], S["O"], S["n"]; MA20 = S["MA20"]; swL = S["swL3"]
    f = np.ones(n); trips = []; 在 = True; e0 = None
    d = 0; L1 = None; 下过20 = False
    target_low = 0.5 if 半 else 0.0
    while d < n - 1:
        if 在 and sig[d]:
            f[d + 1:] = target_low; 在 = False; e0 = d + 1; L1 = d + 1; 下过20 = False; d += 1; continue
        if not 在 and d > e0:
            if C[d] < C[L1]: L1 = d
            if C[d] < MA20[d]: 下过20 = True
            回 = False
            if 回法 == "甲":
                # 最近一个确认了的摆动低点 L2（d-3 以前），在 L1 之后、收盘不低于 L1；两低之间最高收盘被站上
                k = np.flatnonzero(swL[L1 + 1:d - 2]) + L1 + 1
                if len(k):
                    L2 = k[-1]; hb = C[L1:L2 + 1].max()
                    if C[L2] >= C[L1] and C[d] > hb and hb > C[L1]: 回 = True
            else:
                ok量 = (S["V"][d] > S["V20"][d]) if S["有开盘"] else True
                if 下过20 and C[d] > MA20[d] and ok量: 回 = True
            if 回:
                f[d + 1:] = 1.0; 在 = True
                trips.append((e0, d + 1)); e0 = None
        d += 1
    if not 在: trips.append((e0, None))
    # 日收益：开盘动手（有开盘）或收盘动手（只有收盘）
    r_px = np.r_[0, C[1:] / C[:-1] - 1]; cash = np.r_[0, np.nan_to_num(tb[:-1]) / 100 / 252]
    ret = np.zeros(n)
    for d in range(1, n):
        fp, fn = f[d - 1], f[d]
        if fp == fn: ret[d] = fn * r_px[d] + (1 - fn) * cash[d]
        elif S["有开盘"]:
            g1 = O[d] / C[d - 1] - 1; g2 = C[d] / O[d] - 1
            ret[d] = (1 + fp * g1 + (1 - fp) * cash[d]) * (1 + fn * g2) - 1 - abs(fn - fp) * cost
        else:
            ret[d] = fp * r_px[d] + (1 - fp) * cash[d] - abs(fn - fp) * cost
    return ret, f, trips


def 趟表(S, trips, 规则名):
    C, O, idx = S["C"], S["O"], S["idx"]; rows = []
    for a, b in trips:
        sp = O[a] if S["有开盘"] else C[a]
        if b is None: bp = C[-1]; bd = "到2021年底没回来"; seg = C[a:]
        else: bp = O[b] if S["有开盘"] else C[b]; bd = str(idx[b].date()); seg = C[a:b + 1]
        rows.append(dict(规则=规则名, 空仓日=str(idx[a].date()), 回来日=bd, 卖价=round(sp, 2), 买回价=round(bp, 2),
                         这趟躲掉pct=round((sp / bp - 1) * 100, 1), 期间最低离卖价pct=round((seg.min() / sp - 1) * 100, 1), 空了几天=(len(seg) - 1)))
    return rows


def 跑一只(名, D, 有开盘, tb, 段们, 网格):
    S = 准备(D, 有开盘); 汇 = []; 明细 = []
    Dret = np.r_[0, S["C"][1:] / S["C"][:-1] - 1]; cashr = np.r_[0, np.nan_to_num(tb[:-1]) / 100 / 252]
    缓存 = {}
    for g in 网格:
        key = (g["N"], g["X"], g["K"], g["T"], g["前提"])
        if key not in 缓存: 缓存[key] = 顶结构(S, *key)
        nk, pidx = 缓存[key]
        sig, 线 = 出场信号(S, nk, pidx, g["破法"], g["参"])
        ret, f, trips = 模拟(S, sig, g["回法"], g["半"], tb)
        名字 = g["名"]; tr = pd.DataFrame(趟表(S, trips, 名字))
        row = dict(指数=名, **{k: v for k, v in g.items() if k not in ("名",)}, 档=名字)
        for 段, a, b in 段们:
            x = tr[(tr.空仓日 >= a) & (tr.空仓日 <= b)] if len(tr) else tr
            row[f"{段}趟数"] = len(x); row[f"{段}对/错"] = f"{int((x.这趟躲掉pct > 0).sum())}/{int((x.这趟躲掉pct <= 0).sum())}" if len(x) else "0/0"
            row[f"{段}躲掉合计pct"] = round(float(x.这趟躲掉pct.sum()), 1) if len(x) else 0.0
            m = (S["idx"] >= a) & (S["idx"] <= b); row[f"{段}空仓天数pct"] = round(float((f[m] < 1).mean() * 100), 1)
            y, dd = 试.成绩(ret, S["idx"], a, b); row[f"{段}每年赚pct"] = y; row[f"{段}最深亏pct"] = dd
            row[f"{段}随机分位"] = 试.随机分位(f < 1, Dret, cashr, S["idx"], a, b, y, n=200) if not g["半"] and len(x) else np.nan
        汇.append(row)
        for r in tr.to_dict("records"): 明细.append(dict(指数=名, **r))
    return 汇, 明细


def 网格():
    c = dict(N=3, X=0.03, K=3, T=8, 破法="A0", 参=None, 回法="甲", 半=False)
    vs = [("中心档", {})]
    vs += [(f"N={v}", dict(N=v)) for v in (2, 4)] + [(f"X={int(v*100)}%", dict(X=v)) for v in (0.02, 0.05)] + [(f"K={v}", dict(K=v)) for v in (2, 4)]
    vs += [(f"T={v}周", dict(T=v)) for v in (4, 12, 20)]
    vs += [("破1%", dict(破法="A1")), ("连2天", dict(破法="A2"))]
    vs += [(f"等反抽不过W{w}band{int(bd*1000)/10}%", dict(破法="B", 参=(w, bd))) for w, bd in ((5, 0.01), (10, 0.01), (20, 0.01), (10, 0.005), (10, 0.02))]
    vs += [(f"{m}天没站回", dict(破法="C", 参=m)) for m in (2, 3, 4)]
    vs += [("只降一半", dict(半=True))]
    out = []
    for 回法 in ("甲", "乙"):
        for 前提 in (False, True):
            for nm, ch in vs:
                g = dict(c); g.update(ch); g["回法"] = 回法; g["前提"] = 前提
                g["名"] = f"{nm}｜回来{回法}｜{'有前提' if 前提 else '无前提'}"; out.append(g)
    return out


if __name__ == "__main__":
    G = 网格(); 汇, 明细 = [], []
    Ds = {t: 案.读(t) for t in ("SPY", "QQQ")}
    for t, D in Ds.items():
        tb = 试.外部(D.index)["tb"]
        h, m = 跑一只(t, D, True, tb, (("2005-2014", "2005-01-01", "2014-12-31"), ("2015-2021", "2015-01-01", "2021-12-31")), G); 汇 += h; 明细 += m
        print(t, flush=True)
    for 轮, (起, 止, 段们) in {"纳指综合_1987起": ("1984-01-01", "2004-12-31", (("1987-1995", "1987-01-01", "1995-12-31"), ("1996-2004", "1996-01-01", "2004-12-31"))),
                            "纳指综合_2005起": ("2002-01-01", "2021-12-31", (("2005-2014", "2005-01-01", "2014-12-31"), ("2015-2021", "2015-01-01", "2021-12-31")))}.items():
        D, ex = 往.读数(起, 止)
        h, m = 跑一只(轮, D, False, ex["tb"], 段们, G); 汇 += h; 明细 += m
        print(轮, flush=True)
    pd.DataFrame(汇).to_csv(os.path.join(OUT, "v3汇总.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(明细).to_csv(os.path.join(OUT, "v3每一趟.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
