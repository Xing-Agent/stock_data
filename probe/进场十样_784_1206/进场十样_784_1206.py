# -*- coding: utf-8 -*-
"""《784》第二包 · 进场五样 + 做空五样，每样放在它自己的适用条件里验（报告 994）。引擎外，engine/ 不动。只读到 2021-12-31。
用法：python3 进场十样_784_1206.py 新|2015 [起批]      → out/单子_<池>_<批>.pkl、out/随机_<池>_<批>.pkl
定义照 skills_v2/xing-ta-master/references/toolbox.md 第三、五节，不改；书里没给的数写成三档（主档在中间）。

下单那一刻知道什么（自己查过）：信号都在第 t 天收盘以后才认（用到 t 天的收盘、最高最低、成交量），**一律第 t+1 天开盘进**；
止损用 t 天及以前的价算好；不用 t+1 天的最低价、收盘价、成交量。出场：1.5 倍风险平一半、挪到成本、最多 120 天（默认做法）；做空镜像。
成本单边 5 个基点，算在 R 里。跳空开盘越过止损的，按开盘价出（照默认出场函数）。

做多五样（都只在「半年最强的前两成」里做，和默认做法一样；强弱 = 过去 126 天涨幅在当天流动性池里的百分位）：
  多1 突破当天买：箱体放量突破（《543》找突破，本来就要求量 ≥ 1.4 倍）那天收盘认，第二天开盘价不超过突破线 ×(1+x) 才买；x = 3% / 5% / 7%。止损 = 突破那天最低 − 0.5 ATR。
  多2 回踩均线缩量买：突破以后 40 天里第一次回到 m 日线（最低 ≤ 线 × 1.01、收盘 ≥ 线 × 0.99），当天量 < 50 日均量 × 0.7；m = 10 / 20 / 50。止损 = min(当天最低, 线) − 0.5 ATR。
  多3 缩量回调后放量启动：前面连着 n 天收盘下跌（3 ≤ n ≤ 7）、这 n 天后一半的均量 < 前一半，第 t 天阳线、收盘越过前一天最高、量 ≥ k × 50 日均量；k = 1.2 / 1.3 / 1.5。止损 = 回调最低 − 0.5 ATR。
  多4 口袋支点：第 t 天收涨，量 > 过去 N 天里任何一天下跌日的量，收盘在 10 日线上、离 60 天最高收盘 15% 以内（还在平台里）；N = 8 / 10 / 12。止损 = 当天最低 − 0.5 ATR。
  多5 波动一次比一次小：过去 65 天里用 3% 之字形认回调，最近 K 次回调幅度一次比一次小、最后一次 < 10%，最近 10 天均量 < 50 日均量；第 t 天收盘越过最后那个小高点；K = 2 / 3 / 4。止损 = 最后那次回调的低点 − 0.5 ATR。
做空五样（不筛强弱）：
  空1 第四阶段才空：收盘从上往下跌破 150 日线（≈30 周线），而且 150 日线比 w 天前低（掉头向下）；w = 10 / 20 / 40。止损 = 当天最高 + 0.5 ATR。
  空2 熊市旗形下破：10 天内跌了 ≥ D 倍 ATR，之后横 10~20 天（横盘的高低差 ≤ 急跌幅度的一半、均量 < 急跌那几天的均量），第 t 天收盘跌破横盘下沿、量 ≥ 1.3 倍 50 日均量；D = 4 / 5 / 6。止损 = 横盘最高 + 0.5 ATR。
  空3 假突破诱多（只在板块和指数 ETF 上）：当天最高刺穿前 B 天的箱顶，收盘收回箱顶下面、收在全天的下三分之一；B = 40 / 50 / 63。止损 = 当天最高 + 0.5 ATR。
  空4 挑最弱的板块（只在板块 ETF 上）：过去 63 天比 SPY 弱得最多的那只，收盘跌破自己前 P 天最低才空；P = 10 / 20 / 50。止损 = 前 5 天最高 + 0.5 ATR。
  空5 最后一个平台失败：站上 200 日线以后的第 ≥ Q 个箱体突破（平台数照《990》），突破后 10 天内放量（≥ 1.2 倍）收盘跌回突破线下；Q = 3 / 4 / 5。止损 = 突破以来最高 + 0.5 ATR。
随机对照：每只票在可做的日子里随机抽 4% 的天，第二天开盘进，止损 = 进场价 ∓ k × ATR（k = 1 / 1.5 / 2 / 2.5 / 3 / 4），多空都算，出场一样。出表时按每样的笔数和中位止损宽度抽。"""
import os, sys, io, json, glob, importlib.util
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
def mod(n, f):
    sp = importlib.util.spec_from_file_location(n, os.path.join(ROOT, f)); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
甲 = mod("甲", "probe/每只票的脾气_1129/习惯甲_突破后回踩_1129.py"); 基 = mod("基", "probe/脾性表_1129/基准表_1129.py")
FEE = 5e-4; 池 = sys.argv[1]; 起批 = int(sys.argv[2]) if len(sys.argv) > 2 else 0; RNG = np.random.default_rng(784 + 起批 + (0 if 池 == "新" else 99))
hs = set(json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8"))["留出池名单"])
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}
KS = np.array([1.0, 1.5, 2.0, 2.5, 3.0, 4.0])


@njit(cache=True)
def 出场(o, h, l, c, k, Ep, S, 空):
    """k = 进场那根（开盘进，进场那根也查止损和目标）。空=True 镜像。返回 R（扣成本）。"""
    n = len(c); sg = -1.0 if 空 else 1.0; risk = sg * (Ep - S)
    if not (risk > 0): return np.nan
    tgt = Ep + sg * 1.5 * risk; st = S; w = 1.0; pnl = 0.0; half = False; last = k
    for j in range(k, min(n, k + 120)):
        if np.isnan(c[j]): continue
        last = j; oo = o[j] if not np.isnan(o[j]) else c[j]
        lo = l[j] if not 空 else -h[j]; hi = h[j] if not 空 else -l[j]; o2 = oo if not 空 else -oo
        st2 = st if not 空 else -st; tg2 = tgt if not 空 else -tgt; E2 = Ep if not 空 else -Ep
        if lo <= st2:
            fp = min(o2, st2) if j > k else st2; pnl += w * (fp - E2); return pnl / risk - 2 * FEE * abs(Ep) / risk
        if (not half) and hi >= tg2:
            fp = max(o2, tg2) if j > k else tg2; pnl += 0.5 * (fp - E2); w = 0.5; half = True; st = Ep
    cl = c[last] if not 空 else -c[last]
    return (pnl + w * (cl - (Ep if not 空 else -Ep))) / risk - 2 * FEE * abs(Ep) / risk


def 读大盘(idx):
    def 收(p): return pd.read_csv(os.path.join(ROOT, p), parse_dates=["date"]).set_index("date").adjusted_close.loc[:"2021-12-31"]
    spy = 收("market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"); qqq = 收("market_ext_1105/指数ETF长历史_1120/QQQ_日线.csv")
    rsp = 收("market_ext_1105/指数ETF长历史_1120/RSP_日线.csv"); iwm = 收("market_ext_1105/指数ETF长历史_1120/IWM_日线.csv")
    标200 = (spy > spy.rolling(200).mean()).reindex(idx).ffill().fillna(False).to_numpy(); 标50 = (spy > spy.rolling(50).mean()).reindex(idx).ffill().fillna(False).to_numpy()
    rq = (qqq / rsp).pct_change(63).reindex(idx).ffill(); ri = (iwm / spy).pct_change(63).reindex(idx).ffill()
    带 = np.where((ri > 0) & (ri >= rq), "小票带", np.where((rq > 0) & (rq > ri), "大科技带", "都不带")); 带[(rq.isna() | ri.isna()).to_numpy()] = "没数据"
    return 标200, 标50, 带, spy


def 一只(s, idx, o, h, l, c, v, mk, 强, 标200, 标50, 带, 起, 止, 是ETF=False):
    n = len(c); pc = np.r_[np.nan, c[:-1]]; out = []; rnd = []
    ev, atr = 甲.找突破(o, h, l, c, v)
    cs = pd.Series(c); vs = pd.Series(v)
    ma = {m: cs.rolling(m).mean().to_numpy() for m in (10, 20, 50, 150, 200)}
    v50 = vs.shift(1).rolling(50, min_periods=40).mean().to_numpy()
    股性 = pd.Series(atr / c).rolling(252, min_periods=150).median().to_numpy()
    win = (idx >= pd.Timestamp(起)) & (idx <= pd.Timestamp(止)); ok = mk & win & np.isfinite(atr) & (atr > 0)
    ok[-1] = False                                                       # 最后一天没有第二天
    def 记(名, 档, t, S, 空, 小):
        k = t + 1
        if k >= n or not ok[t] or np.isnan(o[k]): return
        Ep = o[k]
        if 空 and not (S > Ep): return
        if (not 空) and not (S < Ep): return
        R = 出场(o, h, l, c, k, Ep, S, 空)
        if np.isfinite(R): out.append((名, 档, s, idx[t], R, abs(Ep - S) / atr[t], bool(小), bool(标200[t]), bool(标50[t]), 带[t], 股性[t], 强[t]))
    强20 = 强 >= 0.8
    # ---------------- 做多（ETF 不做多）
    if not 是ETF:
        # 平台数（照《990》）
        下 = np.r_[0, np.cumsum(c < ma[200])]; 上次 = None; 台 = 0; 平台 = {}
        for e in ev:
            i = e["i"]
            if np.isfinite(ma[200][i]) and c[i] > ma[200][i]: 台 = 1 if (上次 is None or 下[i] - 下[上次 + 1] > 0) else 台 + 1
            else: 台 = 0
            上次 = i; 平台[i] = 台
        沿 = {m: pd.Series((c > ma[m]).astype(float)).rolling(60).mean().to_numpy() >= 0.8 for m in (10, 20, 50)}
        for e in ev:
            i = e["i"]; L = e["L"]
            if i + 1 >= n or not 强20[i]: continue
            # 多1
            for x in (0.03, 0.05, 0.07):
                if o[i + 1] <= L * (1 + x): 记("多1 突破当天买", f"不追过 {x:.0%}", i, l[i] - 0.5 * atr[i], False, 强[i] >= 0.9)
            # 多2
            for m in (10, 20, 50):
                for t in range(i + 1, min(n - 1, i + 41)):
                    if not np.isfinite(ma[m][t]): break
                    if l[t] <= ma[m][t] * 1.01:
                        if c[t] >= ma[m][t] * 0.99 and np.isfinite(v50[t]) and v[t] < 0.7 * v50[t] and 强20[t]:
                            记("多2 回踩均线缩量买", f"{m} 日线", t, min(l[t], ma[m][t]) - 0.5 * atr[t], False, 沿[m][t])
                        break
        # 多3
        dn = np.r_[False, c[1:] < c[:-1]]
        for t in np.where(ok & 强20 & (c > h - 1e9))[0]:
            if t < 60 or not (c[t] > o[t] and c[t] > h[t - 1]) or not np.isfinite(v50[t]): continue
            m_ = 0
            while m_ < 8 and dn[t - 1 - m_]: m_ += 1
            if not (3 <= m_ <= 7): continue
            seg = v[t - m_:t]; hlf = m_ // 2
            if not (seg[hlf:].mean() < seg[:m_ - hlf].mean()): continue
            小 = np.isfinite(ma[200][t]) and ma[50][t] > ma[200][t] and c[t] > ma[200][t]
            for kk in (1.2, 1.3, 1.5):
                if v[t] >= kk * v50[t]: 记("多3 缩量回调后放量启动", f"量 ≥ {kk} 倍", t, l[t - m_:t + 1].min() - 0.5 * atr[t], False, 小)
        # 多4
        mx60 = cs.rolling(60).max().to_numpy(); rng20 = (pd.Series(h).rolling(20).max() / pd.Series(l).rolling(20).min() - 1).to_numpy()
        up = c > pc
        for N in (8, 10, 12):
            dv = np.where(c < pc, v, 0.0); mxdv = pd.Series(dv).shift(1).rolling(N).max().to_numpy()
            sig = ok & 强20 & up & (v > mxdv) & (mxdv > 0) & (c >= ma[10]) & (c >= 0.85 * mx60)
            for t in np.where(sig)[0]:
                记("多4 口袋支点", f"看前 {N} 天", t, l[t] - 0.5 * atr[t], False, (c[t] < mx60[t]) and (rng20[t] < 0.15))
        # 多5
        for t in np.where(ok & 强20)[0]:
            if t < 70 or not np.isfinite(v50[t]): continue
            if np.nanmean(v[t - 10:t]) >= v50[t]: continue
            seg_h = h[t - 65:t]; seg_l = l[t - 65:t]
            piv = 甲_之字(seg_h, seg_l, 0.03)
            if len(piv) < 3: continue
            深 = []; 低 = []
            for a_ in range(len(piv) - 1):
                (i1, t1), (i2, t2) = piv[a_], piv[a_ + 1]
                if t1 == "H" and t2 == "L": 深.append(1 - seg_l[i2] / seg_h[i1]); 低.append(seg_l[i2])
            if not 深 or piv[-1][1] != "L" and piv[-1][1] != "H": continue
            lastH = max(seg_h[i_] for i_, t_ in piv if t_ == "H") if False else seg_h[[i_ for i_, t_ in piv if t_ == "H"][-1]]
            if not (c[t] > lastH and c[t - 1] <= lastH): continue
            小 = np.isfinite(ma[150][t]) and c[t] > ma[50][t] > ma[150][t]
            for K in (2, 3, 4):
                if len(深) >= K and all(深[-K + q] < 深[-K + q - 1] for q in range(1, K)) and 深[-1] < 0.10:
                    记("多5 波动一次比一次小", f"{K} 次收缩", t, 低[-1] - 0.5 * atr[t], False, 小)
        # 空1、空2、空5（个股）
        for w in (10, 20, 40):
            sig = ok & (c < ma[150]) & (pc >= np.r_[np.nan, ma[150][:-1]]) & (ma[150] < np.r_[np.full(w, np.nan), ma[150][:-w]])
            for t in np.where(sig)[0]: 记("空1 第四阶段才空", f"30 周线比 {w} 天前低", t, h[t] + 0.5 * atr[t], True, not 标200[t])
        for D in (4, 5, 6):
            for t in np.where(ok)[0]:
                if t < 40 or not np.isfinite(v50[t]) or v[t] < 1.3 * v50[t]: continue
                for L_ in range(10, 21):
                    b0 = t - L_; 盘h = h[b0:t].max(); 盘l = l[b0:t].min()
                    if not (c[t] < 盘l and c[t - 1] >= 盘l): continue
                    a0 = b0 - 10; 跌 = h[a0:b0].max() - l[b0 - 1] if a0 >= 0 else 0
                    if 跌 >= D * atr[b0] and (盘h - 盘l) <= 0.5 * 跌 and v[b0:t].mean() < v[a0:b0].mean():
                        记("空2 熊市旗形下破", f"急跌 ≥ {D} 倍 ATR", t, 盘h + 0.5 * atr[t], True, not 标200[t]); break
        for e in ev:
            i = e["i"]; L = e["L"]; pt = 平台.get(i, 0)
            for t in range(i + 1, min(n - 1, i + 11)):
                if c[t] < L:
                    if np.isfinite(v50[t]) and v[t] >= 1.2 * v50[t]:
                        for Q in (3, 4, 5):
                            if pt >= Q: 记("空5 最后一个平台失败", f"第 ≥ {Q} 个平台", t, h[i:t + 1].max() + 0.5 * atr[t], True, not 标50[t])
                    break
    else:
        for B in (40, 50, 63):
            top = pd.Series(h).shift(1).rolling(B).max().to_numpy(); rg = h - l
            sig = ok & (h > top) & (c < top) & (c <= l + rg / 3)
            for t in np.where(sig)[0]: 记("空3 假突破诱多", f"箱子 {B} 天", t, h[t] + 0.5 * atr[t], True, not 标200[t])
    # 随机
    cand = np.where(ok & (强20 if not 是ETF else True))[0]; cand_s = np.where(ok)[0]
    for 空, cc in ((False, cand), (True, cand_s)):
        if 是ETF and not 空: continue
        if len(cc) == 0: continue
        pick = cc[RNG.random(len(cc)) < 0.04]
        for t in pick:
            k = t + 1
            if k >= n or np.isnan(o[k]): continue
            Ep = o[k]; Rs = [出场(o, h, l, c, k, Ep, Ep + (1 if 空 else -1) * kk * atr[t], 空) for kk in KS]
            rnd.append((空, s, idx[t], *Rs, bool(标200[t]), bool(标50[t]), 带[t], 股性[t], 是ETF))
    return out, rnd


def 甲_之字(h, l, thr):
    piv = []; 向 = 0; hi = lo = 0
    for i in range(1, len(h)):
        if h[i] > h[hi] and 向 >= 0: hi = i
        if l[i] < l[lo] and 向 <= 0: lo = i
        if 向 >= 0 and l[i] <= h[hi] * (1 - thr): piv.append((hi, "H")); 向 = -1; lo = i
        elif 向 <= 0 and h[i] >= l[lo] * (1 + thr): piv.append((lo, "L")); 向 = 1; hi = i
    if 向 == 1: piv.append((hi, "H"))
    elif 向 == -1: piv.append((lo, "L"))
    return piv


if __name__ == "__main__":
    if 池 == "新":
        f = os.path.join(ROOT, "probe/补退市池_1129/面板_补退市_1129.parquet"); MK = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/流动性池掩膜2004补退市_中_1129.parquet")); 起, 止 = "2005-01-01", "2014-12-31"
        for s_, d in 剔875.items():
            if s_ in MK.columns: MK.loc[MK.index <= d, s_] = False
    else:
        f = os.path.join(ROOT, "probe/newpool_1106/ohlcv_panel_newpool.parquet"); MK = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/out_箱体突破/流动性池掩膜_2015到2021_中_1129.parquet")); 起, 止 = "2015-01-01", "2021-12-31"
    MK.index = pd.to_datetime(MK.index)
    syms = [s for s in MK.columns[MK.any().to_numpy()] if s not in hs]
    试 = int(os.environ.get("TRY", "0"))
    # 强弱百分位（全池一起排）
    fr = os.path.join(OUT, f"强弱_{池}.parquet")
    if not os.path.exists(fr):
        C = []
        for b in range(0, len(syms), 400):
            W = 基.读批(f, syms[b:b + 400], ("close",), "2003-06-01", 止); W.columns = [x[1] for x in W.columns]; C.append(W.astype("float32"))
        C = pd.concat(C, axis=1); r = C / C.shift(126) - 1; m = MK.reindex(C.index).reindex(columns=C.columns).fillna(False).astype(bool)
        r = r.where(m); r.rank(axis=1, pct=True).astype("float32").to_parquet(fr); del C, r
    RK = pd.read_parquet(fr)
    标200, 标50, 带, spy = 读大盘(RK.index)
    批大 = 试 or 250
    for bi, b in enumerate(range(0, len(syms), 批大)):
        if bi < 起批 or (试 and bi > 0): continue
        fo = os.path.join(OUT, f"单子_{池}_{bi:03d}.pkl")
        if os.path.exists(fo): continue
        ss = syms[b:b + 批大]; W = 基.读批(f, ss, ("open", "high", "low", "close", "volume"), "2003-06-01", 止); W = W.reindex(RK.index)
        O, Rn = [], []
        for s in ss:
            try: o, h, l, c, v = (W[(x, s)].to_numpy(float) for x in ("open", "high", "low", "close", "volume"))
            except KeyError: continue
            mk = MK[s].reindex(RK.index).fillna(False).to_numpy(bool); 强 = RK[s].to_numpy(float) if s in RK.columns else np.full(len(RK), np.nan)
            a, r_ = 一只(s, RK.index, o, h, l, c, v, mk, np.nan_to_num(强, nan=0.0), 标200, 标50, 带, 起, 止)
            O += a; Rn += r_
        pd.to_pickle((O, Rn), fo); print(池, bi, len(ss), len(O), len(Rn), flush=True); del W
    # ETF（两段都在 2015 那一池跑一次就够：只跑一次，按日期分段）
    if 池 == "2015" and not 试 and not os.path.exists(os.path.join(OUT, "单子_ETF.pkl")):
        idx = pd.bdate_range("2003-06-01", "2021-12-31"); 标200e, 标50e, 带e, _ = 读大盘(idx); O, Rn = [], []; 收们 = {}
        for s in ("DIA", "IWM", "KRE", "QQQ", "SMH", "SPY", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY"):
            d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index().loc[:"2021-12-31"].reindex(idx)
            k = d.adjusted_close / d.close; o, h, l, c, v = (d.open * k).to_numpy(), (d.high * k).to_numpy(), (d.low * k).to_numpy(), d.adjusted_close.to_numpy(), d.volume.to_numpy()
            mk = np.isfinite(c); 收们[s] = (o, h, l, c, v)
            a, r_ = 一只(s, idx, o, h, l, c, v, mk, np.zeros(len(idx)), 标200e, 标50e, 带e, "2005-01-01", "2021-12-31", 是ETF=True); O += a; Rn += r_
        # 空4：板块 ETF 里过去 63 天比 SPY 弱得最多的那只
        板 = [s for s in 收们 if s.startswith("XL") or s in ("SMH", "KRE")]; spyc = 收们["SPY"][3]
        rel = pd.DataFrame({s: pd.Series(收们[s][3]).pct_change(63).to_numpy() - pd.Series(spyc).pct_change(63).to_numpy() for s in 板})
        全空 = rel.isna().all(axis=1).to_numpy(); 最弱 = rel.fillna(np.inf).idxmin(axis=1).to_numpy().astype(object); 最弱[全空] = None
        for s in 板:
            o, h, l, c, v = 收们[s]; pc_ = pd.Series(c); atr = pd.Series(np.nanmax(np.vstack([h - l, np.abs(h - np.r_[np.nan, c[:-1]]), np.abs(l - np.r_[np.nan, c[:-1]])]), axis=0)).rolling(14).mean().to_numpy()
            for P_ in (10, 20, 50):
                low = pd.Series(l).shift(1).rolling(P_).min().to_numpy(); hi5 = pd.Series(h).rolling(5).max().to_numpy()
                for t in np.where((最弱 == s) & (c < low) & (np.r_[np.nan, c[:-1]] >= np.r_[np.nan, low[:-1]]))[0]:
                    if not (pd.Timestamp("2005-01-01") <= idx[t] <= pd.Timestamp("2021-12-30")) or t + 1 >= len(c) or np.isnan(o[t + 1]) or not np.isfinite(atr[t]): continue
                    S = hi5[t] + 0.5 * atr[t]; Ep = o[t + 1]
                    if S <= Ep: continue
                    R = 出场(o, h, l, c, t + 1, Ep, S, True)
                    if np.isfinite(R): O.append(("空4 挑最弱的板块空", f"跌破前 {P_} 天最低", s, idx[t], R, (S - Ep) / atr[t], not 标200e[t], bool(标200e[t]), bool(标50e[t]), 带e[t], np.nan, 0.0))
        pd.to_pickle((O, Rn), os.path.join(OUT, "单子_ETF.pkl")); print("ETF", len(O), len(Rn))
    print("DONE", 池)
