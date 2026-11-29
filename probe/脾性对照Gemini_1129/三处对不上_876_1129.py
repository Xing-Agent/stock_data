# -*- coding: utf-8 -*-
"""《876》三处对不上：同一批票、同一段时间、同一种习惯，Gemini 的写法（《803》）和跑批的写法（《651》《653》）各猜一遍「后面 3 个月」，看谁准。引擎外。
习惯用 Gemini 第一批的定义（《801》问 1 第 2、3、4 个），都只用当天及以前的数，ATR = 前一天的 14 日平均真实波幅：
  跳空当天补 / 跳空3天内补：|开 − 前收| > 0.5 倍 ATR，去掉财报反应日（财报日期只有 2014 年起，2005–2013 去不掉，两种写法用同一批，公平）。
  回调离21日指数线：SMA20 > SMA50 时，最低价比前后各 2 天都低的那天，(最低价 − EMA21) ÷ ATR（负数 = 在线下面）。知道日 = 后 2 天。
  跌破21日线的穿刺深度：上面那些回调低点里，最低价跌破 EMA21、并且 3 天内收盘收回 EMA21 上面的，(EMA21 − 最低价) ÷ ATR。知道日 = 收回那天（最晚第 3 天）。
  假突破当天跌回 / 假突破3天内跌回：最高价 > 前 20 天最高价，当天收盘跌回它下面；3 天内（t ~ t+2）有一天收盘跌回。
票：2005–2014 = 丁补全的池子（《695》掩膜，先剔掉《875》那 5 只的那几段）；2015–2021 = 并池2004 面板 + 同一条在池规则。19 只 ETF 单列。留出池不碰，美股到 2021-12-31。
每个月 m（只用 m 月以前、结果已经知道的事件）猜「m 月起 3 个月」的平均（那 3 个月至少 5 次才算）。猜法：
  窗口：G180 = 最近 180 个交易日，越近越重（半衰期 60 个交易日；按月近似：第 j 个月以前的那个月权重 0.5^((j−0.5)×21/60)，取最近 9 个月）；
        M12 = 最近 12 个月、不加权；全史 = m 月以前全部。
  和谁掺：波动十分位 = 同一个月、按上个月底 ATR÷股价分十档的同档所有票的同一窗口平均（Gemini 的对照组）；成交额三档 = 同一个月同一成交额三分之一的所有票的同一窗口平均（跑批的写法）。
  掺多少：k = 12（Gemini）/ k = 50（跑批）/ 不掺（只用它自己）/ 只用同类平均。掺法 =（次数 × 自己 + k × 同类）÷（次数 + k），次数用窗口里的实际次数（不加权）。
分组：大票 = 上个月底 60 天日均成交额 > 5,000 万美元（Gemini 的门槛；没有市值数据，市值那一条没用上）；小票 = 其余；ETF。"""
import os, sys, json, importlib.util, numpy as np, pandas as pd, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
sp = importlib.util.spec_from_file_location("基", os.path.join(ROOT, "probe/脾性表_1129/基准表_1129.py")); 基 = importlib.util.module_from_spec(sp); sp.loader.exec_module(基)
ETF19 = 基.ETF19
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}
习惯们 = ["跳空当天补", "跳空3天内补", "回调离21日指数线", "跌破21日线的穿刺深度", "假突破当天跌回", "假突破3天内跌回"]


def 事件(s, idx, o, h, l, c, v, mk, 财报日):
    n = len(c); idx = pd.DatetimeIndex(idx); pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0); A = np.r_[np.nan, pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()[:-1]]
    ok = mk & np.isfinite(A) & (A > 0); out = []
    def add(t, 名, val):
        t = np.asarray(t, int)
        if len(t): out.append(pd.DataFrame({"票": s, "知道日": idx[np.minimum(t, n - 1)], "习惯": 名, "值": np.asarray(val, "float32")}))
    非财报 = np.ones(n, bool)
    if 财报日 is not None and len(财报日): k = idx.searchsorted(pd.DatetimeIndex(财报日)); k = k[k < n]; 非财报[k] = False
    g = (o - pc) / A; t = np.where(ok & 非财报 & np.isfinite(g) & (np.abs(g) > 0.5))[0]
    add(t, "跳空当天补", np.where(g[t] > 0, l[t] <= pc[t], h[t] >= pc[t])); t3 = t[t + 2 < n]
    if len(t3):
        lm = np.minimum.reduce([l[t3], l[t3 + 1], l[t3 + 2]]); hm = np.maximum.reduce([h[t3], h[t3 + 1], h[t3 + 2]]); add(t3 + 2, "跳空3天内补", np.where(g[t3] > 0, lm <= pc[t3], hm >= pc[t3]))
    s20 = pd.Series(c).rolling(20, min_periods=20).mean().to_numpy(); s50 = pd.Series(c).rolling(50, min_periods=50).mean().to_numpy(); e21 = pd.Series(c).ewm(span=21, adjust=False, min_periods=21).mean().to_numpy()
    lo5 = pd.Series(l).rolling(5, center=True).min().to_numpy(); sw = np.where(ok & (s20 > s50) & np.isfinite(lo5) & (l == lo5) & np.isfinite(e21))[0]; sw = sw[sw + 3 < n]
    add(sw + 2, "回调离21日指数线", (l[sw] - e21[sw]) / A[sw])
    pi = sw[l[sw] < e21[sw]]; rec = []
    for t in pi:                                                        # 跌破那天起 3 天内（t ~ t+2）有一天收盘收回 EMA21 上面
        if any(c[t + j] > e21[t + j] for j in (0, 1, 2)): rec.append((t + 2, (e21[t] - l[t]) / A[t]))   # 低点要到 t+2 才认得出来，知道日 = t+2
    if rec: add([r[0] for r in rec], "跌破21日线的穿刺深度", [r[1] for r in rec])
    ph = pd.Series(h).shift(1).rolling(20, min_periods=20).max().to_numpy(); t = np.where(ok & np.isfinite(ph) & (h > ph))[0]
    add(t, "假突破当天跌回", c[t] < ph[t]); t3 = t[t + 2 < n]
    if len(t3): add(t3 + 2, "假突破3天内跌回", (np.minimum.reduce([c[t3], c[t3 + 1], c[t3 + 2]]) < ph[t3]))
    dv = pd.Series(c * v, index=idx).rolling(60, min_periods=20).mean(); ap = pd.Series(A / c, index=idx)
    M = pd.DataFrame({"成交额": dv.groupby(idx.to_period("M")).last(), "波动": ap.groupby(idx.to_period("M")).last(), "在池": pd.Series(mk, index=idx).groupby(idx.to_period("M")).any()})
    M["票"] = s; M = M.reset_index().rename(columns={"index": "月"}); M.columns = ["月"] + list(M.columns[1:])
    return (pd.concat(out, ignore_index=True) if out else None), M


def 抽():
    hold = json.load(open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8")); 留出 = set(hold["留出池名单"]); 财报 = 基.财报表()
    EV = []; MM = []
    f1 = os.path.join(ROOT, "probe/补退市池_1129/面板_补退市_1129.parquet"); M1 = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/流动性池掩膜2004补退市_中_1129.parquet"))
    for s, d in 剔875.items():
        if s in M1.columns: M1.loc[M1.index <= d, s] = False
    f2 = os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet")
    for 段, f, syms, lo, hi in (("2005-2014", f1, sorted(set(M1.columns[M1.any()]) - 留出), "2005-01-01", "2014-12-31"),
                                ("2015-2021", f2, sorted({n.split("'")[3] for n in pq.read_schema(f2).names if n.startswith("('close'")} - 留出 - set(ETF19)), "2015-01-01", "2021-12-31")):
        for b in range(0, len(syms), 250):
            ss = syms[b:b + 250]; W = 基.读批(f, ss, ("open", "high", "low", "close", "volume"), "2003-06-01", hi); 批 = []
            for s in ss:
                try: o, h, l, c, v = (W[(x, s)].to_numpy(float) for x in ("open", "high", "low", "close", "volume"))
                except KeyError: continue
                idx = W.index; inwin = (idx >= pd.Timestamp(lo)) & (idx <= pd.Timestamp(hi))
                if 段 == "2005-2014": mk = (M1[s].reindex(idx).fillna(False).to_numpy(bool) if s in M1.columns else np.zeros(len(idx), bool)) & inwin
                else:
                    dv20 = pd.Series(c * v).rolling(20, min_periods=20).mean().to_numpy(); mk = (c >= 5) & (dv20 >= 1e7) & (np.cumsum(np.isfinite(c)) >= 60) & inwin
                if not mk.any(): continue
                e, M = 事件(s, idx, o, h, l, c, v, mk, 财报.get(s))
                if e is not None: 批.append(e)
                MM.append(M[M.在池].assign(类="个股"))
            if 批:
                x = pd.concat(批, ignore_index=True); x["票"] = x.票.astype("category"); x["习惯"] = x.习惯.astype("category"); EV.append(x)
            print(段, b + len(ss), len(syms), flush=True); del W
    for s in ETF19:
        d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index().loc[:"2021-12-31"]; k = d.adjusted_close / d.close
        e, M = 事件(s, d.index, (d.open * k).to_numpy(float), (d.high * k).to_numpy(float), (d.low * k).to_numpy(float), d.adjusted_close.to_numpy(float), d.volume.to_numpy(float), np.asarray(d.index >= "2005-01-01"), None)
        if e is not None: EV.append(e.astype({"票": "category", "习惯": "category"}))
        MM.append(M.assign(类="ETF"))
    E = pd.concat([x.astype({"票": str, "习惯": str}) for x in EV], ignore_index=True); MMx = pd.concat(MM, ignore_index=True)
    E.to_parquet(os.path.join(OUT, "事件.parquet")); MMx.to_parquet(os.path.join(OUT, "每月.parquet")); return E, MMx


def 比(E, MM):
    E = E[E.知道日.dt.year >= 2005].assign(月=E.知道日.dt.to_period("M")); g = E.groupby(["习惯", "票", "月"]).值.agg(["sum", "count"]).reset_index()
    allm = pd.period_range("2005-01", "2021-12", freq="M"); T = len(allm); pos = {p: i for i, p in enumerate(allm)}
    syms = sorted(g.票.unique()); si = {s: i for i, s in enumerate(syms)}; N = len(syms)
    # 每月的分组（用上个月底的数）
    MM = MM.copy(); MM["月"] = MM.月.astype("period[M]") + 1; MM = MM[MM.月.isin(allm) & MM.票.isin(si)]
    组 = np.full((T, N), "", object); 档10 = np.full((T, N), -1); 档3 = np.full((T, N), -1)
    for cl, x in MM.groupby("类"):
        for m, y in x.groupby("月"):
            ti = pos[m]; jj = y.票.map(si).to_numpy()
            if cl == "ETF": 组[ti, jj] = "ETF"; 档10[ti, jj] = 100; 档3[ti, jj] = 100; continue
            组[ti, jj] = np.where(y.成交额.to_numpy() > 5e7, "大票", "小票")
            v = y.波动.rank(method="first"); 档10[ti, jj] = pd.qcut(v, 10, labels=False).to_numpy() if len(y) >= 10 else -1
            d = y.成交额.rank(method="first"); 档3[ti, jj] = pd.qcut(d, 3, labels=False).to_numpy() if len(y) >= 3 else -1
    w9 = np.array([0.5 ** ((j - 0.5) * 21 / 60) for j in range(1, 10)])
    rows = []
    for hb, x in g.groupby("习惯"):
        S = np.zeros((T, N)); C = np.zeros((T, N)); ti = x.月.map(pos).to_numpy(); jj = x.票.map(si).to_numpy(); S[ti, jj] = x["sum"].to_numpy(); C[ti, jj] = x["count"].to_numpy()
        cS = np.vstack([np.zeros(N), np.cumsum(S, 0)]); cC = np.vstack([np.zeros(N), np.cumsum(C, 0)])
        res = []
        for m in range(24, T - 2):
            fS = cS[m + 3] - cS[m]; fC = cC[m + 3] - cC[m]; 目 = np.where(fC >= 5, fS / np.maximum(fC, 1), np.nan)
            wS = sum(w9[j] * S[m - 1 - j] for j in range(9)); wC = sum(w9[j] * C[m - 1 - j] for j in range(9)); n9 = cC[m] - cC[m - 9]
            win = {"G180": (wS, wC, n9), "M12": (cS[m] - cS[m - 12], cC[m] - cC[m - 12], cC[m] - cC[m - 12]), "全史": (cS[m], cC[m], cC[m])}
            # 同一批票月：三种窗口都够数（180 天窗口里 ≥ 12 次，Gemini 的门槛最严）、后面 3 个月 ≥ 5 次、有分组
            ok = np.isfinite(目) & (n9 >= 12) & (组[m] != "")
            if not ok.any(): continue
            preds = {}
            for wn, (a, bb, nn) in win.items():
                own = a / np.maximum(bb, 1e-12)
                for 同类名, 档 in (("波动十分位", 档10[m]), ("成交额三档", 档3[m])):
                    peer = np.full(N, np.nan)
                    for q in np.unique(档[档 >= 0]):
                        mm = 档 == q; tb = bb[mm].sum()
                        if tb > 0: peer[mm] = a[mm].sum() / tb
                    for kn, k in (("k=12", 12), ("k=50", 50), ("不掺", 0), ("只用同类", None)):
                        preds[(wn, 同类名, kn)] = peer if k is None else (own if k == 0 else (nn * own + k * peer) / (nn + k))
            ok &= np.all([np.isfinite(v) for v in preds.values()], axis=0)
            for key, pr in preds.items(): res.append((m, *key, 组[m][ok], (pr[ok] - 目[ok]) ** 2))
        D = []
        for (m, wn, 同类名, kn, gg, e2) in res:
            for G in ("大票", "小票", "ETF"):
                z = gg == G
                if z.sum() >= 3: D.append((m, wn, 同类名, kn, G, e2[z].sum(), z.sum()))
        D = pd.DataFrame(D, columns=["m", "窗口", "和谁掺", "掺多少", "组", "误差和", "票月"]); D["段"] = np.where(allm[D.m].year <= 2014, "2005-2014", "2015-2021")
        def agg(D):
            A = D.groupby(["组", "窗口", "和谁掺", "掺多少"]).agg(票月=("票月", "sum"), 误差和=("误差和", "sum")).reset_index(); A["猜错"] = A.误差和 / A.票月
            ref = A[(A.窗口 == "G180") & (A.和谁掺 == "波动十分位") & (A.掺多少 == "k=12")].set_index("组").猜错
            A["比Gemini写法少猜错pct"] = ((1 - A.猜错 / A.组.map(ref)) * 100).round(1); return A.drop(columns="误差和")
        A = pd.concat([agg(D).assign(段="2005-2021"), agg(D[D.段 == "2005-2014"]).assign(段="2005-2014"), agg(D[D.段 == "2015-2021"]).assign(段="2015-2021")])
        rows.append(A.assign(习惯=hb)); print(hb, flush=True)
    R = pd.concat(rows); R.to_csv(os.path.join(OUT, "表_三处对不上_全.csv"), index=False); return R


if __name__ == "__main__":
    if os.path.exists(os.path.join(OUT, "事件.parquet")): E = pd.read_parquet(os.path.join(OUT, "事件.parquet")); MM = pd.read_parquet(os.path.join(OUT, "每月.parquet"))
    else: E, MM = 抽()
    R = 比(E, MM); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 400)
    print("DONE")
