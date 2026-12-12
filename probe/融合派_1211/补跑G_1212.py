# -*- coding: utf-8 -*-
"""《1037》补跑（跑批-5 · 2026-12-12）：先报退市补的财报并进来以后的覆盖率，A、D 第一段新旧并排；再跑 G1 / G2 / G3 / G5（G4 另算，见 out/G4_被剔的单子.csv）。

基本面：基本面月表（并了数据组 12-11 补的 1,168 家退市公司财报 = 基本面月表_并_1212；没并的 = 基本面月表_1211）。突破那天 t 用 t 所在月份月初那一行。
默认做法 = 《685》那一版（《681》底子 = 《961》950 不偷看）；第一段从 2009 年起比。
G1 只加一条：最近一季营收同比 ≥ X 且每股收益同比 ≥ X（X = 15% / 20% / 25%）；去年同季每股收益 < 0 的，要求本季转正且营收同比 ≥ 25%。
G2 盈利加速（Gemini 的定义）：每股收益同比 ≥ X（20% / 25% / 30%），且「连续两季加速」或「一季加速 10 个点以上」，营收同比 ≥ 20%，营业利润率比去年同季高，去年同季每股收益 > 0.05。
G3：G1 中间档 + 大盘开关：标普收盘低于 200 日线 2% 以上，或连续 2 天收在 200 日线下方 → 那天不开新仓（用前一天和前两天的收盘）。
G5 价值 + 动量（Gemini 的做法，单独一个组合，不挂在默认做法上）：每月第一个交易日；池子里先在一级行业内剔掉「毛利 ÷ 总资产」后 30%；
   在行业内排：价值 =（EBIT ÷ 企业价值、自由现金流 ÷ 企业价值）两个百分位的平均，动量 = 12 个月剔掉最近 1 个月的涨幅百分位；各占一半；
   拿 15 只（另跑 10 / 20），等权；手里的只要还在前 2 倍（15 只就是前 30 名）就不卖。行业分类只有现在的（组合层 1128 那张表），没有分类的票单算一个「未分类」行业。
对照和随机照《1181》：A = 每季度随机挑同样多只当池子；G1~G3 = 随机剔掉同样多的单子；G5 = 换票不换日子。各 300 次。
多报两栏（《1037》要的）：每笔平均赚、利润因子放最前；只在「下单那天有财报」的单子里比（对照组也只留有财报的）。
用法：python3 补跑G_1212.py [随机次数=300]；输出 out/补跑G.csv、out/覆盖率.csv
"""
import os, sys, importlib.util, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); CACHE = os.environ.get("XING_CACHE", "/tmp/w")
OUT = os.path.join(HERE, "out"); NREP = int(sys.argv[1]) if len(sys.argv) > 1 else 300; sys.argv = sys.argv[:1]
spec = importlib.util.spec_from_file_location("跑四", os.path.join(ROOT, "probe/仓位环境乙_1206/跑第四包_1206.py")); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
sys.path.insert(0, HERE); import 引擎_1211 as Y
from 第一件_融合三条_1211 import 读
from 写法B_1211 import 量 as 量B


def 量(D, r, mask=None):
    m = M.量(D, r); eq = r[0]; d0, d1 = D["d0"], D["d1"]
    e = pd.Series(eq[d0:d1 + 1], index=pd.DatetimeIndex(D["idx"][d0:d1 + 1]))
    yr = pd.concat([pd.Series([1e6]), e.resample("YE").last()]).pct_change().dropna()
    ret = (((r[6] - r[5]) / np.where(r[5] > 0, r[5], 1))[r[4]]) * 100
    return dict(每笔平均赚pct=round(float(ret.mean()), 2) if len(ret) else np.nan, 利润因子=m["利润因子"], 每年赚pct=m["年化pct"], 最深亏pct=m["最深亏损pct"],
                最差一年pct=round(yr.min() * 100, 1), 胜率pct=m["胜率pct"], 笔数=m["做了几笔"], 平均用钱pct=m["资金用了pct"])


def 排(F, col, by="月"):
    """月内百分位"""
    return F.groupby(by)[col].rank(pct=True)


if __name__ == "__main__":
    F新 = pd.read_parquet(os.path.join(CACHE, "基本面月表_并_1212.parquet")); F旧 = pd.read_parquet(os.path.join(CACHE, "基本面月表_1211.parquet"))
    for F in (F新, F旧):
        F["月"] = pd.PeriodIndex(F.月, freq="M"); F["rROE"] = 排(F, "ROE"); F["rEY"] = 排(F, "EBIT除企业价值"); F["rROC"] = 排(F, "ROC")
        F["神奇"] = F.rROC + F.rEY; F["r神奇"] = F.groupby("月")["神奇"].rank(pct=True)
    rows, 覆盖 = [], []
    for 段 in ("一", "二"):
        D = M.准备(段); 段名 = "2009-2014" if 段 == "一" else "2015-2021"; idx = D["idx"]
        if 段 == "一": D["d0"] = int(np.searchsorted(idx, np.datetime64("2009-01-02")))
        rng = np.random.default_rng(1037 if 段 == "一" else 1038)
        fill = np.maximum(D["ed"][:, 0], 0); cand = np.flatnonzero(D["用"] & (fill >= D["d0"]))
        syms = D["数"]["syms"]; T = D["T"]; JJ = D["JJ"]; n = D["nE"]
        月t = pd.PeriodIndex(pd.DatetimeIndex(idx[T]), freq="M"); 季t = pd.PeriodIndex([pd.Period(f"{p.year}-{(p.month - 1) // 3 * 3 + 1:02d}", "M") for p in 月t])
        key = pd.DataFrame({"票": syms[JJ], "月": 月t, "季": 季t})
        def 取(F, col, by="月"):
            return F.set_index(["票", "月"])[col].reindex(pd.MultiIndex.from_arrays([key.票, key[by]])).to_numpy()
        # ---- 覆盖率（分年） ----
        for nm, F in (("没并退市补", F旧), ("并了退市补", F新)):
            有 = np.isfinite(取(F, "ROE", "季")); 有2 = np.isfinite(取(F, "营收同比0")) & np.isfinite(取(F, "EPS同比0"))
            yrs = pd.DatetimeIndex(idx[T]).year
            for y in sorted(set(yrs[cand])):
                c = cand[yrs[cand] == y]; 覆盖.append(dict(段=段名, 财报=nm, 年=int(y), 候选单子=len(c), 有ROE那套的pct=round(有[c].mean() * 100, 1), 有营收和EPS同比的pct=round(有2[c].mean() * 100, 1)))
            c = cand; 覆盖.append(dict(段=段名, 财报=nm, 年="合计", 候选单子=len(c), 有ROE那套的pct=round(有[c].mean() * 100, 1), 有营收和EPS同比的pct=round(有2[c].mean() * 100, 1)))
        pd.DataFrame(覆盖).to_csv(os.path.join(OUT, "覆盖率.csv"), index=False, encoding="utf-8-sig")
        F = F新
        r0 = M.跑(D); base = 量(D, r0); rows.append(dict(段=段名, 写法="对照 1 · 默认做法不加基本面", 档="全部单子", 剔掉几单=0, **base))

        def 带财报对照(有数, 名):
            u = D["用"] & 有数; m = 量(D, M.跑(D, 用=u)); rows.append(dict(段=段名, 写法=f"对照 1′ · 默认做法，只留下单那天有{名}的单子", 档="", 剔掉几单=int((D["用"] & ~有数)[cand].sum()), **m)); return u

        def 剔随机(留, 底=None, 名="", 档="", 记=True, 附=None):
            底 = D["用"] if 底 is None else 底; u = 底 & 留; 剔 = int((底 & ~留)[cand].sum()); m = 量(D, M.跑(D, 用=u)); pool = np.flatnonzero(底 & (fill >= D["d0"])); xs = []
            for _ in range(NREP):
                u2 = 底.copy(); u2[rng.choice(pool, 剔, replace=False)] = False; xs.append(量(D, M.跑(D, 用=u2))["每年赚pct"])
            xs = np.array(xs); row = dict(段=段名, 写法=名, 档=档, 剔掉几单=剔, **m, 随机剔同样多_每年赚中位pct=round(float(np.median(xs)), 2), 排在随机第几分位=round(float((xs < m["每年赚pct"]).mean() * 100), 1))
            if 附: row.update(附)
            rows.append(row); print(段名, 名, 档, m, row["排在随机第几分位"], flush=True)

        # ---- G1 / G2 / G3 ----
        rv, e0, e1, e2, d0_, mg = (取(F, c) for c in ("营收同比0", "EPS同比0", "EPS同比1", "EPS同比2", "EPS同比差0", "营业利润率比去年同季高了"))
        pr = np.where(np.isfinite(e0) & (e0 != 0), d0_ / np.where(e0 != 0, e0, 1), np.nan); cur = pr + d0_
        有G = np.isfinite(rv) & np.isfinite(e0)
        底G = 带财报对照(有G, "营收和每股收益同比")
        for X_ in (0.15, 0.20, 0.25):
            g1 = ((rv >= X_) & (e0 >= X_) & (pr > 0)) | ((pr < 0) & (cur > 0) & (rv >= 0.25))
            剔随机(g1, None, "G1 只加一条：营收和利润增速", f"门槛 {int(X_*100)}%" + ("（Gemini 给的）" if X_ == 0.2 else "") + "·全部单子里剔")
            剔随机(g1, 底G, "G1 只加一条：营收和利润增速", f"门槛 {int(X_*100)}%·只在有财报的单子里比")
        for X_ in (0.20, 0.25, 0.30):
            g2 = (e0 >= X_) & (((e0 > e1) & (e1 > e2)) | (e0 - e1 >= 0.10)) & (rv >= 0.20) & (mg > 0) & (pr > 0.05)
            剔随机(g2, 底G, "G2 盈利加速（Gemini 的定义）", f"利润门槛 {int(X_*100)}%" + ("（Gemini 给的）" if X_ == 0.25 else "") + "·只在有财报的单子里比")
        s = D["数"]["spyC"].astype(float); s200 = pd.Series(s).rolling(200).mean().to_numpy()
        下 = s < s200; 关 = np.r_[False, (s < 0.98 * s200)[:-1]] | np.r_[False, False, (下[1:-1] & 下[:-2])]
        g1m = ((rv >= 0.20) & (e0 >= 0.20) & (pr > 0)) | ((pr < 0) & (cur > 0) & (rv >= 0.25))
        剔随机(g1m & ~关[fill], 底G, "G3 G1 中间档 + 大盘开关", "标普低于 200 日线 2% 或连续 2 天在下方就不开新仓·只在有财报的单子里比")
        # ---- A、D 第一段新旧并排（第二段只跑新的，旧的见《1181》） ----
        for 版, FF in (("并了退市补", F新), ("没并退市补", F旧)) if 段 == "一" else (("并了退市补", F新),):
            r_ = 取(FF, "r神奇", "季"); 有A = np.isfinite(取(FF, "ROE", "季"))
            for nm, col, 附 in (("A1 质量（ROE 前 3 成、现金流 > 0）", "rROE", "OCF"), ("A2 便宜（EBIT ÷ 企业价值 前 3 成）", "rEY", None), ("A3 又好又便宜（神奇公式 前 3 成）", "r神奇", None)):
                rr = 取(FF, col, "季"); 池 = rr >= 0.7
                if 附: 池 &= 取(FF, "经营现金流", "季") > 0
                u = D["用"] & 池; m = 量(D, M.跑(D, 用=u)); 底 = D["用"] & 有A; mb = 量(D, M.跑(D, 用=底))
                rows.append(dict(段=段名, 写法=nm, 档=f"财报：{版}", 剔掉几单=int((D["用"] & ~池)[cand].sum()), **m, 对照_只留有财报的单子_每笔平均赚pct=mb["每笔平均赚pct"], 对照_只留有财报的单子_利润因子=mb["利润因子"], 对照_只留有财报的单子_每年赚pct=mb["每年赚pct"]))
            C_ = D["C"]; ma = {k: pd.DataFrame(C_).rolling(k, min_periods=k).mean().to_numpy() for k in (50, 150, 200)}
            价 = np.array([all(C_[t, j] > ma[k][t, j] for k in (50, 150, 200)) for t, j in zip(T, JJ)])
            g = {f"{a}{i}": 取(FF, f"{a}同比{i}") for a in ("营收", "EPS") for i in range(3)}
            加速 = (g["营收0"] > g["营收1"]) & (g["EPS0"] > g["EPS1"]); u = D["用"] & 价 & 加速; m = 量(D, M.跑(D, 用=u))
            rows.append(dict(段=段名, 写法="D 趋势模板 AND 盈利加速（连续 1 个季度）", 档=f"财报：{版}", 剔掉几单=int((D["用"] & ~(价 & 加速))[cand].sum()), **m))
        pd.DataFrame(rows).to_csv(os.path.join(OUT, "补跑G.csv"), index=False, encoding="utf-8-sig")

    # ---- G5 价值 + 动量（单独一个组合） ----
    hy = pd.read_csv(os.path.join(ROOT, "probe/组合层_1128/out/每只票的行业.csv"), encoding="utf-8-sig").set_index("代码")["一级行业"]
    F = F新.copy(); F["行业"] = F.票.map(hy).fillna("未分类")
    for 段 in ("一", "二"):
        P = 读(段); 段名 = "2009-2014" if 段 == "一" else "2015-2021"; idx = pd.DatetimeIndex(P["idx"]); C = P["C"]; O = P["O"]; 池 = P["池"]
        sy = {s: i for i, s in enumerate(P["syms"])}; d0 = int(idx.searchsorted(pd.Timestamp("2009-01-02" if 段 == "一" else "2015-01-02")))
        调 = [d for d in range(d0, len(idx)) if d == d0 or idx[d - 1].month != idx[d].month]
        for N in (15, 10, 20):
            持 = {}; T = []
            for k, d in enumerate(调):
                m = pd.Period(idx[d], "M"); G = F[(F.月 == m) & F.票.isin(sy)].copy(); G["j"] = G.票.map(sy)
                G = G[[池[d - 1, j] for j in G.j]]
                G["GPA"] = G.毛利TTM / G.总资产
                G = G[G.企业价值.notna() & (G.企业价值 > 0)]
                G["gr"] = G.groupby("行业").GPA.rank(pct=True); G = G[~(G.gr <= 0.3)]  # 毛利只有约两成票有数：没数的不剔（报告里写明）
                G["ey"] = G.EBIT / G.企业价值; G["fy"] = (G.经营现金流 - G.资本开支TTM.fillna(0).abs()) / G.企业价值
                G["mom"] = [C[d - 22, j] / C[d - 253, j] - 1 if d >= 253 else np.nan for j in G.j]
                G = G.dropna(subset=["mom"])
                if len(G) < 30: continue
                G["值"] = (G.groupby("行业").ey.rank(pct=True) + G.groupby("行业").fy.rank(pct=True)) / 2; G["势"] = G.groupby("行业").mom.rank(pct=True)
                G["分"] = 0.5 * G.值.fillna(0.5) + 0.5 * G.势; G = G.sort_values("分", ascending=False); rk = {j: i for i, j in enumerate(G.j)}
                留 = [j for j in 持 if j in rk and rk[j] < 2 * N]
                for j in list(持):
                    if j not in 留: T.append((j, 持.pop(j), d))
                for j in G.j:
                    if len(持) >= N: break
                    if j not in 持: 持[j] = d
            for j, a in 持.items(): T.append((j, a, len(idx) - 1))
            T = np.array(T, dtype=np.int64); w = np.full(len(T), 1.0 / N); typ = np.zeros(len(T), np.int64)
            eq, 用, pnl, done = Y.定票重放(O, C, T[:, 0], T[:, 1], T[:, 2], w, typ, 池, d0, P["d1"], 0.0005, 0, False)
            mm = 量B(P, eq, 用, pnl[done], d0)
            xs = np.array([量B(P, *Y.定票重放(O, C, T[:, 0], T[:, 1], T[:, 2], w, typ, 池, d0, P["d1"], 0.0005, 13000 + q, True)[:2], np.zeros(1), d0)["每年赚pct"] for q in range(NREP)])
            ret = pnl[done] / (w[done] * 1e6)
            rows.append(dict(段=段名, 写法="G5 价值 + 动量（Gemini 的做法，单独组合，行业内排名）", 档=f"拿 {N} 只" + ("（Gemini 给的）" if N == 15 else ""),
                             每笔平均赚pct=round(float(ret.mean() * 100), 2), 利润因子=mm["利润因子"], 每年赚pct=mm["每年赚pct"], 最深亏pct=mm["最深亏pct"], 最差一年pct=mm["最差一年pct"], 胜率pct=mm["赚钱占比pct"],
                             笔数=mm["笔数"], 平均用钱pct=mm["平均用钱pct"], 换票随机_每年赚中位pct=round(float(np.median(xs)), 2), 排在随机第几分位=round(float((xs < mm["每年赚pct"]).mean() * 100), 1),
                             二零二零年二三月跌了pct=mm.get("二零二零年二三月跌了pct")))
            print(段名, "G5", N, rows[-1], flush=True)
        pd.DataFrame(rows).to_csv(os.path.join(OUT, "补跑G.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
