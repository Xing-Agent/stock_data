# -*- coding: utf-8 -*-
"""《856》第三步（Lin 11-29 12:58 同意）：拿稳的两种习惯去调进场，比三组 —— 照它自己的、照所有票的、换别的票的（200 次）。引擎外。
「它自己的数」= 第四步程序在那个月给的「掺着用」的数：(变点以后次数 × 变点以后平均 + 50 × 所有票平均) ÷ (变点以后次数 + 50)，只用那个月以前的事。
票：研发池个股（同第一步，动态选）。美股到 2021-12-31。

一、跳空（日线，2005–2021）：开盘比前收高 > 0.5 倍 ATR 的日子做多。
  两种进法：「开盘就进」= 开盘价买；「等回补」= 在前一天收盘价挂买单，当天最低价碰到才成交，没碰到这次就不做。
  止损 = min(前一天最低价, 前收盘) − 0.5 倍 ATR（两种一样）；出场：1.5R 平一半、剩下挪到成本，最多 120 天（同《543》）。单边 5 个基点。
  怎么选：这只票「跳空当天补」的比例 ≥ 门槛就等回补，否则开盘就进。门槛 0.5（另试 0.4、0.6）。
  照所有票的 = 用同一个月所有票的平均比例来选（所有票同一个选法）；换别的票的 = 随机换一只同月有数的别的票的比例，抽 200 次。另报「全都开盘进」「全都等回补」。
二、头一小时（小时线，2015–2021）：10:30 那根收盘时，跟着头一根的方向进（涨就做多、跌就做空），拿到当天收盘。
  每笔成绩 =（收盘 ÷ 10:30 收盘 − 1）× 方向，单位是百分比（日内单，不设止损，没扣成本；一来一回约 0.1%）。
  （第一版按「÷ 前一天日线 ATR」算，被 ATR 极小、当天又大涨大跌的几天带偏，平均数失真，改成百分比。）
  怎么选：这只票「头一小时同向」的比例 ≥ 当月所有票的平均，才跟；否则这一天不做。照所有票的 = 每只票都一样，相当于全都跟。换别的票的 = 拿别的票的比例来判。"""
import os, sys, glob, json, importlib.util, numpy as np, pandas as pd, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); D = os.path.join(HERE, "out"); OUT = os.path.join(D, "第三步"); os.makedirs(OUT, exist_ok=True)
sp = importlib.util.spec_from_file_location("S1", os.path.join(HERE, "第一步_抽事件_1129.py")); S1 = importlib.util.module_from_spec(sp); sp.loader.exec_module(S1)
sp = importlib.util.spec_from_file_location("F", os.path.join(ROOT, "probe/每只票的脾气_1129/筛子加在突破上_859_1129.py")); F = importlib.util.module_from_spec(sp); sp.loader.exec_module(F)
RNG = np.random.default_rng(8563); K = 50


def 抽别的票(P, mm, n_rep=200):
    """每一次事件，从同一个月有数的票里随机挑一只，取它的「掺」。一次抽完 n_rep 次，返回 (n_rep, 事件数)。"""
    Q = P.reset_index(); Q = Q[Q.月.isin(set(mm))]; grp = Q.groupby("月").掺.apply(np.array)
    keys = list(grp.index); off = np.cumsum([0] + [len(v) for v in grp]); flat = np.concatenate(grp.to_list()); pos = {k: i for i, k in enumerate(keys)}
    gi = np.array([pos[k] for k in mm]); lo = off[gi]; ln = off[gi + 1] - lo
    for _ in range(n_rep): yield flat[lo + (RNG.random(len(mm)) * ln).astype(int)]     # 一次一轮，省内存


def 脾气表(习惯):
    R = pd.read_parquet(os.path.join(D, "第四步_每月状态_z2.0.parquet"), columns=["票", "习惯", "类", "月", "所有票平均", "变点以后次数", "变点以后平均"])
    R = R[(R.习惯 == 习惯) & (R.类 == "个股")].copy()
    R["掺"] = np.where(np.isfinite(R.变点以后平均), (R.变点以后次数 * R.变点以后平均 + K * R.所有票平均) / (R.变点以后次数 + K), R.所有票平均)
    return R.set_index(["票", "月"])[["掺", "所有票平均"]]


def 跳空():
    yrs, dev = S1.个股(); P = 脾气表("跳空当天补"); 月票 = P.reset_index().groupby("月").票.apply(list).to_dict()
    f = os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet"); have = set(pq.read_schema(f).names); syms = sorted(yrs); rows = []
    for b in range(0, len(syms), 300):
        ss = syms[b:b + 300]; cols = [f"('{x}', '{s}')" for s in ss for x in ("open", "high", "low", "close") if f"('{x}', '{s}')" in have]
        W = pq.read_table(f, columns=cols + ["date"]).to_pandas(); W = W.set_index("date") if "date" in W.columns else W; W.index = pd.to_datetime(W.index); W = W.loc[:S1.END]
        if not isinstance(W.columns, pd.MultiIndex): W.columns = pd.MultiIndex.from_tuples([tuple(x.strip("()' ").replace("'", "").split(", ")) for x in W.columns])
        for s in ss:
            try: o, h, l, c = (W[(x, s)].to_numpy(float) for x in ("open", "high", "low", "close"))
            except KeyError: continue
            pc = np.r_[np.nan, c[:-1]]; pl = np.r_[np.nan, l[:-1]]; tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
            A = np.r_[np.nan, pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()[:-1]]
            t_ = np.where(np.isfinite(A) & (A > 0) & ((o - pc) > 0.5 * A) & np.isfinite(pl))[0]
            for t in t_:
                d = W.index[t]
                if d.year not in yrs[s] or d.year < 2006: continue
                m = str(d.to_period("M")); S = min(pl[t], pc[t]) - 0.5 * A[t]
                R1, _ = F.出场(o, h, l, c, t, o[t], S)
                R2 = F.出场(o, h, l, c, t, pc[t], S)[0] if l[t] <= pc[t] else np.nan
                rows.append((s, d, m, float(R1), float(R2)))
        print("跳空", b + len(ss), len(rows), flush=True); del W
    X = pd.DataFrame(rows, columns=["票", "日", "月", "开盘进R", "等回补R"])
    X = X.join(P, on=["票", "月"]).dropna(subset=["掺"]); X["段"] = np.where(X.日.dt.year <= 2014, "2006-2014", "2015-2021")
    out = []
    for th in (0.4, 0.5, 0.6):
        for sg, x in list(X.groupby("段")) + [("2006-2021", X)]:
            def 成绩(wait):                                         # wait: 布尔数组，True = 等回补
                r = np.where(wait, x.等回补R, x.开盘进R); r = r[np.isfinite(r)]; return r
            res = {"照它自己的": 成绩((x.掺 >= th).to_numpy()), "照所有票的": 成绩((x.所有票平均 >= th).to_numpy()),
                   "全都开盘进": 成绩(np.zeros(len(x), bool)), "全都等回补": 成绩(np.ones(len(x), bool))}
            for nm, r in res.items(): out.append(dict(门槛=th, 段=sg, 选法=nm, 跳空次数=len(x), 做了几笔=len(r), 每笔R=round(r.mean(), 3), 总R=round(r.sum(), 1), 赚钱笔pct=round((r > 0).mean() * 100, 1)))
            # 换别的票：每一次跳空，随机换一只同月的别的票的比例
            mm = x.月.to_numpy(); per = []; per_t = []
            for pr in 抽别的票(P, mm):
                r = 成绩(pr >= th); per.append(r.mean()); per_t.append(r.sum())
            own = res["照它自己的"]
            out.append(dict(门槛=th, 段=sg, 选法="换别的票的（200 次中位）", 跳空次数=len(x), 每笔R=round(np.median(per), 3), 总R=round(np.median(per_t), 1),
                            换票_每笔R_5到95=f"{np.percentile(per, 5):.3f}~{np.percentile(per, 95):.3f}", 照自己排在换票第几分位_每笔=round((np.array(per) < own.mean()).mean() * 100, 1),
                            照自己排在换票第几分位_总R=round((np.array(per_t) < own.sum()).mean() * 100, 1)))
            print(th, sg, flush=True)
    return pd.DataFrame(out), X


def 头一小时():
    yrs, dev = S1.个股(); P = 脾气表("头一小时同向"); 月票 = P.reset_index().groupby("月").票.apply(list).to_dict()
    fs = sorted(f for f in glob.glob(os.path.join(ROOT, "market_ext_1105/小时线_1119/全量_2015_2025/*.parquet")) if os.path.basename(f)[:4] <= "2021"); parts = []
    for f in fs:                                                       # 逐个文件算，只留每天的头一根开收和全天收盘，省内存
        t = pq.read_table(f, columns=["symbol", "time_utc", "session", "open_adj", "close_adj"]).to_pandas(); t = t[(t.session == "regular") & t.symbol.isin(set(yrs))].drop(columns="session")
        t["日"] = t.time_utc.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize(); t = t.sort_values(["symbol", "time_utc"])
        parts.append(t.groupby(["symbol", "日"]).agg(o1=("open_adj", "first"), c1=("close_adj", "first"), cd=("close_adj", "last"), k=("close_adj", "size")).reset_index()); del t
    G = pd.concat(parts, ignore_index=True); del parts
    G = G[(G.k >= 5) & (G.c1 != G.o1)]
    # 日线 ATR（前一天的）
    f = os.path.join(ROOT, "probe/并池2004_1107/ohlcv_panel_newpool.parquet"); have = set(pq.read_schema(f).names); A = []
    syms = sorted(set(G.symbol))
    for b in range(0, len(syms), 300):
        ss = syms[b:b + 300]; cols = [f"('{x}', '{s}')" for s in ss for x in ("high", "low", "close") if f"('{x}', '{s}')" in have]
        W = pq.read_table(f, columns=cols + ["date"]).to_pandas(); W = W.set_index("date") if "date" in W.columns else W; W.index = pd.to_datetime(W.index); W = W.loc["2014-10-01":S1.END]
        if not isinstance(W.columns, pd.MultiIndex): W.columns = pd.MultiIndex.from_tuples([tuple(x.strip("()' ").replace("'", "").split(", ")) for x in W.columns])
        for s in ss:
            try: h, l, c = (W[(x, s)].to_numpy(float) for x in ("high", "low", "close"))
            except KeyError: continue
            pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
            A.append(pd.DataFrame({"symbol": s, "日": W.index, "A": np.r_[np.nan, pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()[:-1]]}))
        del W
    G = G.merge(pd.concat(A), on=["symbol", "日"], how="left").dropna(subset=["A"]); G = G[G.A > 0]
    # 改成百分比：按倍 ATR 算会被 ATR 极小的几天带偏
    G["跟着走"] = np.sign(G.c1 - G.o1) * (G.cd / G.c1 - 1) * 100; G["月"] = G.日.dt.to_period("M").astype(str); G = G.rename(columns={"symbol": "票"})
    G = G[[y in yrs.get(s, ()) for s, y in zip(G.票, G.日.dt.year)]]
    X = G.join(P, on=["票", "月"]).dropna(subset=["掺"]); x = X; r_all = x.跟着走.to_numpy(); own_m = (x.掺 >= x.所有票平均).to_numpy(); r_own = r_all[own_m]
    mm = x.月.to_numpy(); base = x.所有票平均.to_numpy(); per = []; per_n = []
    for pr in 抽别的票(P, mm):
        m = pr >= base; per.append((r_all[m] > 0).mean() * 100); per_n.append(m.sum())     # 换票比「顺着走的占比」，不受极端值影响
    med = lambda r: round(float(np.median(r)), 4); trim = lambda r: round(float(r[(r > np.quantile(r, .01)) & (r < np.quantile(r, .99))].mean()), 4)
    out = [dict(选法="照所有票的（全都跟）", 天数=len(r_all), 每笔pct=round(r_all.mean(), 4), 中位pct=med(r_all), 截掉两头1pct平均=trim(r_all), 顺着走的占比pct=round((r_all > 0).mean() * 100, 1)),
           dict(选法="照它自己的（同向比例高于全体才跟）", 天数=int(own_m.sum()), 每笔pct=round(r_own.mean(), 4), 中位pct=med(r_own), 截掉两头1pct平均=trim(r_own), 顺着走的占比pct=round((r_own > 0).mean() * 100, 1)),
           dict(选法="照它自己的：剩下没跟的那些", 天数=int((~own_m).sum()), 每笔pct=round(r_all[~own_m].mean(), 4), 顺着走的占比pct=round((r_all[~own_m] > 0).mean() * 100, 1)),
           dict(选法="换别的票的（200 次中位，比顺着走的占比）", 天数=int(np.median(per_n)), 顺着走的占比pct=round(np.median(per), 2),
                换票_5到95=f"{np.percentile(per, 5):.2f}~{np.percentile(per, 95):.2f}", 照自己排在换票第几分位=round((np.array(per) < (r_own > 0).mean() * 100).mean() * 100, 1))]
    yr = x.日.dt.year.to_numpy()
    for y in range(2016, 2022):
        m = yr == y; out.append(dict(选法=f"{y} 年", 天数=int((own_m & m).sum()), 照它自己的_顺着走pct=round((r_all[own_m & m] > 0).mean() * 100, 1), 全都跟_顺着走pct=round((r_all[m] > 0).mean() * 100, 1),
                                     照它自己的_中位pct=med(r_all[own_m & m]), 全都跟_中位pct=med(r_all[m])))
    return pd.DataFrame(out)


if __name__ == "__main__":
    if not os.path.exists(os.path.join(OUT, "表_跳空.csv")):
        A, X = 跳空(); A.to_csv(os.path.join(OUT, "表_跳空.csv"), index=False); X.to_parquet(os.path.join(OUT, "跳空_逐次.parquet"))
    A = pd.read_csv(os.path.join(OUT, "表_跳空.csv"))
    B = 头一小时(); B.to_csv(os.path.join(OUT, "表_头一小时.csv"), index=False)
    pd.set_option("display.width", 250); print(A.to_string(index=False)); print(B.to_string(index=False)); print("DONE")
