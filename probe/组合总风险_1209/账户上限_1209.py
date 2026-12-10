# -*- coding: utf-8 -*-
"""《1122》账户总风险上限，拿历史验（预备-组合 · 2026-12-09）

大白话：把默认做法（《682》对照 B：半年最强前两成的箱体突破，等回踩挂单，1 小时线出场）的历史交易，
按真实的进出场日期排进一个账户。每笔按「最多亏账户 0.5%」下单，然后比：
  不设上限 / 同方向总风险上限 1.5%、2%、3% / 按笔数上限 3、4、6 笔 / 相关性打折后的总风险 / 再加连亏冷却。
看最深亏损、每年赚多少、被拦掉的单子后来怎么走，并且和「随机拦掉同样多的单子」比。

下单那一刻知道什么（每一条都只用到前一天收盘以前的东西）：
  · 挂单成交：盘中跌到挂单价成交（照《682》的逐笔，进场日、进场价都照抄）。
  · 下单量：0.5% × 前一天收盘的净值 ÷（0.8 × 前一天的 14 日 ATR），单只不超过净值 20%，钱不够就按剩下的现金买。
    真止损（成交那天最低 − 0.5 ATR）要成交那天收盘才知道，所以下单量不用它（和《961》《682》一样）。
  · 总风险：每笔「股数 ×（成本 − 当前止损）」，小于 0 记 0。到第一目标平了一半、止损挪到成本的，从平半那天收盘起记 0。
    当天刚成交、止损还没挂上的，按计划的 0.5% 记。判断用的是前一天收盘时手上的单子 + 当天先成交的单子。
  · 同一天好几笔成交，先后顺序不知道 → 随机排，排 50 次取中位数（随机对照另做 200 次）。
  · 相关性：只用前一天收盘以前 N 天的日收益。
  · 连亏：按平仓日先后数；一笔整笔打到硬止损且亏钱算「止损一次」，赚钱的单子把计数清零。
    连着 K 次 → 第二天起 2 个交易日不开新单（48 小时），之后每笔按 0.25% 下单，直到下一笔赚钱的单子平仓。
  · 进出各 5 个基点。
"""
import os, sys, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
CACHE = os.environ.get("XING_CACHE", "/tmp/w"); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
费 = 0.0005
spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), usecols=["date"], parse_dates=["date"])
CAL = spy.date[spy.date <= "2021-12-31"].reset_index(drop=True)
偏移 = {"一": 79, "二": 2596}           # 《682》逐笔的「第几天」是丁那张面板的序号；对上交易日历的偏移，进场价 99.4% 落在当天高低之间
段名 = {"一": "2005-2014", "二": "2015-2021"}; 段起止 = {"一": ("2005-01-03", "2014-12-31"), "二": ("2015-01-02", "2021-12-31")}


def 备(段):
    T = pd.read_parquet(os.path.join(CACHE, "组合_交易.parquet")); T = T[(T["段"] == 段名[段]) & T.进成].reset_index(drop=True)
    D = pd.read_parquet(os.path.join(CACHE, f"组合_日线_{段}.parquet"))
    a, z = 段起止[段]; days = CAL[(CAL >= pd.Timestamp(a) - pd.Timedelta(days=400)) & (CAL <= z)].reset_index(drop=True)
    syms = sorted(T["票"].unique()); si = {s: k for k, s in enumerate(syms)}
    C = D.pivot(index="date", columns="symbol", values="close").reindex(index=days, columns=syms)
    Hh = D.pivot(index="date", columns="symbol", values="high").reindex(index=days, columns=syms)
    Ll = D.pivot(index="date", columns="symbol", values="low").reindex(index=days, columns=syms)
    pc = C.ffill().shift(1)
    tr = np.fmax(Hh - Ll, np.fmax((Hh - pc).abs(), (Ll - pc).abs()))
    ATR = tr.rolling(14, min_periods=10).mean()
    R = C.ffill().pct_change(fill_method=None)
    di = {d: k for k, d in enumerate(days)}
    def 日(x): return di[CAL[x + 偏移[段]]]
    e = np.array([日(x) for x in T.进场日]); f = np.array([日(x) for x in T.终日])
    h = np.array([日(x) if x >= 0 else -1 for x in T.平半日])
    r = (T.进场价 - T.止损).to_numpy(); full = (T.终价 - T.进场价).to_numpy() / r
    hp = T.进场价.to_numpy() + r * (2 * T.R倍数.to_numpy() - full)          # 平半价从 R 倒推（多数就是成本 + 1.5 倍风险）
    tr_ = dict(j=np.array([si[s] for s in T["票"]]), e=e, f=f, h=h, ep=T.进场价.to_numpy(), sp=T.止损.to_numpy(), fp=T.终价.to_numpy(),
               hp=hp, R=T.R倍数.to_numpy(), 止损走=T.止损走.to_numpy(), atr=ATR.to_numpy()[e - 1, [si[s] for s in T["票"]]])
    d0 = int(np.searchsorted(days.to_numpy(), np.datetime64(a)))
    return dict(T=T, days=days, C=C.ffill().to_numpy(), R=R.to_numpy(), tr=tr_, d0=d0, n=len(T))


def 跑(P, 上限=None, 笔数=None, 相关=None, 模式="拒", 冷却=None, 去掉=None, 种子=0, 风险=0.005):
    """上限：总风险上限（如 0.02）；笔数：最多同时几笔；相关=(窗口, 门槛)：只把相关 ≥ 门槛的老单子算进总风险；
    模式：拒 = 超了就不开；减 = 减到刚好用完剩下的额度（剩下不到 0.1% 就不开）；冷却=K：连着 K 次止损冷却；去掉：随机对照用，直接不开的单子。"""
    tr = P["tr"]; C = P["C"]; days = P["days"]; nd = len(days); d0 = P["d0"]
    rng = np.random.default_rng(种子)
    by_e = {}
    for k in range(P["n"]):
        by_e.setdefault(tr["e"][k], []).append(k)
    events = {}                                      # 每天要平的：(笔, 类型)
    for k in range(P["n"]):
        if tr["h"][k] >= 0: events.setdefault(tr["h"][k], []).append((k, "半"))
        events.setdefault(tr["f"][k], []).append((k, "终"))
    cash = 1.0; pos = {}                             # k -> [股数, 当前止损(None=未挂), 是否平过半]
    eq = np.full(nd, np.nan); 开 = np.zeros(P["n"], bool); 拦 = np.zeros(P["n"], bool); 份 = np.zeros(P["n"])
    连 = 0; 冷到 = -1; 半仓 = False; 热记 = []; 实险 = np.full(P["n"], np.nan)
    for t in range(d0, nd):
        E0 = eq[t - 1] if t > d0 else 1.0
        # —— 前一天收盘时手上的总风险 ——
        def 风(k, v):
            if v[1] is None: return 0.0           # 当天刚成交、止损还没挂的，下面按计划风险单独算一次（12-10 修：原来这里又算了一遍）
            return max(0.0, v[0] * (tr["ep"][k] - v[1]))
        cand = by_e.get(t, [])
        if cand:
            cand = list(cand); rng.shuffle(cand)
        当日 = []
        for k in cand:
            if 去掉 is not None and 去掉[k]: 拦[k] = True; continue
            if t <= 冷到: 拦[k] = True; continue
            rk = (风险 / 2 if 半仓 else 风险)
            a = tr["atr"][k]
            if not np.isfinite(a) or a <= 0: a = tr["ep"][k] - tr["sp"][k]
            sh = rk * E0 / (0.8 * a)
            plan = rk * E0                          # 计划风险（止损没挂上前按它记）
            heat_all = sum(风(i, v) for i, v in pos.items()) + sum(p for _, p in 当日)
            热记.append((heat_all / E0, len(pos)))
            if 笔数 is not None and len(pos) >= 笔数: 拦[k] = True; continue   # pos 已含当天先成交的（12-10 修：原来又加了一遍）
            if 上限 is not None:
                if 相关 is None:
                    heat = sum(风(i, v) for i, v in pos.items()) + sum(p for _, p in 当日)
                else:
                    w, th = 相关; j = tr["j"][k]; Rw = P["R"][max(0, t - w):t]
                    def rho(i):
                        x = Rw[:, j]; y = Rw[:, tr["j"][i]]; m = np.isfinite(x) & np.isfinite(y)
                        if m.sum() < w * 0.6: return 1.0         # 历史不够 → 当成高相关（保守）
                        return np.corrcoef(x[m], y[m])[0, 1]
                    heat = sum(风(i, v) for i, v in pos.items() if rho(i) >= th) + sum(p for i, p in 当日 if rho(i) >= th)
                room = 上限 * E0 - heat
                if room < plan - 1e-12:
                    if 模式 == "减" and room >= 0.001 * E0:
                        sh *= room / plan; plan = room
                    else:
                        拦[k] = True; continue
            sh = min(sh, 0.20 * E0 / tr["ep"][k])
            cost = sh * tr["ep"][k] * (1 + 费)
            if cost > cash:
                if cash <= 0.01 * E0: 拦[k] = True; continue
                sh = cash / (tr["ep"][k] * (1 + 费)); cost = cash
            cash -= cost; pos[k] = [sh, None, False]; 开[k] = True; 份[k] = sh * tr["ep"][k] / E0
            当日.append((k, plan))
        # 收盘：刚成交的挂上止损
        for k, _ in 当日:
            pos[k][1] = tr["sp"][k]; 实险[k] = pos[k][0] * (tr["ep"][k] - tr["sp"][k]) / E0
        # 当天的平仓（平半、全平）
        for k, typ in events.get(t, []):
            if k not in pos: continue
            v = pos[k]
            if typ == "半" and not v[2]:
                q = v[0] / 2; cash += q * tr["hp"][k] * (1 - 费); v[0] -= q; v[2] = True; v[1] = tr["ep"][k]
            elif typ == "终":
                cash += v[0] * tr["fp"][k] * (1 - 费); del pos[k]
                if tr["R"][k] > 0: 连 = 0; 半仓 = False
                elif tr["止损走"][k] and tr["R"][k] < 0: 连 += 1
                if 冷却 is not None and 连 >= 冷却:
                    冷到 = t + 2; 半仓 = True; 连 = 0
        mv = sum(v[0] * C[t, tr["j"][k]] for k, v in pos.items() if np.isfinite(C[t, tr["j"][k]]))
        eq[t] = cash + mv
    return eq[d0:], 开, 拦, 份, np.array(热记), 实险


def 指标(eq, P, 开, 份):
    tr = P["tr"]; n_y = len(eq) / 252
    cagr = eq[-1] ** (1 / n_y) - 1
    dd = (eq / np.maximum.accumulate(eq) - 1).min()
    R = tr["R"][开]
    win = (R > 0).mean() if len(R) else np.nan
    pf = R[R > 0].sum() / -R[R < 0].sum() if (R < 0).any() else np.nan
    盈亏比 = R[R > 0].mean() / -R[R < 0].mean() if (R < 0).any() and (R > 0).any() else np.nan
    return dict(年化=cagr, 最深亏损=dd, 笔数=int(开.sum()), 胜率=win, 盈亏比=盈亏比, 利润因子=pf, 年化除回撤=cagr / -dd if dd < 0 else np.nan)
