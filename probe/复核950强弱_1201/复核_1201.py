# -*- coding: utf-8 -*-
"""任务板 · 跑批老会话第 0 件：独立复核丁《950》最要紧的那一格（等回踩 + 老强弱）。从零写，不看丁的代码，只照《950》的文字。引擎外，engine/ 不动。
用法：python3 复核_1201.py 05|15   [随机次数，默认 1000]

照《950》文字的口径：
  账户 100 万，最多同时拿 10 只，每笔按（前一天收盘总资金 × 1%）÷ 每股风险 下单；不加杠杆，钱不够就少买；单只最多占（前一天收盘总资金）20%。
  同一天成交的比空位多，先买 60 天平均成交额（收盘 × 量）大的。进出各扣 5 个基点。
  进场「等回踩」照《543》《650》（不要求这只票之前至少 5 次突破）：突破那天这只票在流动性池（中档）里；挂单价 = 起涨线 − 深度中位 × ATR，
    深度中位 = 这一天之前所有票已经走完的突破、回踩那批的深度中位（占比 < 1/3 就突破当天收盘追）；等 20 根；止损 = 成交那根最低 − 0.5 ATR；
    1.5R 平一半、止损挪到成本、最多拿 120 根。
  强弱（老定义）：突破那天，看 5 天前收盘比 131 天前收盘涨了多少（126 天、剔最近 5 天），在当天流动性池里的票中排名，只做排前 10% / 20% / 30% 的。
  票：2005–2014 用丁补全的池子（本机现烤的分字段面板），2015–2021 用 2015 那张面板；剔留出池、剔《875》那 5 只那几段。2021 年以后不读。
  账户期：2005-01-03 ~ 2014-12-31、2015-01-02 ~ 2021-12-31；期末还拿着的按最后一天收盘算。原始价格不套并股修正（和《950》一样）。
我自己定的（《950》没写到的）：
  同一天先出后进（平掉的钱当天能用）；进场价就是挂单成交价，平一半那天按目标价（跳空按开盘）；夏普 = 日收益均值 ÷ 标准差 × √252，不扣无风险利率。
  随机对照：从同一段「所有在池里的突破」里不放回随机挑和这一组一样多的信号，同样的账户规矩跑一遍，1,000 次；报年化排在第几分位。
"""
import os, sys, io, json, glob, bisect, importlib.util
import numpy as np, pandas as pd
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
SRC = os.path.join(ROOT, "probe/每只票的脾气_1129")
for f in glob.glob(os.path.join(SRC, "__pycache__", "*.nb*")): os.remove(f)
def mod(n, f):
    sp = importlib.util.spec_from_file_location(n, f); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
甲 = mod("甲543", os.path.join(SRC, "习惯甲_突破后回踩_1129.py"))
sys.path.insert(0, os.path.join(ROOT, "probe/补退市池_1129")); import 环境2004补退市_1129 as E
段 = sys.argv[1]; NR = int(sys.argv[2]) if len(sys.argv) > 2 else 1000
FEE = 5e-4; BUF = 0.5; MAXH = 120
剔875 = {"WEX": "2013-04-12", "MS": "2006-01-13", "T": "2005-11-30", "MGM": "2005-04-29", "RBC": "2014-12-31"}
hold = set(json.load(io.open(os.path.join(ROOT, "probe/新策略_1106/holdout_newpool_1106.json"), encoding="utf-8"))["留出池名单"])


@njit(cache=False)
def 成交和出场(o, h, l, c, atr, t, lim):
    """返回 成交日 k, 进场价, 止损, 平一半日(-1), 平一半价, 出场日, 出场价"""
    n = len(c)
    if lim < 0:
        k = t; Ep = c[t]
    else:
        k = -1; Ep = np.nan
        for j in range(t + 1, min(n, t + 21)):
            if np.isnan(l[j]): continue
            if l[j] <= lim:
                k = j; Ep = min(o[j], lim) if not np.isnan(o[j]) else lim; break
        if k < 0: return -1, np.nan, np.nan, -1, np.nan, -1, np.nan
    S = l[k] - BUF * atr[k]
    if not (Ep - S > 0): return -1, np.nan, np.nan, -1, np.nan, -1, np.nan
    risk = Ep - S; tgt = Ep + 1.5 * risk; st = S; hk = -1; hp = np.nan; last = k
    for j in range(k + 1, min(n, k + 1 + MAXH)):
        if np.isnan(c[j]): continue
        last = j
        if l[j] <= st:
            fp = min(o[j], st) if not np.isnan(o[j]) else st
            return k, Ep, S, hk, hp, j, fp
        if hk < 0 and h[j] >= tgt:
            hp = max(o[j], tgt) if not np.isnan(o[j]) else tgt; hk = j; st = Ep
    return k, Ep, S, hk, hp, last, c[last]


@njit(cache=False)
def 账户(sel, 票, k, Ep, S, hk, hp, x, xp, dv, C, n天, 起, 止, 先进, 上限, 用ATR, atrk, 息):
    """sel: 这次用哪些单子（布尔）；C: 天 × 票 的收盘（已前向填充）。返回每天收盘总资金。"""
    eq = np.empty(止 - 起 + 1); npos = np.empty(止 - 起 + 1); used = np.empty(止 - 起 + 1); cash = 1e6; prev = 1e6
    # 按成交日分组（单子已按 成交日、成交额降序 排好）
    m = len(k); p = 0
    while p < m and k[p] < 起: p += 1
    pos_i = np.full(10, -1); pos_sh = np.zeros(10)
    for d in range(起, 止 + 1):
        cash += cash * 息[d]
        if not 先进:
            # 先出
            for s in range(10):
                i = pos_i[s]
                if i < 0: continue
                if hk[i] == d and x[i] != d:
                    cash += 0.5 * pos_sh[s] * hp[i] * (1 - FEE); pos_sh[s] *= 0.5
                if x[i] == d:
                    if hk[i] == d:   # 同一天先到目标再打到成本止损
                        cash += 0.5 * pos_sh[s] * hp[i] * (1 - FEE); pos_sh[s] *= 0.5
                    cash += pos_sh[s] * xp[i] * (1 - FEE); pos_i[s] = -1; pos_sh[s] = 0.0
        # 再进
        while p < m and k[p] == d:
            i = p; p += 1
            if not sel[i]: continue
            free = -1
            for s in range(10):
                if pos_i[s] < 0: free = s; break
            if free < 0: continue
            sh = prev * 0.01 / ((1.5 * atrk[i]) if 用ATR else (Ep[i] - S[i]))
            notional = min(sh * Ep[i], prev * 上限, cash / (1 + FEE))
            if notional <= 0: continue
            sh = notional / Ep[i]; cash -= notional * (1 + FEE)
            if x[i] == d:          # 当天进当天出（成交那根就打到止损的不会有，这里只防万一）
                cash += sh * xp[i] * (1 - FEE); continue
            pos_i[free] = i; pos_sh[free] = sh
        if 先进:
            # 先出
            for s in range(10):
                i = pos_i[s]
                if i < 0: continue
                if hk[i] == d and x[i] != d:
                    cash += 0.5 * pos_sh[s] * hp[i] * (1 - FEE); pos_sh[s] *= 0.5
                if x[i] == d:
                    if hk[i] == d:   # 同一天先到目标再打到成本止损
                        cash += 0.5 * pos_sh[s] * hp[i] * (1 - FEE); pos_sh[s] *= 0.5
                    cash += pos_sh[s] * xp[i] * (1 - FEE); pos_i[s] = -1; pos_sh[s] = 0.0
        v = cash
        for s in range(10):
            i = pos_i[s]
            if i >= 0: v += pos_sh[s] * C[d, 票[i]]
        eq[d - 起] = v; prev = v; cnt = 0
        for s in range(10):
            if pos_i[s] >= 0: cnt += 1
        npos[d - 起] = cnt; used[d - 起] = 1 - cash / v
    return eq, npos, used


def 指标(eq, dates):
    r = eq[1:] / eq[:-1] - 1; yrs = (dates[-1] - dates[0]).days / 365.25
    return dict(年化pct=round((eq[-1] / eq[0]) ** (1 / yrs) * 100 - 100, 2), 最深回撤pct=round((eq / np.maximum.accumulate(eq) - 1).min() * 100, 1),
                夏普=round(r.mean() / r.std() * np.sqrt(252), 2))


# ---------- 读票 ----------
if 段 == "05":
    D = os.path.join(ROOT, "probe/等回踩补没成交_1129")
    P = {f: pd.read_parquet(os.path.join(D, f"面板_补退市_{f}.parquet")) for f in ("open", "high", "low", "close", "volume")}
    for f in P: P[f].index = pd.to_datetime(P[f].index)
    MK = E.掩膜("新", "中"); 起日, 止日 = "2005-01-01", "2014-12-31"
else:
    P = E.读面板(os.path.join(ROOT, "probe/newpool_1106/ohlcv_panel_newpool.parquet")); P = {f: d.loc[:"2021-12-31"] for f, d in P.items() if f != "dollar_volume"}
    MK = pd.read_parquet(os.path.join(ROOT, "probe/补退市池_1129/out_箱体突破/流动性池掩膜_2015到2021_中_1129.parquet")); 起日, 止日 = "2015-01-01", "2021-12-31"
idx = P["close"].index; MKr = MK.reindex(idx).fillna(False).astype(bool)
syms = [s for s in MK.columns[MK.any().to_numpy()] if s not in hold and s in P["close"].columns]
CL = P["close"][syms].replace(0, 1e-4)
# 强弱：5 天前收盘 ÷ 131 天前收盘，当天池子里排名（百分位，1 = 最强）
动 = CL.shift(5) / CL.shift(131) - 1
动 = 动.where(MKr[syms] & np.isfinite(动))
排 = 动.rank(axis=1, pct=True)
dv = (CL * P["volume"][syms]).rolling(60, min_periods=20).mean().shift(1)
dv20 = (CL * P["volume"][syms]).rolling(20, min_periods=20).mean()
口径 = os.environ.get("口径", "950")

ALL = []; 票号 = {s: i for i, s in enumerate(syms)}; ARR = {}
for s in syms:
    a = [P[f][s].to_numpy(float) for f in ("open", "high", "low", "close", "volume")]
    a = [np.where(x == 0, 1e-4, x) if q < 4 else x for q, x in enumerate(a)]
    o, h, l, c, v = a
    ev, atr = 甲.找突破(o, h, l, c, v); ARR[s] = (o, h, l, c, atr); m = MKr[s].to_numpy()
    for e in ev:
        i = e["i"]
        ALL.append(dict(e, 在池=bool(m[i]), 票=s, 日=idx[i], 走完日=idx[min(len(idx) - 1, e["走完ix"])] if e["done"] else pd.Timestamp("2100-01-01")))
del P
Ev = pd.DataFrame(ALL).sort_values("日").reset_index(drop=True)
D_ = Ev[Ev.done].sort_values("走完日").reset_index(drop=True); dW = D_.走完日.to_numpy(); ptr = 0; n踩 = 0; n总 = 0; 深 = []
rows = []
for r in Ev.itertuples():
    while ptr < len(D_) and dW[ptr] < np.datetime64(r.日):
        q = D_.iloc[ptr]; n总 += 1
        if q.踩: n踩 += 1; bisect.insort(深, q.深)
        ptr += 1
    if not r.在池 or not (pd.Timestamp(起日) <= r.日 <= pd.Timestamp(止日)): continue
    if r.票 in 剔875 and r.日 <= pd.Timestamp(剔875[r.票]): continue
    mm = len(深); d_all = np.nan if mm == 0 else (深[mm // 2] if mm % 2 else 0.5 * (深[mm // 2 - 1] + 深[mm // 2]))
    无 = (n总 == 0 or n踩 / n总 < 1 / 3 or not np.isfinite(d_all))
    o, h, l, c, atr = ARR[r.票]; lim = -1.0 if 无 else r.L - d_all * r.A
    k, Ep, S, hk, hp, x, xp = 成交和出场(o, h, l, c, atr, r.i, lim)
    rows.append(dict(票=r.票, 日=r.日, t=r.i, 排名=排.at[r.日, r.票] if r.日 in 排.index else np.nan, k=k, Ep=Ep, S=S, hk=hk, hp=hp, x=x, xp=xp,
                     atrk=atr[k] if k >= 0 else np.nan, 收=c[r.i], 额20=dv20.at[r.日, r.票],
                     dv=dv.at[idx[k], r.票] if k >= 0 else np.nan))
X = pd.DataFrame(rows)
if 口径 == "952": X = X[(X.收 >= 10) & (X.额20 >= 2e7)].reset_index(drop=True)
print(段, 口径, "在池突破", len(X), "成交", int((X.k >= 0).sum()), flush=True)
X.to_parquet(os.path.join(OUT, f"信号_{段}.parquet"))

# ---------- 账户 ----------
先买 = os.environ.get("先买", "成交额")
T = X[X.k >= 0].copy(); T["dvs"] = T.dv.fillna(0); T["排s"] = T.排名.fillna(-1)
T = T.sort_values(["k", "排s" if 先买 == "强弱" else "dvs"], ascending=[True, False], kind="stable").reset_index(drop=True)
C = CL.ffill().to_numpy(float)
fr = pd.read_csv(os.path.join(ROOT, "market_ext_1105/FRED_1125/DGS3MO.csv"))
fr.columns = ["date", "v"]; fr["date"] = pd.to_datetime(fr.date); fr["v"] = pd.to_numeric(fr.v, errors="coerce")
息 = (fr.set_index("date").v.reindex(idx).ffill().fillna(0).to_numpy() / 100 / 252) if 口径 == "952" else np.zeros(len(idx))
起 = int(idx.searchsorted(pd.Timestamp(起日))); 止 = int(idx.searchsorted(pd.Timestamp(止日), side="right") - 1)
dates = idx[起:止 + 1]
args = (T.票.map(票号).to_numpy(np.int64), T.k.to_numpy(np.int64), T.Ep.to_numpy(float), T.S.to_numpy(float), T.hk.to_numpy(np.int64), T.hp.to_numpy(float),
        T.x.to_numpy(np.int64), T.xp.to_numpy(float), T.dvs.to_numpy(float), C, len(idx), 起, 止, os.environ.get("先进后出") == "1",
        0.10 if 口径 == "952" else 0.20, 口径 == "952", T.atrk.to_numpy(float), 息)
# 随机对照按「信号」抽：先在全部在池突破里抽，再看哪些成交了
sig_all = X.reset_index(drop=True); sig_fill_row = {}
key = list(zip(T.票, T.t)); 行 = {kk: i for i, kk in enumerate(key)}
sig_to_T = np.array([行.get((a, b), -1) for a, b in zip(sig_all.票, sig_all.t)])
res = []; rng = np.random.default_rng(9501)
spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), parse_dates=["date"]).set_index("date").adjusted_close.reindex(dates).ffill().to_numpy()
res.append(dict(段=段, 组="买入持有标普", **指标(spy / spy[0] * 1e6, dates)))
eqs = {}
for 名, q in [("光突破（等回踩）", None), ("强弱前10%", 0.10), ("强弱前20%", 0.20), ("强弱前30%", 0.30)]:
    if q is None: sig = np.ones(len(sig_all), bool)
    else: sig = (sig_all.排名 >= 1 - q).to_numpy()
    sel = np.zeros(len(T), bool); sel[sig_to_T[sig & (sig_to_T >= 0)]] = True
    eq, npos, used = 账户(sel, *args); eqs[名] = eq; met = 指标(eq, dates)
    rec = dict(段=段, 组=名, 信号数=int(sig.sum()), 成交单数=int(sel.sum()), **met, 平均拿几只=round(npos.mean(), 1), 资金用了几成pct=round(used.mean() * 100, 1))
    if q is not None:
        rnd = []
        for _ in range(NR):
            pick = rng.choice(len(sig_all), int(sig.sum()), replace=False); s2 = np.zeros(len(T), bool); tt = sig_to_T[pick]; s2[tt[tt >= 0]] = True
            rnd.append(指标(账户(s2, *args)[0], dates)["年化pct"])
        rnd = np.array(rnd); rec.update(随机年化中位=round(np.median(rnd), 2), 随机年化95=round(np.percentile(rnd, 95), 2), 排随机第几分位=round((rnd < met["年化pct"]).mean() * 100, 1))
    res.append(rec); print(rec, flush=True)
    for y in (2008, 2011, 2018, 2020):
        m_ = (dates.year == y)
        if m_.any(): rec[f"{y}年最深"] = round((eq[m_] / np.maximum.accumulate(eq[m_]) - 1).min() * 100, 1)
R = pd.DataFrame(res)
tag = ("_952口径" if 口径 == "952" else "") + ("_先进后出" if os.environ.get("先进后出") == "1" else "") + ("_按强弱先买" if 先买 == "强弱" else "")
R.to_csv(os.path.join(OUT, f"表_{段}{tag}.csv"), index=False, encoding="utf-8-sig"); pd.DataFrame(eqs, index=dates).to_parquet(os.path.join(OUT, f"净值_{段}{tag}.parquet"))
pd.set_option("display.width", 250); print(R.to_string(index=False)); print("DONE")
