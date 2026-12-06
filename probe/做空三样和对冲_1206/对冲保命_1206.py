# -*- coding: utf-8 -*-
"""《993》第 4 样：对冲保命（Gemini《822》1.3 默认方案，照原样）。跑批老会话 · 2026-12-06。引擎外，engine/ 不动。只读到 2021-12-31。
底子 = 现在的默认做法：强弱前 20% + 突破后等回踩 + 老规矩出场，账户用《961》的「950 不偷看」（1% 风险、按成交前一天 0.8 ATR 下单、单只 ≤20%、最多 10 只、进出各 5 个基点），
直接借丁的 准备_1201 / 出场Gemini_1202 / 中间档和ABC_1203 里的函数，和《961》一模一样。

下单那一刻知道什么：
  · 开关看「前一天收盘」：标普（SPY 复权）收盘 < 200 日线，且 BAA10Y 利差比过去 252 天最低点高 ≥ th（th = 0.6 / 0.8 / 1.0）→ 进入保命状态。
  · 撤：标普收盘站回 200 日线连续 3 天；或「跟进日」：保命期间标普最低收盘之后第 4~15 天，某天涨 ≥ 1.25% 且量比前一天大。撤了以后要开关重新亮才再进。
  · 保命状态里：新开仓单笔风险 1% → 0.4%（按成交前一天的状态定）。已有持仓不动。
  · 另一版再加反向标普：保命状态里按「前一天收盘的多头市值」的 30% / 50% / 70% 拿 1 倍反向标普。
    用「SPY 当天复权涨跌取负」模拟每天的反向 ETF（每天再平衡，和 SH 一样），另扣年费 0.89%（SH 的费率）÷ 252 每天，进出不再另扣成本。写明：这是模拟，不是真的 SH 价格。
用法：python3 对冲保命_1206.py
"""
import os, sys, importlib
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
D1 = os.path.join(ROOT, "probe/大盘强弱换尺子_1201"); sys.path.insert(0, D1)
A1 = importlib.import_module("账户_1201"); G = importlib.import_module("出场Gemini_1202"); Z = importlib.import_module("中间档和ABC_1203")

spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/ETF和币_1120/日线/SPY_日线.csv"), parse_dates=["date"]).set_index("date").loc[:"2021-12-31"]
sc = spy.adjusted_close; sv = spy.volume; s200 = sc.rolling(200).mean()
baa = pd.read_csv(os.path.join(ROOT, "market_ext_1105/FRED_1125/BAA10Y.csv"), parse_dates=["observation_date"]).set_index("observation_date").BAA10Y
baa = pd.to_numeric(baa, errors="coerce").loc[:"2021-12-31"].ffill(); 利升 = (baa - baa.rolling(252, min_periods=200).min()).reindex(sc.index).ffill()


def 状态(th):
    """每天收盘后的保命状态（True = 在保命里），次日生效。"""
    on = np.zeros(len(sc), bool); st = False; 站 = 0; 低 = np.inf; 低天 = -1; 次 = 0
    c = sc.to_numpy(); m = s200.to_numpy(); v = sv.to_numpy(); u = 利升.to_numpy()
    for d in range(1, len(c)):
        if not st:
            if np.isfinite(m[d]) and c[d] < m[d] and u[d] >= th: st = True; 站 = 0; 低 = c[d]; 低天 = d; 次 += 1
        else:
            站 = 站 + 1 if c[d] > m[d] else 0
            if c[d] < 低: 低 = c[d]; 低天 = d
            ftd = 4 <= d - 低天 <= 15 and c[d] / c[d - 1] - 1 >= 0.0125 and v[d] > v[d - 1]
            if 站 >= 3 or ftd: st = False
        on[d] = st
    return pd.Series(on, index=sc.index), 次


rows = []; 曲线 = {}
for 段, a in (("一", "2005-01-03"), ("二", "2015-01-02")):
    z = np.load(os.path.join(D1, f"数_{段}.npz"), allow_pickle=True); 数 = {k: z[k] for k in z.files}
    idx = 数["idx"].astype("datetime64[D]"); ev = pd.read_parquet(os.path.join(D1, f"突破_{段}.parquet")).reset_index(drop=True); nE = len(ev)
    d0 = int(np.searchsorted(idx, np.datetime64(a))); d1 = len(idx) - 1; C = 数["C"]; 段名 = "2005-2014" if 段 == "一" else "2015-2021"
    JJ = ev.j.to_numpy(np.int64); K950 = -ev.adv60.fillna(0).to_numpy(); 强 = ev.强_老.to_numpy()
    Q, _, ED, EF, EP, RPS, A0, _, _ = G.造单(数, ev, "老规矩", "老", 0)
    ed = np.full((nE, 4), -1, np.int64); ef = np.zeros((nE, 4)); ep = np.zeros((nE, 4)); rps = np.full(nE, np.nan); ok = np.zeros(nE, bool)
    ed[Q], ef[Q], ep[Q], rps[Q], ok[Q] = ED, EF, EP, RPS, True
    a0前 = np.where(ok, 数["ATR"][np.maximum(ed[:, 0] - 1, 0), JJ], np.nan)
    dix = pd.DatetimeIndex(idx.astype("datetime64[ns]")); spyr = sc.pct_change().reindex(dix).fillna(0).to_numpy()
    for 底名, 用 in (("强弱前20%（默认）", ok & (强 <= 0.20)), ("老规矩（不挑强弱）", ok.copy())):
        for th in (None, 0.6, 0.8, 1.0):
            if th is None: 保 = np.zeros(len(idx), bool); 次 = 0
            else:
                s_, 次 = 状态(th); 保 = s_.reindex(dix).ffill().fillna(False).to_numpy(bool)
                次 = int(s_.loc[str(idx[d0]):str(idx[d1])].astype(int).diff().clip(lower=0).sum())
            k = np.where(ok, ed[:, 0], 0); 前 = np.maximum(k - 1, 0)
            M = np.where(ok & 保[前], 0.4, 1.0)
            eq, npos, inv, ntr = Z.账户全(C, ed, ef, ep, rps, a0前, JJ, K950, 用, M, 数["tb3"], d0, d1, 2, 0.0005, 1e9)
            for h in ((0.0,) if th is None else (0.0, 0.3, 0.5, 0.7)):
                e2 = eq.copy()
                if h > 0:
                    r = np.zeros(len(eq)); r[d0 + 1:d1 + 1] = eq[d0 + 1:d1 + 1] / eq[d0:d1] - 1
                    hed = np.zeros(len(eq)); hed[d0 + 1:d1 + 1] = np.where(保[d0:d1], h * inv[d0:d1] * (-spyr[d0 + 1:d1 + 1] - 0.0089 / 252), 0.0)
                    e2[d0:d1 + 1] = eq[d0] * np.cumprod(1 + np.r_[0, (r + hed)[d0 + 1:d1 + 1]])
                m = A1.量(e2, idx, None, d0, d1)
                名 = "不用" if th is None else f"利差升≥{th}：单笔降到0.4%" + (f" + 反向标普{int(h*100)}%" if h > 0 else "")
                rows.append(dict(段=段名, 底子=底名, 组=名, 保命次数=次, 保命天数占比pct=round(float(保[d0:d1 + 1].mean()) * 100, 1), **m))
                曲线[(段名, 底名, 名)] = pd.Series(e2[d0:d1 + 1], index=dix[d0:d1 + 1])
    print(段, "done", flush=True)
T = pd.DataFrame(rows); T.to_csv(os.path.join(OUT, "对冲保命.csv"), index=False, encoding="utf-8-sig")
pd.to_pickle(曲线, os.path.join(OUT, "对冲保命_曲线.pkl"))
# 保命期列表（看是哪几次）
for th in (0.6, 0.8, 1.0):
    s_, _ = 状态(th); s_ = s_.loc["2005":"2021"]; d = s_.astype(int).diff()
    st = s_.index[d == 1]; en = s_.index[d == -1]
    print(th, [(str(a.date()), str(en[en > a][0].date()) if (en > a).any() else "末") for a in st])
print(T.to_string())
