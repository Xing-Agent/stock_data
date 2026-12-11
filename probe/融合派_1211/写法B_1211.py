# -*- coding: utf-8 -*-
"""《1031》写法 B · 技术面当过滤（跑批-5 · 2026-12-11）：基本面策略照原样选股（用《788》那次跑出来的逐笔流水），
只在「个股站在 200 日线上方」时买；持有中收盘跌破 200 日线，第二天开盘走。

三条：基-4 神奇公式（30 只）、基-20 价值 + 动量（价值权重 0.5）、基-16 特里·史密斯（ROCE 前 20%）。
原版和加过滤的版本都在同一个账户里重放（丁的两段面板价格、同样的每笔占净值比例、进出各 5 个基点），这样两边口径一样；《788》原来的成绩另列。
随机对照两种：① 换票不换日子（同样的进场日、同样拿到哪天、同样仓位，票换成池子里随机一只）；② 随机剔掉同样多的单子（看「200 日线」这道过滤是不是比瞎剔好）。各 300 次。
用法：python3 写法B_1211.py [随机次数=300]；输出 out/写法B.csv
"""
import os, sys, json, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); M_ = os.path.join(ROOT, "probe/手册重写_1206")
sys.path.insert(0, HERE); import 引擎_1211 as Y
from 第一件_融合三条_1211 import 读
OUT = os.path.join(HERE, "out"); NREP = int(sys.argv[1]) if len(sys.argv) > 1 else 300; FEE = 0.0005
条 = [("基-4 神奇公式", "基-4_神奇公式·30只"), ("基-20 价值 + 动量", "基-20_价值动量双因子·价值权重0.5"), ("基-16 特里·史密斯", "基-16_特里史密斯·ROCE前20%")]


def 量(P, eq, 用, pnl, d0):
    d1 = P["d1"]; e = pd.Series(eq[d0:d1 + 1], index=pd.DatetimeIndex(P["idx"][d0:d1 + 1]))
    yrs = (e.index[-1] - e.index[0]).days / 365.25; ann = (e.iloc[-1] / Y.起始) ** (1 / yrs) - 1; dd = (e / e.cummax() - 1).min()
    yr = pd.concat([pd.Series([Y.起始]), e.resample("YE").last()]).pct_change().dropna()
    g = pnl[pnl > 0].sum(); l = -pnl[pnl < 0].sum(); 二零 = e.loc["2020-02-19":"2020-03-23"]
    return dict(每年赚pct=round(ann * 100, 2), 最深亏pct=round(dd * 100, 1), 最差一年pct=round(yr.min() * 100, 1), 利润因子=round(g / l, 2) if l > 0 else np.nan,
                赚钱占比pct=round((pnl > 0).mean() * 100, 1), 笔数=len(pnl), 平均用钱pct=round(float(np.mean(用[d0:d1 + 1])) * 100, 1),
                二零二零年二三月跌了pct=round((二零.min() / 二零.iloc[0] - 1) * 100, 1) if len(二零) else np.nan)


if __name__ == "__main__":
    rows = []
    for 段, seg in (("一", "2009"), ("二", "2015")):
        P = 读(段); 段名 = "2009-2014" if 段 == "一" else "2015-2021"; idx = pd.DatetimeIndex(P["idx"]); sy = {s: i for i, s in enumerate(P["syms"])}
        C = P["C"]; 线下 = C < P["ma200"]
        for 名, 版 in 条:
            if not os.path.exists(os.path.join(M_, f"out_基本面融合_{seg}", f"流水_{版}.csv")):
                rows.append(dict(段=段名, 条=名, 版本="这一段《788》没有跑出这一条的流水（基-20、基-16 只跑了 2015–2021）")); continue
            L = pd.read_csv(os.path.join(M_, f"out_基本面融合_{seg}", f"流水_{版}.csv"), parse_dates=["entry_date", "exit_date"])
            eqo = pd.read_parquet(os.path.join(M_, f"out_基本面融合_{seg}", f"日线_{版}.parquet"))["eq"]
            cj = json.load(open(os.path.join(M_, f"out_基本面融合_{seg}", f"成绩单_{版}.json")))
            L["j"] = L.symbol.map(sy); 缺 = L.j.isna().mean()
            L = L[L.j.notna()].copy(); L["j"] = L.j.astype(int)
            L["a"] = idx.searchsorted(L.entry_date); L["b"] = np.minimum(idx.searchsorted(L.exit_date), len(idx) - 1)
            L["w"] = L.notional_in / eqo.reindex(L.entry_date, method="ffill").to_numpy()
            d0 = int(L.a.min()); sym = L.j.to_numpy(np.int64); a = L.a.to_numpy(np.int64); b = L.b.to_numpy(np.int64); w = L.w.to_numpy(); typ = np.zeros(len(L), np.int64)
            def 放(sym, a, b, w, typ, seed=0, 随机=False):
                return Y.定票重放(P["O"], C, sym, a, b, w, typ, P["池"], d0, P["d1"], FEE, seed, 随机)
            eq, 用, pnl, done = 放(sym, a, b, w, typ); m0 = 量(P, eq, 用, pnl[done], d0)
            # 加 200 日线过滤
            keep = np.array([not 线下[x - 1, j] if x >= 1 and not np.isnan(P["ma200"][x - 1, j]) else False for x, j in zip(a, sym)])
            b2 = b.copy(); typ2 = typ.copy()
            for i in np.flatnonzero(keep):
                hit = np.flatnonzero(线下[a[i]:b[i], sym[i]])
                if len(hit): b2[i] = a[i] + hit[0] + 1                  # 收盘跌破 → 第二天开盘走
            eq1, 用1, pnl1, done1 = 放(sym[keep], a[keep], b2[keep], w[keep], typ2[keep]); m1 = 量(P, eq1, 用1, pnl1[done1], d0)
            # 加 200 日线过滤（能回来版）：选中的这一年里，跌破就走，收盘重新站上 200 日线第二天开盘再买回来
            sa, sb, ss, sw = [], [], [], []
            for i in range(len(a)):
                x = a[i]; inpos = False; st_ = -1
                for d in range(max(a[i], 1), b[i] + 1):
                    if np.isnan(P["ma200"][d - 1, sym[i]]): continue
                    up = not 线下[d - 1, sym[i]]
                    if not inpos and up: inpos = True; st_ = d
                    elif inpos and not up: sa.append(st_); sb.append(d); ss.append(sym[i]); sw.append(w[i]); inpos = False
                if inpos: sa.append(st_); sb.append(b[i]); ss.append(sym[i]); sw.append(w[i])
            sa, sb, ss, sw = (np.array(v, dtype=t) for v, t in ((sa, np.int64), (sb, np.int64), (ss, np.int64), (sw, float)))
            eq3, 用3, pnl3, done3 = 放(ss, sa, sb, sw, np.zeros(len(sa), np.int64)); m3 = 量(P, eq3, 用3, pnl3[done3], d0)
            # 随机 ①：换票不换日子（加过滤那版的日子）
            xs = np.array([量(P, *放(sym[keep], a[keep], b2[keep], w[keep], typ2[keep], 9000 + k, True)[:2], np.zeros(1), d0)["每年赚pct"] for k in range(NREP)])
            # 随机 ②：随机剔掉同样多的单子（不提前走）
            g_ = np.random.default_rng(1031); nk = int(keep.sum()); ys = []
            for k in range(NREP):
                kk = np.zeros(len(a), bool); kk[g_.choice(len(a), nk, replace=False)] = True
                ys.append(量(P, *放(sym[kk], a[kk], b[kk], w[kk], typ[kk])[:2], np.zeros(1), d0)["每年赚pct"])
            ys = np.array(ys)
            r0 = cj["结果"]["从第一笔进场算起"]
            rows.append(dict(段=段名, 条=名, 版本=f"《788》原来的成绩（{版}）", 每年赚pct=r0["每年赚pct"], 最深亏pct=r0["最深亏损pct"], 最差一年pct=r0["最差一年pct"],
                             利润因子=r0["利润因子"], 赚钱占比pct=r0["赚钱的笔pct"], 笔数=r0["笔数"], 平均用钱pct=r0["平均仓位pct"]))
            rows.append(dict(段=段名, 条=名, 版本="原样（同一个账户重放）", 流水里面板找不到的票pct=round(缺 * 100, 1), **m0))
            rows.append(dict(段=段名, 条=名, 版本="加：站在 200 日线上才买、跌破就走", **m1, 剔掉几单=int((~keep).sum()),
                             随机换票_每年赚中位pct=round(float(np.median(xs)), 2), 排在随机换票第几分位=round(float((xs < m1["每年赚pct"]).mean() * 100), 1),
                             随机剔同样多_每年赚中位pct=round(float(np.median(ys)), 2), 排在随机剔单第几分位=round(float((ys < m1["每年赚pct"]).mean() * 100), 1)))
            rows.append(dict(段=段名, 条=名, 版本="加：站在 200 日线上才拿、跌破就走、重新站上再买回来（选中的那一年里）", **m3))
            print(段名, 名, m0, m1, m3, flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "写法B.csv"), index=False, encoding="utf-8-sig"); print("DONE")
