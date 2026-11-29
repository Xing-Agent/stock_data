# -*- coding: utf-8 -*-
"""《869》基准表：每种习惯在「一般的票」上是多少 —— 个股按成交额分大 / 中 / 小三档，ETF 单列。只用 2021 年底以前的数据。
个股：2005–2014 用《695》补全的池子（probe/补退市池_1129/面板_补退市_1129.parquet + 中档掩膜，只算当天在池的日子）；
      2015–2021 用 probe/并池2004_1107 面板，照同一条在池规则每天判（收盘 ≥ 5 美元、20 日均成交额 ≥ 1,000 万美元、上市满 60 天）。留出池不碰。
分档：每个月按上个月底 60 天日均成交额，把当月在池的票分三档；事件按「知道日」所在月份归档。
ETF：19 只（2005–2021）。头一小时：用《856》第一步的小时线事件（研发池，2015–2021），分档同上。
输出 out/事件_个股.parquet、out/事件_ETF.parquet、out/基准表.csv。"""
import os, sys, json, importlib.util, numpy as np, pandas as pd, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
sp = importlib.util.spec_from_file_location("算", os.path.join(HERE, "脾性_算法_1129.py")); 算 = importlib.util.module_from_spec(sp); sp.loader.exec_module(算)
ETF19 = ["SPY", "QQQ", "IWM", "DIA", "XLK", "SMH", "XLF", "KRE", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC", "TQQQ", "SOXL"]; 杠杆 = {"TQQQ", "SOXL"}


def 财报表():
    e = pd.read_csv(os.path.join(ROOT, "probe/fund_expand_1103/earnings_calendar_8k202_1103.csv.gz"), usecols=["symbols", "effective_trade_date", "is_main_release"])
    e = e[e.is_main_release & e.effective_trade_date.notna()]; e["d"] = pd.to_datetime(e.effective_trade_date)
    return {k: g.d.sort_values().to_numpy() for k, g in e.groupby("symbols")}


def 读批(f, ss, fields, lo, hi):
    have = set(pq.read_schema(f).names); cols = [f"('{x}', '{s}')" for s in ss for x in fields if f"('{x}', '{s}')" in have]
    W = pq.read_table(f, columns=cols + ["date"]).to_pandas(); W = W.set_index("date") if "date" in W.columns else W; W.index = pd.to_datetime(W.index); W = W.loc[lo:hi]
    if not isinstance(W.columns, pd.MultiIndex): W.columns = pd.MultiIndex.from_tuples([tuple(x.strip("()' ").replace("'", "").split(", ")) for x in W.columns])
    return W


def 一段(f, syms, lo, hi, 掩膜表, 财报, 段名):
    EV = []; DV = []
    for b in range(0, len(syms), 250):
        ss = syms[b:b + 250]; W = 读批(f, ss, ("open", "high", "low", "close", "volume"), "2003-06-01", hi); 批 = []
        for s in ss:
            try: o, h, l, c, v = (W[(x, s)].to_numpy(float) for x in ("open", "high", "low", "close", "volume"))
            except KeyError: continue
            idx = W.index; inwin = (idx >= pd.Timestamp(lo)) & (idx <= pd.Timestamp(hi))
            if 掩膜表 is not None: mk = 掩膜表[s].reindex(idx).fillna(False).to_numpy(bool) if s in 掩膜表.columns else np.zeros(len(idx), bool)
            else:
                dv20 = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy(); age = np.cumsum(np.isfinite(c))
                mk = (c >= 5) & (dv20 >= 1e7) & (age >= 60)
            mk &= inwin
            if not mk.any(): continue
            e = 算.日线习惯(s, idx, o, h, l, c, v, 0.40, 财报.get(s), mk)
            if len(e): 批.append(e)
            dv = pd.Series(c * v, index=idx).rolling(60, min_periods=20).mean(); mon = dv.groupby(idx.to_period("M")).last()
            inm = pd.Series(mk, index=idx).groupby(idx.to_period("M")).any()
            DV.append(pd.DataFrame({"票": s, "月": mon.index, "成交额": mon.to_numpy(), "在池": inm.reindex(mon.index).to_numpy()}))
        if 批:
            x = pd.concat(批, ignore_index=True); x["票"] = x.票.astype("category"); x["习惯"] = x.习惯.astype("category"); x["值"] = x.值.astype("float32")
            if "形态" in x: x["形态"] = x.形态.astype("category")
            EV.append(x)
        print(段名, b + len(ss), len(syms), flush=True); del W
    from pandas.api.types import union_categoricals
    E = pd.concat([x.astype({"票": str, "习惯": str}) for x in EV], ignore_index=True); E["票"] = E.票.astype("category"); E["习惯"] = E.习惯.astype("category")
    return E, pd.concat(DV, ignore_index=True)


def 分档(E, DV):
    DV = DV[DV.在池 & DV.成交额.notna()].copy(); DV["月"] = DV.月 + 1      # 上个月底的成交额给这个月用
    DV["档"] = DV.groupby("月").成交额.transform(lambda x: pd.qcut(x.rank(method="first"), 3, labels=["小票", "中票", "大票"])).astype(str)
    E = E.assign(月=E.知道日.dt.to_period("M")).merge(DV[["票", "月", "档"]], on=["票", "月"], how="left")
    return E


def 汇总(E, 组列="档"):
    rows = []
    for (hb, g), x in E.groupby(["习惯", 组列]):
        if hb == 算.清单[15][0]:
            vc = x.形态.value_counts(normalize=True)
            rows.append(dict(习惯=hb, 组=g, 次数=len(x), 票数=x.票.nunique(), 基准=vc.idxmax(), 基准_说明="；".join(f"{k} {v*100:.0f}%" for k, v in vc.items())))
            continue
        val = x.值.astype(float); b = val.median() if 算.单位[hb] in ("百分比", "周", "天") else val.mean()
        rows.append(dict(习惯=hb, 组=g, 次数=len(x), 票数=x.票.nunique(), 基准=round(float(b), 4), 基准_说明="中位数" if 算.单位[hb] in ("百分比", "周", "天") else "平均"))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    hold = json.load(open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8")); 留出 = set(hold["留出池名单"])
    财报 = 财报表()
    if not os.path.exists(os.path.join(OUT, "事件_个股.parquet")):
        f1 = os.path.join(ROOT, "probe/补退市池_1129/面板_补退市_1129.parquet"); M1 = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/流动性池掩膜2004补退市_中_1129.parquet"))
        s1 = sorted(set(M1.columns[M1.any()]) - 留出)
        p1 = os.path.join(OUT, "_段1.parquet")
        if os.path.exists(p1): E1 = pd.read_parquet(p1); D1 = pd.read_parquet(os.path.join(OUT, "_段1_dv.parquet"))
        else:
            E1, D1 = 一段(f1, s1, "2005-01-01", "2014-12-31", M1, 财报, "2005-2014"); E1.to_parquet(p1); D1.to_parquet(os.path.join(OUT, "_段1_dv.parquet"))
        del M1; E1 = 分档(E1, D1).assign(段="2005-2014"); E1.to_parquet(p1.replace("_段1", "_段1档"))
        f2 = os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet"); s2 = sorted({n.split("'")[3] for n in pq.read_schema(f2).names if n.startswith("('close'")} - 留出 - set(ETF19))
        E2, D2 = 一段(f2, s2, "2015-01-01", "2021-12-31", None, 财报, "2015-2021")
        E = pd.concat([E1, 分档(E2, D2).assign(段="2015-2021")], ignore_index=True)
        E = E[E.档.notna()]; E.to_parquet(os.path.join(OUT, "事件_个股.parquet")); pd.concat([D1, D2]).to_parquet(os.path.join(OUT, "每月成交额.parquet"))
    E = pd.read_parquet(os.path.join(OUT, "事件_个股.parquet"))
    # ETF
    EE = []
    for s in ETF19:
        d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index().loc[:"2021-12-31"]; k = d.adjusted_close / d.close
        o, h, l, c, v = (d.open * k).to_numpy(float), (d.high * k).to_numpy(float), (d.low * k).to_numpy(float), d.adjusted_close.to_numpy(float), d.volume.to_numpy(float)
        mk = (d.index >= "2005-01-01")
        EE.append(算.日线习惯(s, d.index, o, h, l, c, v, 0.40 if s in 杠杆 else 0.20, None, np.asarray(mk)))
    EE = pd.concat(EE, ignore_index=True).assign(档="ETF", 段=lambda x: np.where(x.知道日.dt.year <= 2014, "2005-2014", "2015-2021")); EE.to_parquet(os.path.join(OUT, "事件_ETF.parquet"))
    # 头一小时（《856》第一步的小时线事件 + 那边的分档）
    Hh = pd.read_parquet(os.path.join(ROOT, "probe/脾气第二轮_1129/out/事件_小时.parquet")); Hh = Hh[Hh.习惯 == "头一小时同向"].copy(); Hh["习惯"] = 算.清单[18][0]
    MM = pd.read_parquet(os.path.join(ROOT, "probe/脾气第二轮_1129/out/每月_波动成交额.parquet")); MM = MM[MM.类 == "个股"].copy(); MM["月"] = MM.月.astype("period[M]") + 1
    MM["档"] = MM.groupby("月").成交额.transform(lambda x: pd.qcut(x.rank(method="first"), 3, labels=["小票", "中票", "大票"])).astype(str)
    Hh = Hh.assign(月=Hh.知道日.dt.to_period("M")).merge(MM[["票", "月", "档"]], on=["票", "月"], how="left")
    Hh.loc[Hh.票.isin(["SPY", "QQQ"]), "档"] = "ETF"; Hh = Hh[Hh.档.notna()].assign(段="2015-2021")
    ALL = pd.concat([E, EE, Hh], ignore_index=True)
    B = 汇总(ALL).assign(段="2005-2021"); B1 = 汇总(ALL[ALL.段 == "2005-2014"]).assign(段="2005-2014"); B2 = 汇总(ALL[ALL.段 == "2015-2021"]).assign(段="2015-2021")
    # 波动在所有票里排第几：给每个月底的「ATR 占股价」做截面分位（个股），基准写各档中位数所在的分位
    T = pd.concat([B, B1, B2]); T.to_csv(os.path.join(OUT, "基准表.csv"), index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300); print(B.to_string(index=False)); print("DONE")
