# -*- coding: utf-8 -*-
"""《老数重算》第 2 步：技-8（高紧旗形）、技-5（VCP）照库里写的规则，不用引擎，我自己从头写一遍、从头跑一遍，
和引擎当时存下的流水逐笔对、和库里那张表逐项对。跑批-1 · 2026-12-14。engine/ 一个字节不碰，不 import engine。

规则照哪里抄的（只读文字，代码自己写）：
  · engine/configs/技-8.yaml、技-8-行业-时间止损20日.yaml、技-5-XING.yaml、技-5-原著.yaml、技-5-原著-中值.yaml、技-5-原著-宽松端.yaml、技-5-行业.yaml
  · 形态的文字定义：engine/ops_a0.py htf_flag_breakout 的说明文字；engine/matrices.py 里 VCP 那一节的说明文字和 vcp_volume_duo 的说明文字
池子：
  · 2015–2021：研发池（probe/新策略_1106/holdout_newpool_1106.json）+ 流动性池中档。中档掩膜文件已经不在仓库里了，照 probe/流动性池_1114/建流动性池_1114.py 写的规则
    自己重建（每季第一个交易日调，用前一天的数：进池 收盘 ≥5、20 日均成交额 ≥1,000 万、满 60 天；留池 收盘 ≥4、成交额 ≥800 万）。
  · 2005–2014：probe/两段时间_1120/流动性池掩膜2004_中.parquet（现成的）；价格用 probe/并池2004_1107 的面板，套上 1123 修坏点那三份表的系数（同引擎修坏点那一版）。
账户（照 yaml）：每笔风险 1%、最多 10 只、单只 ≤10%、同一天信号多按 20 日均成交额大的先买、信号收盘定、次日开盘进；
  止损盘中碰到就走（按 min(开盘, 止损) 成交）；离场规则收盘判、次日开盘走；没数据了按最后收盘「退市结算」；
  成本按当天 20 日均成交额在池子里的三分位：前 1/3 每边 5 个基点、中 15、后 30。
  ★ 没做的：分红（引擎是含分红的，这里只用价格）——每年会差一点。
用法：python3 重算_1214.py 一|二 [技-8|技-5]
"""
import os, sys, io, json, time
import numpy as np, pandas as pd
from numba import njit
R = "/home/claude/stock_data/"; HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
段 = sys.argv[1]; 只做 = sys.argv[2] if len(sys.argv) > 2 else None
t0 = time.time()


# ---------------------------------------------------------------- 数据和池子
def 读面板(path, syms, start, end):
    import pyarrow.parquet as pq
    f = pq.ParquetFile(path); have = set(f.schema_arrow.names)
    out = {}
    for fld in ("open", "high", "low", "close", "volume"):
        cols = [f"('{fld}', '{s}')" for s in syms if f"('{fld}', '{s}')" in have]
        idx_col = [n for n in f.schema_arrow.names if not n.startswith("(")]
        t = pq.read_table(path, columns=cols + idx_col).to_pandas()
        if isinstance(t.columns, pd.MultiIndex):
            t = t[fld]
        else:
            t.columns = [c[len(f"('{fld}', '"):-2] if isinstance(c, str) and c.startswith("(") else c for c in t.columns]
        t = t.loc[(t.index >= pd.Timestamp(start)) & (t.index <= pd.Timestamp(end))]
        out[fld] = t.astype(float)
    return out


if 段 == "一":
    hold = json.load(io.open(R + "probe/新策略_1106/holdout_newpool_1106.json", encoding="utf-8")); dev = hold["研发池名单"]
    P = 读面板(R + "probe/newpool_1106/ohlcv_panel_newpool.parquet", dev, "2013-06-01", "2021-12-31")
    C = P["close"]; idx = C.index; dev = list(C.columns)
    adv = (C * P["volume"]).rolling(20, min_periods=20).mean(); nbar = C.notna().cumsum()
    perf = idx[idx >= "2015-01-02"]; q = pd.Series(perf.quarter, index=perf)
    调仓 = [perf[0]] + [d for d, a, b in zip(perf[1:], q.values[1:], q.values[:-1]) if a != b]
    MK = pd.DataFrame(False, index=idx, columns=dev); mem = pd.Series(False, index=dev)
    for k, d in enumerate(调仓):
        i = idx.get_loc(d); c, a, n = C.iloc[i - 1], adv.iloc[i - 1], nbar.iloc[i - 1]
        mem = (((c >= 5) & (a >= 1e7) & (n >= 60)) | (mem & (c >= 4) & (a >= 8e6))).fillna(False)
        end = 调仓[k + 1] if k + 1 < len(调仓) else None
        seg = idx[(idx >= d) & ((idx < end) if end is not None else True)]
        MK.loc[seg, :] = mem.values
    起, 止 = "2015-01-02", "2021-12-31"
else:
    mk = pd.read_parquet(R + "probe/两段时间_1120/流动性池掩膜2004_中.parquet"); dev = [s for s in mk.columns if mk[s].any()]
    P = 读面板(R + "probe/并池2004_1107/ohlcv_panel_newpool.parquet", dev, "2003-06-01", "2014-12-31")
    dev = [s for s in dev if s in P["close"].columns]
    # 修坏点（同 跑手册全套_修坏点_1123.py 的三份表；只调价量，不碰规则）
    FIXD = R + "market_ext_1105/日线修正_1123/"
    adj = {}
    try:
        a = pd.read_csv(FIXD + "优先核的47处_1123.csv", encoding="utf-8-sig")
        for _, r in a[a["系数"].notna()].iterrows(): adj[(r["代码"], str(r["日期"])[:10])] = float(r["系数"])
        b = pd.read_csv(FIXD + "2005-2014面板_单日跳超30pct且没记拆股_待核.csv")
        for _, r in b[b["应补系数"].notna()].iterrows(): adj.setdefault((r["代码"], str(r["日期"])[:10]), float(r["应补系数"]))
        c_ = pd.read_csv(FIXD + "三只票的修正.csv")
        for _, r in c_[c_["系数"].notna()].iterrows(): adj.setdefault((r["代码"], str(r["从哪天"])[:10]), float(r["系数"]))
    except FileNotFoundError as e:
        print("修坏点的表没找到：", e, flush=True)
    for (s, d), k in sorted(adj.items()):
        if s not in P["close"].columns: continue
        m = P["close"].index < pd.Timestamp(d)
        for f in ("open", "high", "low", "close"): P[f].loc[m, s] = P[f].loc[m, s] * k
        P["volume"].loc[m, s] = P["volume"].loc[m, s] / k
    C = P["close"]; idx = C.index
    MK = mk.reindex(index=idx, columns=dev).fillna(False).astype(bool)
    起, 止 = "2005-01-03", "2014-12-31"
O, H, L, Cl, V = (P[f][dev].to_numpy(np.float64) for f in ("open", "high", "low", "close", "volume")); MKa = MK[dev].to_numpy(bool)
nd, ns = Cl.shape; d0 = int(idx.searchsorted(pd.Timestamp(起))); d1 = int(idx.searchsorted(pd.Timestamp(止), side="right")) - 1
ADV = pd.DataFrame(Cl * V).rolling(20, min_periods=20).mean().to_numpy()
Q1, Q2 = None, None
print(段, "票", ns, "天", nd, "绩效", idx[d0].date(), "→", idx[d1].date(), "修坏点", len(adj) if 段 == "二" else 0, round(time.time() - t0, 1), flush=True)


def 全面板分位():
    """成本三档的分位线：当天全面板（不套流动性池）所有票 ADV20 的 1/3、2/3 分位。"""
    if 段 == "一":
        a = pd.DataFrame(P["close"].to_numpy() * P["volume"].to_numpy()).rolling(20, min_periods=20).mean().to_numpy()
    else:
        import pyarrow.parquet as pq
        path = R + "probe/并池2004_1107/ohlcv_panel_newpool.parquet"; f = pq.ParquetFile(path); names = f.schema_arrow.names
        syms = [n[len("('close', '"):-2] for n in names if n.startswith("('close', ")]; parts = []
        for k in range(0, len(syms), 3000):
            ch = syms[k:k + 3000]; t = pq.read_table(path, columns=[f"('close', '{x}')" for x in ch] + [f"('volume', '{x}')" for x in ch] + ["date"]).to_pandas()
            if "date" in t.columns: t = t.set_index(pd.DatetimeIndex(t.pop("date")))
            if isinstance(t.columns, pd.MultiIndex): c_, v_ = t["close"], t["volume"]
            else: c_ = t[[f"('close', '{x}')" for x in ch]]; v_ = t[[f"('volume', '{x}')" for x in ch]]
            ii = c_.index.searchsorted(idx[0]); jj = c_.index.searchsorted(idx[-1], side="right")
            parts.append(pd.DataFrame(c_.to_numpy(np.float32) * v_.to_numpy(np.float32)).rolling(20, min_periods=20).mean().to_numpy(np.float32)[ii:jj])
        a = np.hstack(parts)
    q = np.full((a.shape[0], 2), np.nan)
    for t in range(a.shape[0]):
        r = a[t][np.isfinite(a[t])]
        if len(r) >= 10: q[t] = np.quantile(r, [1 / 3, 2 / 3])
    return q[:, 0], q[:, 1]


def atr14(h, l, c):
    pc = np.r_[np.nan, c[:-1]]; tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    return pd.Series(tr).rolling(14, min_periods=14).mean().to_numpy()   # 简单平均（引擎写的是 atr_period 14，没说是哪种平均：差在这里会让止损差一点点）


# ---------------------------------------------------------------- 技-8 信号（照 ops_a0 说明文字）
@njit(cache=False)
def htf(c, h, l, runup, pull, fmin, fmax):
    n = len(c); out = np.zeros(n, np.bool_)
    for t in range(40 + fmax + 1, n):
        if not np.isfinite(c[t]): continue
        # 主升段峰值：t 之前 fmax 根里（离 t 至少 fmin 根）最高的收盘
        tp = -1; P = -1.0
        for k in range(t - fmax, t - fmin + 1):
            if np.isfinite(c[k]) and c[k] > P: P = c[k]; tp = k
        if tp < 0 or P <= 0: continue
        s0 = tp - 40; s1 = tp - 20
        if s0 < 0: continue
        base = 1e18
        for k in range(s0, s1 + 1):
            if np.isfinite(c[k]) and c[k] < base: base = c[k]
        if base >= 1e18 or P / base - 1 < runup: continue
        lo = 1e18; hi = -1.0
        for k in range(tp, t):
            if np.isfinite(l[k]) and l[k] < lo: lo = l[k]
            if np.isfinite(h[k]) and h[k] > hi: hi = h[k]
        if lo < P * (1 - pull): continue
        if c[t] > hi: out[t] = True
    return out


# ---------------------------------------------------------------- 技-5 信号（照 matrices.py VCP 那一节的说明文字）
def vcp_gate(h, l, p):
    n = len(h); hw = 2; g = np.zeros(n, bool)
    is_h = np.zeros(n, bool); is_l = np.zeros(n, bool)
    for t in range(hw, n - hw):
        wh = h[t - hw:t + hw + 1]; wl = l[t - hw:t + hw + 1]
        if np.isfinite(h[t]) and np.all(np.isfinite(wh)) and h[t] >= wh.max(): is_h[t] = True
        if np.isfinite(l[t]) and np.all(np.isfinite(wl)) and l[t] <= wl.min(): is_l[t] = True
    piv = []
    for t in np.flatnonzero(is_h | is_l):
        for typ, px in (("H", h[t]), ("L", l[t])):
            if (typ == "H" and is_h[t]) or (typ == "L" and is_l[t]):
                if piv and piv[-1][1] == typ:
                    if (typ == "H" and px > piv[-1][2]) or (typ == "L" and px < piv[-1][2]): piv[-1] = (t, typ, px)
                else:
                    piv.append((t, typ, px))
    con = [(i, piv[i][0], piv[i + 1][0], (piv[i][2] - piv[i + 1][2]) / piv[i][2]) for i in range(len(piv) - 1)
           if piv[i][1] == "H" and piv[i + 1][1] == "L" and piv[i][2] > 0 and piv[i + 1][2] < piv[i][2]]
    conf = [c[2] + hw for c in con]
    for e in range(len(con)):
        best = None
        for m in range(p["kmax"], p["kmin"] - 1, -1):
            s = e - m + 1
            if s < 0: continue
            seq = con[s:e + 1]
            if any(seq[k][0] != seq[k - 1][0] + 2 for k in range(1, len(seq))): continue
            if seq[0][3] > p["d1"]: continue
            if any(seq[k][3] > p["decay"] * seq[k - 1][3] for k in range(1, len(seq))): continue
            best = seq; break
        if best is None: continue
        bs = best[0][1]; lo = max(conf[e], bs + 15); hi = min(bs + 65, (conf[e + 1] if e + 1 < len(conf) else n) - 1, n - 1)
        if lo <= hi: g[lo:hi + 1] = True
    return g


VCP_P = {"技-5-XING": dict(d1=0.30, decay=0.65, kmin=2, kmax=4, dry=0.60), "技-5-原著": dict(d1=0.33, decay=0.50, kmin=2, kmax=4, dry=0.50),
         "技-5-原著-中值": dict(d1=0.33, decay=0.50, kmin=2, kmax=4, dry=0.55), "技-5-原著-宽松端": dict(d1=0.33, decay=0.50, kmin=2, kmax=4, dry=0.60)}
# 行业版 yaml 现读
import yaml
y5 = yaml.safe_load(open(R + "engine/configs/技-5-行业.yaml", encoding="utf-8"))
r0 = [r for r in y5["entry"]["rules"] if r["type"] == "vcp_contraction"][0]["params"]; r1 = [r for r in y5["entry"]["rules"] if r["type"] == "vcp_volume_duo"][0]["params"]
VCP_P["技-5-行业"] = dict(d1=r0["first_contraction_max_depth"], decay=r0["decay_coefficient"], kmin=r0["min_contractions"], kmax=r0["max_contractions"], dry=r1["dryup_day_ratio"])
行业其他 = {k: y5[k] for k in ("initial_stop", "exit")}


# ---------------------------------------------------------------- 账户（逐日）
def 跑账户(sig, stop0, exitk, maxhold, name, rr=None):
    """sig[t,j] 信号；stop0[t,j] 信号那天定的止损价（nan = 这单不做）；exitk：'stop_close'（收盘跌破止损次日走，技-8）或 'ema10'（收盘跌破 10 日 EMA 次日走，技-5）。"""
    EMA10 = pd.DataFrame(Cl).ewm(span=10, adjust=False, min_periods=10).mean().to_numpy() if exitk == "ema10" else None
    tier = np.where(ADV >= Q2[:, None], 5.0, np.where(ADV >= Q1[:, None], 15.0, 30.0))   # 成本档：全面板当天横截面 ADV20 的 1/3、2/3 分位（engine/chain.py 说明文字：「全池当日横截面」）
    cash = 1.0; pos = {}; eq = np.full(nd, np.nan); L_ = []
    lastc = np.full(ns, np.nan)
    def 平(j, k, px, why):
        nonlocal cash
        p = pos.pop(j); fee = p["sh"] * px * p["bps"] / 1e4; cash += p["sh"] * px - fee
        pnl = p["sh"] * (px - p["E"]) - fee - p["fee_in"]
        L_.append(dict(symbol=dev[j], entry_date=idx[p["k"]], exit_date=idx[k], entry_price=p["E"], exit_price=px, initial_stop=p["S"], reason=why,
                       holding_days=k - p["k"], shares=p["sh"], eq_at_entry=p["eq0"], r_net=pnl / (p["sh"] * (p["E"] - p["S"])), r_multiple=(px - p["E"]) / (p["E"] - p["S"]), net_pnl=pnl, signal_day=idx[p["k"] - 1]))
    pending_exit = set()
    for d in range(d0, d1 + 1):
        # 1) 开盘：先走昨天收盘定了要走的
        for j in list(pending_exit):
            if j in pos:
                px = O[d, j] if np.isfinite(O[d, j]) else lastc[j]; 平(j, d, px, "离场规则" if exitk == "ema10" else "止损")
        pending_exit = set()
        # 2) 开盘：昨天的信号进场
        if d - 1 >= 0:
            cand = [j for j in np.flatnonzero(sig[d - 1]) if j not in pos and np.isfinite(stop0[d - 1, j]) and np.isfinite(O[d, j])]
            if rr is None: cand.sort(key=lambda j: -(ADV[d - 1, j] if np.isfinite(ADV[d - 1, j]) else 0))
            else: rr.shuffle(cand)                     # 乱序检验：同一天信号排队的先后随机
            # 净值用昨天收盘
            E_prev = cash + sum(p["sh"] * lastc[j] for j, p in pos.items())
            for j in cand:
                if len(pos) >= 10: break
                E = O[d, j]; S = stop0[d - 1, j]
                if not (E > S): continue
                if 硬闸 and (E - S) / E > 硬闸: continue          # 止损离「进场价」超过 8% 这单不做，名额让给下一只（版本 B：按进场价判）
                sh = min(E_prev * 0.01 / (E - S), E_prev * 0.10 / E)
                if sh <= 0 or sh * E > cash: continue
                bps = tier[d - 1, j] if np.isfinite(tier[d - 1, j]) else 30.0; fee = sh * E * bps / 1e4
                cash -= sh * E + fee; pos[j] = dict(sh=sh, E=E, S=S, k=d, bps=bps, fee_in=fee, eq0=E_prev)
        # 3) 盘中：碰止损就走
        for j in list(pos):
            p = pos[j]
            if not np.isfinite(L[d, j]):
                continue
            if L[d, j] <= p["S"]:
                px = min(O[d, j], p["S"]) if np.isfinite(O[d, j]) else p["S"]; 平(j, d, px, "止损")
        # 4) 收盘：离场规则、时间止损、退市
        for j in list(pos):
            p = pos[j]
            if not np.isfinite(Cl[d, j]):
                # 这一天没数：往后看还有没有，没有了就按最后收盘结算
                if not np.isfinite(Cl[d:min(nd, d + 30), j]).any(): 平(j, d, lastc[j], "退市结算")
                continue
            lastc[j] = Cl[d, j]
            if exitk == "ema10" and np.isfinite(EMA10[d, j]) and Cl[d, j] < EMA10[d, j]: pending_exit.add(j)
            if exitk == "stop_close" and Cl[d, j] < p["S"]: pending_exit.add(j)
            if maxhold and d - p["k"] >= maxhold: pending_exit.add(j)
        for j in range(ns):
            if np.isfinite(Cl[d, j]): lastc[j] = Cl[d, j]
        eq[d] = cash + sum(p["sh"] * lastc[j] for j, p in pos.items())
    held = len(pos)
    for j in list(pos): 平(j, d1, lastc[j], "期末还拿着")
    T = pd.DataFrame(L_); e = pd.Series(eq[d0:d1 + 1], index=idx[d0:d1 + 1]).ffill()
    return T, e, held


def 成绩(T, e, held):
    # 引擎的口径（第 1 步对出来的）：2005–2014 那段到 2014 年底强平、算成交易（流水里记「退市结算」）；2015–2021 那段引擎一直跑到 2025，表里只数 2021 年底前平掉的
    t = T if 段 == "二" else T[T.reason != "期末还拿着"]; yrs = (e.index[-1] - e.index[0]).days / 365.25
    pnl = t.net_pnl
    return dict(笔数=len(t), 还拿着=held, 胜率=round((t.r_net > 0).mean() * 100, 1), 利润因子=round(pnl[pnl > 0].sum() / -pnl[pnl < 0].sum(), 2) if (pnl < 0).any() else np.nan,
                每年赚=round(((e.iloc[-1] / e.iloc[0]) ** (1 / yrs) - 1) * 100, 1), 最深亏=round((e / e.cummax() - 1).min() * 100, 1),
                年2008=round((e[:"2008-12-31"].iloc[-1] / e[:"2007-12-31"].iloc[-1] - 1) * 100, 1) if 段 == "二" else None,
                每笔R=round(t.r_net.mean(), 2), 平均拿几天=round(t.holding_days.mean(), 1))


def 对流水(T, name):
    """和引擎当时存的流水逐笔对：进场日 + 代码。"""
    A = R + "probe/成绩单_1122/out_手册/"; B = R + "probe/成绩单_1122/out_手册_修/"
    d = B if (段 == "二" and os.path.exists(B + f"流水_二_{name}.csv")) else A
    E = pd.read_csv(d + f"流水_{段}_{name}.csv", parse_dates=["entry_date", "exit_date"])
    E = E[(E.entry_date <= 止)]
    k1 = set(zip(E.symbol, E.entry_date)); k2 = set(zip(T.symbol, T.entry_date))
    both = k1 & k2
    m = E.merge(T, on=["symbol", "entry_date"], suffixes=("_引擎", "_我"))
    same_exit = (m.exit_date_引擎 == m.exit_date_我).mean() * 100 if len(m) else np.nan
    stop_diff = (abs(m.initial_stop_引擎 - m.initial_stop_我) / m.entry_price_引擎).median() * 100 if len(m) else np.nan
    r_diff = (m.r_multiple_引擎 - m.r_multiple_我).abs().median() if len(m) else np.nan
    # 信号层面：引擎做过的每一笔，它的信号日（进场前一个交易日）在我这边有没有信号——和账户排队无关
    di = {x: i for i, x in enumerate(idx)}; cj = {x: i for i, x in enumerate(dev)}
    hit = [bool(SIG[di[e] - 1, cj[sy]]) if (e in di and sy in cj and di[e] >= 1) else False for sy, e in zip(E.symbol, E.entry_date)]
    return dict(引擎那些笔我也有信号pct=round(np.mean(hit) * 100, 1), 引擎流水笔数=len(E), 我的笔数=len(T), 两边都有=len(both), 只在引擎=len(k1 - k2), 只在我这=len(k2 - k1),
                两边都有里出场日相同pct=round(same_exit, 1), 止损价差中位pct=round(stop_diff, 3), 每笔R差中位=round(r_diff, 3)), m


Q1, Q2 = 全面板分位(); print("成本分位线就绪", round(time.time() - t0, 1), flush=True)
结果 = []; 明细 = {}; 分组 = []; rng = np.random.default_rng(1214); 段名 = "2015-2021" if 段 == "一" else "2005-2014"
_c = pd.DataFrame(Cl); _ma = _c.rolling(200, min_periods=200).mean()
OWN = (((_c > _ma) & (_ma > _ma.shift(20))).astype(int) - ((_c < _ma) & (_ma < _ma.shift(20))).astype(int)).to_numpy()
只版本 = sys.argv[3] if len(sys.argv) > 3 else None
# 8% 止损硬闸按什么价判：文字（yaml）只写了「止损距离超过 8% 这单不做」。版本 A = 按信号那天收盘判（第一遍我这样读）；版本 B = 按次日进场价判（引擎 chain.py 是这样做的）
硬闸 = 0.08 if os.environ.get("硬闸按进场价") == "1" else 0.0
后缀 = "_硬闸按进场价" if 硬闸 else ""
todo = []
if 只做 in (None, "技-8"):
    todo += [("技-8", None), ("技-8-行业-时间止损20日", 20)]
if 只做 in (None, "技-5"):
    todo += [(k, None) for k in VCP_P]
Hs = {}
if 只版本: todo = [x for x in todo if x[0] == 只版本]
for name, maxhold in todo:
    t1 = time.time()
    sig = np.zeros((nd, ns), bool); stop0 = np.full((nd, ns), np.nan)
    if name.startswith("技-8"):
        for j in range(ns):
            s = htf(Cl[:, j], H[:, j], L[:, j], 1.0, 0.20, 3, 25); sig[:, j] = s & MKa[:, j]
        LO25 = pd.DataFrame(L).rolling(25, min_periods=1).min().to_numpy()
        stop0 = np.where(sig, LO25, np.nan)                     # 止损 = 整理段最低（往回 25 根的最低价，含信号那天），缓冲 0
        T, e, held = 跑账户(sig, stop0, "stop_close", maxhold, name)
    else:
        p = VCP_P[name]
        if "gate" not in Hs or Hs["gate_p"] != (p["d1"], p["decay"], p["kmin"], p["kmax"]):
            G = np.zeros((nd, ns), bool)
            for j in range(ns): G[:, j] = vcp_gate(H[:, j], L[:, j], p)
            Hs["gate"] = G; Hs["gate_p"] = (p["d1"], p["decay"], p["kmin"], p["kmax"])
        G = Hs["gate"]
        Vd = pd.DataFrame(V); sma50p = Vd.rolling(50, min_periods=50).mean().shift(1).to_numpy(); vmin5 = Vd.rolling(5, min_periods=5).min().shift(1).to_numpy()
        hi5 = pd.DataFrame(Cl).rolling(5, min_periods=5).max().shift(1).to_numpy()
        with np.errstate(invalid="ignore"):
            sig = G & (vmin5 <= p["dry"] * sma50p) & (Cl > hi5) & MKa
        A14 = np.full((nd, ns), np.nan)
        for j in range(ns): A14[:, j] = atr14(H[:, j], L[:, j], Cl[:, j])
        LO5 = pd.DataFrame(L).rolling(5, min_periods=5).min().to_numpy()
        S = LO5 - 0.2 * A14
        with np.errstate(invalid="ignore"):
            ok = (Cl - S) / Cl <= 0.08                           # 止损离收盘超过 8% 这单不做（硬门槛，按信号那天收盘算）
        stop0 = np.where(sig & ok, S, np.nan) if not 硬闸 else np.where(sig, S, np.nan)
        T, e, held = 跑账户(sig, stop0, "ema10", None, name)
    NR = int(os.environ.get("乱序", "0"))
    if NR:
        rr = np.random.default_rng(99); out_ = []
        for it in range(NR):
            T2, e2, h2 = 跑账户(sig, stop0, "stop_close" if name.startswith("技-8") else "ema10", maxhold, name, rr); out_.append(dict(版本=name, 段=段名, 第几次=it, **成绩(T2, e2, h2)))
        pd.DataFrame(out_).to_csv(os.path.join(OUT, f"第2步_排队先后随机{NR}次_{段}_{name}.csv"), index=False, encoding="utf-8-sig")
        print(pd.DataFrame(out_)[["笔数", "利润因子", "每年赚", "最深亏", "每笔R"]].describe().round(2).to_string(), flush=True)
    SIG = sig; m = 成绩(T, e, held); c, M = 对流水(T, name); 明细[name] = M
    # 按这只票自己的大趋势分三组（信号那天：收盘在 200 日线上且线比 20 天前高 = 涨；线下且线比 20 天前低 = 跌；其余横盘）
    tt = T if 段 == "二" else T[T.reason != "期末还拿着"]
    di = {x: i for i, x in enumerate(idx)}; cj = {x: i for i, x in enumerate(dev)}
    kk = np.array([di[x] for x in tt.signal_day])
    jj = np.array([cj[x] for x in tt.symbol]); lab = OWN[kk, jj]
    for g_, nm_ in ((1, "涨"), (-1, "跌"), (0, "横盘")):
        x = tt[lab == g_]; pn = x.net_pnl
        分组.append(dict(版本=name, 段=段名, 这只票自己=nm_, 笔数=len(x), 胜率=round((x.r_net > 0).mean() * 100, 1) if len(x) else np.nan,
                       每笔R=round(x.r_net.mean(), 2) if len(x) else np.nan, 利润因子=round(pn[pn > 0].sum() / -pn[pn < 0].sum(), 2) if (pn < 0).any() else np.nan,
                       标记="样本不够" if len(x) < 30 else ("不到100笔" if len(x) < 100 else "")))
    # 随机对照：每一笔换成同一天进场、池子里随便一只票、拿一样多天（次日开盘进、到同一天收盘出），比每笔平均涨幅；抽 200 次
    ek = np.array([di[x] for x in tt.entry_date]); xk = np.array([di[x] for x in tt.exit_date])
    real = (tt.exit_price / tt.entry_price - 1).mean() * 100; rs = []
    pools = {k: np.flatnonzero(MKa[k - 1] & np.isfinite(O[k]) & (O[k] > 0)) for k in set(ek)}
    for _ in range(200):
        v = []
        for a_, b_ in zip(ek, xk):
            pl = pools[a_]
            if not len(pl): continue
            j = pl[rng.integers(len(pl))]; c2 = Cl[a_:b_ + 1, j]; c2 = c2[np.isfinite(c2)]
            if len(c2): v.append(c2[-1] / O[a_, j] - 1)
        rs.append(np.mean(v) * 100)
    rs = np.array(rs)
    m.update(每笔平均涨幅pct=round(real, 2), 随机同天同长度平均pct=round(np.median(rs), 2), 随机200次里不小于真值pct=round((rs >= real).mean() * 100))
    结果.append(dict(版本=name, 段="2015-2021" if 段 == "一" else "2005-2014", 信号天数=int(sig[d0:d1 + 1].sum()), **m, **c))
    T.to_csv(os.path.join(OUT, f"我的流水_{段}_{name}{后缀}.csv"), index=False); M.to_csv(os.path.join(OUT, f"逐笔对上的_{段}_{name}{后缀}.csv"), index=False)
    print(结果[-1], round(time.time() - t1, 1), flush=True)
tag = 只版本 or 只做 or "全部"
pd.DataFrame(结果).to_csv(os.path.join(OUT, f"第2步_重跑_{段}_{tag}{后缀}.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(分组).to_csv(os.path.join(OUT, f"第2步_按这只票自己涨跌横盘_{段}_{tag}{后缀}.csv"), index=False, encoding="utf-8-sig")
print("DONE", round(time.time() - t0, 1))
