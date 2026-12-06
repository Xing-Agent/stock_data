# -*- coding: utf-8 -*-
"""《965》第二步：规则 v1（《797》）和 v2（Gemini《826》、怎么报照《827》第四节）在标普（SPY）、纳指（QQQ）上试（跑批-3 · 2026-12-06）

下单那一刻知道什么：所有认定、确认、买回都只用**当天收盘以前**的数，当天收盘判断，**第二天开盘**动手。
  箱子、颈线、摆动低点都按当天往回看（摆动低点要右边 5 根走完才算确认）；VIX、VIX3M、利差、宽度都用当天收盘值（利差是 FRED 日值，当天就有）。
空仓期间拿国库券（DTB3）利息；进出各算 5 个基点。

轨道：
  P1 = v1 派发顶（《797》：箱子 60 天、高低差 ≤15%、之前 12 个月涨 ≥20%、箱子最高在一年最高 3% 以内、下沿碰 ≥2 次；收盘破箱底 − 0.5 ATR）。
  P2 = v2 派发顶（《826》第 1 节合成版）三档：
       宽：前涨 ≥20%、箱子 30~100 天、宽 5~14%、摸顶 ≥2 次；默认：25%、40~140、6~16%、2 次；严：35%、60~180、8~20%、3 次。
       颈线 = 窗口里确认的摆动低点中最低的收盘价，且至少 2 个摆动低点落在颈线到颈线 + 1.5 ATR20 里；摸顶 = 间隔 ≥15 天、落在箱顶下 1 ATR20 以内的摆动高点；
       箱顶要在两年最高 5% 以内；破位 = 收盘 < 颈线 × 0.995 且当天量 ≥ 20 日均量 × 1.1。
       确认三版：只看形态 / 形态 +（VIX 倒挂或 VIX>20，没有 VIX3M 的年份用 VIX>22）+ 标普宽度 <45% / 再加利差（BAA10Y 比一年最低高 ≥0.65）。
       确认可以在破位后 10 天内补齐（期间收盘一直在颈线下面）。
  K = 急跌熔断（《826》第 4 节）三档：标普收盘破 50 日线且 5 天累计跌 ≥3.5/4.5/5.5%；VIX ≥22/24/28 且 VIX÷VIX3M ≥1.05（没有 VIX3M 时只看 VIX）；
      宽度 5 天内掉超过 15 个点且 <40%。三条同时满足。
买回（每种分开）：A 宽度冲击或 VIX 回落；B 跟进日 + 站回 50 日线；A 或 B 先到；v1①站回颈线（急跌那趟用 50 日线）；②跟进日（低点后 4~15 天、涨 ≥1.25%、量比前一天大）；
     ③站回 200 日线连着 3 天；④（派发那趟要先到过目标位）低点后出现更高的低点、再创反弹新高。
用法：python3 指数上试_1206.py
"""
import os, sys, gzip, json, itertools
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out_指数"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, HERE); import importlib; 案 = importlib.import_module("案卷_1206")
M5 = os.path.join(ROOT, "market_macro_1105"); rng = np.random.default_rng(965)


def 外部(idx):
    j = lambda p: pd.DataFrame(json.load(gzip.open(os.path.join(M5, p)))["data"]).assign(date=lambda x: pd.to_datetime(x.date)).set_index("date")["close"]
    vix = j("VIX/daily.json.gz").reindex(idx).ffill(); tb = j("DTB3/daily.json.gz").reindex(idx).ffill()
    v3 = pd.read_csv(os.path.join(M5, "领先信号_1128/VIX3M/VIX3M_日线.csv"), parse_dates=["date"]).set_index("date").close.reindex(idx)
    v3 = v3.where(idx >= pd.Timestamp("2006-07-17")).ffill(limit=3)
    baa = pd.read_csv(os.path.join(M5, "领先信号_1128/信用利差/BAA10Y_FRED.csv"), parse_dates=["date"]).set_index("date").value_pct
    baa = baa.reindex(baa.index.union(idx)).ffill(); baa_up = (baa - baa.rolling(252, min_periods=200).min()).reindex(idx)
    b50 = pd.read_csv(os.path.join(M5, "领先信号_1128/标普500_站上50日线比例/标普500_站上50日线比例.csv"), parse_dates=["date"]).set_index("date").pct_above_50dma.reindex(idx).ffill(limit=3)
    return dict(vix=vix.values, v3=v3.values, baa_up=baa_up.values, b50=b50.values, tb=tb.values)


def 基础(D):
    H, L, C, V = D.H.values, D.L.values, D.C.values, D.V.values.astype(float)
    pc = np.r_[np.nan, C[:-1]]; TR = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc)))
    s = lambda x, n: pd.Series(x).rolling(n, min_periods=n).mean().values
    return dict(ATR14=s(TR, 14), ATR20=s(TR, 20), MA10e=pd.Series(C).ewm(span=10, adjust=False).mean().values, MA20=s(C, 20), MA50=s(C, 50), MA200=s(C, 200), V20=s(V, 20),
                swL=摆动(L, low=True), swH=摆动(H, low=False))


def 摆动(x, low, n=5):
    m = np.zeros(len(x), bool)
    for i in range(n, len(x) - n):
        w = x[i - n:i + n + 1]
        m[i] = (x[i] == w.min() and (x[i - n:i] > x[i]).all()) if low else (x[i] == w.max() and (x[i - n:i] < x[i]).all())
    return m


def P1信号(D, W=60, 高差=0.15, 涨=0.20):
    sig = np.zeros(len(D), bool); neck = np.full(len(D), np.nan); tgt = np.full(len(D), np.nan)
    for s in 案.v1信号(D, W, 高差, 涨):
        i = D.index.get_loc(s["日"]); sig[i] = True; neck[i] = s["箱底"]; tgt[i] = s["目标"]
    return sig, neck, tgt


def P2形态(D, b, 档):
    前涨, (w0, w1), (k0, k1), 摸 = {"宽": (0.20, (30, 100), (0.05, 0.14), 2), "默认": (0.25, (40, 140), (0.06, 0.16), 2), "严": (0.35, (60, 180), (0.08, 0.20), 3)}[档]
    H, L, C, V = D.H.values, D.L.values, D.C.values, D.V.values.astype(float); n = len(C); A = b["ATR20"]
    C252 = pd.Series(C).rolling(252, min_periods=200).max().values; L504 = pd.Series(L).rolling(504, min_periods=300).min().values
    H504 = pd.Series(H).rolling(504, min_periods=300).max().values
    swL = np.flatnonzero(b["swL"]); swH = np.flatnonzero(b["swH"])
    brk = np.zeros(n, bool); neck = np.full(n, np.nan); top = np.full(n, np.nan)
    for d in range(400, n):
        if not (C252[d - 1] >= (1 + 前涨) * L504[d - 1]): continue
        if not (C[d] < C[d - 1]): continue
        best = None
        for W in range(w0, w1 + 1, 5):
            s = d - W; hi = H[s:d].max()
            if hi < 0.95 * H504[d - 1]: continue
            lows = swL[(swL >= s) & (swL <= d - 6)]
            if len(lows) < 2: continue
            nk = C[lows].min(); a = A[d - 1]
            if ((C[lows] >= nk) & (C[lows] <= nk + 1.5 * a)).sum() < 2: continue
            wid = (hi - nk) / hi
            if not (k0 <= wid <= k1): continue
            hs = swH[(swH >= s) & (swH <= d - 6)]; hs = hs[H[hs] >= hi - a]
            cnt = 0; last = -100
            for h in hs:
                if h - last >= 15: cnt += 1; last = h
            if cnt < 摸: continue
            best = (nk, hi); break
        if best is None: continue
        nk, hi = best
        if C[d] < nk * 0.995 and C[d - 1] >= nk * 0.995 and V[d] >= 1.1 * b["V20"][d]:
            brk[d] = True; neck[d] = nk; top[d] = hi
    return brk, neck, top


def P2信号(D, b, ex, 档, 确认):
    brk, neck, top = P2形态(D, b, 档); C = D.C.values; n = len(C)
    vix, v3, b50, baa = ex["vix"], ex["v3"], ex["b50"], ex["baa_up"]
    def ok(d):
        if 确认 == "只看形态": return True
        vv = (vix[d] > 20 or (v3[d] > 0 and vix[d] / v3[d] >= 1.0)) if np.isfinite(v3[d]) else vix[d] > 22
        c = vv and b50[d] < 45
        if 确认 == "再加利差": c = c and baa[d] >= 0.65
        return c
    sig = np.zeros(n, bool); nk = np.full(n, np.nan); tg = np.full(n, np.nan)
    for d in np.flatnonzero(brk):
        for e in range(d, min(n, d + 11)):
            if C[e] >= neck[d]: break
            if ok(e): sig[e] = True; nk[e] = neck[d]; tg[e] = neck[d] - (top[d] - neck[d]); break
    return sig, nk, tg


def K信号(Dspy, bspy, ex, 档):
    跌, vx = {"宽": (0.035, 22), "默认": (0.045, 24), "严": (0.055, 28)}[档]
    C = Dspy.C.values; n = len(C); vix, v3, b50 = ex["vix"], ex["v3"], ex["b50"]; sig = np.zeros(n, bool)
    for d in range(60, n):
        a = C[d] < bspy["MA50"][d] and C[d] / C[d - 5] - 1 <= -跌
        bb = vix[d] >= vx and (vix[d] / v3[d] >= 1.05 if np.isfinite(v3[d]) else True)
        c = np.isfinite(b50[d - 5]) and b50[d - 5] - b50[d] > 15 and b50[d] < 40
        sig[d] = a and bb and c
    return sig


def 模拟(D, b, ex, 触发, 买法, 对冲=False, A档=55, B线="MA50"):
    """触发：list of (名, sig, neck, tgt)。返回逐趟明细和每日收益。"""
    O, H, L, C, V = D.O.values, D.H.values, D.L.values, D.C.values, D.V.values.astype(float); n = len(C)
    vix, b50, baa, tb = ex["vix"], ex["b50"], ex["baa_up"], ex["tb"]
    ret = np.zeros(n); inpos = True; trips = []; cur = None; FEE = 0.0005
    for d in range(1, n):
        cash = (tb[d - 1] if np.isfinite(tb[d - 1]) else 0) / 100 / 252
        if cur is not None and cur.get("出日") == d:          # 今天开盘卖
            ret[d] = (O[d] / C[d - 1] - 1) + cash - FEE; inpos = False
            if cur["对冲"]: ret[d] += 0.25 * -(C[d] / O[d] - 1)
        elif cur is not None and cur.get("回日") == d:        # 今天开盘买回
            ret[d] = cash + (C[d] / O[d] - 1) - FEE; inpos = True
            trips.append(cur); cur = None
        else:
            if inpos: ret[d] = C[d] / C[d - 1] - 1
            else:
                ret[d] = cash
                if cur["对冲"] and d - cur["出日"] < 40: ret[d] += 0.25 * -(C[d] / C[d - 1] - 1) - 0.0089 / 252
        if d >= n - 1: continue
        # 收盘判断
        if inpos and cur is None:
            for 名, sig, nk, tg in 触发:
                if sig[d]:
                    pk = C[max(0, d - 252):d + 1].max()
                    cur = dict(轨道=名, 认定日=d, 出日=d + 1, 认定那天已跌pct=round((C[d] / pk - 1) * 100, 1), 颈线=nk[d], 目标=tg[d], 出价=O[d + 1],
                               对冲=对冲 and baa[d] >= 0.65, 低=C[d], 低日=d, 到过目标=False, 反弹高=None, vixmax=vix[d], b50低日=(d if b50[d] < 25 else -999))
                    break
        elif (not inpos) and cur is not None and d > cur["出日"]:
            # 更新状态
            if C[d] < cur["低"]: cur["低"] = C[d]; cur["低日"] = d; cur["反弹高"] = None
            if np.isfinite(cur["目标"]) and L[d] <= cur["目标"]: cur["到过目标"] = True
            if vix[d] > cur["vixmax"]: cur["vixmax"] = vix[d]
            if b50[d] < 25: cur["b50低日"] = d
            buy = None; e = cur["出日"]
            A1 = cur["b50低日"] >= e - 10 and d - cur["b50低日"] <= 10 and b50[d] >= A档
            A2 = cur["vixmax"] >= 35 and vix[d] <= cur["vixmax"] * 0.7 and C[d - 3:d + 1].min() > cur["低"] - 1e-9 and d - cur["低日"] >= 3 and C[d] > b["MA10e"][d]
            ftd = lambda x: 4 <= d - cur["低日"] <= 15 and C[d] / C[d - 1] - 1 >= x and V[d] > V[d - 1]
            Bc = ftd(0.015) and C[d] > b[B线][d]
            if 买法 == "A": buy = A1 or A2
            elif 买法 == "B": buy = Bc
            elif 买法 == "A或B": buy = A1 or A2 or Bc
            elif 买法 == "v1①站回颈线": lvl = cur["颈线"] if np.isfinite(cur["颈线"]) else b["MA50"][d]; buy = C[d] > lvl
            elif 买法 == "v1②跟进日": buy = ftd(0.0125)
            elif 买法 == "v1③站回200日线3天": buy = (C[d - 2:d + 1] > b["MA200"][d - 2:d + 1]).all()
            elif 买法 == "v1④更高低点再创反弹新高":
                if (cur["到过目标"] or not np.isfinite(cur["目标"])) and d - cur["低日"] >= 6:
                    seg = C[cur["低日"]:d + 1]; hiaft = seg.max()
                    # 低点之后：先反弹出一个高点，再回落出一个高于低点的低点（左右 3 根确认），今天收盘过那个反弹高点
                    i_hi = cur["低日"] + int(np.argmax(C[cur["低日"]:d - 3])) if d - 3 > cur["低日"] else None
                    if i_hi is not None and i_hi < d - 3:
                        lo2 = C[i_hi:d].min()
                        if lo2 > cur["低"] and C[d] > C[i_hi] and C[d - 1] <= C[i_hi]: buy = True
            if buy:
                cur.update(回认日=d, 回日=d + 1, 回价=O[d + 1])
    df = []
    for t in trips:
        df.append(dict(轨道=t["轨道"], 认定日=str(D.index[t["认定日"]].date()), 认定那天已跌pct=t["认定那天已跌pct"], 卖出日=str(D.index[t["出日"]].date()),
                       买回日=str(D.index[t["回日"]].date()), 空仓几天=t["回日"] - t["出日"], 这趟躲掉pct=round((t["出价"] / t["回价"] - 1) * 100, 1),
                       空仓期间最多又跌pct=round((t["低"] / t["出价"] - 1) * 100, 1), 加了对冲=t["对冲"]))
    if cur is not None:
        df.append(dict(轨道=cur["轨道"], 认定日=str(D.index[cur["认定日"]].date()), 认定那天已跌pct=cur["认定那天已跌pct"], 卖出日=str(D.index[cur["出日"]].date()) if cur["出日"] < n else "", 买回日="到2021年底没买回",
                       空仓几天=n - cur["出日"], 这趟躲掉pct=round((cur["出价"] / C[-1] - 1) * 100, 1) if cur["出日"] < n else np.nan, 空仓期间最多又跌pct=round((cur["低"] / cur["出价"] - 1) * 100, 1) if cur["出日"] < n else np.nan, 加了对冲=cur["对冲"]))
    return pd.DataFrame(df), ret


def 成绩(ret, idx, a, b):
    m = (idx >= a) & (idx <= b); r = ret[m]; eq = np.cumprod(1 + r); yrs = len(r) / 252
    return round((eq[-1] ** (1 / yrs) - 1) * 100, 1), round(float((eq / np.maximum.accumulate(eq) - 1).min() * 100), 1)


def 随机分位(ret_off_mask, Dret, cashr, idx, a, b, real, n=300):
    """同一段里，空仓的段数、每段多长都不变，随机挪位置。"""
    m = np.flatnonzero((idx >= a) & (idx <= b)); off = ret_off_mask[m]
    runs = []; i = 0
    while i < len(off):
        if off[i]:
            j = i
            while j < len(off) and off[j]: j += 1
            runs.append(j - i); i = j
        else: i += 1
    if not runs: return np.nan
    xs = []
    for _ in range(n):
        o = np.zeros(len(m), bool)
        for L_ in runs:
            s = rng.integers(0, max(1, len(m) - L_)); o[s:s + L_] = True
        r = np.where(o, cashr[m], Dret[m]); eq = np.cumprod(1 + r); xs.append((eq[-1] ** (252 / len(r)) - 1) * 100)
    return round(float((np.array(xs) < real).mean() * 100), 1)


if __name__ == "__main__":
    Ds = {t: 案.读(t) for t in ("SPY", "QQQ")}; idx = Ds["SPY"].index; Ds["QQQ"] = Ds["QQQ"].reindex(idx).ffill()
    ex = 外部(idx); bs = {t: 基础(Ds[t]) for t in Ds}
    print("VIX3M 从", idx[np.flatnonzero(np.isfinite(ex["v3"]))[0]].date(), "起有数", flush=True)
    K = {档: K信号(Ds["SPY"], bs["SPY"], ex, 档) for 档 in ("宽", "默认", "严")}
    汇 = []; 明细 = []; 段们 = (("2005-2014", "2005-01-01", "2014-12-31"), ("2015-2021", "2015-01-01", "2021-12-31"))
    买法们 = ["A或B", "A", "B", "v1①站回颈线", "v1②跟进日", "v1③站回200日线3天", "v1④更高低点再创反弹新高"]
    for t in ("SPY", "QQQ"):
        D = Ds[t]; b = bs[t]; Dret = np.r_[0, D.C.values[1:] / D.C.values[:-1] - 1]; cashr = np.r_[0, np.nan_to_num(ex["tb"][:-1]) / 100 / 252]
        n0 = np.full(len(D), np.nan)
        组们 = []
        s1 = P1信号(D); 组们.append(("v1 派发顶（默认）", [("v1派发", *s1)]))
        for 档 in ("宽", "默认", "严"):
            for 确认 in ("只看形态", "形态+VIX+宽度", "再加利差"):
                组们.append((f"v2 派发顶（{档}，{确认}）", [("v2派发", *P2信号(D, b, ex, 档, 确认))]))
        for 档 in ("宽", "默认", "严"): 组们.append((f"急跌熔断（{档}）", [("急跌", K[档], n0, n0)]))
        for 档 in ("宽", "默认", "严"):
            组们.append((f"两条轨道（v2 {档}+VIX+宽度、熔断 {档}）", [("v2派发", *P2信号(D, b, ex, 档, "形态+VIX+宽度")), ("急跌", K[档], n0, n0)]))
        for 名, 触发 in 组们:
            for 买法 in 买法们:
                for 对冲 in ((False, True) if 名.startswith("两条轨道（v2 默认") and 买法 == "A或B" else (False,)):
                    tr, ret = 模拟(D, b, ex, 触发, 买法, 对冲)
                    off = np.zeros(len(D), bool)
                    for r in tr.itertuples():
                        a_ = D.index.get_loc(pd.Timestamp(r.卖出日)) if r.卖出日 else len(D); e_ = D.index.get_loc(pd.Timestamp(r.买回日)) if r.买回日 != "到2021年底没买回" else len(D)
                        off[a_:e_] = True
                    row = dict(指数=t, 规则=名, 买回=买法, 加对冲=对冲, 一共几趟=len(tr), 躲掉的趟=int((tr.这趟躲掉pct > 0).sum()) if len(tr) else 0,
                               踏空的趟=int((tr.这趟躲掉pct <= 0).sum()) if len(tr) else 0, 躲掉合计pct=round(float(tr.这趟躲掉pct.sum()), 1) if len(tr) else 0,
                               空仓天数占比pct=round(off.mean() * 100, 1))
                    for 段, a, bb in 段们:
                        y, dd = 成绩(ret, D.index, a, bb); row[f"{段}每年赚pct"] = y; row[f"{段}最深亏pct"] = dd
                        row[f"{段}随机挪空仓排第几分位"] = 随机分位(off, Dret, cashr, D.index, a, bb, y) if not 对冲 else np.nan
                    # 大跌躲没躲：案卷里每次回撤的低点那天在不在空仓
                    汇.append(row)
                    if 买法 in ("A或B", "v1③站回200日线3天") or 名.startswith("v1"):
                        for r in tr.itertuples(): 明细.append(dict(指数=t, 规则=名, 买回=买法, 加对冲=对冲, **r._asdict()))
            print(t, 名, flush=True)
        # 不空仓（只当口径对照，不拿来评）
        for 段, a, bb in 段们:
            y, dd = 成绩(Dret, D.index, a, bb); 汇.append(dict(指数=t, 规则="（口径核对：一直拿着）", 买回="", **{f"{段}每年赚pct": y, f"{段}最深亏pct": dd}))
    pd.DataFrame(汇).to_csv(os.path.join(OUT, "汇总.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(明细).drop(columns=["Index"], errors="ignore").to_csv(os.path.join(OUT, "每一趟.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
