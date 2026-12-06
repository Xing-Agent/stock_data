# -*- coding: utf-8 -*-
"""《994》第二包 · 进场五样（任务单《784》，定义照 skills_v2/xing-ta-master/references/toolbox.md 第三节）。跑批老会话 · 2026-12-06。
引擎外，engine/ 不动。只读到 2021-12-31。底子和丁《961》《964》同一套：强弱前 20% + 箱体突破 + 等回踩 + 老规矩出场（1.5R 平一半、挪成本、最多 120 天），
止损一律 = 成交那天最低 − 0.5 ATR（底子的规矩，不换），每次只换「怎么进场」。借用丁的 准备_1201（数_{段}.npz、突破_{段}.parquet）和 账户_1201 / 出场Gemini_1202 / 中间档和ABC_1203。

下单那一刻知道什么：
  · 底子：挂单价 = 箱顶线 − 合深度 × ATR，突破那天收盘算好；跌到就按 min(开盘, 挂单价) 成交。
  · E1 突破当天买：突破那天收盘确认（放量、收在箱顶 + 0.3 ATR 上方）以后，第二天开盘买；开盘高过箱顶线 5% 就不买（「不追过 5%」）。
       书上是盘中突破就买，但「是不是放量突破」要收盘才知道，所以改成第二天开盘，写明。
  · E2 回踩均线缩量买：突破后 30 天内第一次最低价碰到 10 / 20 / 50 日线（三档）那天：量 < 前 50 天均量的 0.7，且收盘 ≥ 均线（收稳）→ 第二天开盘买。
       第一次碰不满足就不买（书上说的是「第一次回到」）。
  · E3 缩量回调后放量启动：突破后 30 天内，先连着 3~7 天收盘一天比一天低、量也一路变小（最后一天的量 < 第一天的量，且后两天均量 < 前两天均量），
       接着第一根：收阳、最高过前一天最高、量 ≥ 前 50 天均量 × 1.3（1.2 / 1.3 / 1.5 三档）→ 第二天开盘买。
  · E4 口袋支点（不靠突破事件，整张面板逐日找）：还在平台里 = 收盘在 50 日线上、离 63 天最高不到 10%、没收过前 20 天最高；
       强弱排在前 20%（和底子同一个强弱：126 天剔最近 5 天）；当天收涨，量 > 前 10 天里所有下跌日的量（10 / 10 / 15 天三档：10 天、10 天且收在全天上半、15 天）→ 第二天开盘买。
       同一只票 10 天内只认第一次。
  · E5 波动一次比一次小（整张面板逐日找）：前 60 天分成三段各 20 天，每段「最高 → 之后最低」的回撤一段比一段小，最后一段 ≤ 10%（8 / 10 / 12% 三档），
       最后一段均量 < 第一段均量；收盘在 50、200 日线上；强弱前 20%。满足的那天收盘后，挂「最后一段最高价」的突破买单，5 天内碰到按 max(开盘, 挂单价) 成交。
       同一只票 20 天内只认第一次。
  · 每笔下单量（账户）按成交前一天的 0.8 × ATR 估每股风险（同《961》「950 不偷看」），不看成交那天的最低价。
  · 适用 / 不适用的分法都用信号那天收盘以前的数。

适用条件（大条件只用三样：标普在 200 日线上 / 下；带；稳标准妖。小条件用工具自己的「适合」）：
  E1：适用 = 标普在 200 日线上 且 强弱前 10%（最强的龙头）；不适用 = 标普在 200 日线下（大盘弱）。
  E2：适用 = 标普在 200 日线上 且 「沿均线走」= 突破前 60 天收盘在 20 日线上方 ≥ 80% 的天数；不适用 = 这个比例 < 60%。
  E3：适用 = 标普在 200 日线上 且 突破那天 50 日线比 20 天前高、收盘在 50 日线上；不适用 = 标普在 200 日线下。
  E4：适用 = 标普在 200 日线上；不适用 = 标普在 200 日线下（「大盘在跌」）。
  E5：适用 = 标普在 200 日线上 且 收盘在 200 日线上方 ≤ 50%（中继平台、不是涨疯了）；不适用 = 标普在 200 日线下。
随机对照：
  E1~E3（事件里换进法）：每一笔都换成「随机挑一个强弱前 20% 的突破事件，在突破后同样多天的那天开盘买」，同样止损出场，抽 300 次。
       （不用「同一批事件里随机挑一天」：E2、E3 是等票先跌下来再进，同一批事件里早进的随机单必然吃到那一跌，对照会偏低。）
  E4、E5（面板信号）：同一天、池子里强弱前 20% 且在 50 日线上的票里随机挑一只，第二天开盘买，同样止损出场，抽 300 次。
用法：python3 进场五样_1206.py 一|二
"""
import os, sys, importlib, time
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
D1 = os.path.join(ROOT, "probe/大盘强弱换尺子_1201"); sys.path.insert(0, D1)
A1 = importlib.import_module("账户_1201"); B = importlib.import_module("出场进账户_1201"); G = importlib.import_module("出场Gemini_1202"); Z = importlib.import_module("中间档和ABC_1203")
段 = sys.argv[1]; a = "2005-01-03" if 段 == "一" else "2015-01-02"; 段名 = "2005-2014" if 段 == "一" else "2015-2021"; rng = np.random.default_rng(994)
z = np.load(os.path.join(D1, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}; 数["V"] = np.load(os.path.join(D1, f"量_{段}.npz"))["V"].astype(float)
idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(D1, f"突破_{段}.parquet")).reset_index(drop=True); nE = len(ev)
O, H, L, C, V, ATR, MK = 数["O"], 数["H"], 数["L"], 数["C"], 数["V"], 数["ATR"], 数["M"]
nd, ns = C.shape; d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = nd - 1
Cs = pd.DataFrame(C); MA = {10: Cs.rolling(10, min_periods=10).mean().to_numpy(), 20: 数["ma20"], 50: 数["ma50"]}
MA200 = Cs.rolling(200, min_periods=200).mean().to_numpy()
VMA50p = pd.DataFrame(V).rolling(50, min_periods=40).mean().shift(1).to_numpy()
强 = Cs.shift(5) / Cs.shift(131) - 1; 强 = 强.where(MK); 强排 = 强.rank(axis=1, ascending=False, pct=True).to_numpy()   # 越小越强，同 准备_1201 的「强_老」
HI63 = pd.DataFrame(H).rolling(63, min_periods=63).max().to_numpy(); HI20p = pd.DataFrame(H).rolling(20, min_periods=20).max().shift(1).to_numpy()
上20 = (Cs > pd.DataFrame(数["ma20"])).astype(float).rolling(60, min_periods=60).mean().to_numpy()
del Cs
spy = 数["spyC"]; s200 = pd.Series(spy).rolling(200).mean().to_numpy(); 标上 = spy > s200
JJ_ev = ev.j.to_numpy(np.int64); TT = ev.t.to_numpy(np.int64); 强ev = ev.强_老.to_numpy(); K950 = -ev.adv60.fillna(0).to_numpy()

# 三样分条件标签（对每一笔，按信号那天）
import pandas as _pd
def 收(p): return _pd.read_csv(os.path.join(ROOT, p), parse_dates=["date"]).set_index("date").adjusted_close.loc[:"2021-12-31"]
dix = pd.DatetimeIndex(idx.astype("datetime64[ns]"))
qqq = 收("market_ext_1105/指数ETF长历史_1120/QQQ_日线.csv"); rsp = 收("market_ext_1105/指数ETF长历史_1120/RSP_日线.csv")
iwm = 收("market_ext_1105/指数ETF长历史_1120/IWM_日线.csv"); spyS = 收("market_ext_1105/ETF和币_1120/日线/SPY_日线.csv")
rq = (qqq / rsp).pct_change(63).reindex(dix).ffill(); ri = (iwm / spyS).pct_change(63).reindex(dix).ffill()
带 = np.where((ri > 0) & (ri >= rq), "小票带", np.where((rq > 0) & (rq > ri), "大科技带", "都不带")); 带[(rq.isna() | ri.isna()).to_numpy()] = "没数据"
def 股性(j, t):
    x = ATR[max(0, t - 251):t + 1, j] / C[max(0, t - 251):t + 1, j]; x = x[np.isfinite(x)]
    if len(x) < 150: return "没数据"
    m = np.median(x); return "稳" if m < 0.028 else ("妖" if m > 0.05 else "标准")


def 一单(j, k, E):
    """k = 成交那根，E = 成交价；止损 = 成交那天最低 − 0.5 ATR；出场老规矩。"""
    S = L[k, j] - 0.5 * ATR[k, j]
    if not (E - S > 0) or not np.isfinite(S): return None
    ed = np.full(4, -1, np.int64); ef = np.zeros(4); ep = np.zeros(4); A1.我们的出场(O, H, L, C, j, k, E, S, ed, ef, ep)
    return ed, ef, ep, E - S, ATR[k - 1, j] if k > 0 else np.nan


行 = []   # (工具, 档, j, t信号, k, E, ed, ef, ep, rps, a0前)
def 加(工具, 档, j, t, k, E):
    if k >= nd or not np.isfinite(E): return
    r = 一单(j, k, E)
    if r is not None: 行.append((工具, 档, j, t, k, E) + r)


t0_ = time.time()
# ---- 底子：等回踩 ----
Q, _, ED, EF, EP, RPS, A0, JJx, _ = G.造单(数, ev, "老规矩", "老", 0)
for u, q in enumerate(Q):
    k = int(ED[u, 0]); 行.append(("底子 等回踩", "—", int(JJ_ev[q]), int(TT[q]), k, EP[u, 0], ED[u], EF[u], EP[u], RPS[u], 数["ATR"][max(k - 1, 0), JJ_ev[q]]))
print("底子", len(行), flush=True)
# ---- 事件里换进法 E1~E3 ----
for q in range(nE):
    j, t = int(JJ_ev[q]), int(TT[q]); 线 = ev.线.iat[q]
    # E1
    if t + 1 < nd and np.isfinite(O[t + 1, j]):
        for cap, 档 in ((0.03, "不追过3%"), (0.05, "不追过5%"), (0.08, "不追过8%")):
            if O[t + 1, j] <= 线 * (1 + cap): 加("E1 突破当天买", 档, j, t, t + 1, O[t + 1, j])
    # E2：第一次碰均线
    for n_ in (10, 20, 50):
        m = MA[n_][:, j]
        for d in range(t + 1, min(nd - 1, t + 31)):
            if np.isfinite(L[d, j]) and np.isfinite(m[d]) and L[d, j] <= m[d]:
                if V[d, j] < 0.7 * VMA50p[d, j] and C[d, j] >= m[d]: 加("E2 回踩均线缩量买", f"{n_}日线", j, t, d + 1, O[d + 1, j])
                break
    # E3：缩量回调后放量启动
    for mult in (1.2, 1.3, 1.5):
        done = False
        for d in range(t + 4, min(nd - 1, t + 31)):
            if done: break
            if not (C[d, j] > O[d, j] and H[d, j] > H[d - 1, j] and V[d, j] >= mult * VMA50p[d, j]): continue
            # 往回数连着下跌的天数（d−1 往回）
            nn = 0; i = d - 1
            while i > t and np.isfinite(C[i, j]) and np.isfinite(C[i - 1, j]) and C[i, j] < C[i - 1, j] and nn < 8: nn += 1; i -= 1
            if 3 <= nn <= 7:
                vv = V[d - nn:d, j]
                if vv[-1] < vv[0] and vv[-2:].mean() < vv[:2].mean():
                    加("E3 缩量回调后放量启动", f"放量{mult}倍", j, t, d + 1, O[d + 1, j]); done = True
            break_ = False
print("E1~E3", len(行), time.time() - t0_, flush=True)

# ---- 面板信号 E4、E5 ----
with np.errstate(invalid="ignore"):
    基4 = MK & (强排 <= 0.20) & (C > MA[50]) & (C >= 0.90 * HI63) & (C <= HI20p) & (C > np.vstack([np.full((1, ns), np.nan), C[:-1]]))
    下跌量 = np.where(np.vstack([np.zeros((1, ns), bool), C[1:] < C[:-1]]), V, 0.0)
    最大下10 = pd.DataFrame(下跌量).rolling(10, min_periods=10).max().shift(1).to_numpy()
    最大下15 = pd.DataFrame(下跌量).rolling(15, min_periods=15).max().shift(1).to_numpy()
    上半 = (C - L) >= 0.5 * (H - L)
    for 档, m in (("10天", 基4 & (V > 最大下10)), ("10天且收在上半", 基4 & (V > 最大下10) & 上半), ("15天", 基4 & (V > 最大下15))):
        tt, jj = np.nonzero(m); 上次 = {}
        for q in np.lexsort((tt, jj)):
            t, j = int(tt[q]), int(jj[q])
            if t < d0 - 1 or t >= nd - 1 or (j in 上次 and t - 上次[j] < 10): continue
            上次[j] = t; 加("E4 口袋支点", 档, j, t, t + 1, O[t + 1, j])
print("E4", len(行), time.time() - t0_, flush=True)


@njit(cache=False)
def vcp(H, L, V, C, ma50, ma200, 强排, MK, d0, th):
    nd, ns = C.shape; out = []
    for j in range(ns):
        last = -99
        for t in range(max(d0 - 1, 60), nd - 1):
            if t - last < 20 or not MK[t, j] or not (强排[t, j] <= 0.2): continue
            if not (C[t, j] > ma50[t, j] and C[t, j] > ma200[t, j]): continue
            dep = np.zeros(3); vm = np.zeros(3); pv = 0.0; ok = True
            for s in range(3):
                a = t - 59 + 20 * s; hi = -1.0; hd = -1
                for i in range(a, a + 20):
                    if np.isnan(H[i, j]): ok = False; break
                    if H[i, j] > hi: hi = H[i, j]; hd = i
                if not ok: break
                lo = 1e18; vs = 0.0
                for i in range(hd, a + 20):
                    if L[i, j] < lo: lo = L[i, j]
                for i in range(a, a + 20): vs += V[i, j]
                dep[s] = 1 - lo / hi; vm[s] = vs / 20; pv = hi
            if not ok: continue
            if dep[0] > dep[1] and dep[1] > dep[2] and dep[2] <= th and vm[2] < vm[0]:
                out.append((j, t, pv)); last = t
    return out
with np.errstate(invalid="ignore"):
    for th, 档 in ((0.08, "最后一段≤8%"), (0.10, "最后一段≤10%"), (0.12, "最后一段≤12%")):
        sigs = vcp(H, L, V, C, MA[50], MA200, np.nan_to_num(强排, nan=9.0), MK, d0, th)
        for j, t, pv in sigs:
            for k in range(t + 1, min(nd, t + 6)):
                if np.isfinite(H[k, j]) and H[k, j] >= pv:
                    加("E5 波动一次比一次小", 档, j, t, k, max(O[k, j], pv) if np.isfinite(O[k, j]) else pv); break
print("E5", len(行), time.time() - t0_, flush=True)

# ---- 整理：单笔 ----
N = len(行); 工具 = np.array([x[0] for x in 行]); 档 = np.array([x[1] for x in 行]); jj = np.array([x[2] for x in 行], np.int64); tt = np.array([x[3] for x in 行], np.int64)
kk = np.array([x[4] for x in 行], np.int64); ED = np.array([x[6] for x in 行]).reshape(N, 4); EF = np.array([x[7] for x in 行]).reshape(N, 4); EP = np.array([x[8] for x in 行]).reshape(N, 4)
RPS = np.array([x[9] for x in 行]); A0p = np.array([x[10] for x in 行])
R, P, Dd = B.单笔(ED, EF, EP, RPS, np.ones(N, bool))
强t = 强排[tt, jj]
# 事件来的单子，强弱用突破那天的 强_老（和底子一样）
T = pd.DataFrame(dict(工具=工具, 档=档, j=jj, t=tt, k=kk, 信号日=dix[tt], R=R, P=P, 天=Dd, 强=强t, 标普200上=标上[tt], 带=带[tt],
                      上20占比=上20[tt, jj], ma50升=(MA[50][tt, jj] > MA[50][np.maximum(tt - 20, 0), jj]) & (C[tt, jj] > MA[50][tt, jj]),
                      离200=C[tt, jj] / MA200[tt, jj] - 1, 在池=MK[tt, jj]))
T["股性"] = [股性(j, t) for j, t in zip(jj, tt)]
T = T[T.t >= d0 - 1].reset_index(drop=True)
T.to_parquet(os.path.join(OUT, f"单笔_{段}.parquet"))
np.savez_compressed(os.path.join(OUT, f"单_{段}.npz"), ED=ED, EF=EF, EP=EP, RPS=RPS, A0p=A0p, jj=jj, tt=tt, 工具=工具, 档=档)
print("单笔", len(T), time.time() - t0_, flush=True)

# ---- 账户（950 不偷看：0.8 ATR 估风险、单只 ≤20%、最多 10 只、1%） ----
def 账户(m, key):
    eq, npos, inv, ntr = Z.账户全(C, ED, EF, EP, RPS, A0p, jj, key, m, np.ones(N), 数["tb3"], d0, d1, 2, 0.0005, 1e9)
    return A1.量(eq, idx, None, d0, d1), ntr
acc = []
key_ev = np.nan_to_num(强t, nan=9.0)      # 同一天信号多，先买强的（面板信号没有 adv60，统一按强弱；底子原来按成交额，这里也改成按强弱，底子行另报）
for (工, 档_), _ in pd.DataFrame(dict(工=工具, 档=档)).groupby(["工", "档"]):
    base = (工具 == 工) & (档 == 档_) & (tt >= d0 - 1) & (强t <= 0.20)
    for 条, cm in (("全部", np.ones(N, bool)), ("适用", None), ("不适用", None)):
        if 条 != "全部":
            if 工.startswith("E1"): ap = 标上[tt] & (强t <= 0.10); na = ~标上[tt]
            elif 工.startswith("E2"): ap = 标上[tt] & (上20[tt, jj] >= 0.8); na = 上20[tt, jj] < 0.6
            elif 工.startswith("E3"): ap = 标上[tt] & (MA[50][tt, jj] > MA[50][np.maximum(tt - 20, 0), jj]) & (C[tt, jj] > MA[50][tt, jj]); na = ~标上[tt]
            elif 工.startswith("E4"): ap = 标上[tt]; na = ~标上[tt]
            elif 工.startswith("E5"): ap = 标上[tt] & (C[tt, jj] / MA200[tt, jj] - 1 <= 0.5); na = ~标上[tt]
            else: continue
            cm = ap if 条 == "适用" else na
        m = base & cm
        if m.sum() == 0: continue
        mm, ntr = 账户(m, key_ev)
        acc.append(dict(段=段名, 工具=工, 档=档_, 条件=条, 候选=int(m.sum()), 成交=int(ntr), **mm))
pd.DataFrame(acc).to_csv(os.path.join(OUT, f"账户_{段}.csv"), index=False, encoding="utf-8-sig")
print("账户 done", time.time() - t0_, flush=True)

# ---- 随机对照（单笔每笔 %） ----
随 = []
强事件 = np.flatnonzero((强ev <= 0.2) & (TT >= d0 - 1))
池强 = (MK & (np.nan_to_num(强排, nan=9) <= 0.2) & (C > MA[50]))
池大 = 池强.sum(1); 偏 = np.r_[0, np.cumsum(池大)]; 池平 = np.concatenate([np.flatnonzero(池强[t]) for t in range(nd)]).astype(np.int64)
def 随机单(j, k):
    if k >= nd or not np.isfinite(O[k, j]): return np.nan
    r = 一单(j, k, O[k, j])
    if r is None: return np.nan
    _, p, _ = B.单笔(r[0][None], r[1][None], r[2][None], np.array([r[3]]), np.array([True])); return p[0]
for (工, 档_), g in T[(T.强 <= 0.2)].groupby(["工具", "档"]):
    if 工.startswith("底子"): continue
    g = g.sample(min(len(g), 600), random_state=1)        # 太多的抽 600 笔来比（省时间），真实均值用全部
    真 = T[(T.工具 == 工) & (T.档 == 档_) & (T.强 <= 0.2)].P.mean(); ms = []
    for _ in range(300):
        ps = []
        for j, t, k0 in zip(g.j.to_numpy(), g.t.to_numpy(), g.k.to_numpy()):
            if 工[:2] in ("E1", "E2", "E3"):
                off = k0 - t; q = int(rng.integers(len(强事件))); t = int(TT[强事件[q]]); j = int(JJ_ev[强事件[q]]); k = t + off
            else:
                if 池大[t] == 0: continue
                j = int(池平[偏[t] + rng.integers(池大[t])]); k = t + 1
            ps.append(随机单(j, k))
        ms.append(np.nanmean(ps))
    ms = np.array(ms); 随.append(dict(段=段名, 工具=工, 档=档_, 真每笔pct=真, 随机中位=np.median(ms), 随机95=np.percentile(ms, 95), 随机99=np.percentile(ms, 99), 分位=(ms < 真).mean() * 100))
    print(随[-1], flush=True)
pd.DataFrame(随).to_csv(os.path.join(OUT, f"随机_{段}.csv"), index=False, encoding="utf-8-sig")
print("DONE", time.time() - t0_, flush=True)
