# -*- coding: utf-8 -*-
"""《1101》Gemini 的三级预警（《841》第 1~5 节）照它的写法跑一遍（跑批-3 · 2026-12-09）。只记亮灯，不动仓位。它的数全部「待核」。

每天收盘算，只用当天收盘以前的数（下单那一刻知道什么）：
 黄（停止加仓），三条同时：
   ① 过去 252 天涨幅 ≥ 20%（今天收盘 ÷ 252 天前收盘），且收盘离 252 天最高收盘不超过 5%；
   ② 二次摸高背离：首次摸高 = 过去 252 天里、至少 15 天以前的最高收盘；最近 10 天里有一天收盘在它 ±3% 以内，
      而那天标普 500 站上 50 日线的比例比首次摸高那天低 ≥10 个点。
      （它给的另一种「或：10 日内创 52 周新低家数 ≥ 新高家数」：没有标普的新高新低家数，没法算，只用宽度这一种。）
   ③ 过去 20 天里派发日 ≥ 4 个（收跌 ≥0.2% 且量大于前一天）。
 橙（收紧止损），黄亮着的时候再加两条：
   ① 放量（量 ≥ 20 日均量 × 1.1）收盘跌破 50 日线（前一天还在上面）；
   ② 黄亮以来出现过「收盘突破前高、3 天内又收回前高下面」，或「这次反弹高点比前高低 ≥1.5%」；且 50 日线走平（今天 ≤ 5 天前 × 1.002）。
 红（可先减两三成），橙亮着的时候再加：
   顶部横满 30 天（颈线照下面的认法，第一次摸高到今天 ≥ 30 天）；收盘在颈线和颈线 + 0.8×ATR20 之间；
   最近两个局部小高点（左右各 3 天，已确认）后一个比前一个低 ≥ 0.3×ATR20，且收盘在 20 日 EMA 下、EMA 向下；
   过去 20 天里这是第 2 或第 3 次进入颈线带（隔 ≥3 天算另一次）；过去 10 天下跌日均量 ≥ 上涨日均量 × 1.25。
 颈线（只能用当时已经走出来的 K 线）：往回 189 天的最高收盘（已确认的摆动高点），离它 3% 以内的已确认摆动高点算摸高，
   相邻两次之间回落 ≥3×ATR，≥2 次；颈线 = 第一次到最后一次摸高之间的最低收盘。每天重算。
 跌破：收盘 < 颈线 ×(1 − 0.8%)（相邻跑 0.5% / 1.2%）。
 撤销（任一条，第二天撤）：
   甲 放量（≥1.2 倍 20 日均量）收盘比顶部区间最高收盘高 ≥0.5%，且宽度 > 55% → 全撤；
   乙 橙或红亮着时，放量站上 50 日线、连着 5 天收在 50 日线上、50 日线向上（> 5 天前 × 1.003）→ 全撤；
   丙 红亮满 20 天没跌破 → 降回黄；红亮满 40 天还没跌破 → 全撤。
   （我们补的：一轮预警从黄亮起满 120 天、既没跌破也没撤，按「过期」结束。）
宽度：标普 500 成分股站上 50 日线的比例（2003-11 起 Polygon，每天约 480 只；`market_macro_1105/领先信号_1128/标普500_站上50日线比例/`）。
另数《841》第 4 节那句「把 20 日线换成放量跌破 50 日线且 50 日线走平，19 次能降到 5~7 次，真的大顶一个不漏」。
数据：SPY、QQQ 日线（2003-09 起），只读到 2021-12-31。报 2005–2021。
用法：python3 三级预警_1209.py
"""
import os, sys, importlib
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(UP))
sys.path.insert(0, UP); 案 = importlib.import_module("案卷_1206")
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
M5 = os.path.join(ROOT, "market_macro_1105")


def 准备(t):
    D = 案.读(t); idx = D.index
    C, O, H, L, V = (D[k].values.astype(float) for k in "COHLV"); n = len(C)
    s = lambda x, w: pd.Series(x).rolling(w, min_periods=w).mean().values
    pc = np.r_[np.nan, C[:-1]]; TR = np.fmax(H - L, np.fmax(np.abs(H - pc), np.abs(L - pc)))
    B = pd.read_csv(os.path.join(M5, "领先信号_1128/标普500_站上50日线比例/标普500_站上50日线比例.csv"), parse_dates=["date"]).set_index("date").pct_above_50dma
    B = B[B.index >= "2003-11-01"].reindex(idx).ffill(limit=3).values
    hyg = pd.read_csv(os.path.join(M5, "领先信号_1128/信用利差/HYG_复权日线.csv"), parse_dates=["date"]).set_index("date").adjusted_close.reindex(idx).ffill(limit=3)
    q = 案.读("QQQ").C.reindex(idx).ffill(limit=3); sp = 案.读("SPY").C.reindex(idx); rs = (q / sp)
    swH = np.zeros(n, bool); swH3 = np.zeros(n, bool)
    for i in range(5, n - 5): swH[i] = C[i] == C[i - 5:i + 6].max()
    for i in range(3, n - 3): swH3[i] = C[i] == C[i - 3:i + 4].max()
    return dict(t=t, idx=idx, C=C, O=O, H=H, L=L, V=V, n=n, MA20=s(C, 20), MA50=s(C, 50), V20=pd.Series(V).shift(1).rolling(20).mean().values,
                ATR=s(TR, 14), ATR20=s(TR, 20), EMA20=pd.Series(C).ewm(span=20, adjust=False).mean().values, B=B, swH=swH, swH3=swH3,
                hyg=hyg.values, hyg50=hyg.rolling(50).mean().values, rs=rs.values, rs50=rs.rolling(50).mean().values)


def 颈线(S, d):
    C, A, sw = S["C"], S["ATR"], S["swH"]; s = d - 189; e = d - 1
    if s < 0: return np.nan, None
    p = s + int(np.argmax(C[s:e + 1])); P = C[p]
    if p + 5 > e or not sw[p]: return np.nan, None
    cand = np.flatnonzero(sw[s:e - 4]) + s; cand = cand[C[cand] >= P * 0.97]; ch = []
    for i in cand:
        if ch and (C[ch[-1]] - C[ch[-1]:i + 1].min()) < 3 * A[i]:
            if C[i] > C[ch[-1]]: ch[-1] = i
            continue
        ch.append(i)
    if len(ch) < 2: return np.nan, None
    return C[ch[0]:ch[-1] + 1].min(), ch


def 黄条件(S, d):
    C, B, V = S["C"], S["B"], S["V"]
    if d < 260 or not np.isfinite(B[d]): return False
    hi = C[d - 252:d + 1].max()
    条1 = C[d] / C[d - 252] - 1 >= 0.20 and C[d] >= hi * 0.95
    i1 = d - 252 + int(np.argmax(C[d - 252:d - 14])); H1 = C[i1]
    条2 = False
    for j in range(d - 9, d + 1):
        if j - i1 >= 15 and abs(C[j] / H1 - 1) <= 0.03 and np.isfinite(B[j]) and np.isfinite(B[i1]) and B[j] <= B[i1] - 10: 条2 = True
    r = C[d - 19:d + 1] / C[d - 20:d] - 1; vu = V[d - 19:d + 1] > V[d - 20:d]
    条3 = ((r <= -0.002) & vu).sum() >= 4
    return 条1 and 条2 and 条3


def 跑(S, 破=0.008):
    C, V, V20, MA50, B, n = S["C"], S["V"], S["V20"], S["MA50"], S["B"], S["n"]; idx = S["idx"]
    轮们 = []; 轮 = None; 灯 = []
    for d in range(262, n):
        nk, ch = 颈线(S, d)
        if 轮 is not None:
            # 跌破
            if np.isfinite(nk) and C[d] < nk * (1 - 破):
                轮["结局"] = "跌破颈线"; 轮["结束日"] = d; 轮["结束颈线"] = nk; 轮们.append(轮); 轮 = None; continue
            级 = 轮["级"]
            # 撤销甲
            区高 = C[轮["起"] - 189:d].max() if 轮["起"] >= 189 else C[:d].max()
            if V[d] >= 1.2 * V20[d] and C[d] >= 区高 * 1.005 and B[d] > 55:
                轮["结局"] = "撤：放量创新高且宽度 >55"; 轮["结束日"] = d; 轮们.append(轮); 轮 = None; continue
            if 级 in ("橙", "红") and (C[d - 4:d + 1] > MA50[d - 4:d + 1]).all() and V[d - 4:d + 1].max() >= V20[d] and MA50[d] > MA50[d - 5] * 1.003 and C[d - 5] <= MA50[d - 5]:
                轮["结局"] = "撤：站回 50 日线 5 天"; 轮["结束日"] = d; 轮们.append(轮); 轮 = None; continue
            if 级 == "红" and d - 轮["红日"] >= 40:
                轮["结局"] = "撤：红亮满 40 天没破"; 轮["结束日"] = d; 轮们.append(轮); 轮 = None; continue
            if 级 == "红" and d - 轮["红日"] >= 20 and not 轮.get("降过"):
                轮["级"] = "黄"; 轮["降过"] = True; 轮["降级日"] = d; 级 = "黄"
            if d - 轮["起"] >= 120:
                轮["结局"] = "过期（我们补的：满 120 天）"; 轮["结束日"] = d; 轮们.append(轮); 轮 = None; continue
            # 升级
            if 级 == "黄" and "橙日" not in 轮:
                a = C[d] < MA50[d] and C[d - 1] >= MA50[d - 1] and V[d] >= 1.1 * V20[d]
                s0 = 轮["起"] - 15; 假 = False; 降 = False
                for j in range(max(s0, 3), d + 1):
                    ph = C[j - 252:j].max()
                    if C[j] > ph and (C[j + 1:min(d, j + 3) + 1] < ph).any(): 假 = True
                hs = np.flatnonzero(S["swH3"][s0:d - 2]) + s0
                if len(hs) >= 2 and C[hs[-1]] <= C[hs[:-1]].max() * 0.985: 降 = True
                b = (假 or 降) and MA50[d] <= MA50[d - 5] * 1.002
                if a and b:
                    轮["级"] = "橙"; 轮["橙日"] = d; 灯.append(("橙", d, nk)); continue
            if 轮["级"] == "橙" and "红日" not in 轮 and np.isfinite(nk) and d - ch[0] >= 30:
                A = S["ATR20"][d]; 带 = (C >= nk) & (C <= nk + 0.8 * A)
                c1 = nk <= C[d] <= nk + 0.8 * A
                hs = np.flatnonzero(S["swH3"][d - 60:d - 2]) + d - 60
                c2 = len(hs) >= 2 and C[hs[-1]] < C[hs[-2]] - 0.3 * A and C[d] < S["EMA20"][d] and S["EMA20"][d] < S["EMA20"][d - 1]
                进 = np.flatnonzero(带[d - 19:d + 1]) + d - 19; k = 0; last = -99
                for i in 进:
                    if i - last >= 3: k += 1
                    last = i
                c3 = k in (2, 3)
                up = C[d - 9:d + 1] > C[d - 10:d]; dn = ~up
                c4 = dn.any() and up.any() and V[d - 9:d + 1][dn].mean() >= 1.25 * V[d - 9:d + 1][up].mean()
                if c1 and c2 and c3 and c4:
                    轮["级"] = "红"; 轮["红日"] = d; 灯.append(("红", d, nk)); continue
        else:
            if 黄条件(S, d):
                轮 = dict(起=d, 级="黄", 黄日=d, 黄颈线=nk); 灯.append(("黄", d, nk))
    if 轮 is not None: 轮["结局"] = "到 2021 年底还亮着"; 轮["结束日"] = n - 1; 轮们.append(轮)
    return 轮们, 灯


def 之后跌破(S, d0, 破, 窗=60):
    C = S["C"]
    for d in range(d0 + 1, min(S["n"], d0 + 1 + 窗)):
        nk, _ = 颈线(S, d)
        if np.isfinite(nk) and C[d] < nk * (1 - 破): return d, nk
    return None, None


def 左灯(S, 条3法, 过滤=None):
    """《1100》v5 的左侧灯（一年涨过 25%、离一年高点不到 6%、宽度背离或假突破），条件 3 两种写法；宽度用《1100》的池子宽度。"""
    C, V, V20, MA20, MA50 = S["C"], S["V"], S["V20"], S["MA20"], S["MA50"]; n = S["n"]; B = S["Bpool"]; out = []; last = -999
    放量跌 = (C < np.r_[np.nan, C[:-1]]) & (V > V20)
    for d in range(262, n):
        if not np.isfinite(B[d]): continue
        s_ = d - 252; hi = C[s_:d + 1].max(); ih = s_ + int(np.argmax(C[s_:d + 1])); lo_before = C[s_:ih + 1].min()
        条1 = hi / lo_before - 1 >= 0.25 and C[d] >= hi * 0.94
        tops = np.flatnonzero(S["swH"][d - 126:d - 4]) + d - 126; tops = tops[C[tops] >= hi * 0.97]
        背 = 2 <= len(tops) <= 3 and np.isfinite(B[tops[-1]]) and np.isfinite(B[tops[-2]]) and B[tops[-1]] <= B[tops[-2]] - 10 and d - tops[-1] <= 20
        假 = any(C[j] > C[j - 252:j].max() and C[d] < C[j - 252:j].max() for j in range(d - 3, d))
        if 条3法 == "20日线": 条3 = C[d] < MA20[d] and 放量跌[d - 14:d + 1].sum() >= 4
        else: 条3 = C[d] < MA50[d] and C[d - 1] >= MA50[d - 1] and V[d] >= 1.1 * V20[d] and MA50[d] <= MA50[d - 5] * 1.002
        if 过滤 == "QQQ/SPY 或 HYG 先破 50 日线":
            f1 = np.isfinite(S["rs50"][d]) and (S["rs"][d - 9:d + 1] < S["rs50"][d - 9:d + 1]).any()
            f2 = np.isfinite(S["hyg50"][d]) and (S["hyg"][d - 9:d + 1] < S["hyg50"][d - 9:d + 1]).any()
            if not (f1 or f2): continue
        if 条1 and (背 or 假) and 条3:
            if d - last > 20: out.append(d)
            last = d
    return out


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(UP, "规则v4_1208")); v4 = importlib.import_module("规则v4_1208")
    行, 灯行, 轮行, 左行, 大跌行 = [], [], [], [], []
    for t in ("SPY", "QQQ"):
        S = 准备(t); S["Bpool"] = v4.池子宽度().reindex(S["idx"]).values
        轮们, 灯 = 跑(S)
        idx, C = S["idx"], S["C"]
        for 级, d, nk in 灯:
            if idx[d] < pd.Timestamp("2005-01-01"): continue
            hi = C[d - 252:d + 1].max(); r = dict(票=t, 级=级, 日期=str(idx[d].date()), 收盘=round(C[d], 2), 离一年高点pct=round((C[d] / hi - 1) * 100, 1),
                                                 当天颈线=round(nk, 2) if np.isfinite(nk) else "还没有（摸高不到 2 次）")
            for 破 in (0.005, 0.008, 0.012):
                b, bn = 之后跌破(S, d, 破)
                r[f"60天内跌破{破*100:.1f}%"] = f"{idx[b].date()}（隔 {b - d} 天，颈线 {bn:.2f}）" if b is not None else "没破"
            r["之后60天最低离亮灯pct"] = round((C[d:d + 61].min() / C[d] - 1) * 100, 1)
            灯行.append(r)
        for z in 轮们:
            if idx[z["起"]] < pd.Timestamp("2005-01-01"): continue
            e = z["结束日"]; b, bn = 之后跌破(S, e, 0.008) if z["结局"].startswith("撤") else (None, None)
            轮行.append(dict(票=t, 黄=str(idx[z["黄日"]].date()), 橙=str(idx[z["橙日"]].date()) if "橙日" in z else "", 红=str(idx[z["红日"]].date()) if "红日" in z else "",
                             降级=str(idx[z["降级日"]].date()) if "降级日" in z else "", 结局=z["结局"], 结束=str(idx[e].date()),
                             撤了以后60天内又跌破=(f"{idx[b].date()}" if b is not None else "没有") if z["结局"].startswith("撤") else ""))
        # ④ 左侧灯：20 日线 vs 50 日线
        for 法, 滤 in (("20日线", None), ("50日线", None), ("50日线", "QQQ/SPY 或 HYG 先破 50 日线")):
            for d in 左灯(S, 法, 滤):
                if idx[d] < pd.Timestamp("2005-01-01"): continue
                左行.append(dict(票=t, 写法=法 + ("＋" + 滤 if 滤 else ""), 日期=str(idx[d].date()), 离一年高点pct=round((C[d] / C[d - 252:d + 1].max() - 1) * 100, 1),
                                之后60天最低pct=round((C[d:d + 61].min() / C[d] - 1) * 100, 1)))
        for e in 案.回撤们(pd.Series(C, index=idx), 起="2005-01-01"):
            d10 = idx[(idx > e["高点日"]) & (pd.Series(C, index=idx) <= e["高点"] * 0.9).values]
            大跌行.append(dict(票=t, 高点=str(e["高点日"].date()), 低点=str(e["低点日"].date()), 跌幅pct=e["跌幅pct"], 跌到10那天=str(d10[0].date()) if len(d10) else ""))
        print(t, flush=True)
    灯d = pd.DataFrame(灯行); 轮d = pd.DataFrame(轮行); 左d = pd.DataFrame(左行); 大d = pd.DataFrame(大跌行)
    # 每次 10% 以上大跌：高点前 60 天到跌满 10% 那天之间，有没有灯
    for 名, src, col in (("三级黄", 灯d[灯d.级 == "黄"], None), ("三级橙", 灯d[灯d.级 == "橙"], None), ("三级红", 灯d[灯d.级 == "红"], None)):
        大d[名] = [", ".join(src[(src.票 == r.票) & (src.日期 >= str((pd.Timestamp(r.高点) - pd.Timedelta(days=90)).date())) & (src.日期 <= r.跌到10那天)].日期) for r in 大d.itertuples()]
    for 写法 in 左d.写法.unique():
        src = 左d[左d.写法 == 写法]
        大d["左灯_" + 写法] = [", ".join(src[(src.票 == r.票) & (src.日期 >= str((pd.Timestamp(r.高点) - pd.Timedelta(days=90)).date())) & (src.日期 <= r.跌到10那天)].日期) for r in 大d.itertuples()]
    灯d.to_csv(os.path.join(OUT, "三级灯_每一次.csv"), index=False, encoding="utf-8-sig")
    轮d.to_csv(os.path.join(OUT, "三级灯_每一轮和撤销.csv"), index=False, encoding="utf-8-sig")
    左d.to_csv(os.path.join(OUT, "左侧灯_20日线对50日线.csv"), index=False, encoding="utf-8-sig")
    大d.to_csv(os.path.join(OUT, "每次10pct以上大跌_前面亮没亮.csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30); pd.set_option("display.unicode.east_asian_width", True); pd.set_option("display.max_colwidth", 60)
    print(灯d.to_string(index=False)); print(轮d.to_string(index=False)); print(左d.groupby(["票", "写法"]).size()); print(大d.to_string(index=False))
