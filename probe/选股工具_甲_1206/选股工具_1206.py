# -*- coding: utf-8 -*-
"""《784》第三包 · 选股（甲 · 2026-12-06）· 引擎外（engine/ 没动）· 只读到 2021-12-31 · 含退市股。

底子（不动）= 默认做法：箱体突破后等回踩（丁 probe/大盘强弱换尺子_1201 的事件表 + 老规矩出场：赚 1.5 倍风险平一半、挪到成本、最多 120 天），
           只做强弱前 20%（半年涨幅剔掉最近一周，排在池子前两成）。账户口径 = 丁《961》的「950 不偷看」：单只最多 20%、每笔 1% 净值风险、
           下单量按成交前一天的 ATR 估、最多 10 只、单边成本 0.05%。
每样工具 = 在底子的单子上再加一道选股筛子（只用突破那天收盘就知道的数，挂单前就能算），和不加的并排比。

下单那一刻知道什么（逐条查过）：
  · 所有筛子只用突破那天（t）收盘以前的价、量、指数；挂单价在 t 收盘算好，之后跌到才成交。
  · 不用成交当天（k）的最低价、收盘价、成交量；止损用成交那天最低 − 0.5 ATR 是底子本身的规矩，收盘后才挂，不参与选股。
  · 财报跳空：财报「生效交易日」= 第一个能对消息反应的交易日（日历里的 effective_trade_date），只用 t 以前已经发生的。

工具（工具箱 toolbox.md 第四节原文的写法；★ = 书里没给数、我定的，跑三档）：
  ① 创一年新高：t 收盘创 252 天收盘新高（另一写法：离 252 天最高收盘不到 5%）。
     适用 = 牛市（标普在 200 日线上）；不适用 = 熊市反弹（标普在 200 日线下）。
  ② 强弱线先创新高：强弱线 = 收盘 ÷ SPY。最近 ★10 天（5 / 20）里强弱线创过 126 天新高，而 t 收盘还没创 126 天新高。
     适用 = 大盘回调：标普离自己 63 天最高收盘跌了 ★5%（3% / 8%）以上；不适用 = 没回调。
  ③ 走势模板：收盘在 50、150、200 日线上方；200 日线比 21 天前高；比 252 天最低高三成以上；离 252 天最高不到两成半。
     「适合 / 别用」是看人（只想做走出来的票 / 想抄底的人），不是看行情，没有可算的小条件 → 只按三样大条件分开报。
  ④ 波动收窄：最近 10 天日均波幅（(高−低)÷收）< ★0.7（0.6 / 0.8）× 最近 50 天的。
     适用 = 强势股的中继平台：过去 60 天收盘在 50 日线上方的天数 ≥ ★八成（七成 / 九成）；不适用 = 不到。
  ⑤ 财报后跳空不补：t 以前 ≤42 个交易日（两个月）内有一次财报，生效日开盘比前一天收盘高 ≥5%，从那天到 t 最低价一直没跌到前一天收盘。
     财报日历只有 2014 年起 → 只测 2015–2021。适用 = 大盘不弱（标普在 200 日线上）；不适用 = 大盘转弱（在下面）。
  另外三样大条件（丁 条件_1203.py，Lin 12-03 定死的）全部工具都分开报：标普 200 日线上 / 下；小票带 / 大科技带；稳的 / 标准的 / 妖的。

每格报：笔数、每笔 %、赚钱占比、利润因子；「加了比不加多多少」= 筛过的每笔 % − 同一格里全部底子单的每笔 %。
随机对照：同一格底子单里随机抽同样多笔，2,000 次，看筛过的那批排第几分位（99 = 有统计，95~98 = 有苗头）。
条件成立：适用格的「多多少」− 不适用格的「多多少」；把适用 / 不适用标签在底子单里打乱 2,000 次看分位。
账户：底子 vs「处处都加筛子」vs「只在适用条件里加筛子」，年化、最深回撤、年化÷回撤。
用法：python3 选股工具_1206.py"""
import os, sys, importlib, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
DING = os.path.join(ROOT, "probe/大盘强弱换尺子_1201"); sys.path.insert(0, DING)
A1 = importlib.import_module("账户_1201"); B = importlib.import_module("出场进账户_1201"); G = importlib.import_module("出场Gemini_1202"); Z = importlib.import_module("中间档和ABC_1203")
rng = np.random.default_rng(930)
ETF = os.path.join(ROOT, "market_ext_1105/指数ETF长历史_1120")


def 摊开(nE, Q, ED, EF, EP, RPS, A0):
    ed = np.full((nE, 4), -1, np.int64); ef = np.zeros((nE, 4)); ep = np.zeros((nE, 4)); r = np.full(nE, np.nan); a = np.full(nE, np.nan); ok = np.zeros(nE, bool)
    ed[Q], ef[Q], ep[Q], r[Q], a[Q], ok[Q] = ED, EF, EP, RPS, A0, True
    return ed, ef, ep, r, a, ok


def 格(P, R, m):
    x = P[m]; x = x[np.isfinite(x)]
    if len(x) == 0: return dict(笔数=0)
    g = x[x > 0].sum(); l = -x[x < 0].sum()
    return dict(笔数=int(len(x)), 每笔pct=round(float(x.mean()), 3), 赚钱占比pct=round(float((x > 0).mean() * 100), 1), 利润因子=round(float(g / l), 2) if l > 0 else np.nan,
                每笔R=round(float(np.nanmean(R[m])), 3), 不到50笔="⚠" if len(x) < 50 else "")


def 随机分位(P, 底, 筛, n=2000):
    pool = np.flatnonzero(底 & np.isfinite(P)); k = int((底 & 筛 & np.isfinite(P)).sum())
    if k == 0 or k >= len(pool): return np.nan
    real = np.nanmean(P[底 & 筛]); xs = np.array([P[rng.choice(pool, k, replace=False)].mean() for _ in range(n)])
    return round(float((xs < real).mean() * 100), 1)


def 条件分位(P, 底, 筛, 适, 不适, n=2000):
    def 好(a): return np.nanmean(P[a & 筛]) - np.nanmean(P[a]) if (a & 筛).sum() else np.nan
    real = 好(底 & 适) - 好(底 & 不适); pool = np.flatnonzero(底 & (适 | 不适)); na = int((底 & 适).sum()); xs = []
    for _ in range(n):
        p = rng.permutation(pool); a = np.zeros_like(底); b = np.zeros_like(底); a[p[:na]] = True; b[p[na:]] = True
        x = 好(a) - 好(b)
        if np.isfinite(x): xs.append(x)
    xs = np.array(xs); return (round(float(real), 3) if np.isfinite(real) else np.nan), (round(float((xs < real).mean() * 100), 1) if len(xs) and np.isfinite(real) else np.nan)


def 财报日(syms, idx):
    e = pd.read_csv(os.path.join(ROOT, "probe/fund_expand_1103/earnings_calendar_8k202_1103.csv.gz"), usecols=["symbols", "effective_trade_date", "is_main_release"])
    e = e[e.is_main_release & e.effective_trade_date.notna()]; e = e[e.effective_trade_date <= "2021-12-31"]
    pos = {s: q for q, s in enumerate(syms)}; out = {}
    for s, d in zip(e.symbols.astype(str), e.effective_trade_date):
        for x in s.split(","):
            x = x.strip()
            if x in pos:
                k = int(np.searchsorted(idx, np.datetime64(d)))
                if k < len(idx): out.setdefault(pos[x], []).append(k)
    return {j: np.unique(v) for j, v in out.items()}


if __name__ == "__main__":
    单笔行 = []; 账行 = []; 覆盖 = {}
    for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
        z = np.load(os.path.join(DING, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
        idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(DING, f"突破_{段}.parquet")).reset_index(drop=True); nE = len(ev)
        cd = pd.read_parquet(os.path.join(DING, f"条件_{段}.parquet")).reset_index(drop=True)
        d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; 段名 = "2005-2014" if 段 == "一" else "2015-2021"
        O, H, L, C = 数["O"], 数["H"], 数["L"], 数["C"]; V = np.load(os.path.join(DING, f"量_{段}.npz"))["V"].astype(float); 数["V"] = V
        t = ev.t.to_numpy(np.int64); J = ev.j.to_numpy(np.int64)
        Cs = pd.DataFrame(C)
        hi252 = Cs.rolling(252, min_periods=200).max().to_numpy(); lo252 = Cs.rolling(252, min_periods=200).min().to_numpy()
        hi126 = Cs.rolling(126, min_periods=100).max().to_numpy()
        ma50 = Cs.rolling(50, min_periods=50).mean().to_numpy(); ma150 = Cs.rolling(150, min_periods=150).mean().to_numpy(); ma200 = Cs.rolling(200, min_periods=200).mean().to_numpy()
        rng10 = pd.DataFrame((H - L) / C).rolling(10, min_periods=8).mean().to_numpy(); rng50 = pd.DataFrame((H - L) / C).rolling(50, min_periods=40).mean().to_numpy()
        上50占 = pd.DataFrame((C > ma50).astype(float)).where(np.isfinite(ma50)).rolling(60, min_periods=50).mean().to_numpy()
        spy = pd.read_csv(os.path.join(ETF, "SPY_日线.csv"), parse_dates=["date"]).set_index("date")["adjusted_close"]
        spy = spy.reindex(pd.DatetimeIndex(idx)).ffill().to_numpy()
        RS = C / spy[:, None]; RSs = pd.DataFrame(RS); rs126 = RSs.rolling(126, min_periods=100).max().to_numpy()
        spy63 = pd.Series(spy).rolling(63, min_periods=50).max().to_numpy(); 回调 = 1 - spy / spy63
        # 每个事件的筛子（只用 t 收盘以前）
        c_t = C[t, J]
        f = {}
        f["①新高·收盘创252天新高"] = c_t >= hi252[t, J] - 1e-12
        f["①新高·离252天新高5%以内"] = c_t >= 0.95 * hi252[t, J]
        for w in (5, 10, 20):
            rsnew = np.array([np.nanmax(RS[max(0, tt - w + 1):tt + 1, jj] - rs126[max(0, tt - w + 1):tt + 1, jj]) >= -1e-12 for tt, jj in zip(t, J)])
            f[f"②强弱线先新高·{w}天内"] = rsnew & (c_t < hi126[t, J] - 1e-12)
        f["③走势模板"] = (c_t > ma50[t, J]) & (c_t > ma150[t, J]) & (c_t > ma200[t, J]) & (ma200[t, J] > ma200[np.maximum(t - 21, 0), J]) & (c_t >= 1.3 * lo252[t, J]) & (c_t >= 0.75 * hi252[t, J])
        for r_ in (0.6, 0.7, 0.8): f[f"④波动收窄·10天<{r_}×50天"] = rng10[t, J] < r_ * rng50[t, J]
        if 段 == "二":
            ed_ = 财报日(list(数["syms"]), idx); 覆盖[段名] = {"有财报日的票": len(ed_), "池子里的票": int(C.shape[1]), "事件里有财报日的票占比": round(float(np.mean([j in ed_ for j in J])) * 100, 1)}
            for g in (0.03, 0.05, 0.08):
                x = np.zeros(nE, bool)
                for q, (tt, jj) in enumerate(zip(t, J)):
                    ks = ed_.get(jj)
                    if ks is None: continue
                    for k in ks[(ks <= tt) & (ks >= tt - 42)]:
                        if k < 1 or not np.isfinite(C[k - 1, jj]): continue
                        if O[k, jj] >= (1 + g) * C[k - 1, jj] and np.nanmin(L[k:tt + 1, jj]) > C[k - 1, jj]: x[q] = True; break
                f[f"⑤财报跳空不补·跳空≥{int(g*100)}%"] = x
        # 适用 / 不适用（工具自己的小条件）
        标上 = (cd.标普200 == "标普在200日线上").to_numpy(); 标下 = (cd.标普200 == "标普在200日线下").to_numpy()
        适用 = {}
        for k in f:
            if k.startswith("①") or k.startswith("⑤") or k.startswith("③"): 适用[k] = {"": (标上, 标下)}
            if k.startswith("②"): 适用[k] = {f"标普离63天高点≥{int(p*100)}%": (回调[t] >= p, 回调[t] < p) for p in (0.03, 0.05, 0.08)}
            if k.startswith("④"): 适用[k] = {f"60天里在50日线上≥{int(p*100)}%": (上50占[t, J] >= p, 上50占[t, J] < p) for p in (0.7, 0.8, 0.9)}
        大条件 = {"标普200": cd.标普200.to_numpy(), "带": cd.带.to_numpy(), "类别": cd.类别.to_numpy()}
        # 底子
        Q, _, ED, EF, EP, RPS, A0, _, _ = G.造单(数, ev, "老规矩", "老", 0); 老 = 摊开(nE, Q, ED, EF, EP, RPS, A0)
        R, P, D = B.单笔(老[0], 老[1], 老[2], 老[3], 老[5]); 强 = ev.强_老.to_numpy(); 底 = 老[5] & (强 <= 0.20) & np.isfinite(P)
        单笔行.append(dict(段=段名, 工具="底子（不加）", 档="", 条件="全部", **格(P, R, 底)))
        for k, fx in f.items():
            nm, 档 = (k.split("·", 1) + [""])[:2]
            单笔行.append(dict(段=段名, 工具=nm, 档=档, 条件="全部", 加了=json.dumps(格(P, R, 底 & fx), ensure_ascii=False), 不加每笔pct=格(P, R, 底)["每笔pct"],
                              多多少=round(float(np.nanmean(P[底 & fx]) - np.nanmean(P[底])), 3) if (底 & fx).sum() else np.nan, 随机分位=随机分位(P, 底, fx), 加了笔数=int((底 & fx).sum())))
            for 条名, (适, 不适) in 适用[k].items():
                for side, m in (("适用", 适), ("不适用", 不适)):
                    g1 = 格(P, R, 底 & m & fx); g0 = 格(P, R, 底 & m)
                    单笔行.append(dict(段=段名, 工具=nm, 档=档, 条件=f"{side}{('：' + 条名) if 条名 else ''}", 加了笔数=g1.get("笔数", 0), 加了每笔pct=g1.get("每笔pct"), 加了赚钱占比=g1.get("赚钱占比pct"),
                                      加了利润因子=g1.get("利润因子"), 不加笔数=g0.get("笔数", 0), 不加每笔pct=g0.get("每笔pct"),
                                      多多少=round(g1["每笔pct"] - g0["每笔pct"], 3) if g1.get("笔数") and g0.get("笔数") else np.nan, 随机分位=随机分位(P, 底 & m, fx), 不到50笔=g1.get("不到50笔", "")))
                real, pc = 条件分位(P, 底, fx, 适, 不适)
                单笔行.append(dict(段=段名, 工具=nm, 档=档, 条件=f"条件成立？适用减不适用{('：' + 条名) if 条名 else ''}", 多多少=real, 随机分位=pc))
            for 大名, arr in 大条件.items():
                for v in [x for x in pd.unique(arr) if x != "不知道"]:
                    m = arr == v; g1 = 格(P, R, 底 & m & fx); g0 = 格(P, R, 底 & m)
                    单笔行.append(dict(段=段名, 工具=nm, 档=档, 条件=f"大条件·{v}", 加了笔数=g1.get("笔数", 0), 加了每笔pct=g1.get("每笔pct"), 不加笔数=g0.get("笔数", 0), 不加每笔pct=g0.get("每笔pct"),
                                      多多少=round(g1["每笔pct"] - g0["每笔pct"], 3) if g1.get("笔数") and g0.get("笔数") else np.nan, 随机分位=随机分位(P, 底 & m, fx, 1000), 不到50笔=g1.get("不到50笔", "")))
        # 账户
        JJ = J; K950 = -ev.adv60.fillna(0).to_numpy(); a0前 = np.where(老[5], 数["ATR"][np.maximum(老[0][:, 0] - 1, 0), JJ], np.nan); 一 = np.ones(nE)
        def 账(用):
            eq, npos, inv, ntr = Z.账户全(C, 老[0], 老[1], 老[2], 老[3], a0前, JJ, K950, 用, 一, 数["tb3"], d0, d1, 2, 0.0005, 1e9)
            m = A1.量(eq, idx, None, d0, d1); return dict(年化pct=m["年化pct"], 最深回撤pct=m["最深回撤pct"], 年化除以回撤=m["年化除以回撤"], 夏普=m["夏普"], 一年几笔=round(ntr / ((d1 - d0 + 1) / 252), 1))
        账行.append(dict(段=段名, 工具="底子（不加）", 档="", 口径="", **账(底)))
        for k, fx in f.items():
            nm, 档 = (k.split("·", 1) + [""])[:2]
            账行.append(dict(段=段名, 工具=nm, 档=档, 口径="处处都加", **账(底 & fx)))
            for 条名, (适, 不适) in 适用[k].items():
                账行.append(dict(段=段名, 工具=nm, 档=档, 口径=f"只在适用里加{('：' + 条名) if 条名 else ''}", **账(底 & (fx | ~适))))
        print(段名, "done", flush=True)
        pd.DataFrame(单笔行).to_csv(os.path.join(OUT, "单笔.csv"), index=False, encoding="utf-8-sig"); pd.DataFrame(账行).to_csv(os.path.join(OUT, "账户.csv"), index=False, encoding="utf-8-sig")
    json.dump(覆盖, open(os.path.join(OUT, "财报日覆盖.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("DONE")
