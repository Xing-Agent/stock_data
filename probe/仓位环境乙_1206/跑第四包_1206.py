# -*- coding: utf-8 -*-
"""《784》第四包（乙 · 报告 940）：加减仓、仓位、大环境，一样一样往默认做法上加，和不加的并排，再和随机比（乙 · 2026-12-06）

用法：python3 跑第四包_1206.py [随机次数=300]
结果：out/总表.csv（每样每段一行）、out/随机.csv、out/腿.csv（加仓那几份自己的成绩）。能断点续跑：已经算过的（段, 名）跳过。
下单那一刻知道什么、每样怎么写成数，见报告《940》开头。
"""
import os, sys, gzip, json, importlib, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); DING = os.path.join(ROOT, "probe/大盘强弱换尺子_1201")
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, DING); sys.path.insert(0, HERE)
A1 = importlib.import_module("账户_1201"); G = importlib.import_module("出场Gemini_1202"); K = importlib.import_module("核心_1206")
NREP = int(sys.argv[1]) if len(sys.argv) > 1 else 300
FEE = 0.0005; 截 = np.datetime64("2021-12-31")
板名 = ["信息技术", "医疗保健", "工业", "可选消费", "金融", "原材料", "能源", "必需消费", "公用事业", "房地产", "通信服务"]


def 准备(段):
    z = np.load(os.path.join(DING, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
    idx = 数["idx"].astype("datetime64[D]"); assert idx[-1] <= 截
    ev = pd.read_parquet(os.path.join(DING, f"突破_{段}.parquet")).reset_index(drop=True); nE = len(ev)
    a = "2005-01-03" if 段 == "一" else "2015-01-02"; d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1
    C = 数["C"]; V = np.load(os.path.join(DING, f"量_{段}.npz"))["V"].astype(float)
    Cs = pd.DataFrame(C); MA200 = Cs.rolling(200, min_periods=200).mean().to_numpy(); del Cs
    V50 = pd.DataFrame(V).rolling(50, min_periods=30).mean().shift(1).to_numpy()          # 前 50 天均量（不含当天）
    Q, _, ED, EF, EP, RPS, A0, _, _ = G.造单(数, ev, "老规矩", "老", 0)
    ed = np.full((nE, 4), -1, np.int64); ef = np.zeros((nE, 4)); ep = np.zeros((nE, 4)); rps = np.full(nE, np.nan); ok = np.zeros(nE, bool)
    ed[Q], ef[Q], ep[Q], rps[Q], ok[Q] = ED, EF, EP, RPS, True
    JJ = ev.j.to_numpy(np.int64); T = ev.t.to_numpy(np.int64)
    a0前 = np.where(ok, 数["ATR"][np.maximum(ed[:, 0] - 1, 0), JJ], np.nan)
    用 = ok & (ev.强_老.to_numpy() <= 0.20)
    X = np.full(nE, -1, np.int64); B = np.full(nE, 10 ** 9, np.int64)
    for q in np.flatnonzero(ok):
        for e in range(1, 4):
            if ed[q, e] >= 0 and ef[q, e] < -1: X[q] = ed[q, e]
            if ed[q, e] >= 0 and -1 <= ef[q, e] < 0: B[q] = ed[q, e]
    # 拿着的时候碰上没复权的拆股（隔夜跳空 >30% 而且正好是 1/2、1/3、1/4…）的单子剔掉：底子和每样都一起剔（2005-2014 只有 HANS 2006-07-10 一拆四这 1 笔）
    O_ = 数["O"]; rr = np.full(O_.shape, np.nan); rr[1:] = O_[1:] / C[:-1]; 分 = np.array([1/2, 1/3, 1/4, 1/5, 1/10, 2/3, 3/4, 4/5, 2, 3, 4, 1.5, 5/4])
    拆股 = np.zeros(nE, bool)
    for q in np.flatnonzero(用):
        x = rr[ed[q, 0] + 1:X[q] + 1, JJ[q]]; x = x[np.isfinite(x) & (np.abs(np.log(np.where(np.isfinite(x), x, 1.0))) > np.log(1.3))]
        拆股[q] = any(np.min(np.abs(v / 分 - 1)) < 0.04 for v in x)
    用 = 用 & ~拆股
    # 大盘每天的数
    s, sv = 数["spyC"].astype(float), 数["spyV"].astype(float); sma200 = pd.Series(s).rolling(200, min_periods=200).mean().to_numpy()
    d_ = json.load(gzip.open(os.path.join(ROOT, "market_macro_1105/VIX/daily.json.gz"))); bars = [b for b in d_["data"] if b["date"] <= "2021-12-31"]   # 2022 以后的一行都不留
    vix = pd.Series({pd.Timestamp(b["date"]): b["close"] for b in bars}).sort_index()
    vix = vix.reindex(pd.DatetimeIndex(idx), method="ffill").to_numpy()
    # 板块（只有最新分类）
    hy = pd.read_csv(os.path.join(ROOT, "probe/组合层_1128/out/每只票的行业.csv"), encoding="utf-8-sig").set_index("代码")["一级行业"]
    syms = 数["syms"]; 板 = pd.Series(syms[JJ]).map(hy).map({n: i for i, n in enumerate(板名)}).fillna(-1).to_numpy(np.int64)
    # 条件（都在突破那天收盘算好）
    挂 = np.where(np.isfinite(ev.合占比) & (ev.合占比 >= 1 / 3) & np.isfinite(ev.合深度), ev.线 - ev.合深度 * ev.A, C[T, JJ])
    atrp = ev.A.to_numpy() / 挂; med = np.nanmedian(atrp[用]); 离群 = (atrp > 1.5 * med) | (atrp < med / 1.5)
    spy上 = s[T] > sma200[T]
    放量 = V[T, JJ] >= 1.5 * V50[T, JJ]
    ma50 = 数["ma50"]; ma200t = MA200[T, JJ]; ma200t20 = MA200[np.maximum(T - 20, 0), JJ]
    单边 = (C[T, JJ] > ma50[T, JJ]) & (ma50[T, JJ] > ma200t) & (ma200t > ma200t20)
    涨久 = C[T, JJ] >= 1.3 * ma200t
    return dict(数=数, idx=idx, ev=ev, nE=nE, d0=d0, d1=d1, C=C, V=V, V50=V50, MA200=MA200, ed=ed, ef=ef, ep=ep, rps=rps, ok=ok, JJ=JJ, T=T,
                a0=a0前, 用=用, 拆股=拆股, X=X, B=B, K950=-ev.adv60.fillna(0).to_numpy(), s=s, sv=sv, sma200=sma200, vix=vix, 板=板,
                离群=离群, spy上=spy上, 放量=放量, 单边=单边, 涨久=涨久, 线=ev.线.to_numpy())


空L = (np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0), np.zeros(0))
空T = (np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0), np.zeros(0))


def 跑(D, 用=None, M=None, 开=None, 起仓=None, 腿=空L, 减=空T, 份法=0, kA=1.0, w=0.1, nL=0, ddL=0.0, kS=0, rS=1e9, 单只顶=0.20, 板=None):
    nE = D["nE"]; nd = D["C"].shape[0]
    用 = D["用"] if 用 is None else 用; M = np.ones(nE) if M is None else M; 开 = np.ones(nd, bool) if 开 is None else 开
    起仓 = np.ones(nE) if 起仓 is None else 起仓; 板 = D["板"] if 板 is None else 板
    r = K.账户(D["C"], D["ed"], D["ef"], D["ep"], D["rps"], D["a0"], D["JJ"], D["K950"], 用, M, 开, 起仓, *腿, *减,
             份法, kA, w, nL, ddL, 板, kS, rS, 单只顶, D["d0"], D["d1"], FEE)
    return r


def 量(D, r):
    eq, npos, inv, ntr, taken, spent, got, eq_in, 半中, lfill, lpnl, lcost, tdone = r
    m = A1.量(eq, D["idx"], None, D["d0"], D["d1"])
    fin = taken & (D["X"] <= D["d1"]); p = got - spent; pf = p[fin]
    g = pf[pf > 0].sum(); l = -pf[pf < 0].sum()
    return dict(年化pct=m["年化pct"], 最深亏损pct=m["最深回撤pct"], 利润因子=round(float(g / l), 2) if l > 0 else np.nan,
                胜率pct=round(float((pf > 0).mean() * 100), 1), 做了几笔=int(taken.sum()), 资金用了pct=round(float(inv[D["d0"]:D["d1"] + 1].mean() * 100), 1),
                熊2008pct=m.get("熊_2008_pct", np.nan), 熊2020pct=m.get("熊_2020_pct", np.nan))


def 贡献(r):
    taken, spent, got, eq_in = r[4], r[5], r[6], r[7]
    return np.where(taken, (got - spent) / np.where(eq_in > 0, eq_in, 1.0), 0.0) * 1e4      # 每笔占进场时净值的万分之几


def 拆(D, c0, c1, t0, 条件):
    """条件里 / 条件外：每笔（底子做了的那批）换了以后多赚几个万分点。"""
    out = {}
    for nm, m in (("条件里", 条件), ("条件外", ~条件)):
        mm = t0 & m & D["用"]; n = int(mm.sum())
        out[f"{nm}笔数"] = n; out[f"{nm}每笔多赚bp"] = round(float((c1[mm] - c0[mm]).mean()), 1) if n else np.nan
        out[f"{nm}不到50笔"] = "⚠" if n < 50 else ""
    for nm, m in (("标普200上", D["spy上"]), ("标普200下", ~D["spy上"])):
        mm = t0 & m & D["用"]; out[f"{nm}每笔多赚bp"] = round(float((c1[mm] - c0[mm]).mean()), 1) if mm.sum() else np.nan; out[f"{nm}笔数"] = int(mm.sum())
    return out


# ---------- 加仓的腿 ----------
def 造腿(D, 种, 参, 要保本, rng=None, 照抄=None):
    数 = D["数"]; O, H, L, C = 数["O"], 数["H"], 数["L"], 数["C"]; MA50 = 数["ma50"]
    LQ, LD, LP, LF, LB = [], [], [], [], []
    od = np.zeros(8, np.int64); op = np.zeros(8); of = np.zeros(8); ob = np.zeros(8, np.bool_)
    for q in np.flatnonzero(D["用"]):
        j = D["JJ"][q]; k = D["ed"][q, 0]; X = D["X"][q]; Bq = D["B"][q]; E = D["ep"][q, 0]; R = D["rps"][q]; N = D["a0"][q]
        if X <= k: continue
        if 种 in ("金字塔一", "海龟"):
            base = E + 1.5 * R if 要保本 else E
            st = 参 * R if 种 == "金字塔一" else 0.5 * N
            nlv = 2 if 种 == "金字塔一" else 3
            lv = base + st * np.arange(1, nlv + 1); fr = np.array([0.3, 0.2]) if 种 == "金字塔一" else np.ones(3)
            m = K.腿_价位(O, H, C, j, k, X, Bq, lv, fr, 要保本, 1e18, od, op, of, ob)
        elif 种 == "金字塔二":
            m = K.腿_价位(O, H, C, j, k, X, Bq, E + R * np.array([3.0, 4.5]), np.array([0.5, 0.25]), True, 1e18, od, op, of, ob)
        elif 种 == "欧奈尔":
            m = K.腿_价位(O, H, C, j, k, X, Bq, E * (1 + 参 * np.array([1.0, 2.0])), np.array([0.3, 0.2]), False, 1.05 * D["线"][q], od, op, of, ob)
        elif 种 == "新平台":
            m = K.腿_新平台(O, H, C, j, D["T"][q], k, X, Bq, 参, 2, 0.5, 要保本, od, op, of, ob)
        elif 种 == "回踩50":
            m = K.腿_回踩50(O, L, C, D["V"], MA50, D["V50"], j, k, X, Bq, 0.5, 0.7, 要保本, od, op, of, ob)
        for i in range(m):
            LQ.append(q); LD.append(od[i]); LP.append(op[i]); LF.append(of[i]); LB.append(ob[i])
    return np.array(LQ, np.int64), np.array(LD, np.int64), np.array(LP, float), np.array(LF, float), np.array(LB, bool)


def 随机腿(D, LQ, LF, 要保本, rng):
    """同样的单子、同样几次、同样几成，日子随机挑（在那一笔拿着的日子里；要保本的只在保本以后挑），按那天开盘价加。"""
    O = D["数"]["O"]; LD = np.empty(len(LQ), np.int64); LP = np.empty(len(LQ)); keep = np.ones(len(LQ), bool)
    for i, q in enumerate(LQ):
        lo = (D["B"][q] + 1) if 要保本 else D["ed"][q, 0] + 1; hi = D["X"][q] + 1
        if hi <= lo: keep[i] = False; continue
        d = rng.integers(lo, hi); LD[i] = d; LP[i] = O[d, D["JJ"][q]]
        if not np.isfinite(LP[i]): keep[i] = False
    return LQ[keep], LD[keep], LP[keep], LF[keep]


# ---------- 大环境开关（都用前一天收盘） ----------
def 派发开关(D, W, T):
    s, v = D["s"], D["sv"]; dd = np.r_[False, (s[1:] / s[:-1] - 1 <= -0.002) & (v[1:] > v[:-1])]
    n = pd.Series(dd.astype(int)).rolling(W, min_periods=1).sum().to_numpy(); off = n >= T
    return np.r_[True, ~off[:-1]]


def 跟进开关(D, X, 用跟进=True):
    """大跌 = 标普收盘离 250 天最高收盘跌了 X 以上 → 停开新单。用跟进日：停了以后，反弹第 4~15 天里某天涨 ≥1.25% 且量比前一天大 → 恢复；
    跌破这次反弹的低点就重新数。不用跟进日（对照）：跌幅收回到 X 以内才恢复。"""
    s, v = D["s"], D["sv"]; n = len(s); hi = pd.Series(s).rolling(250, min_periods=1).max().to_numpy(); off = np.zeros(n, bool)
    停 = False; 低 = np.inf; 一天 = -1
    for d in range(1, n):
        dd = s[d] / hi[d] - 1
        if not 停:
            if dd <= -X: 停 = True; 低 = s[d]; 一天 = -1
        else:
            if 用跟进:
                if s[d] < 低: 低 = s[d]; 一天 = -1
                elif 一天 < 0 and s[d] > s[d - 1]: 一天 = d
                elif 一天 >= 0:
                    第 = d - 一天 + 1
                    if 4 <= 第 <= 15 and s[d] / s[d - 1] - 1 >= 0.0125 and v[d] > v[d - 1]: 停 = False
                    elif 第 > 15: 一天 = -1
            else:
                if dd > -X: 停 = False
        off[d] = 停
    return np.r_[True, ~off[:-1]]


def 记(rows, 段名, 名, 档, 类, m, extra):
    rows.append(dict(段=段名, 类=类, 名=名, 档=档, **m, **extra))


if __name__ == "__main__":
    t00 = time.time(); fn = os.path.join(OUT, "总表.csv"); fr_ = os.path.join(OUT, "随机.csv"); fl = os.path.join(OUT, "腿.csv")
    rows = pd.read_csv(fn, encoding="utf-8-sig").to_dict("records") if os.path.exists(fn) else []
    随 = pd.read_csv(fr_, encoding="utf-8-sig").to_dict("records") if os.path.exists(fr_) else []
    腿表 = pd.read_csv(fl, encoding="utf-8-sig").to_dict("records") if os.path.exists(fl) else []
    做过 = {(r["段"], r["名"], r["档"]) for r in rows}

    def 存():
        pd.DataFrame(rows).to_csv(fn, index=False, encoding="utf-8-sig"); pd.DataFrame(随).to_csv(fr_, index=False, encoding="utf-8-sig")
        pd.DataFrame(腿表).to_csv(fl, index=False, encoding="utf-8-sig")

    for 段 in ("一", "二"):
        段名 = "2005-2014" if 段 == "一" else "2015-2021"; D = 准备(段); rng = np.random.default_rng(940 if 段 == "一" else 941)
        nd = D["C"].shape[0]; print(段名, "准备好", round(time.time() - t00), "秒；候选", int(D["用"].sum()), flush=True)
        r0 = 跑(D); m0 = 量(D, r0); c0 = 贡献(r0); t0 = r0[4]
        if (段名, "底子", "") not in 做过: 记(rows, 段名, "底子", "", "底子", m0, {})
        print(段名, "底子", m0, flush=True)

        def 比随机(名, 档, 真年化, 真回撤, 造一次):
            xs, ds = [], []
            for _ in range(NREP):
                mm = 量(D, 造一次()); xs.append(mm["年化pct"]); ds.append(mm["最深亏损pct"])
            xs = np.array(xs); ds = np.array(ds)
            随.append(dict(段=段名, 名=名, 档=档, 真年化=真年化, 随机年化中位=round(float(np.median(xs)), 2), 随机95=round(float(np.percentile(xs, 95)), 2),
                          随机99=round(float(np.percentile(xs, 99)), 2), 排在随机第几分位=round(float((xs < 真年化).mean() * 100), 1),
                          真最深亏损=真回撤, 随机最深亏损中位=round(float(np.median(ds)), 1), 最深亏损比随机浅的分位=round(float((ds < 真回撤).mean() * 100), 1)))

        def 一样(名, 档, 类, 条件, 随机造=None, **kw):
            if (段名, 名, 档) in 做过: return None
            t1 = time.time(); r = 跑(D, **kw); m = 量(D, r); c1 = 贡献(r)
            记(rows, 段名, 名, 档, 类, m, 拆(D, c0, c1, t0, 条件) if 条件 is not None else {})
            if 随机造 is not None: 比随机(名, 档, m["年化pct"], m["最深亏损pct"], 随机造)
            存(); print(段名, 名, 档, m["年化pct"], m["最深亏损pct"], f"{time.time() - t1:.0f}s", flush=True); return r

        def 随机丢(n_丢):
            pool = np.flatnonzero(D["用"])
            def f():
                u = D["用"].copy(); u[rng.choice(pool, n_丢, replace=False)] = False; return 跑(D, 用=u)
            return f

        # ===== 大环境 =====
        fill = np.maximum(D["ed"][:, 0], 0)
        def 门(名, 档, 开):
            挡 = D["用"] & ~开[fill]; n = int(挡.sum())
            一样(名, 档, "大环境", 挡, 随机丢(n), 开=开)
        门("标普在200日线上才做多", "", np.r_[True, (D["s"] > D["sma200"])[:-1]])
        for W, Tn in ((20, 5), (20, 6), (25, 5), (25, 6)): 门("派发日攒够停开新单", f"{W}天{Tn}个", 派发开关(D, W, Tn))
        for X_ in (0.08, 0.10, 0.12):
            门("大跌停开·跟进日重开", f"跌{int(X_*100)}%", 跟进开关(D, X_, True))
            门("大跌停开·跌幅收回才重开（对照）", f"跌{int(X_*100)}%", 跟进开关(D, X_, False))
        for vx in (25, 30, 35):
            off = np.r_[False, (D["vix"] > vx)[:-1]]; 门("波动率指数高于X停开", f"{vx}", ~off)
            Mv = np.where(off[fill], 0.5, 1.0); 挡 = D["用"] & off[fill]
            pool = np.flatnonzero(D["用"]); n = int(挡.sum())
            def fv(n=n):
                Mr = np.ones(D["nE"]); Mr[rng.choice(pool, n, replace=False)] = 0.5; return 跑(D, M=Mr)
            一样("波动率指数高于X减半", f"{vx}", "大环境", 挡, fv, M=Mv)

        # ===== 仓位 =====
        一样("按波动定份数（1%÷1倍ATR）", "", "仓位", D["离群"], None, 份法=1, kA=1.0)
        for w_ in (0.10, 0.15, 0.20): 一样("每只一样多的钱", f"{int(w_*100)}%", "仓位", ~D["离群"], None, 份法=2, w=w_)
        for nL, ddL, 档 in ((4, 0.0, "连亏4笔"), (0, 0.08, "回撤8%"), (4, 0.08, "连亏4笔或回撤8%")):
            if (段名, "连亏或回撤就减半", 档) in 做过: continue
            r = 跑(D, nL=nL, ddL=ddL); 半中 = r[8] & r[4]; n = int(半中.sum())
            def fz(n=n):
                Mr = np.ones(D["nE"]); Mr[rng.choice(np.flatnonzero(D["用"]), n, replace=False)] = 0.5; return 跑(D, M=Mr)
            一样("连亏或回撤就减半", 档, "仓位", 半中, fz, nL=nL, ddL=ddL)
        if (D["板"][D["用"]] >= 0).mean() > 0.6:
            for kS in (2, 3):
                if (段名, "同板块上限", f"{kS}笔") in 做过: continue
                r = 跑(D, kS=kS, rS=0.03); 挡 = t0 & ~r[4]; n = int(挡.sum())
                一样("同板块上限", f"{kS}笔", "仓位", 挡, 随机丢(n), kS=kS, rS=0.03)

        # ===== 减仓 =====
        for 量倍 in (2.0, 2.5, 3.0):
            TQ, TD, TP = [], [], []
            for q in np.flatnonzero(D["用"]):
                d, p = K.减_离200(D["数"]["O"], D["C"], D["V"], D["MA200"], D["V50"], D["JJ"][q], D["ed"][q, 0], D["X"][q], 1.5, 量倍)
                if d >= 0: TQ.append(q); TD.append(d); TP.append(p)
            TQ = np.array(TQ, np.int64); TD = np.array(TD, np.int64); TP = np.array(TP); TF = np.full(len(TQ), 1 / 3)
            def ft(TQ=TQ):
                O = D["数"]["O"]; d_ = []; p_ = []; q_ = []
                for q in TQ:
                    lo, hi = D["ed"][q, 0] + 1, D["X"][q] + 1
                    if hi <= lo: continue
                    d = rng.integers(lo, hi); px = O[d, D["JJ"][q]]
                    if np.isfinite(px): q_.append(q); d_.append(d); p_.append(px)
                return 跑(D, 减=(np.array(q_, np.int64), np.array(d_, np.int64), np.array(p_), np.full(len(q_), 1 / 3)))
            r = 一样("离200日线太远减三分之一", f"高出五成·天量{量倍}倍", "减仓", D["涨久"], ft, 减=(TQ, TD, TP, TF))
            if r is not None: rows[-1]["触发几笔"] = len(TQ); rows[-1]["真减了几笔"] = int(r[12].sum()); 存()

        # ===== 加仓 =====
        加 = [("金字塔一（五三二）", "金字塔一", s_, b_, f"每{s_}R加一次" + ("·保本后" if b_ else "·不限"), D["用"]) for s_ in (0.5, 1.0, 1.5) for b_ in (False, True)]
        加 += [("金字塔二（保本后每1.5R加半份、四分之一）", "金字塔二", None, True, "", D["用"])]
        加 += [("欧奈尔的加法", "欧奈尔", g_, False, f"每涨{g_*100:.1f}%", D["spy上"] & D["放量"]) for g_ in (0.02, 0.025)]
        加 += [("海龟的加法", "海龟", None, b_, "保本后" if b_ else "不限", D["单边"]) for b_ in (False, True)]
        加 += [("新平台突破再加", "新平台", P, b_, f"平台{P}天" + ("·保本后" if b_ else "·不限"), D["用"]) for P in (10, 15, 20) for b_ in (False, True)]
        加 += [("回踩50日线不破再加", "回踩50", None, b_, "保本后" if b_ else "不限", D["用"]) for b_ in (False, True)]
        for 名, 种, 参, 要保本, 档, 条件 in 加:
            for 顶, 顶名 in ((0.20, ""), (0.40, "·加的单只顶放到40%")):
                if 顶 == 0.40 and 种 not in ("海龟", "金字塔二"): continue
                if (段名, 名, 档 + 顶名) in 做过: continue
                LQ, LD, LP, LF, LB = 造腿(D, 种, 参, 要保本)
                起 = np.full(D["nE"], 0.5 if 种 in ("金字塔一", "欧奈尔") else 1.0)
                def fa(LQ=LQ, LF=LF, 要保本=要保本, 起=起, 顶=顶):
                    return 跑(D, 起仓=起, 腿=随机腿(D, LQ, LF, 要保本, rng), 单只顶=顶)
                r = 一样(名, 档 + 顶名, "加仓", 条件, fa, 起仓=起, 腿=(LQ, LD, LP, LF), 单只顶=顶)
                if r is None: continue
                lfill, lpnl, lcost, eq_in = r[9], r[10], r[11], r[7]
                for nm_, mk in (("保本后加的", LB), ("保本前加的", ~LB)):
                    mm = lfill & mk; n = int(mm.sum()); x = lpnl[mm]; ret = x / np.where(lcost[mm] > 0, lcost[mm], 1) * 100
                    腿表.append(dict(段=段名, 名=名, 档=档 + 顶名, 哪种=nm_, 想加几次=int(mk.sum()), 真加上几次=n,
                                    每次赚pct=round(float(ret.mean()), 2) if n else np.nan, 赚钱占比pct=round(float((x > 0).mean() * 100), 1) if n else np.nan,
                                    利润因子=round(float(x[x > 0].sum() / -x[x < 0].sum()), 2) if n and (x < 0).any() else np.nan,
                                    每次占净值bp=round(float((x / eq_in[LQ[mm]]).mean() * 1e4), 1) if n else np.nan, 不到50次="⚠" if n < 50 else ""))
                rows[-1]["想加几次"] = len(LQ); rows[-1]["真加上几次"] = int(lfill.sum()); 存()
        print(段名, "完", round(time.time() - t00), "秒", flush=True)
    print("DONE", round(time.time() - t00), "秒")
