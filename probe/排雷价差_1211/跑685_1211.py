# -*- coding: utf-8 -*-
"""《685》基本面排雷四条 + 价差和成交额（跑批-5 · 2026-12-11）。Gemini 的数全部「待核」。

底子 = 默认做法（《681》底子 = 《961》950 不偷看账户：强弱前两成 + 等回踩 + 1.5R 平一半挪成本 + 最多 120 天），一点不改；排雷只决定「这一单下不下」。
财报：fundamentals_ext/（SEC 原始申报，每条带 accepted_at）。下单那天（突破那天收盘后挂单）只用 accepted_at 的日期早于那天的申报；
      同一期改过的，用那天以前最后一版。数据 2009 年起才有 → 第一段只能比 2009–2014。
四条：
  ① 经营现金流为负：最近四个季度（TTM）< 0；只管非金融股（Gemini 原话）。
  ② 利息保障倍数 = EBIT(TTM) ÷ 利息支出(TTM) < 1.5（相邻 1.0 / 2.0）；没有利息支出的算不欠债，放行。
  ③ 一年股本增发：最近一期摊薄加权股数 ÷ 同一份申报里附带的去年同期数 > 10%（相邻 5% / 15%）；同一份申报两期同口径，拆股不影响。
  ④ 市值 = 突破那天没折算的收盘价 × 申报封面上的流通股数（按封面日期到下单日之间的拆股折算）< 10 亿美元（相邻 5 亿 / 20 亿）。机构持股没有数据，没法算。
  算不出来（没申报、科目缺）的一律放行，另外单数有多少。
TTM：最近一期是全年就用全年；是年初到现在的累计（10-Q），就用「上一个全年 + 今年累计 − 去年同期累计」；凑不齐用最近一个全年（18 个月以内）。
用法：python3 跑685_1211.py [随机次数=300]；输出 out/
"""
import os, sys, json, gzip, importlib.util, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
CACHE = os.environ.get("XING_CACHE", "/tmp/w"); NREP = int(sys.argv[1]) if len(sys.argv) > 1 else 300
sys.argv = sys.argv[:1]
spec = importlib.util.spec_from_file_location("跑四", os.path.join(ROOT, "probe/仓位环境乙_1206/跑第四包_1206.py")); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
FD = os.path.join(ROOT, "fundamentals_ext")
要 = ["OperatingCashFlow", "EBIT", "OperatingIncomeLoss", "InterestExpense", "WeightedAverageDilutedShares", "NetIncome", "TotalAssets", "Liabilities", "CurrentAssets", "CurrentLiabilities"]
_缓 = {}


def 读财报(sym, 日):
    """这只票的财报（多个同名目录时挑申报覆盖这一天的那个）。返回 {科目: DataFrame(start,end,val,acc)}。"""
    if sym in _缓: return _缓[sym]
    cand = [d for d in (sym, *[x for x in os.listdir(FD) if x.startswith(sym + "__")]) if os.path.exists(os.path.join(FD, d, "fundamentals.json.gz"))]
    best = None
    for d in cand:
        J = json.load(gzip.open(os.path.join(FD, d, "fundamentals.json.gz"))); fv = J["financial_versions"]
        out = {}
        dei = (J.get("raw_tags") or {}).get("dei:EntityCommonStockSharesOutstanding|shares") or []
        if dei:   # 封面上的「流通股数」（截至某一天），申报日期 filed 那天以后才能用
            out["封面股数"] = pd.DataFrame({"start": pd.NaT, "end": pd.to_datetime([r[2] for r in dei], errors="coerce"),
                                        "val": pd.to_numeric([r[0] for r in dei], errors="coerce"), "acc": pd.to_datetime([r[6] for r in dei], errors="coerce")}).dropna(subset=["end", "acc"])
        for k in 要:
            rs = [r for r in (fv.get(k) or []) if r.get("accepted_at")]   # 没有申报时间戳的不用
            if not rs: continue
            out[k] = pd.DataFrame({"start": pd.to_datetime([r["period_start"] for r in rs]), "end": pd.to_datetime([r["period_end"] for r in rs]),
                                   "val": pd.to_numeric([r["value"] for r in rs], errors="coerce"), "acc": pd.to_datetime([r["accepted_at"][:10] for r in rs])})
        acc = pd.concat([v.acc for v in out.values()]) if out else pd.Series([], dtype="datetime64[ns]")
        score = ((acc.min() <= 日) & (acc.max() >= 日 - pd.Timedelta(days=500))) if len(acc) else False
        if best is None or score: best = out
        if score: break
    _缓[sym] = best or {}
    return _缓[sym]


def 当时(F, k, 日):
    """那一天以前已经申报的版本；同一期取最后一版。"""
    if k not in F: return None
    x = F[k]; x = x[(x.acc < 日) & x.val.notna()]
    if x.empty: return None
    return x.sort_values("acc").groupby(["start", "end"], dropna=False).last().reset_index()


def ttm(F, k, 日):
    x = 当时(F, k, 日)
    if x is None: return np.nan
    x = x[x.start.notna()].copy(); x["dur"] = (x.end - x.start).dt.days
    x = x[x.end >= 日 - pd.Timedelta(days=550)]
    if x.empty: return np.nan
    E = x.end.max(); now = x[x.end == E]
    fy = now[now.dur >= 350]
    if len(fy): return float(fy.val.iloc[0])
    ytd = now.sort_values("dur").iloc[-1]
    if ytd.dur < 80: return np.nan
    pfy = x[(x.dur >= 350) & (abs((x.end - (ytd.start - pd.Timedelta(days=1))).dt.days) <= 10)]
    py = x[(abs((x.end - (E - pd.Timedelta(days=365))).dt.days) <= 12) & (abs(x.dur - ytd.dur) <= 12)]
    if len(pfy) and len(py): return float(pfy.val.iloc[0] + ytd.val - py.val.iloc[0])
    fy2 = x[x.dur >= 350]
    if len(fy2) and fy2.end.max() >= 日 - pd.Timedelta(days=550): return float(fy2.sort_values("end").val.iloc[-1])
    return np.nan


def 时点(F, k, 日):
    x = 当时(F, k, 日)
    if x is None: return np.nan
    x = x[x.end >= 日 - pd.Timedelta(days=550)]
    return float(x.sort_values("end").val.iloc[-1]) if len(x) else np.nan


def 系数(RA, sym, 日):
    """没折算收盘价、拆股系数（那天或之前最近一个交易日）。"""
    if sym not in RA: return np.nan, np.nan
    s = RA[sym]; i = s.index.searchsorted(日, side="right") - 1
    if i < 0 or (日 - s.index[i]).days > 10: return np.nan, np.nan
    return float(s.close.iloc[i]), float(s.af.iloc[i])


def 股数(F, RA, sym, 日):
    """最近一期摊薄加权股数、一年前同长度那期；都按拆股系数折到同一口径。返回 (现在股数（折到那天口径）, 一年增发比例)。"""
    x = 当时(F, "WeightedAverageDilutedShares", 日)
    if x is None: return np.nan, np.nan
    x = x[x.start.notna()].copy(); x["dur"] = (x.end - x.start).dt.days; x = x[(x.val > 0) & (x.end >= 日 - pd.Timedelta(days=550))]
    if x.empty: return np.nan, np.nan
    E = x.end.max(); now = x[x.end == E].sort_values("dur").iloc[0]
    # 算市值的股数用封面上的流通股数（摊薄加权股数有的公司单位报错，例如 A、LUV 报出来只有几千股）；按封面日期到下单日之间的拆股折算
    sh_t = np.nan; c = 当时(F, "封面股数", 日)
    if c is not None:
        c = c[(c.end >= 日 - pd.Timedelta(days=550)) & (c.val > 0)]
        if len(c):
            c = c.sort_values("end").iloc[-1]; _, af_c = 系数(RA, sym, c.end); _, af_t = 系数(RA, sym, 日)
            if np.isfinite(af_c) and np.isfinite(af_t): sh_t = c.val * (af_c / af_t)
    # 一年前同长度那期，只用「同一份申报里附带的去年同期数」：同一份申报里两期是同一口径（中间拆过股，公司会把去年的数一起改），不用再扣拆股
    F0 = F["WeightedAverageDilutedShares"]; F0 = F0[(F0.acc == now.acc) & F0.start.notna()].copy(); F0["dur"] = (F0.end - F0.start).dt.days
    py = F0[(abs((F0.end - (E - pd.Timedelta(days=365))).dt.days) <= 12) & (abs(F0.dur - now.dur) <= 12) & (F0.val > 0)]
    g = float(now.val / py.val.iloc[0] - 1) if len(py) else np.nan
    return sh_t, g


def 每笔收益(D, q):
    E = D["ep"][q, 0]; half = None; fin = None
    for e in range(1, 4):
        if D["ed"][q, e] >= 0:
            if -1 <= D["ef"][q, e] < 0: half = D["ep"][q, e]
            if D["ef"][q, e] < -1: fin = D["ep"][q, e]
    if fin is None: return np.nan
    return ((0.5 * half + 0.5 * fin) / E - 1) * 100 if half is not None else (fin / E - 1) * 100


if __name__ == "__main__":
    RAraw = pd.read_parquet(os.path.join(CACHE, "原价系数_1211.parquet")); RA = {s: g.set_index("date")[["close", "af"]] for s, g in RAraw.groupby("symbol")}
    meta = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/面板元数据_补退市_1129.parquet"))
    rows, 被剔, 指标表, 价差表 = [], [], [], []
    for 段 in ("一", "二"):
        段名 = "2009-2014" if 段 == "一" else "2015-2021"; D = M.准备(段); idx = D["idx"]
        if 段 == "一": D["d0"] = int(np.searchsorted(idx, np.datetime64("2009-01-02")))
        rng = np.random.default_rng(685 if 段 == "一" else 686)
        fill = np.maximum(D["ed"][:, 0], 0)
        cand = np.flatnonzero(D["用"] & (fill >= D["d0"]))
        syms = D["数"]["syms"]; T = D["T"]; JJ = D["JJ"]
        金融 = set(meta.index[meta.sector.astype(str).str.match(r"^(Finance|6[0-7]\d\d$)", na=False)])
        print(段名, "候选单子", len(cand), flush=True)
        # ---- 每笔下单那天的四样 ----
        rec = []
        for q in cand:
            s = syms[JJ[q]]; 日 = pd.Timestamp(idx[T[q]]); F = 读财报(s, 日)
            ocf = ttm(F, "OperatingCashFlow", 日); ebit = ttm(F, "EBIT", 日)
            if not np.isfinite(ebit): ebit = ttm(F, "OperatingIncomeLoss", 日)
            ie = ttm(F, "InterestExpense", 日); ni = ttm(F, "NetIncome", 日)
            ta, tl, ca, cl = (时点(F, k, 日) for k in ("TotalAssets", "Liabilities", "CurrentAssets", "CurrentLiabilities"))
            sh, g = 股数(F, RA, s, 日); px, _ = 系数(RA, s, 日)
            cov = (ebit / ie) if (np.isfinite(ebit) and np.isfinite(ie) and ie > 0) else (np.inf if np.isfinite(ebit) else np.nan)
            mc = px * sh if np.isfinite(px) and np.isfinite(sh) else np.nan
            zm = -4.336 - 4.513 * ni / ta + 5.679 * tl / ta + 0.004 * ca / cl if all(np.isfinite([ni, ta, tl, ca, cl])) and ta > 0 and cl > 0 else np.nan
            rec.append(dict(q=q, 票=s, 下单日=日.date(), 金融=s in 金融, 经营现金流TTM=ocf, 利息保障=cov, 一年增发=g, 市值=mc,
                            Zmijewski概率=1 / (1 + np.exp(-zm)) if np.isfinite(zm) else np.nan, Sloan应计=(ni - ocf) / ta if all(np.isfinite([ni, ocf, ta])) and ta > 0 else np.nan,
                            每笔收益pct=每笔收益(D, q)))
        R = pd.DataFrame(rec); R["段"] = 段名; 指标表.append(R)
        sl = R.Sloan应计.rank(pct=True)
        规 = {
            "①经营现金流为负": (~R.金融) & (R.经营现金流TTM < 0),
            "②利息保障<1.0": R.利息保障 < 1.0, "②利息保障<1.5": R.利息保障 < 1.5, "②利息保障<2.0": R.利息保障 < 2.0,
            "③一年增发>5%": R.一年增发 > 0.05, "③一年增发>10%": R.一年增发 > 0.10, "③一年增发>15%": R.一年增发 > 0.15,
            "④市值<5亿": R.市值 < 5e8, "④市值<10亿": R.市值 < 10e8, "④市值<20亿": R.市值 < 20e8,
        }
        规["四条一起（中间档）"] = 规["①经营现金流为负"] | 规["②利息保障<1.5"] | 规["③一年增发>10%"] | 规["④市值<10亿"]
        规["四条一起（严档：2.0/5%/20亿）"] = 规["①经营现金流为负"] | 规["②利息保障<2.0"] | 规["③一年增发>5%"] | 规["④市值<20亿"]
        规["四条一起（松档：1.0/15%/5亿）"] = 规["①经营现金流为负"] | 规["②利息保障<1.0"] | 规["③一年增发>15%"] | 规["④市值<5亿"]
        五 = {"五道闸里能算的·利息覆盖<1": R.利息保障 < 1.0, "五道闸里能算的·Zmijewski>50%": R.Zmijewski概率 > 0.5, "五道闸里能算的·Sloan应计最高10%": sl > 0.9}
        五["五道闸里能算的三道合起来"] = 五["五道闸里能算的·利息覆盖<1"] | 五["五道闸里能算的·Zmijewski>50%"] | 五["五道闸里能算的·Sloan应计最高10%"]
        算不出 = {"①现金流": (~R.金融 & R.经营现金流TTM.isna()).mean(), "②利息保障": R.利息保障.isna().mean(), "③增发": R.一年增发.isna().mean(), "④市值": R.市值.isna().mean()}
        # ---- 账户 ----
        r0 = M.跑(D); m0 = M.量(D, r0)
        rows.append(dict(段=段名, 规="不挂（默认做法）", 剔掉几单=0, 占候选pct=0.0, **m0))
        for nm, mk in {**规, **五}.items():
            mk = mk.fillna(False).to_numpy(bool); 剔 = R.q.to_numpy()[mk]; u = D["用"].copy(); u[剔] = False
            r = M.跑(D, 用=u); m = M.量(D, r); x = R.每笔收益pct[mk]
            row = dict(段=段名, 规=nm, 剔掉几单=int(mk.sum()), 占候选pct=round(mk.mean() * 100, 1), **m,
                       被剔的_赚几笔=int((x > 0).sum()), 被剔的_亏几笔=int((x <= 0).sum()), 被剔的_平均每笔pct=round(float(x.mean()), 2) if len(x) else np.nan,
                       留下的_平均每笔pct=round(float(R.每笔收益pct[~mk].mean()), 2), 不到50单="⚠" if mk.sum() < 50 else "")
            if mk.sum() >= 1 and not nm.startswith("五道闸"):
                xs = []
                for _ in range(NREP):
                    u2 = D["用"].copy(); u2[rng.choice(cand, int(mk.sum()), replace=False)] = False; xs.append(M.量(D, M.跑(D, 用=u2))["年化pct"])
                xs = np.array(xs); row["随机剔同样多_年化中位"] = round(float(np.median(xs)), 2); row["年化排在随机第几分位"] = round(float((xs < m["年化pct"]).mean() * 100), 1)
            if nm.startswith("四条一起（中") or nm.startswith("五道闸里能算的三道"):
                a = 规["四条一起（中间档）"].fillna(False); b = 五["五道闸里能算的三道合起来"].fillna(False)
                row["和五道闸三道重合_两边都剔"] = int((a & b).sum()); row["只有新四条剔"] = int((a & ~b).sum()); row["只有五道闸剔"] = int((~a & b).sum())
            rows.append(row); print(段名, nm, row["剔掉几单"], m["年化pct"], m["最深亏损pct"], row.get("年化排在随机第几分位"), flush=True)
            if not nm.startswith("五道闸"):
                被剔.append(R[mk].assign(规=nm)[["段", "规", "票", "下单日", "每笔收益pct", "经营现金流TTM", "利息保障", "一年增发", "市值"]])
        rows.append(dict(段=段名, 规="（算不出来、放行的占比 ①②③④）", **{k: round(v * 100, 1) for k, v in 算不出.items()}))
        # ---- 价差和成交额（这一段全部候选单子） ----
        z = D["数"]; Vv = D["V"]; C = D["C"]; H = z["H"]; L = z["L"]
        dv = pd.DataFrame(C * Vv).rolling(20, min_periods=15).mean().to_numpy()
        amp = pd.DataFrame((H - L) / C).rolling(20, min_periods=15).mean().to_numpy()
        # Corwin-Schultz 2012（两天一组，负的记 0，20 天平均）
        lh = np.log(H / L); b2 = lh[1:] ** 2 + lh[:-1] ** 2
        g2 = np.log(np.fmax(H[1:], H[:-1]) / np.fmin(L[1:], L[:-1])) ** 2; k = 3 - 2 * np.sqrt(2)
        al = (np.sqrt(2 * b2) - np.sqrt(b2)) / k - np.sqrt(g2 / k); S = 2 * (np.exp(al) - 1) / (1 + np.exp(al)); S = np.where(S < 0, 0, S)
        S = np.vstack([np.full((1, S.shape[1]), np.nan), S]); cs = pd.DataFrame(S).rolling(20, min_periods=15).mean().to_numpy()
        for q in cand:
            t, j = T[q], JJ[q]
            价差表.append(dict(段=段名, q=q, 票=syms[j], 下单日=str(idx[t])[:10], 成交额20日=dv[t, j], CS价差pct=cs[t, j] * 100,
                              Gemini简化式pct=amp[t, j] / np.sqrt(dv[t, j] / 1e6) * 0.15 * 100 if dv[t, j] > 0 else np.nan, 每笔收益pct=每笔收益(D, q)))
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "排雷汇总.csv"), index=False, encoding="utf-8-sig")
    pd.concat(被剔).to_csv(os.path.join(OUT, "被剔的单子.csv"), index=False, encoding="utf-8-sig")
    pd.concat(指标表).to_csv(os.path.join(OUT, "每单四样指标.csv"), index=False, encoding="utf-8-sig")
    P = pd.DataFrame(价差表); P.to_csv(os.path.join(OUT, "价差成交额每单.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
