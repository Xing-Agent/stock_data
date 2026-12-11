# -*- coding: utf-8 -*-
"""《1031》写法 A / C / D（跑批-5 · 2026-12-11）：都挂在默认做法（《685》那一版：《681》底子 = 《961》950 不偷看账户）上。

基本面都从 基本面月表_1211.py 来（每个月第一个交易日，只用那天以前已经申报的；市值用上个月末没折算的价）。
突破那天 t 用「t 所在月份那一行」（那一行是月初算的，月初 < t，不偷看）。
A · 基本面当池子：每季度（1/4/7/10 月）按当时的基本面排出池子，只在池子里做默认做法。
    A1 质量：ROE（四季净利 ÷ 最近净资产）排前三成，且四季经营现金流 > 0；A2 便宜：EBIT ÷ 企业价值 排前三成；A3 又好又便宜：神奇公式（ROC 排名 + EBIT/企业价值 排名）合起来前三成。
    「前三成」是在那个月有这个数的票里排。三成是任务单给的数，另跑两成、四成两档。
C · 基本面加分：默认做法照旧，同一天信号多于空位时，先买神奇公式合起来排名靠前的（原来是按 60 天成交额大的先买）；没数据的排最后。另跑一版按 ROE。
D · 趋势模板 AND 盈利加速：默认做法的单子里，只做突破那天收盘站在 50 / 150 / 200 日线上方、且最近 k 个季度营收同比增速和每股收益同比增速都是一个比一个高的（k = 1 / 2 / 3）。
随机：A = 每季度随机挑同样多只当池子；C = 同一天信号随机排先后；D = 随机剔掉同样多的单子。各 300 次。
用法：python3 写法ACD_1211.py [随机次数=300]；输出 out/写法ACD.csv
"""
import os, sys, importlib.util, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); CACHE = os.environ.get("XING_CACHE", "/tmp/w")
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True); NREP = int(sys.argv[1]) if len(sys.argv) > 1 else 300; sys.argv = sys.argv[:1]
spec = importlib.util.spec_from_file_location("跑四", os.path.join(ROOT, "probe/仓位环境乙_1206/跑第四包_1206.py")); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)


def 量(D, r):
    m = M.量(D, r); eq = r[0]; d0, d1 = D["d0"], D["d1"]
    e = pd.Series(eq[d0:d1 + 1], index=pd.DatetimeIndex(D["idx"][d0:d1 + 1]))
    yr = pd.concat([pd.Series([1e6]), e.resample("YE").last()]).pct_change().dropna()
    return dict(每年赚pct=m["年化pct"], 最深亏pct=m["最深亏损pct"], 最差一年pct=round(yr.min() * 100, 1), 利润因子=m["利润因子"], 胜率pct=m["胜率pct"],
                笔数=m["做了几笔"], 平均用钱pct=m["资金用了pct"], 每笔平均赚pct=round(float(((r[6] - r[5]) / np.where(r[5] > 0, r[5], 1))[r[4]].mean() * 100), 2))


if __name__ == "__main__":
    F = pd.read_parquet(os.path.join(CACHE, "基本面月表_1211.parquet")); F["月"] = pd.PeriodIndex(F.月, freq="M")
    def 排(col, 月表):
        return 月表.groupby("月")[col].rank(pct=True)
    F["rROE"] = 排("ROE", F); F["rEY"] = 排("EBIT除企业价值", F); F["rROC"] = 排("ROC", F)
    F["神奇"] = (F.rROC + F.rEY)
    F["r神奇"] = F.groupby("月")["神奇"].rank(pct=True)
    rows = []
    for 段 in ("一", "二"):
        D = M.准备(段); 段名 = "2009-2014" if 段 == "一" else "2015-2021"; idx = D["idx"]
        if 段 == "一": D["d0"] = int(np.searchsorted(idx, np.datetime64("2009-01-02")))
        rng = np.random.default_rng(1031 if 段 == "一" else 1032)
        fill = np.maximum(D["ed"][:, 0], 0); cand = np.flatnonzero(D["用"] & (fill >= D["d0"]))
        syms = D["数"]["syms"]; T = D["T"]; JJ = D["JJ"]; n = D["nE"]
        月t = pd.PeriodIndex(pd.DatetimeIndex(idx[T]), freq="M"); 季t = pd.PeriodIndex([pd.Period(f"{p.year}-{(p.month - 1) // 3 * 3 + 1:02d}", "M") for p in 月t])
        key = pd.DataFrame({"票": syms[JJ], "月": 月t, "季": 季t})
        Fi = F.set_index(["票", "月"])
        def 取(col, by="月"):
            k = pd.MultiIndex.from_arrays([key.票, key[by]]); return Fi[col].reindex(k).to_numpy()
        r0 = M.跑(D); base = 量(D, r0)
        rows.append(dict(段=段名, 写法="对照 1 · 默认做法不加基本面", 档="", 剔掉几单=0, **base))
        有数 = np.isfinite(取("ROE", "季"))
        # ---------- A ----------
        for nm, col, 附 in (("A1 质量（ROE 前 X、现金流 > 0）", "rROE", "OCF"), ("A2 便宜（EBIT ÷ 企业价值 前 X）", "rEY", None), ("A3 又好又便宜（神奇公式 前 X）", "r神奇", None)):
            r_ = 取(col, "季")
            for X_ in (0.3, 0.2, 0.4):
                池 = r_ >= 1 - X_
                if 附 == "OCF": 池 &= 取("经营现金流", "季") > 0
                u = D["用"] & 池; 剔 = int((D["用"] & ~池)[cand].sum())
                m = 量(D, M.跑(D, 用=u))
                # 随机池：每个季度在有这个数的票里随机挑同样多只（先把每个季度的票排好，每一遍只洗牌）
                Fq = F[F.月.dt.month.isin([1, 4, 7, 10]) & F[col].notna()]
                中 = (Fq[col] >= 1 - X_) & ((Fq.经营现金流 > 0) if 附 == "OCF" else True)
                季k = key.季.to_numpy(); off = {}; 票表 = []; k_ = {}; o = 0
                for q, gq in Fq.groupby("月"):
                    tk = gq.票.to_numpy(); off[q] = (o, len(tk)); k_[q] = int(中[gq.index].sum()); 票表.append(tk); o += len(tk)
                pos = np.full(n, -1, np.int64)
                for i in cand:
                    q = 季k[i]
                    if q in off:
                        a0, L0 = off[q]; w_ = np.flatnonzero(票表[list(off).index(q)] == key.票.iat[i])
                        if len(w_): pos[i] = a0 + w_[0]
                xs = []
                for _ in range(NREP):
                    sel = np.zeros(o, bool)
                    for q, (a0, L0) in off.items():
                        sel[a0 + rng.choice(L0, k_[q], replace=False)] = True
                    u2 = D["用"] & (pos >= 0) & sel[np.maximum(pos, 0)]
                    xs.append(量(D, M.跑(D, 用=u2))["每年赚pct"])
                xs = np.array(xs)
                rows.append(dict(段=段名, 写法=nm.replace("X", f"{int(X_*10)}成"), 档=f"前 {int(X_*10)} 成" + ("（任务单给的）" if X_ == 0.3 else ""), 剔掉几单=剔, **m,
                                 随机池_每年赚中位pct=round(float(np.median(xs)), 2), 排在随机第几分位=round(float((xs < m["每年赚pct"]).mean() * 100), 1)))
                print(段名, nm, X_, m, rows[-1]["排在随机第几分位"], flush=True)
        # ---------- C ----------
        for nm, col in (("C 基本面加分（神奇公式排名靠前的先买）", "r神奇"), ("C 基本面加分（ROE 排名靠前的先买）", "rROE")):
            sc = 取(col); D2 = dict(D); D2["K950"] = np.where(np.isfinite(sc), -sc, 1.0)
            m = 量(D2, M.跑(D2))
            xs = []
            for _ in range(NREP):
                D3 = dict(D); D3["K950"] = rng.random(n); xs.append(量(D3, M.跑(D3))["每年赚pct"])
            xs = np.array(xs)
            rows.append(dict(段=段名, 写法=nm, 档="", 剔掉几单=0, **m, 随机排先后_每年赚中位pct=round(float(np.median(xs)), 2), 排在随机第几分位=round(float((xs < m["每年赚pct"]).mean() * 100), 1),
                             有基本面数的单子占pct=round(float(np.isfinite(sc[cand]).mean() * 100), 1)))
            print(段名, nm, m, flush=True)
        # ---------- D ----------
        C = D["C"]; ma = {k: pd.DataFrame(C).rolling(k, min_periods=k).mean().to_numpy() for k in (50, 150, 200)}
        价 = np.array([all(C[t, j] > ma[k][t, j] for k in (50, 150, 200)) for t, j in zip(T, JJ)])
        g = {f"{a}{i}": 取(f"{a}同比{i}") for a in ("营收", "EPS") for i in range(4)}
        for kq in (1, 2, 3):
            加速 = np.ones(n, bool)
            for i in range(kq):
                加速 &= (g[f"营收{i}"] > g[f"营收{i+1}"]) & (g[f"EPS{i}"] > g[f"EPS{i+1}"])
            留 = 价 & 加速; u = D["用"] & 留; 剔 = int((D["用"] & ~留)[cand].sum())
            m = 量(D, M.跑(D, 用=u)); xs = []
            for _ in range(NREP):
                u2 = D["用"].copy(); u2[rng.choice(cand, 剔, replace=False)] = False; xs.append(量(D, M.跑(D, 用=u2))["每年赚pct"])
            xs = np.array(xs)
            rows.append(dict(段=段名, 写法="D 趋势模板 AND 盈利加速", 档=f"连续 {kq} 个季度加速" + ("" if kq != 2 else ""), 剔掉几单=剔, **m,
                             随机剔同样多_每年赚中位pct=round(float(np.median(xs)), 2), 排在随机第几分位=round(float((xs < m["每年赚pct"]).mean() * 100), 1),
                             单子里有营收和EPS数的占pct=round(float(np.isfinite(g["营收2"][cand] + g["EPS2"][cand]).mean() * 100), 1), 价格那一半就剔掉的=int((D["用"] & ~价)[cand].sum())))
            print(段名, "D", kq, m, flush=True)
        rows.append(dict(段=段名, 写法="（这一段候选单子里有季度基本面数的占比）", 档=f"{有数[cand].mean()*100:.1f}%"))
        pd.DataFrame(rows).to_csv(os.path.join(OUT, "写法ACD.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
