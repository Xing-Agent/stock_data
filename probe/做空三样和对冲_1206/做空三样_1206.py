# -*- coding: utf-8 -*-
"""《993》前三样：Gemini《822》1.2 的三条个股做空，照原样写成能算的规则（跑批老会话 · 2026-12-06）。引擎外，engine/ 不动。只读到 2021-12-31。
用法：python3 做空三样_1206.py 一|二      （一 = 2005–2014 补全含退市池；二 = 2015–2021 新池）→ out/单子_<段>.parquet、out/随机_<段>.parquet

下单那一刻知道什么（每条都过一遍）：
  · 信号全部用 t 日（财报那条是 t0）收盘以后已知的数：开高低收、量、均线、ATR、强弱排名、利差（FRED 当天值）。
  · 进场 = t+1 开盘。止损 = 信号那几天的最高价 + 0.5 × ATR20（t 日收盘已知）。
  · 「止损幅度 > 12% 放弃」用 t+1 开盘价算 —— 开盘那一刻知道，不算偷看。
  · 出场：先看止损（同一根里止损和目标都碰到算先止损）；跟 EMA 那段用收盘判断、次日开盘走；最长 N 天 = 第 N 天收盘平。
  · 没有用到进场那天的最低价、收盘价、成交量来决定做不做、空多少。

三样（默认档 + 相邻档，全部照《822》原文）：
  1 财报暴雷跳空空（A 版 = 只认财报日 t0；B 版 = 不看财报日，任何一天满足四条都算）：
      t0 开盘 < 前一天收盘（向下跳空）；收盘跌幅 ≥ X%（X = 6/8/10）或 ≤ −2.5 × ATR20；量 ≥ 2.5 × 前 50 日均量；
      收盘位置 (收−低)÷(高−低) ≤ 0.25；收盘 < 50 日线；收盘 ≥ 10 美元且 20 日均成交额 ≥ 2,000 万美元。
      止损 = t0 最高 + 0.5 ATR20，幅度 > 12% 不做。1.5R 平一半、止损挪到进场价，剩下收盘站上 10 日 EMA 次日开盘走；最长 10/15/20 天。
  2 最弱一成反抽短空（开关 甲 = 标普收盘 < 200 日线且 50 日线 < 200 日线；开关 乙 = 利差比 252 日最低高 ≥ 0.5/0.6/0.8 且标普 50 日线 < 200 日线且收盘 ≤ 200 日线 × 1.03）：
      过去 126 天涨幅（剔最近 5 天：C[t−5]/C[t−126]−1）排池子最弱 10%；前 3~5 天缩量反抽（k=3/4/5 任一：C[t−1] > C[t−1−k]，且这 k 天均量 < 再往前 50 天均量）；
      收盘在 10 日 EMA 的 0.98~1.02 倍、10 日 EMA 比 5 天前低（向下）；当天收阴（收 < 开）。
      止损 = 反抽那几天（t−k ~ t）最高 + 0.5 ATR20。到 1.0/1.2/1.5R 全平；最长 3/5/8 天。
  3 前期翻倍股放量破位空：过去 252 天里先低后高、最高 ÷ 最低 ≥ 1.8/2.0/2.5；最高那天离 t ≥ 20 天；t 日量 ≥ 1.8 × 前 50 日均量；
      收盘 < 50 日线；收盘 < 前 20 天最低价。止损 = t 日最高 + 0.5 ATR20。1.5R 平一半挪到成本，剩下收盘站上 20 日 EMA 次日开盘走；最长 20/30/45 天。
      同一只票 20 天内只认第一次。
共同：在流动性池（中档）里、留出池不碰、《875》那 5 段剔掉；持有期里有一天收盘对收盘涨 ≥ 1.8 倍或跌到 ≤ 1/1.8 的单子剔掉（拆股没调好的嫌疑，做空的跌一半也剔，偏保守），剔了多少报出来。
成本：进出各 5 个基点；借券费按年 1% / 3% 两档，按拿了几个交易日 ÷ 252 扣。
随机对照：每一笔都在同一天的池子里随机挑一只，t+1 开盘空、拿一样多天、收盘平、扣一样的成本；整批重抽 300 次。
"""
import os, sys, io, json, time
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "probe/补退市池_1129")); import 环境2004补退市_1129 as E
段 = sys.argv[1]; FEE = 0.0005; rng = np.random.default_rng(993)
hold = set(json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8"))["留出池名单"])
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}
if 段 == "一":
    P = {f: pd.read_parquet(os.path.join(ROOT, f"probe/等回踩补没成交_1129/面板_补退市_{f}.parquet")) for f in ("open", "high", "low", "close", "volume")}
    for f in P: P[f].index = pd.to_datetime(P[f].index)
    MK = E.掩膜("新", "中"); 起, 止 = "2005-01-01", "2014-12-31"
else:
    P = E.读面板(os.path.join(ROOT, "probe/newpool_1106/ohlcv_panel_newpool.parquet")); 起, 止 = "2015-01-01", "2021-12-31"
    P = {f: d.loc[:止] for f, d in P.items() if f != "dollar_volume"}
    MK = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/out_箱体突破/流动性池掩膜_2015到2021_中_1129.parquet"))
idx = P["close"].index; syms = [s for s in MK.columns[MK.any().to_numpy()] if s not in hold and s in P["close"].columns]
MKa = MK.reindex(index=idx, columns=syms).fillna(False).to_numpy(bool, copy=True)
O, Hh, Lw, C, V = (P[f][syms].to_numpy(np.float64, copy=True) for f in ("open", "high", "low", "close", "volume")); del P
for A_ in (O, Hh, Lw, C): A_[A_ == 0] = 1e-4
for s, d in 剔875.items():
    if s in syms: MKa[idx <= pd.Timestamp(d), syms.index(s)] = False
nd, ns = C.shape; i0 = int(idx.searchsorted(pd.Timestamp(起))); print(段, "票", ns, "天", nd, flush=True)

# ---------- 大盘：标普、利差、三样分条件标签 ----------
def 收(p): return pd.read_csv(os.path.join(ROOT, p), parse_dates=["date"]).set_index("date").adjusted_close.loc[:"2021-12-31"]
spy = 收("market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"); qqq = 收("market_ext_1105/指数ETF长历史_1120/QQQ_日线.csv")
rsp = 收("market_ext_1105/指数ETF长历史_1120/RSP_日线.csv"); iwm = 收("market_ext_1105/指数ETF长历史_1120/IWM_日线.csv")
s200 = spy.rolling(200).mean(); s50 = spy.rolling(50).mean()
baa = pd.read_csv(os.path.join(ROOT, "market_ext_1105/FRED_1125/BAA10Y.csv"), parse_dates=["observation_date"]).set_index("observation_date").BAA10Y
baa = pd.to_numeric(baa, errors="coerce").loc[:"2021-12-31"].ffill(); 利升 = (baa - baa.rolling(252, min_periods=200).min())
def 对齐(x): return x.reindex(idx).ffill().to_numpy()
spyC, s200a, s50a, 利升a = 对齐(spy), 对齐(s200), 对齐(s50), 对齐(利升)
标200上 = spyC > s200a
rq = (qqq / rsp).pct_change(63).reindex(idx).ffill(); ri = (iwm / spy).pct_change(63).reindex(idx).ffill()
带 = np.where((ri > 0) & (ri >= rq), "小票带", np.where((rq > 0) & (rq > ri), "大科技带", "都不带")); 带[(rq.isna() | ri.isna()).to_numpy()] = "没数据"
开关甲 = (spyC < s200a) & (s50a < s200a)
def 开关乙(th): return (利升a >= th) & (s50a < s200a) & (spyC <= s200a * 1.03)

# ---------- 指标（整张面板） ----------
Cdf = pd.DataFrame(C)
pc = np.vstack([np.full((1, ns), np.nan), C[:-1]])
TR = np.nanmax(np.stack([Hh - Lw, np.abs(Hh - pc), np.abs(Lw - pc)]), axis=0); TR[~np.isfinite(C)] = np.nan
ATR = pd.DataFrame(TR).rolling(20, min_periods=20).mean().to_numpy(); del TR, pc
MA50 = Cdf.rolling(50, min_periods=50).mean().to_numpy()
EMA10 = Cdf.ewm(span=10, adjust=False, min_periods=10).mean().to_numpy(); EMA20 = Cdf.ewm(span=20, adjust=False, min_periods=20).mean().to_numpy()
VMA50p = pd.DataFrame(V).rolling(50, min_periods=40).mean().shift(1).to_numpy()
ADV20 = pd.DataFrame(C * V).rolling(20, min_periods=15).mean().to_numpy()
R126 = (Cdf.shift(5) / Cdf.shift(126) - 1).to_numpy(copy=True); R126[~MKa] = np.nan
弱排 = pd.DataFrame(R126).rank(axis=1, pct=True).to_numpy(); del R126      # 越小越弱，池子里排
LOW20p = pd.DataFrame(Lw).rolling(20, min_periods=20).min().shift(1).to_numpy()
del Cdf
# 跳变累计（拆股嫌疑）：收盘对收盘 ≥1.8 或 ≤1/1.8
跳 = np.zeros((nd, ns), np.int32)
for j in range(ns):
    c = C[:, j]; cv = np.flatnonzero(np.isfinite(c))
    if len(cv) > 1:
        rr = c[cv[1:]] / c[cv[:-1]]; jj = cv[1:][(rr >= 1.8) | (rr <= 1 / 1.8)]; 跳[jj, j] = 1
跳 = np.cumsum(跳, axis=0)


@njit(cache=False)
def 模拟(o, h, l, c, trail, e, stop, partR, fullR, maxd):
    """空单。e = 进场那根（开盘进）。返回 (每股赚的钱, 风险, 出场那根, 拿了几根, 是不是撞到数据尾)。"""
    n = len(c); ent = o[e]; R = stop - ent
    if not (R > 0) or not np.isfinite(ent): return np.nan, np.nan, -1, 0, False
    pos = 1.0; got = 0.0; st = stop; half = False; last = e
    for i in range(e, min(n, e + maxd)):
        if not np.isfinite(c[i]):
            return got + pos * (ent - c[last]), R, last, last - e + 1, True
        last = i
        if h[i] >= st:
            px = st if i == e else max(o[i], st)
            return got + pos * (ent - px), R, i, i - e + 1, False
        if fullR > 0:
            tg = ent - fullR * R
            if l[i] <= tg:
                px = tg if i == e else min(o[i], tg)
                return got + pos * (ent - px), R, i, i - e + 1, False
        if partR > 0 and not half:
            tg = ent - partR * R
            if l[i] <= tg:
                px = tg if i == e else min(o[i], tg)
                got += 0.5 * (ent - px); pos = 0.5; half = True; st = ent
        if half and np.isfinite(trail[i]) and c[i] > trail[i]:
            if i + 1 < n and np.isfinite(o[i + 1]):
                return got + pos * (ent - o[i + 1]), R, i + 1, i + 2 - e, False
            return got + pos * (ent - c[i]), R, i, i - e + 1, True
    return got + pos * (ent - c[last]), R, last, last - e + 1, (last < e + maxd - 1)


单 = []; 股性缓存 = {}
def 记(类, 版, 档, j, t, stop, partR, fullR, maxd, trail, 跳过12=False, **ex):
    e = t + 1
    if e >= nd or not np.isfinite(O[e, j]): return
    if 跳过12 and (stop - O[e, j]) / O[e, j] > 0.12: return
    g, R, x, dd, 尾 = 模拟(O[:, j], Hh[:, j], Lw[:, j], C[:, j], trail[:, j] if trail is not None else np.full(nd, np.nan), e, stop, partR, fullR, maxd)
    if not np.isfinite(g): return
    跳了 = 跳[x, j] - 跳[t, j] > 0
    if (j, t) not in 股性缓存:
        a = ATR[max(t - 251, 0):t + 1, j] / C[max(t - 251, 0):t + 1, j]; a = a[np.isfinite(a)]; 股性缓存[(j, t)] = float(np.median(a)) if len(a) >= 150 else np.nan
    单.append(dict(类=类, 版=版, 档=档, 票=syms[j], j=j, t=t, 信号日=idx[t], 进场日=idx[e], 出场日=idx[x], 拿几天=int(dd), 进价=O[e, j], 止损=stop,
                   每股赚=g, 风险=R, 撞尾=bool(尾), 跳变剔=bool(跳了), 标普200上=bool(标200上[t]), 带=带[t], 股性=股性缓存[(j, t)], **ex))


t0_ = time.time()
rng_t = range(max(i0, 260), nd - 1)
# ---------- 1 财报暴雷 ----------
cal = pd.read_csv(os.path.join(ROOT, "probe/fund_expand_1103/earnings_calendar_8k202_1103.csv.gz"))
cal = cal[cal.is_main_release & cal.effective_trade_date.notna()]
s2j = {s: k for k, s in enumerate(syms)}; 财报 = np.zeros((nd, ns), bool); 覆盖票 = set()
for sy, d in zip(cal.symbols.astype(str), pd.to_datetime(cal.effective_trade_date)):
    ii = idx.searchsorted(d)
    if ii >= nd or idx[ii] != d: continue
    for s in sy.split(";"):
        if s in s2j: 财报[ii, s2j[s]] = True; 覆盖票.add(s)
with np.errstate(invalid="ignore", divide="ignore"):
    跌 = C / np.vstack([np.full((1, ns), np.nan), C[:-1]]) - 1
    跳空 = O < np.vstack([np.full((1, ns), np.nan), C[:-1]])
    位 = (C - Lw) / (Hh - Lw)
    atr跌 = 跌 * np.vstack([np.full((1, ns), np.nan), C[:-1]]) <= -2.5 * ATR
    底1 = MKa & 跳空 & (V >= 2.5 * VMA50p) & (位 <= 0.25) & (C < MA50) & (C >= 10) & (ADV20 >= 2e7)
for X in (0.06, 0.08, 0.10):
    sig = 底1 & ((跌 <= -X) | atr跌)
    for 版, m in (("A只认财报日", sig & 财报), ("B不看财报日", sig)):
        tt, jj = np.nonzero(m)
        for t, j in zip(tt, jj):
            if t < rng_t.start or t > rng_t.stop - 1: continue
            stop = Hh[t, j] + 0.5 * ATR[t, j]
            for md in (10, 15, 20):
                记("1财报暴雷", 版, f"跌{int(X*100)}%|{md}天", j, t, stop, 1.5, 0.0, md, EMA10, 跳过12=True)
print("1 done", len(单), time.time() - t0_, flush=True)

# ---------- 2 最弱一成反抽 ----------
with np.errstate(invalid="ignore"):
    基2 = MKa & (弱排 <= 0.10) & (C >= 0.98 * EMA10) & (C <= 1.02 * EMA10) & (C < O)
    EMA10_5 = np.vstack([np.full((5, ns), np.nan), EMA10[:-5]]); 基2 &= EMA10 < EMA10_5
    Vcs = np.vstack([np.zeros((1, ns)), np.nancumsum(np.nan_to_num(V), axis=0)])
    反k = np.zeros((nd, ns), np.int8)
    for k in (3, 4, 5):
        up = np.zeros((nd, ns), bool); up[k + 1:] = C[k:-1] > C[:-k - 1]                       # C[t−1] > C[t−1−k]
        vm = np.full((nd, ns), np.nan); vm[k:] = (Vcs[k:-1] - Vcs[:-k - 1]) / k                 # t−k..t−1 均量
        vb = np.full((nd, ns), np.nan); vb[k:] = VMA50p[:-k] if k > 0 else VMA50p               # t−k 之前 50 天均量
        ok = up & (vm < vb) & (反k == 0); 反k[ok] = k
    基2 &= 反k > 0
开关们 = {"甲（标普<200且50<200）": 开关甲, "乙 利差升0.5": 开关乙(0.5), "乙 利差升0.6": 开关乙(0.6), "乙 利差升0.8": 开关乙(0.8)}
tt, jj = np.nonzero(基2)
for t, j in zip(tt, jj):
    if t < rng_t.start or t > rng_t.stop - 1: continue
    on = [nm for nm, sw in 开关们.items() if sw[t]]
    k = int(反k[t, j]); stop = np.nanmax(Hh[t - k:t + 1, j]) + 0.5 * ATR[t, j]
    for md in (3, 5, 8):
        for tp in (1.0, 1.2, 1.5):
            记("2最弱反抽", "不看开关", f"{tp}R|{md}天", j, t, stop, 0.0, tp, md, None, 开关="|".join(on))
print("2 done", len(单), time.time() - t0_, flush=True)

# ---------- 3 翻倍股破位 ----------
@njit(cache=False)
def 翻倍(h, l, t):
    a = max(0, t - 251); hi = -1.0; hd = -1
    for i in range(a, t + 1):
        if np.isfinite(h[i]) and h[i] > hi: hi = h[i]; hd = i
    if hd < 0: return 0.0, -1
    lo = 1e18
    for i in range(a, hd + 1):
        if np.isfinite(l[i]) and l[i] < lo: lo = l[i]
    return hi / lo if lo > 0 else 0.0, hd
with np.errstate(invalid="ignore"):
    基3 = MKa & (V >= 1.8 * VMA50p) & (C < MA50) & (C < LOW20p)
tt, jj = np.nonzero(基3); 上次 = {}
order = np.lexsort((tt, jj))
for q in order:
    t, j = int(tt[q]), int(jj[q])
    if t < rng_t.start or t > rng_t.stop - 1: continue
    if j in 上次 and t - 上次[j] < 20: continue
    x, hd = 翻倍(Hh[:, j], Lw[:, j], t)
    if x < 1.8 or t - hd < 20: continue
    上次[j] = t; stop = Hh[t, j] + 0.5 * ATR[t, j]
    for 涨, 门 in (("涨80%", 1.8), ("涨100%", 2.0), ("涨150%", 2.5)):
        if x < 门: continue
        for md in (20, 30, 45):
            记("3翻倍破位", "—", f"{涨}|{md}天", j, t, stop, 1.5, 0.0, md, EMA20, 前期倍数=x)
print("3 done", len(单), time.time() - t0_, flush=True)

D = pd.DataFrame(单)
D["%"] = D.每股赚 / D.进价; D["R毛"] = D.每股赚 / D.风险
for b in (0.01, 0.03):
    cost = 2 * FEE + b * D.拿几天 / 252
    D[f"%净_借{int(b*100)}"] = D["%"] - cost; D[f"R净_借{int(b*100)}"] = D.R毛 - cost * D.进价 / D.风险
D.to_parquet(os.path.join(OUT, f"单子_{段}.parquet"))
print("单子", len(D), "跳变剔", int(D.跳变剔.sum()), flush=True)

# ---------- 随机对照：同一天池子里随机挑一只，拿一样多天（挑到的没数据就记空，不重挑） ----------
池大 = MKa.sum(1); 偏 = np.r_[0, np.cumsum(池大)]; 池平 = np.concatenate([np.flatnonzero(MKa[t]) for t in range(nd)])
def 随机均值(ts, ds, n=300):
    ts = np.asarray(ts); ds = np.asarray(ds); e = ts + 1; x = np.minimum(nd - 1, e + ds - 1); out = []
    for _ in range(n):
        j = 池平[偏[ts] + (rng.random(len(ts)) * 池大[ts]).astype(np.int64)]
        r = (O[e, j] - C[x, j]) / O[e, j]; r[跳[x, j] - 跳[ts, j] > 0] = np.nan
        out.append(np.nanmean(r))
    return out
随 = []
for (类, 版, 档), g in D[~D.跳变剔].groupby(["类", "版", "档"]):
    if 类 == "2最弱反抽": continue
    随.append(dict(类=类, 版=版, 档=档, 开关="—", 笔数=len(g), 随机均值=随机均值(g.t, g.拿几天)))
for 档, g0 in D[(D.类 == "2最弱反抽") & ~D.跳变剔].groupby("档"):
    for nm in ["不看开关"] + list(开关们):
        g = g0 if nm == "不看开关" else g0[g0.开关.str.contains(nm, regex=False)]
        if len(g): 随.append(dict(类="2最弱反抽", 版="—", 档=档, 开关=nm, 笔数=len(g), 随机均值=随机均值(g.t, g.拿几天)))
pd.DataFrame(随).to_parquet(os.path.join(OUT, f"随机_{段}.parquet"))
print("DONE", time.time() - t0_, flush=True)
