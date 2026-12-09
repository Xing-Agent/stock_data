# -*- coding: utf-8 -*-
"""规则 v5（《797》末尾「12-08 补：规则 v5」）回测（跑批-3 · 2026-12-09 · 报告《1100》）
v5 = v4 拿掉「左侧减 30%」和它的买回（左侧条件照旧每天算，只记亮灯，不动仓位）；不带 C；右侧减多少跑三档（50% / 80% / 分两次各 40%）；
清零两种写法都报（刚凑齐那天才清 / 照字面）；另数「左侧灯亮了以后右侧减多少天内跟来」。下面是 v4 原来的说明，v5 只改了上面这几处。

原 v4 说明：规则 v4（《797》末尾「12-08 补：规则 v4」，Lin 12-08 的分步减仓 + Gemini《839》的数）回测

A 三步减仓（满仓起）：左侧减 30% → 右侧再减 50% → 清零（减掉剩下的）。B 熊市锁。C 没有顶的急跌里左侧接、右侧接。D = A+B+C。
Gemini 的数全部「待核」，一次动一个数、各跑相邻三档。凡是我们为了能跑补的写法，都标「我们补的」。

每一天收盘算，下一个交易日开盘动手（纳指综合只有收盘价，改成下一个交易日收盘）。只读到 2021-12-31。

数据：
  · SPY、QQQ：开高低收量（2003-09 起）。
  · 宽度：我们自己的池子（含退市；2005–2014 补全的池子、2015–2021 面板），每天池子里站上 50 日线的占比（probe/大盘强弱换尺子_1201/数_{一,二}.npz 的「宽度」）。
    每天池子 1,090~1,609 只（2005–2014）、634~1,149 只（2015–2021）。2005 年以前没有。当天收盘就知道。
  · 信用利差 BAA10Y（FRED，1986 起）；VIX（C 右侧接的另一条用）。
  · 1996–2004 旁证：纳指综合收盘价（没有量，要量的条件去掉）+ 标普 500 站上 50 日线比例（Yahoo，只有活下来的公司，偏高）。
用法：python3 规则v4_1208.py
"""
import os, sys, importlib, gzip, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(UP))
sys.path.insert(0, UP); 试 = importlib.import_module("指数上试_1206"); 案 = importlib.import_module("案卷_1206")
sys.path.insert(0, os.path.join(UP, "往前到1987_1207")); 往 = importlib.import_module("往前到1987_1207")
M5 = os.path.join(ROOT, "market_macro_1105"); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(1208)

默认 = dict(左减=0.0, 放量跌日=4, 横=30, 破=0.008, 利差=0.65, 急档="默认", 清法="刚凑齐", 右减="50%")
急档们 = {"宽": (0.08, 32, 25), "默认": (0.10, 28, 20), "严": (0.12, 24, 15)}   # 离 20 日高点跌多少（QQQ、纳指 +2 个点）、RSI 低于、宽度低于


def 池子宽度():
    out = []
    for s, a, b in (("一", "2005-01-01", "2014-12-31"), ("二", "2015-01-01", "2021-12-31")):
        d = np.load(os.path.join(ROOT, f"probe/大盘强弱换尺子_1201/数_{s}.npz"), allow_pickle=True)
        w = pd.Series(d["宽度"] * 100, index=pd.to_datetime(d["idx"])); out.append(w.loc[a:b])
    return pd.concat(out)


def 外部(idx, 宽度源):
    baa = pd.read_csv(os.path.join(M5, "领先信号_1128/信用利差/BAA10Y_FRED.csv"), parse_dates=["date"]).set_index("date").value_pct
    baa = baa.shift(1).reindex(baa.index.union(idx)).ffill().reindex(idx)        # 往后挪一天：FRED 的日利差第二天才发布
    vix = pd.DataFrame(json.load(gzip.open(os.path.join(M5, "VIX/daily.json.gz")))["data"]).assign(date=lambda x: pd.to_datetime(x.date)).set_index("date")["close"].astype(float)
    vix = vix.reindex(idx).ffill(limit=3)
    if 宽度源 == "池子": B = 池子宽度().reindex(idx)
    else: B = pd.read_csv(os.path.join(M5, "领先信号_1128/标普500_站上50日线比例/标普500_站上50日线比例.csv"), parse_dates=["date"]).set_index("date").pct_above_50dma.reindex(idx).ffill(limit=3)
    return baa.values, vix.values, B.values


def 准备(D, 有量, baa, vix, B, 急跌门槛加):
    C, O, H, L = (D[k].values.astype(float) for k in "COHL"); n = len(C)
    V = D.V.values.astype(float) if 有量 else np.full(n, np.nan)
    s = lambda x, w: pd.Series(x).rolling(w, min_periods=w).mean().values
    MA20, MA50, MA200 = s(C, 20), s(C, 50), s(C, 200)
    V20 = pd.Series(V).shift(1).rolling(20).mean().values                     # 前 20 天均量
    pc = np.r_[np.nan, C[:-1]]; TR = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc))) if 有量 else np.r_[np.nan, np.abs(np.diff(C))]
    ATR = s(TR, 14)
    dC = np.r_[0, np.diff(C)]; up = pd.Series(np.where(dC > 0, dC, 0)).ewm(alpha=1 / 14).mean().values; dn = pd.Series(np.where(dC < 0, -dC, 0)).ewm(alpha=1 / 14).mean().values
    RSI = 100 - 100 / (1 + up / np.maximum(dn, 1e-12))
    放量跌 = (C < pc) & (V > V20) if 有量 else np.zeros(n, bool)
    swH = np.zeros(n, bool)
    for i in range(5, n - 5): swH[i] = C[i] == C[i - 5:i + 6].max()
    baa_min = pd.Series(baa).rolling(252, min_periods=200).min().values
    V60max = pd.Series(V).rolling(60).max().values
    return dict(C=C, O=O, H=H, L=L, V=V, V20=V20, MA20=MA20, MA50=MA50, MA200=MA200, ATR=ATR, RSI=RSI, 放量跌=放量跌, swH=swH, baa=baa, baa_min=baa_min, vix=vix, B=B,
                V60max=V60max, n=n, idx=D.index, 有量=有量, 急跌门槛加=急跌门槛加)


def 颈线(S, d, 横):
    """到 d-1 为止：往回 189 天的最高收盘（已确认的摆动高点），摸高 = 离它 3% 以内的确认摆动高点，相邻两次之间回落 ≥3 倍 ATR，≥2 次，第一次摸高到今天 ≥ 横 天。"""
    C, A, sw = S["C"], S["ATR"], S["swH"]; s = d - 189; e = d - 1
    if s < 0: return np.nan
    p = s + int(np.argmax(C[s:e + 1])); P = C[p]
    if p + 5 > e or not sw[p]: return np.nan
    cand = np.flatnonzero(sw[s:e - 4]) + s; cand = cand[C[cand] >= P * 0.97]; ch = []
    for i in cand:
        if ch and (C[ch[-1]] - C[ch[-1]:i + 1].min()) < 3 * A[i]:
            if C[i] > C[ch[-1]]: ch[-1] = i
            continue
        ch.append(i)
    if len(ch) < 2 or d - ch[0] < 横: return np.nan
    return C[ch[0]:ch[-1] + 1].min()


def 跑(S, P, 用B, 用C):
    C, O, H, L, V, V20, B = S["C"], S["O"], S["H"], S["L"], S["V"], S["V20"], S["B"]
    MA20, MA50, MA200 = S["MA20"], S["MA50"], S["MA200"]; n = S["n"]; 有量 = S["有量"]
    急跌, rsi门, 宽门 = 急档们[P["急档"]]; 急跌 += S["急跌门槛加"]
    f = np.ones(n); p = 1.0; 锁 = False; ev = []; 清条件昨 = False; 灯 = []; 灯末 = -999
    左 = None; 右 = None; 锁起 = None; 急 = None
    def 记(d, 动作, 新p, 说明=""):
        hi = C[max(0, d - 252):d + 1].max()
        ev.append(dict(日期=str(S["idx"][d].date()), 动作=动作, 仓位从=round(p, 2), 仓位到=round(新p, 2), 收盘=round(C[d], 2), 离一年高点pct=round((C[d] / hi - 1) * 100, 1), 说明=说明))
    for d in range(260, n - 1):
        if not np.isfinite(B[d]) and S["宽度必须"]: f[d + 1] = p; continue
        宽 = B[d] if np.isfinite(B[d]) else np.nan
        放 = (V[d] > V20[d]) if 有量 else True
        利差升 = S["baa"][d] - S["baa_min"][d]
        # ---- 左侧：只记亮灯，不动仓位（前 20 个交易日亮过的不重复算）----
        s_ = d - 252; hi = C[s_:d + 1].max(); ih = s_ + int(np.argmax(C[s_:d + 1])); lo_before = C[s_:ih + 1].min()
        条1 = hi / lo_before - 1 >= 0.25 and C[d] >= hi * 0.94
        tops = np.flatnonzero(S["swH"][d - 126:d - 4]) + d - 126; tops = tops[C[tops] >= hi * 0.97]
        背 = len(tops) >= 2 and len(tops) <= 3 and np.isfinite(B[tops[-1]]) and np.isfinite(B[tops[-2]]) and B[tops[-1]] <= B[tops[-2]] - 10 and d - tops[-1] <= 20
        假 = False
        for j in range(d - 3, d):
            ph = C[j - 252:j].max()
            if C[j] > ph and C[d] < ph: 假 = True
        条3 = C[d] < MA20[d] and (S["放量跌"][d - 14:d + 1].sum() >= P["放量跌日"] if 有量 else True)
        if 条1 and (背 or 假) and 条3:
            if d - 灯末 > 20: 灯.append(dict(日期=str(S["idx"][d].date()), d=d, 收盘=C[d], 离一年高点pct=round((C[d] / hi - 1) * 100, 1), 为什么=("宽度背离" if 背 else "") + ("假突破" if 假 else ""), 当时仓位=p))
            灯末 = d
        # ---- B 熊市锁 ----
        if 锁:
            锁起["利差高"] = max(锁起["利差高"], S["baa"][d])
            ok = (C[d - 4:d + 1] > MA50[d - 4:d + 1]).all() and MA50[d] > MA50[d - 5] and 宽 >= 60 and 锁起["利差高"] - S["baa"][d] >= 0.3
            if ok: 记(d, "B 开锁买回", 1.0); p = 1.0; 锁 = False; 左 = 右 = None
            f[d + 1] = p; continue
        # ---- 清零（我们补的：只在三条「刚凑齐」那天算，凑齐以后一直成立不重复算，免得开锁 / 回满第二天又清）----
        清条件 = C[d] < MA200[d] and MA200[d] / MA200[d - 20] - 1 <= 0.003 and 利差升 >= P["利差"]
        清边 = (清条件 and not 清条件昨) if P["清法"] == "刚凑齐" else 清条件; 清条件昨 = 清条件
        if p > 0 and 清边:
            记(d, "A 清零", 0.0, f"利差比一年最低高 {利差升:.2f}"); p = 0.0
            if 用B: 锁 = True; 锁起 = dict(利差高=S["baa"][d])
            右 = dict(nk=np.nan, 站回=False, 清过=True, d=d, 上方天=0) if 右 is None else {**右, "清过": True}
            f[d + 1] = p; continue
        # ---- 右侧 ----
        if 右 is None and p >= 1.0 - 1e-9:
            nk = 颈线(S, d, P["横"]); a = b = False
            if np.isfinite(nk) and C[d - 1] >= nk * (1 - P["破"]):
                a = C[d] < nk * (1 - P["破"]) or (C[d] < nk and C[d - 1] < nk and C[d - 2] >= nk)
            if C[d] < MA50[d] and C[d - 1] >= MA50[d - 1] and 放 and MA50[d] < MA50[d - 5] and 宽 < 45: b = True
            if a or b:
                减 = {"50%": 0.5, "80%": 0.8, "两次各40%": 0.4}[P["右减"]]
                新 = max(0.0, p - 减); 记(d, "A 右侧减", 新, "跌破颈线" if a else "放量破 50 日线、50 日线拐头、宽度 < 45"); p = 新
                右 = dict(nk=nk if a else MA50[d], 站回=False, 清过=False, d=d, 上方天=0); f[d + 1] = p; continue
        # ---- 右侧以后：站回颈线的处理、回补 ----
        if 右 is not None and p < 1.0:
            nk = 右["nk"]
            if np.isfinite(nk) and C[d] > nk: 右["站回"] = True; 右["上方天"] += 1
            else: 右["上方天"] = 0
            if 右["上方天"] >= 3 and 放 and C[d] > MA50[d] and MA50[d] > MA50[d - 5] and 宽 > 55:
                记(d, "A 右侧后站稳买回", 1.0); p = 1.0; 左 = 右 = None; f[d + 1] = p; continue
            if 右["站回"] and p > 0 and C[d] < L[d - 1] and C[d] < O[d] and not 右["清过"]:
                if P["右减"] == "两次各40%" and p > 0.2 + 1e-9:
                    记(d, "A 站回又收阴破前低：第二次减 40%", 0.2); p = 0.2; 右["清过"] = True; f[d + 1] = p; continue
                记(d, "A 站回又收阴破前低：剩下的也减", 0.0); p = 0.0; 右["清过"] = True; f[d + 1] = p; continue
            # 我们补的：没有锁的时候，右侧减以后（至少 5 天）站上 50 日线 5 天、50 日线向上、宽度 ≥ 55 → 回满
            if d - 右.get("d", -99) >= 5 and (C[d - 4:d + 1] > MA50[d - 4:d + 1]).all() and MA50[d] > MA50[d - 5] and 宽 >= 55:
                记(d, "A 回满（我们补的：站上 50 日线 5 天）", 1.0); p = 1.0; 左 = 右 = None; f[d + 1] = p; continue
        # ---- C 没有顶的急跌 ----
        if 用C:
            hi20 = C[d - 19:d + 1].max(); 跌 = C[d] / hi20 - 1; 坡 = MA200[d] / MA200[d - 20] - 1
            if 急 is None and 跌 <= -急跌 and 坡 >= 0.012:
                急 = dict(起=d, 低=C[d], 低日=d, 接=False, 止=np.nan, vix高=S["vix"][d] if np.isfinite(S["vix"][d]) else np.nan)
            if 急 is not None:
                if C[d] < 急["低"]: 急["低"] = C[d]; 急["低日"] = d
                if np.isfinite(S["vix"][d]): 急["vix高"] = np.nanmax([急["vix高"], S["vix"][d]])
                # 左侧接
                量最大 = (V[d] >= S["V60max"][d]) if 有量 else True
                if not 急["接"] and p < 1.0 and (L[d] <= MA200[d]) and S["RSI"][d] < rsi门 and 宽 < 宽门 and 量最大 and C[d] >= L[d] + 0.5 * (H[d] - L[d]):
                    新 = min(1.0, p + 0.3); 记(d, "C 左侧接", 新, f"离 20 日高点 {跌*100:.1f}%"); p = 新; 急["接"] = True; 急["止"] = L[d] - 0.5 * S["ATR"][d]; 急["加"] = 新 - ev[-1]["仓位从"]
                    f[d + 1] = p; continue
                if 急["接"] and np.isfinite(急["止"]) and C[d] < 急["止"]:
                    新 = max(0.0, p - 急["加"]); 记(d, "C 左侧接止损", 新); p = 新; 急["止"] = np.nan
                k = d - 急["低日"]
                a = 4 <= k <= 12 and 放 and C[d] / C[d - 1] - 1 >= 0.015 and C[d] > MA20[d]
                b = np.isfinite(急["vix高"]) and np.isfinite(S["vix"][d]) and S["vix"][d] <= 0.7 * 急["vix高"] and 5 <= k <= 10 and C[d] > C[急["低日"]:d].max()
                if (a or b) and p < 1.0:
                    记(d, "C 右侧接（补满）", 1.0, "放量涨 1.5% 站回 20 日线" if a else "VIX 回落三成、突破震荡上沿"); p = 1.0; 左 = 右 = None; 急 = None
                    f[d + 1] = p; continue
                if d - 急["起"] > 60: 急 = None
        f[d + 1] = p
    return f, pd.DataFrame(ev), pd.DataFrame(灯)


def 账户(S, f, tb, cost=0.0005):
    C, O, n = S["C"], S["O"], S["n"]; r_px = np.r_[0, C[1:] / C[:-1] - 1]; cash = np.r_[0, np.nan_to_num(tb[:-1]) / 100 / 252]; ret = np.zeros(n)
    for d in range(1, n):
        fp, fn = f[d - 1], f[d]
        if fp == fn: ret[d] = fn * r_px[d] + (1 - fn) * cash[d]
        elif S["有量"]:
            g1 = O[d] / C[d - 1] - 1; g2 = C[d] / O[d] - 1
            ret[d] = (1 + fp * g1 + (1 - fp) * cash[d]) * (1 + fn * g2 + (1 - fn) * 0) - 1 - abs(fn - fp) * cost
        else: ret[d] = fp * r_px[d] + (1 - fp) * cash[d] - abs(fn - fp) * cost
    return ret


def 随机分位(f, S, tb, a, b, real, reps=200):
    """同一段里，每一段「减了仓」的长度和减到几成不变，随机挪位置。"""
    idx = S["idx"]; m = np.flatnonzero((idx >= a) & (idx <= b)); ff = f[m]; runs = []; i = 0
    while i < len(ff):
        if ff[i] < 1:
            j = i
            while j < len(ff) and ff[j] == ff[i]: j += 1
            runs.append((j - i, ff[i])); i = j
        else: i += 1
    if not runs: return np.nan
    C = S["C"]; r_px = np.r_[0, C[1:] / C[:-1] - 1][m]; cash = np.r_[0, np.nan_to_num(tb[:-1]) / 100 / 252][m]; xs = []
    for _ in range(reps):
        g = np.ones(len(m))
        for L_, lv in runs:
            s = rng.integers(0, max(1, len(m) - L_)); g[s:s + L_] = np.minimum(g[s:s + L_], lv)
        r = g * r_px + (1 - g) * cash; eq = np.cumprod(1 + r); xs.append((eq[-1] ** (252 / len(r)) - 1) * 100)
    return round(float((np.array(xs) < real).mean() * 100), 1)


def 网格():
    out = []
    for 右减 in ("50%", "80%", "两次各40%"):
        for 清法 in ("刚凑齐", "字面"):
            P = dict(默认); P.update(右减=右减, 清法=清法); out.append((f"右侧减{右减}｜清零{'刚凑齐那天' if 清法 == '刚凑齐' else '照字面'}", P))
    for nm, ch in [(f"横{v}天", dict(横=v)) for v in (20, 40)] + [(f"破{v*100:.1f}%", dict(破=v)) for v in (0.005, 0.012)] + [(f"利差{v}", dict(利差=v)) for v in (0.5, 0.8)]:
        P = dict(默认); P.update(ch); out.append((f"{nm}（其余照默认：右侧减50%、刚凑齐）", P))
    return out


if __name__ == "__main__":
    汇, 动作 = [], []; 仓位打印 = {}; 灯们 = []
    口们 = []
    for t in ("SPY", "QQQ"):
        D = 案.读(t); tb = 试.外部(D.index)["tb"]; baa, vix, B = 外部(D.index, "池子")
        S = 准备(D, True, baa, vix, B, 0.0 if t == "SPY" else 0.02); S["宽度必须"] = True
        口们.append((t, S, tb, (("2005-2014", "2005-01-01", "2014-12-31"), ("2015-2021", "2015-01-01", "2021-12-31"))))
    D, ex = 往.读数("1993-01-01", "2004-12-31"); baa, vix, B = 外部(D.index, "标普活下来的")
    S = 准备(D, False, baa, vix, B, 0.02); S["宽度必须"] = True
    口们.append(("纳指综合（旁证，没有量、宽度用标普活下来的）", S, ex["tb"], (("1996-2004", "1996-01-01", "2004-12-31"),)))
    for 名, S, tb, 段们 in 口们:
        for 档, P in 网格():
            for 组 in ("A", "A+B"):
                f, ev, 灯 = 跑(S, P, "B" in 组, False); ret = 账户(S, f, tb)
                row = dict(指数=名, 档=档, 组=组)
                for 段, a, b in 段们:
                    m = (S["idx"] >= a) & (S["idx"] <= b); y, dd = 试.成绩(ret, S["idx"], a, b)
                    e = ev[(ev.日期 >= a) & (ev.日期 <= b)] if len(ev) else ev
                    row[f"{段}每年赚pct"] = y; row[f"{段}最深亏pct"] = dd; row[f"{段}平均仓位pct"] = round(f[m].mean() * 100, 1)
                    row[f"{段}一年调仓几次"] = round(len(e) / (m.sum() / 252), 1)
                    for k in ("A 右侧减", "A 清零", "A 站回又收阴破前低：剩下的也减", "A 站回又收阴破前低：第二次减 40%", "B 开锁买回"):
                        row[f"{段}{k}次"] = int((e.动作 == k).sum()) if len(e) else 0
                    row[f"{段}随机分位"] = 随机分位(f, S, tb, a, b, y)
                汇.append(row)
                if 档.startswith("右侧减"):
                    for r in ev.to_dict("records"): 动作.append(dict(指数=名, 组=组, 档=档, **r))
                    if 档.startswith("右侧减50%｜清零刚凑齐") and 组 == "A+B":
                        for r in 灯.to_dict("records"):
                            k = ev[(ev.动作 == "A 右侧减") & (ev.日期 > r["日期"])] if len(ev) else ev
                            nx = (S["idx"].get_loc(pd.Timestamp(k.日期.iloc[0])) - r["d"]) if len(k) else None
                            灯们.append(dict(指数=名, **{x: y for x, y in r.items() if x != "d"}, 下一次右侧减隔几天=nx,
                                          之后60天最低离亮灯pct=round((S["C"][r["d"]:r["d"] + 61].min() / r["收盘"] - 1) * 100, 1)))
                    仓位打印[(名, 组, 档)] = pd.Series(f, index=S["idx"])
            print(名, 档, flush=True)
    pd.DataFrame(汇).to_csv(os.path.join(OUT, "v5汇总.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(动作).to_csv(os.path.join(OUT, "v5每一步_六种.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(灯们).to_csv(os.path.join(OUT, "v5左侧亮灯.csv"), index=False, encoding="utf-8-sig")
    w = []
    for (名, 组, 档), s in 仓位打印.items():
        for a, b in (("2000-09-01", "2003-03-31"), ("2008-01-01", "2009-04-30")):
            x = s.loc[a:b]
            if len(x): w.append(pd.DataFrame({"指数": 名, "组": 组, "档": 档, "段": f"{a[:7]}~{b[:7]}", "日期": x.index.date, "仓位": x.values}))
    pd.concat(w).to_csv(os.path.join(OUT, "两段每天的仓位_六种.csv"), index=False, encoding="utf-8-sig")
    print("DONE")
