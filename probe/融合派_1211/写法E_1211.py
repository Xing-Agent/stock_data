# -*- coding: utf-8 -*-
"""《1031》写法 E · 财报超预期 + 站稳再买（跑批-5 · 2026-12-11）

没有分析师预期数据，「超预期」只能用这个办法（报告里写明）：
  超预期程度 = 这个季度每股收益比去年同季的变化 ÷ 过去 8 个季度这个变化的标准差（至少要有 4 个，Gemini 给的是 8 个）。
  排前两成：和过去 90 天里所有公布过的超预期程度比（只用已经公布的，不偷看同一季度后面才公布的）。
  财报日 = 这份申报的 accepted_at 日期；从它后面第一个交易日起算「财报日以来的成交均价」（每天 (高+低+收)/3 按成交量加权）。
  连续 3 天收盘在这条均价线上方 → 第二天开盘买；20 个交易日内等不到就算了（我们填的数，跑 10 / 20 / 40 三档）。
  收盘跌破这条均价线 → 第二天开盘走；最多拿 60 天。
仓位：每笔买账户的 10%（任务单没给，我们填的），钱不够就少买。池子：丁的两段池子（流动性够的那些）。
随机对照两种（任务单要的）：① 换票不换日子：同样的进场日、走的那天、仓位，票换成那天池子里随机一只；
  ② 看进场：同一批单子，同一只票，在财报日后 60 天里随机挑一天进，看进场后 5 / 10 / 20 天的平均涨跌，我们排第几分位。各 300 次。
用法：python3 写法E_1211.py [随机次数=300]；输出 out/写法E.csv、out/写法E_逐笔.csv
"""
import os, sys, json, gzip, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); FD = os.path.join(ROOT, "fundamentals_ext")
sys.path.insert(0, HERE); import 引擎_1211 as Y
from 第一件_融合三条_1211 import 读
from 写法B_1211 import 量 as 量B
import 基本面月表_1211 as JB
OUT = os.path.join(HERE, "out"); NREP = int(sys.argv[1]) if len(sys.argv) > 1 else 300; FEE = 0.0005


def 事件(sym, dirs, D0, D1):
    """这只票每份申报带出来的新季度：(申报日, 季末, 超预期程度)。"""
    Fs = []
    for d in dirs:
        try: Fs.append(JB.读(os.path.join(FD, d, "fundamentals.json.gz")))
        except Exception: pass
    if not Fs: return []
    F = max(Fs, key=lambda f: sum(len(v[2]) for v in f.values()))
    if "DilutedEPS" not in F: return []
    acs = sorted(set(F["DilutedEPS"][3].tolist())); out = []; 上季末 = -1
    for A in acs:
        if A < D0 or A > D1: continue
        q = JB.单季(F, "DilutedEPS", A + 1, n=13)
        if not q: continue
        e_new = q[-1][0]
        if e_new <= 上季末: continue
        上季末 = e_new
        if A - e_new > 120: continue                       # 太老的补申报不算
        diffs = []
        for e, x in q:
            pr = [x2 for (e2, x2) in q if abs((e - e2) - 365) <= 15]
            diffs.append((e, x - pr[0] if pr else np.nan))
        cur = diffs[-1][1]; past = np.array([d for e, d in diffs[:-1] if np.isfinite(d)])[-8:]
        if not np.isfinite(cur) or len(past) < 4 or past.std(ddof=1) <= 0: continue
        out.append((A, e_new, cur / past.std(ddof=1)))
    return out


if __name__ == "__main__":
    rows, 逐笔 = [], []
    for 段 in ("一", "二"):
        P = 读(段); 段名 = "2009-2014" if 段 == "一" else "2015-2021"; idx = P["idx"]; d0 = int(np.searchsorted(idx, np.datetime64("2009-01-02") if 段 == "一" else np.datetime64("2015-01-02")))
        D0 = int((idx[d0] - JB.D0).astype(np.int64)); D1 = int((idx[-1] - JB.D0).astype(np.int64))
        syms = P["syms"]; dirs = {}
        for d in os.listdir(FD):
            s = d.split("__")[0]; dirs.setdefault(s, []).append(d)
        E = []
        for j, s in enumerate(syms):
            if s not in dirs: continue
            for A, e, sue in 事件(s, dirs[s], D0 - 120, D1):
                E.append((j, A, sue))
        E = pd.DataFrame(E, columns=["j", "A", "sue"]).sort_values("A").reset_index(drop=True)
        # 过去 90 天公布过的里面排前两成（只用已经公布的）
        thr = np.array([np.nanpercentile(E.sue[(E.A < a) & (E.A >= a - 90)], 80) if ((E.A < a) & (E.A >= a - 90)).sum() >= 30 else np.nan for a in E.A])
        E["前两成"] = E.sue >= thr
        dd = ((idx - JB.D0).astype(np.int64)); E["锚"] = np.searchsorted(dd, E.A.to_numpy(), side="right")   # 申报日之后第一个交易日
        E = E[(E.锚 >= d0) & (E.锚 < len(idx))]
        O, H, L, C, V, 池 = P["O"], P["H"], P["L"], P["C"], P["V"], P["池"]
        print(段名, "事件", len(E), "前两成", int(E.前两成.sum()), flush=True)
        for 等 in (20, 10, 40):
            T = []
            for _, ev in E[E.前两成].iterrows():
                j, a = int(ev.j), int(ev.锚)
                if not 池[a - 1, j]: continue
                pv = 0.0; vv = 0.0; 连 = 0; 进 = -1
                for d in range(a, min(a + 60 + 等, len(idx) - 1)):
                    if np.isnan(C[d, j]) or np.isnan(V[d, j]): continue
                    tp = (H[d, j] + L[d, j] + C[d, j]) / 3; pv += tp * V[d, j]; vv += V[d, j]; vw = pv / vv if vv > 0 else np.nan
                    if 进 < 0:
                        if d - a >= 等: break
                        连 = 连 + 1 if C[d, j] > vw else 0
                        if 连 >= 3: 进 = d + 1
                    elif d >= 进:
                        if C[d, j] < vw or d - 进 + 1 >= 60:
                            T.append((j, 进, d + 1, ev.A)); break
                else:
                    if 进 >= 0: T.append((j, 进, min(进 + 60, len(idx) - 1), ev.A))
            T = pd.DataFrame(T, columns=["j", "a", "b", "A"]); T = T[(T.a < len(idx)) & (T.b < len(idx)) & (T.b > T.a)]
            sym = T.j.to_numpy(np.int64); a = T.a.to_numpy(np.int64); b = T.b.to_numpy(np.int64); w = np.full(len(T), 0.10); typ = np.zeros(len(T), np.int64)
            eq, 用, pnl, done = Y.定票重放(O, C, sym, a, b, w, typ, 池, d0, P["d1"], FEE, 0, False)
            m = 量B(P, eq, 用, pnl[done], d0); m.pop("二零二零年二三月跌了pct", None)
            xs = np.array([量B(P, *Y.定票重放(O, C, sym, a, b, w, typ, 池, d0, P["d1"], FEE, 11000 + k, True)[:2], np.zeros(1), d0)["每年赚pct"] for k in range(NREP)])
            # 看进场：进场后 5 / 10 / 20 天
            fw = {}
            for h in (5, 10, 20):
                ok = a + h < len(idx); r = C[np.minimum(a + h, len(idx) - 1), sym] / O[a, sym] - 1; fw[h] = np.nanmean(r[ok]) * 100
            g_ = np.random.default_rng(1033); A0 = np.searchsorted(dd, T.A.to_numpy(), side="right"); rr = {5: [], 10: [], 20: []}
            for _ in range(NREP):
                ra = np.minimum(A0 + g_.integers(0, 60, len(A0)), len(idx) - 21)
                for h in (5, 10, 20): rr[h].append(np.nanmean(C[ra + h, sym] / O[ra, sym] - 1) * 100)
            row = dict(段=段名, 档=f"等站稳最多 {等} 天" + ("（我们填的中间档）" if 等 == 20 else ""), 事件=len(E), 超预期前两成=int(E.前两成.sum()), **m,
                       换票随机_每年赚中位pct=round(float(np.median(xs)), 2), 排在换票随机第几分位=round(float((xs < m["每年赚pct"]).mean() * 100), 1))
            for h in (5, 10, 20):
                row[f"进场后{h}天平均涨跌pct"] = round(fw[h], 2); row[f"随机进场{h}天中位pct"] = round(float(np.median(rr[h])), 2); row[f"进场{h}天排在随机第几分位"] = round(float((np.array(rr[h]) < fw[h]).mean() * 100), 1)
            rows.append(row); print(段名, 等, row, flush=True)
            if 等 == 20: 逐笔.append(T.assign(段=段名, 票=syms[T.j], 进场日=idx[T.a], 走的那天=idx[T.b]))
        pd.DataFrame(rows).to_csv(os.path.join(OUT, "写法E.csv"), index=False, encoding="utf-8-sig")
    pd.concat(逐笔).to_csv(os.path.join(OUT, "写法E_逐笔.csv"), index=False, encoding="utf-8-sig"); print("DONE")
