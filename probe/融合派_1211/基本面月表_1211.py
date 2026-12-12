# -*- coding: utf-8 -*-
"""《1031》第 2 件用的基本面月表（跑批-5 · 2026-12-11）：两段池子里每只票、每个月第一个交易日，当时已经能看到的基本面。

只用 accepted_at 的日期早于那一天的申报；同一期改过的，用那天以前最后一版（《685》同一套读法，改成纯 numpy 快一点）。
流量科目用最近四个季度（TTM）：最近一期是全年就用全年；是年初累计就用「上一个全年 + 今年累计 − 去年同期累计」；凑不齐用 18 个月内最近一个全年。
单季度数（营收、每股收益）：有三个月那期就用；没有就用累计相减（例如九个月 − 六个月，全年 − 九个月）。
市值：上个月最后一个交易日没折算的收盘价（没折算的日线优先，没有的用小时线） × 申报封面上的流通股数（按封面日期到那天之间的拆股系数折算）。
企业价值 = 市值 + 长期债 + 一年内到期的债 + 短期借款 − 现金。
用法：python3 基本面月表_1211.py；输出 $XING_CACHE/基本面月表_并_1212.parquet（并了退市补的财报）；并退市补=0 时输出原来的 基本面月表_1211.parquet
"""
import os, json, gzip, time, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); CACHE = os.environ.get("XING_CACHE", "/tmp/w"); FD = os.path.join(ROOT, "fundamentals_ext")
流量 = ["NetIncome", "OperatingCashFlow", "EBIT", "OperatingIncomeLoss", "Revenue", "DilutedEPS", "DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet",
        "PaymentsOfDividends", "DividendsPaid", "PaymentsOfDividendsCommonStock", "PaymentsForRepurchaseOfCommonStock", "ShareRepurchase",
        "GrossProfit", "PaymentsToAcquirePropertyPlantAndEquipment"]
时点 = ["StockholdersEquity", "CurrentAssets", "CurrentLiabilities", "PropertyPlantAndEquipmentNet", "LongTermDebt", "DebtCurrent", "ShortTermBorrowings",
        "CashAndCashEquivalentsAtCarryingValue", "TotalAssets"]
D0 = np.datetime64("1970-01-01")


def 天(s):
    return (np.array(s, dtype="datetime64[D]") - D0).astype(np.int64)


def 读(path):
    J = json.load(gzip.open(path)); fv = J["financial_versions"]; out = {}
    for k in 流量 + 时点:
        rs = [r for r in (fv.get(k) or []) if r.get("accepted_at") and r.get("period_end") and r.get("value") is not None]
        if not rs: continue
        st = np.array([天([r["period_start"]])[0] if r.get("period_start") else -1 for r in rs]); en = 天([r["period_end"] for r in rs])
        ac = 天([r["accepted_at"][:10] for r in rs]); v = np.array([float(r["value"]) for r in rs])
        o = np.argsort(ac, kind="stable"); out[k] = (st[o], en[o], v[o], ac[o])
    dei = (J.get("raw_tags") or {}).get("dei:EntityCommonStockSharesOutstanding|shares") or []
    dei = [r for r in dei if r[2] and r[6] and r[0]]
    if dei:
        en = 天([r[2] for r in dei]); ac = 天([r[6] for r in dei]); v = np.array([float(r[0]) for r in dei]); o = np.argsort(ac, kind="stable")
        out["封面股数"] = (np.full(len(v), -1)[o], en[o], v[o], ac[o])
    return out


def 当时(a, D):
    st, en, v, ac = a; m = ac < D
    if not m.any(): return None
    d = {}
    for s, e, x in zip(st[m], en[m], v[m]): d[(s, e)] = x          # 按申报先后排过，后面的盖前面的
    return d


def ttm(F, k, D):
    if k not in F: return np.nan
    d = 当时(F[k], D)
    if not d: return np.nan
    rec = [(s, e, x) for (s, e), x in d.items() if s >= 0 and e >= D - 550]
    if not rec: return np.nan
    E = max(r[1] for r in rec); now = [r for r in rec if r[1] == E]
    fy = [r for r in now if r[1] - r[0] >= 350]
    if fy: return fy[0][2]
    y = max(now, key=lambda r: r[1] - r[0]); dur = y[1] - y[0]
    if dur >= 80:
        pfy = [r for r in rec if r[1] - r[0] >= 350 and abs(r[1] - (y[0] - 1)) <= 10]
        py = [r for r in rec if abs(r[1] - (E - 365)) <= 12 and abs((r[1] - r[0]) - dur) <= 12]
        if pfy and py: return pfy[0][2] + y[2] - py[0][2]
    fy2 = [r for r in rec if r[1] - r[0] >= 350]
    return max(fy2, key=lambda r: r[1])[2] if fy2 else np.nan


def 时(F, k, D):
    if k not in F: return np.nan
    d = 当时(F[k], D)
    if not d: return np.nan
    rec = [(e, x) for (s, e), x in d.items() if e >= D - 550]
    return max(rec)[1] if rec else np.nan


def 单季(F, k, D, n=13):
    """最近 n 个季度的单季度数（按季末排，新的在后）。"""
    if k not in F: return []
    d = 当时(F[k], D)
    if not d: return []
    rec = [(s, e, x) for (s, e), x in d.items() if s >= 0 and e >= D - 1500]
    by = {}
    for s, e, x in rec: by.setdefault(e, []).append((e - s, s, x))
    q = {}
    for e, lst in by.items():
        for dur, s, x in lst:
            if 80 <= dur <= 100: q[e] = x
    for e, lst in by.items():
        if e in q: continue
        for dur, s, x in sorted(lst):
            if dur < 150: continue
            prev = [(s2, e2, x2) for (s2, e2, x2) in rec if s2 == s and abs((e - e2) - 91) <= 12 and abs((e2 - s2) - (dur - 91)) <= 15]
            if prev: q[e] = x - prev[0][2]; break
    es = sorted(q)[-n:]
    return [(e, q[e]) for e in es]


if __name__ == "__main__":
    t0 = time.time()
    syms = set()
    for g in ("一", "二"):
        syms |= set(np.load(os.path.join(ROOT, f"probe/大盘强弱换尺子_1201/数_{g}.npz"), allow_pickle=True)["syms"])
    dirs = {}
    并 = os.environ.get("并退市补", "1") == "1"      # 《1037》起默认把数据组 12-11 补的退市公司财报并进来（《924》）
    for base in ([FD, os.path.join(ROOT, "fundamentals_ext_退市补_1211")] if 并 else [FD]):
        for d in os.listdir(base):
            if not os.path.exists(os.path.join(base, d, "fundamentals.json.gz")): continue
            s = d.split("__")[0]
            if s in syms: dirs.setdefault(s, []).append(os.path.join(base, d))
    RA = pd.read_parquet(os.path.join(CACHE, "月末原价_合_1211.parquet")); RA["m"] = RA.date.dt.to_period("M")
    RA = {s: g.set_index("m") for s, g in RA.groupby("symbol")}
    月 = pd.period_range("2009-01", "2021-12", freq="M"); rows = []
    for n, (s, ds) in enumerate(sorted(dirs.items())):
        Fs = []
        for d in ds:
            try: Fs.append(读(os.path.join(d, "fundamentals.json.gz")))
            except Exception: pass
        if not Fs: continue
        F = max(Fs, key=lambda f: sum(len(v[2]) for v in f.values()))
        ra = RA.get(s)
        for m in 月:
            D = int((np.datetime64(m.start_time.date()) - D0).astype(np.int64))
            ni, ocf = ttm(F, "NetIncome", D), ttm(F, "OperatingCashFlow", D)
            ebit = ttm(F, "EBIT", D)
            if not np.isfinite(ebit): ebit = ttm(F, "OperatingIncomeLoss", D)
            eq_, ca, cl, ppe, ltd, dc, stb, cash, ta = (时(F, k, D) for k in 时点)
            mc = np.nan
            if ra is not None and (m - 1) in ra.index and "封面股数" in F:
                px, af_t = ra.loc[m - 1, "close"], ra.loc[m - 1, "af"]
                d = 当时(F["封面股数"], D)
                if d:
                    rec = [(e, x) for (st_, e), x in d.items() if e >= D - 550 and x > 0]
                    if rec:
                        e, sh = max(rec); me = pd.Period(np.datetime64(int(e), "D").astype("datetime64[D]").astype(str)[:7], "M")
                        af_c = ra.af[ra.index <= me].iloc[-1] if (ra.index <= me).any() else af_t
                        mc = px * sh * af_c / af_t
            债 = np.nansum([ltd, dc, stb]); ev = mc + 债 - (cash if np.isfinite(cash) else 0) if np.isfinite(mc) else np.nan
            rev = 单季(F, "Revenue", D); eps = 单季(F, "DilutedEPS", D)
            def 同比(q):
                g = []
                for i in range(len(q)):
                    e, x = q[i]; pr = [x2 for (e2, x2) in q if abs((e - e2) - 365) <= 15]
                    g.append((e, (x - pr[0]) / abs(pr[0]) if pr and pr[0] != 0 else np.nan, x - pr[0] if pr else np.nan))
                return g
            gr, ge = 同比(rev), 同比(eps)
            row = dict(票=s, 月=str(m), ROE=ni / eq_ if np.isfinite(eq_) and eq_ > 0 else np.nan, 经营现金流=ocf, EBIT=ebit, 市值=mc, 企业价值=ev,
                       ROC=ebit / ((ca - cl if np.isfinite(ca) and np.isfinite(cl) else 0) + (ppe if np.isfinite(ppe) else 0))
                       if np.isfinite(ebit) and ((np.isfinite(ca) and np.isfinite(cl)) or np.isfinite(ppe)) and ((ca - cl if np.isfinite(ca) and np.isfinite(cl) else 0) + (ppe if np.isfinite(ppe) else 0)) > 0 else np.nan,
                       EBIT除企业价值=ebit / ev if np.isfinite(ebit) and np.isfinite(ev) and ev > 0 else np.nan)
            # 第 F 种（奥肖内西趋势价值）要的
            row["净利TTM"] = ni; row["净资产"] = eq_; row["营收TTM"] = ttm(F, "Revenue", D)
            da = ttm(F, "DepreciationDepletionAndAmortization", D)
            if not np.isfinite(da): da = ttm(F, "DepreciationAmortizationAndAccretionNet", D)
            row["折旧摊销TTM"] = da
            dv = np.nan
            for k in ("PaymentsOfDividends", "DividendsPaid", "PaymentsOfDividendsCommonStock"):
                dv = ttm(F, k, D)
                if np.isfinite(dv): break
            bb = np.nan
            for k in ("PaymentsForRepurchaseOfCommonStock", "ShareRepurchase"):
                bb = ttm(F, k, D)
                if np.isfinite(bb): break
            row["分红TTM"] = dv; row["回购TTM"] = bb
            # 《1037》G2、G5 要的：毛利、资本开支（四季）；单季营业利润和营收的同比（营业利润率比去年同季高没高）
            row["毛利TTM"] = ttm(F, "GrossProfit", D); row["资本开支TTM"] = ttm(F, "PaymentsToAcquirePropertyPlantAndEquipment", D); row["总资产"] = ta
            oi = 单季(F, "OperatingIncomeLoss", D)
            if not oi: oi = 单季(F, "EBIT", D)
            rq = dict(rev); m0 = np.nan
            if oi and rev:
                e0, o0 = oi[-1]; pr = [(e2, x2) for (e2, x2) in oi if abs((e0 - e2) - 365) <= 15]
                r0 = rq.get(e0); rp = [x2 for (e2, x2) in rev if pr and abs(e2 - pr[0][0]) <= 5]
                if pr and r0 and rp and r0 > 0 and rp[0] > 0: m0 = o0 / r0 - pr[0][1] / rp[0]
            row["营业利润率比去年同季高了"] = m0
            for i in range(4):
                row[f"营收同比{i}"] = gr[-1 - i][1] if len(gr) > i else np.nan; row[f"EPS同比{i}"] = ge[-1 - i][1] if len(ge) > i else np.nan
            row["最近季末"] = str(np.datetime64(int(rev[-1][0]), "D")) if rev else ""
            # 第 E 种要的：每股收益比去年同季的变化，最近 8 个
            for i in range(9):
                row[f"EPS同比差{i}"] = ge[-1 - i][2] if len(ge) > i else np.nan
            rows.append(row)
        if n % 200 == 0: print(n, s, round(time.time() - t0), "秒", flush=True)
    X = pd.DataFrame(rows); X.to_parquet(os.path.join(CACHE, "基本面月表_并_1212.parquet" if 并 else "基本面月表_1211.parquet")); print("存好", len(X), X.票.nunique(), round(time.time() - t0))
