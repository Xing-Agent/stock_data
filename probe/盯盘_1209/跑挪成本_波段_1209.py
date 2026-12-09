# -*- coding: utf-8 -*-
"""预备-盯盘 · 第 3 样用在持有几天到几周的默认做法上（2026-12-09）。用法：python3 跑挪成本_波段_1209.py

单子：《682》里的「对照 B · 默认做法等回踩」全部进成了的单子（同一批信号、同一个进场价和止损），两段。
  丁那张表的第 0 天：2015–2021 段 = 2014-01-02，2005–2014 段 = 2004-01-02（对日历_1209.py 用进场价对出来的，98% 以上对得上）。
  止损 = 成交那天最低 − 0.5 倍日线 ATR，第二天起生效；从第二天第一根小时线起走；最多拿 120 个交易日。
出场几种（都在 1 小时线上走；同一根止损和目标都碰到算先止损）：
  现行   = 到 1.5 倍风险平一半，剩下的止损挪到进场价（《682》原样；先拿它对《682》的 R，对不上就是我抄错了）
  甲K    = 现行 + 到 K 倍风险先把止损挪到进场价（下一根起生效），K = 0.8 / 1.0 / 1.2
  乙K    = 到 K 倍风险挪到进场价，不平一半，一直拿到止损或 120 天
随机：同一只票，信号后 20 个交易日内随便挑一根小时线收盘进，止损距离照这笔单子的；每种出场各算一遍（看差别是不是出场本身带来的）。
账户：100 万起，最多 10 只，单只 ≤ 20%，每笔按真止损算 1% 风险，进出各 5 个基点，每天按收盘记账。
"""
import os, sys, importlib, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
K = importlib.import_module("核心_1209"); t0 = time.time()
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
dates = []
with open(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), encoding="utf-8") as f:
    next(f)
    for line in f:
        if line[:10] >= "2022-01-01": break
        dates.append(line[:10])
dates = np.array(dates, dtype="datetime64[D]")
起点 = {"2015-2021": np.datetime64("2014-01-02"), "2005-2014": np.datetime64("2004-01-02")}
X0 = pd.read_parquet(os.path.join(ROOT, "probe/小挂件_1208/out/逐笔.parquet"))
X0 = X0[X0.样.str.contains("对照B") & (X0.周期 == "1小时") & (X0.N天 == 5)]
成本 = 0.0005
规则 = [("现行：1.5倍平一半+剩下挪成本", 1.5, None, True)] + [(f"甲：现行+到{k}倍先挪成本", 1.5, k, True) for k in (0.8, 1.0, 1.2)] + \
       [(f"乙：到{k}倍挪成本、不平一半", None, k, False) for k in (0.8, 1.0, 1.2)]


def 走(O, H, L, C, E, S, 半目标, K挪, 平半):
    """O..C：从出场起点起的小时线（已截到 120 天）。返回 (R, 平半的根, 半价, 终根, 终价, 怎么走)。"""
    R = E - S; st = S; 半 = False; 半价 = 0.0; 半根 = -1; 挪 = False; 待挪 = False
    for b in range(len(O)):
        if 待挪 and not 挪: st = max(st, E); 挪 = True
        if L[b] <= st:
            px = min(O[b], st)
            r = (0.5 * (半价 - E) + 0.5 * (px - E)) / R if 半 else (px - E) / R
            return r, 半根, 半价, b, px, (2 if (挪 or 半) and px >= E - 1e-9 else 1)
        if 平半 and (not 半) and H[b] >= E + 半目标 * R:
            半 = True; 半根 = b; 半价 = max(O[b], E + 半目标 * R); st = max(st, E); 挪 = True
        if K挪 is not None and not 挪 and H[b] >= E + K挪 * R: 待挪 = True
    px = C[-1]
    r = (0.5 * (半价 - E) + 0.5 * (px - E)) / R if 半 else (px - E) / R
    return r, 半根, 半价, len(O) - 1, px, 0


rows = []; 逐 = []
for 段, 段名 in (("二", "2015-2021"), ("一", "2005-2014")):
    D = K.读(段); sm = {s: i for i, s in enumerate(D["syms"])}; dm = {d: i for i, d in enumerate(D["days"])}
    o = int(np.searchsorted(dates, 起点[段名])); nd = len(D["days"])
    b = X0[(X0.段 == 段名)].copy()
    b["进日"] = [dates[o + int(i)] if v and o + int(i) < len(dates) else np.datetime64("NaT") for i, v in zip(b.进场日, b.进成)]
    b["信号日D"] = b.信号日.values.astype("datetime64[D]")
    g = np.random.default_rng(3)
    res = {r[0]: [] for r in 规则}; res随 = {r[0]: [] for r in 规则}; 账单 = {r[0]: [] for r in 规则}; 对682 = []
    for _, t in b.iterrows():
        if not t.进成 or t.票 not in sm: continue
        j = dm.get(t.进日); s = sm[t.票]
        if j is None or j + 1 >= nd: continue
        j1 = j + 1; j2 = min(nd, j + 1 + 120)                       # 第二天起，最多 120 个交易日（按我们这张表的天数，半日交易日不在表里）
        O = D["O"][s, j1:j2].ravel(); H = D["H"][s, j1:j2].ravel(); L = D["L"][s, j1:j2].ravel(); C = D["C"][s, j1:j2].ravel()
        ok = np.isfinite(C) & np.isfinite(O)
        if ok.sum() < 2: continue
        bar_day = np.repeat(np.arange(j1, j2), 7)[ok]; O, H, L, C = O[ok], H[ok], L[ok], C[ok]
        E = float(t.进场价); S = float(t.止损)
        if not E > S: continue
        # 随机：信号后 20 个交易日内随便一根收盘进，止损距离照这笔
        js = dm.get(t.信号日D)
        rr_in = None
        if js is not None and js + 21 < nd:
            jr = js + 1 + g.integers(0, 20); kr = g.integers(0, 7)
            if np.isfinite(D["C"][s, jr, kr]):
                RE = float(D["C"][s, jr, kr]); RS = RE * (S / E)
                rO = np.concatenate([D["O"][s, jr, kr + 1:], D["O"][s, jr + 1:min(nd, jr + 121)].ravel()]); rH = np.concatenate([D["H"][s, jr, kr + 1:], D["H"][s, jr + 1:min(nd, jr + 121)].ravel()])
                rL = np.concatenate([D["L"][s, jr, kr + 1:], D["L"][s, jr + 1:min(nd, jr + 121)].ravel()]); rC = np.concatenate([D["C"][s, jr, kr + 1:], D["C"][s, jr + 1:min(nd, jr + 121)].ravel()])
                m_ = np.isfinite(rC) & np.isfinite(rO)
                if m_.sum() >= 2: rr_in = (RE, RS, rO[m_], rH[m_], rL[m_], rC[m_])
        for 名, 半目标, K挪, 平半 in 规则:
            r, hb, hp, fb, fp, how = 走(O, H, L, C, E, S, 半目标, K挪, 平半)
            pct = ((0.5 * (hp - E) + 0.5 * (fp - E)) if hb >= 0 else (fp - E)) / E * 100 - 2 * 成本 * 100
            res[名].append((r - 2 * 成本 * E / (E - S), pct, how, int(bar_day[fb] - j)))
            账单[名].append((j, E, S, int(bar_day[hb]) if hb >= 0 else -1, hp, int(bar_day[fb]), fp))
            if 名.startswith("现行"): 对682.append((r, t.R倍数))
            if rr_in is not None:
                RE, RS, rO, rH, rL, rC = rr_in
                r2, hb2, hp2, fb2, fp2, _ = 走(rO, rH, rL, rC, RE, RS, 半目标, K挪, 平半)
                p2 = ((0.5 * (hp2 - RE) + 0.5 * (fp2 - RE)) if hb2 >= 0 else (fp2 - RE)) / RE * 100 - 2 * 成本 * 100
                res随[名].append((r2 - 2 * 成本 * RE / (RE - RS), p2))
    a = np.array(对682); same = np.isfinite(a[:, 1]) & (np.abs(a[:, 0] - a[:, 1]) < 0.02)
    print(段名, "对《682》的 R：", len(a), "笔，差不到 0.02R 的", round(same.mean() * 100, 1), "%", round(time.time() - t0), flush=True)
    dC = D["dC"]
    rows_seg = []
    for 名, *_ in 规则:
        z = np.array(res[名], dtype=float); zr = np.array(res随[名], dtype=float)
        r, pct, how, 天 = z[:, 0], z[:, 1], z[:, 2], z[:, 3]
        m = K.量(r, pct); m.update(dict(段=段名, 出场=名, 打回成本走的pct=round(float((how == 2).mean() * 100), 1),
                                    碰原始止损pct=round(float((how == 1).mean() * 100), 1), 平均拿几天=round(float(天.mean()), 1),
                                    随机进场同一出场_每笔平均R=round(float(np.nanmean(zr[:, 0])), 3), 随机进场同一出场_每笔赚pct=round(float(np.nanmean(zr[:, 1])), 3),
                                    随机笔数=len(zr)))
        rows.append(m); print(m, flush=True)
    逐.append(pd.DataFrame({名: np.array(res[名])[:, 0] for 名, *_ in 规则}).assign(段=段名))
    # ---- 账户：每条规则同一批进场信号，按进场日排队 ----
    syms_of = [t.票 for _, t in b.iterrows() if t.进成 and t.票 in sm and dm.get(t.进日) is not None and dm.get(t.进日) + 1 < nd]
    for 名, *_ in 规则:
        L_ = 账单[名]
        if len(L_) != len(syms_of): print("账户对不上笔数", 名, len(L_), len(syms_of)); continue
        order = np.argsort([x[0] for x in L_], kind="stable")
        cash = 1e6; pos = []; eq = np.full(nd, np.nan); qi = 0; done = 0
        for d in range(nd):
            # 先走当天要出场的（平半、终了）
            keep = []
            for P_ in pos:
                s_, sh, E, hd, hp, fd, fp, 半了 = P_
                if not 半了 and hd == d: cash += sh / 2 * hp * (1 - 成本); sh = sh / 2; 半了 = True
                if fd == d: cash += sh * fp * (1 - 成本); done += 1; continue
                keep.append([s_, sh, E, hd, hp, fd, fp, 半了])
            pos = keep
            mtm = sum(P_[1] * (dC[P_[0], d] if np.isfinite(dC[P_[0], d]) else P_[2]) for P_ in pos)
            eqv = cash + mtm
            while qi < len(order) and L_[order[qi]][0] <= d:
                i = order[qi]; qi += 1
                j, E, S, hd, hp, fd, fp = L_[i]
                if j != d or len(pos) >= 10: continue
                sh = min(0.01 * eqv / (E - S), 0.20 * eqv / E, cash / (E * (1 + 成本)))
                if sh <= 0: continue
                cash -= sh * E * (1 + 成本); pos.append([sm[syms_of[i]], sh, E, hd, hp, fd, fp, False])
            mtm = sum(P_[1] * (dC[P_[0], d] if np.isfinite(dC[P_[0], d]) else P_[2]) for P_ in pos)
            eq[d] = cash + mtm
        d0 = int(np.searchsorted(D["days"], np.datetime64("2015-01-02" if 段 == "二" else "2005-01-03")))
        e = pd.Series(eq[d0:]).ffill().to_numpy(); yrs = len(e) / 252
        cagr = ((e[-1] / e[0]) ** (1 / yrs) - 1) * 100; dd = (e / np.maximum.accumulate(e) - 1).min() * 100
        for m in rows:
            if m["段"] == 段名 and m["出场"] == 名: m["账户年化pct"] = round(cagr, 2); m["账户最深亏损pct"] = round(dd, 1)
        print(段名, 名, "账户年化", round(cagr, 2), "最深亏损", round(dd, 1), flush=True)
pd.DataFrame(rows).to_csv(os.path.join(OUT, "挪成本_波段_汇总.csv"), index=False, encoding="utf-8-sig")
pd.concat(逐).to_parquet(os.path.join(OUT, "挪成本_波段_逐笔R.parquet"))
print("DONE", round(time.time() - t0))
