# -*- coding: utf-8 -*-
"""《593》第二件：《540》总风险上限那套算法，照《594》写的逐条文字从零重写一遍（不 import 540 和 573 的脚本），
先确认文字能复现《540》csv 的数，再把每一条换成《585》可能用的另一种读法，看哪一步把数推到 585 那边。引擎外，engine/ 不动。

用法：python3 照文字重写_1129.py [读法名,...]      不给就跑全部读法
输出：out/重写_<读法>.csv（34 版本 × 两段 × 四档上限，一行一组，只有四档的主数，不做抽样和去掉最好 2%）
"""
import os, sys, glob, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
A = os.path.join(ROOT, "probe/成绩单_1122/out_手册"); B = os.path.join(ROOT, "probe/成绩单_1122/out_手册_修")
PANEL = {"一": "probe/newpool_1106/ohlcv_panel_newpool.parquet", "二": "probe/并池2004_1107/ohlcv_panel_newpool.parquet"}

# ---- 每一条的默认值 = 《540》实际用的；改成别的就是另一种读法 ----
默认 = dict(
    拦法="混合",        # 第 6 条。混合：已占(按实际仓位算的 R) + 1 > 上限 就不开；名义：已占(每笔都按 1R) + 1 > 上限；已超：已占(实际) ≥ 上限；实际：已占(实际) + 这笔实际 R > 上限
    先出后进=True,      # 第 5 条。同一天先把要平的平掉、钱回来，再开新单
    当天进出不占=True,  # 第 5 条。当天进当天出的那笔，钱马上回来、不占槽、不占风险
    现金限=True,        # 第 4 条。本钱不超过手上现金；现金 ≤ 0 不开
    保本粘住=True,      # 第 7 条。保本一次就一直算保本
    当天可保本=True,    # 第 7 条。进场当天收盘就可以算保本
    风险下限=0.003,     # 第 3 条。风险占进场价比例夹在 [0.3%, 90%]
    同价排序="流水序",  # 第 2 条。20 日成交额一样时（多半是缺数记 0），按流水里的原始行号；另一种：按代码
    名义风险重算R=True, # 第 9 条。每笔 R = 净收益 ÷ 这里用的风险比例（技-2、技-12 用 2×ATR）
)
读法 = {
    "540原样": {},
    "拦法_名义": dict(拦法="名义"), "拦法_已超": dict(拦法="已超"), "拦法_实际": dict(拦法="实际"),
    "先进后出": dict(先出后进=False),
    "当天进出占槽": dict(当天进出不占=False),
    "保本不粘": dict(保本粘住=False),
    "进场当天不算保本": dict(当天可保本=False),
    "同价按代码": dict(同价排序="代码"),
    "建议版_先进后出_按实际R拦": dict(先出后进=False, 拦法="实际"),
    "先进后出_当天进出占槽": dict(先出后进=False, 当天进出不占=False),
    "先进后出_名义": dict(先出后进=False, 拦法="名义"),
    "先进后出_名义_保本不粘": dict(先出后进=False, 拦法="名义", 保本粘住=False),
    "先进后出_名义_保本不粘_当天不算": dict(先出后进=False, 拦法="名义", 保本粘住=False, 当天可保本=False),
}
_C, _ATR = {}, {}
CAPS = [None if c == "不设" else float(c) for c in os.environ.get("CAPS", "不设,4,3,2").split(",")]


def 面板(seg):
    if seg not in _C:
        W = pd.read_parquet(os.path.join(ROOT, PANEL[seg]))
        H, L, C = (W.xs(x, axis=1, level=0).astype("float32") for x in ("high", "low", "close"))
        pc = C.shift(1); tr = np.maximum(H - L, np.maximum((H - pc).abs(), (L - pc).abs()))
        _ATR[seg] = tr.rolling(20, min_periods=10).mean()                       # 第 3 条：整张面板算，不截段
        _C[seg] = C.loc["2014-12-01":"2021-12-31"] if seg == "一" else C.loc["2004-06-01":"2014-12-31"]
    return _C[seg], _ATR[seg]


def 读单子(nm, seg):
    """第 1 条：单子、日期轴、每天的价值倍数。"""
    d = B if seg == "二" and os.path.exists(os.path.join(B, f"流水_二_{nm}.csv")) else A
    t = pd.read_csv(os.path.join(d, f"流水_{seg}_{nm}.csv"), parse_dates=["entry_date", "exit_date"]).reset_index(drop=True)
    e = pd.read_parquet(os.path.join(d, f"日线_{seg}_{nm}.parquet"))["eq"]
    if seg == "一": e = e[:"2021-12-31"]
    dates = e.index; C, ATR = 面板(seg)
    t = t[t.entry_date <= dates[-1]].reset_index(drop=True)
    a = dates.searchsorted(t.entry_date.to_numpy()); 平 = (t.exit_date <= dates[-1]).to_numpy()
    b = np.where(平, dates.searchsorted(t.exit_date.to_numpy()), len(dates) - 1)
    ret = (t.net_pnl / t.notional_in).to_numpy(float); P = []
    for k in range(len(t)):
        s = t.symbol.iat[k]
        if s in C.columns:
            px = C[s].reindex(dates[a[k]:b[k] + 1]).ffill().to_numpy(float); m = np.where(np.isnan(px), 1.0, px / t.entry_price.iat[k])
        else: m = np.ones(b[k] - a[k] + 1)
        if 平[k]: m[-1] = 1 + ret[k]
        P.append(m)
    # 第 3 条：风险比例
    rf = (t.risk_per_share / t.entry_price).to_numpy(float)
    bad = (t.initial_stop.to_numpy(float) <= 0) | (rf >= 0.999)
    if bad.any():
        v = np.full(len(t), np.nan)
        for k in np.where(bad)[0]:
            s = t.symbol.iat[k]
            if s in ATR.columns:
                i = ATR.index.searchsorted(t.entry_date.iat[k]) - 1
                if i >= 0: v[k] = 2 * ATR[s].iat[i] / t.entry_price.iat[k]
        rf = np.where(bad, v, rf); rf = np.where(np.isnan(rf), np.nanmedian(rf), rf)
    return t, a, b, 平, ret, P, rf, dates


def 跑(t, a, b, 平, ret, P, rf, n, cap, o):
    rf = np.clip(rf, o["风险下限"], 0.9)
    adv = -t.adv20_at_entry.fillna(0).to_numpy()
    tie = np.arange(len(t)) if o["同价排序"] == "流水序" else t.symbol.rank(method="dense").to_numpy()
    order = np.lexsort((tie, adv, a)); 当天 = {}
    for k in order: 当天.setdefault(int(a[k]), []).append(k)
    cash = 1.0; prev = 1.0; 开着 = []; eq = np.empty(n); 在场 = np.zeros(n); 进了 = []; 拦 = 0
    for d in range(n):
        def 平掉():
            nonlocal cash, 开着
            keep = []
            for p in 开着:
                if b[p[0]] == d and 平[p[0]]: cash += p[1] * P[p[0]][-1]
                else: keep.append(p)
            开着 = keep
        if o["先出后进"]: 平掉()
        for k in 当天.get(d, ()):
            if len(开着) >= 8: continue
            al = min(0.01 * prev / rf[k], 0.25 * prev, cash if o["现金限"] else 9e9)
            这笔R = al * rf[k] / (0.01 * prev)
            if cap is not None:
                已占实际 = sum(p[2] for p in 开着 if not p[3]); 已占名义 = sum(1.0 for p in 开着 if not p[3])
                挡 = {"混合": 已占实际 + 1.0 > cap + 1e-9, "名义": 已占名义 + 1.0 > cap + 1e-9,
                      "已超": 已占实际 >= cap - 1e-9, "实际": 已占实际 + 这笔R > cap + 1e-9}[o["拦法"]]
                if 挡: 拦 += 1; continue
            if al <= 0: continue
            cash -= al; 进了.append(k)
            if o["当天进出不占"] and b[k] == d and 平[k]: cash += al * P[k][-1]; continue
            开着.append([k, al, 这笔R, False])
        if not o["先出后进"] or not o["当天进出不占"]: 平掉()          # 占槽那种读法：当天进当天出的单子挡住当天后面的单子，收盘前再收掉
        v = cash
        for p in 开着:
            k = p[0]; m = P[k][d - a[k]]; v += p[1] * m
            可 = o["当天可保本"] or d > a[k]
            if o["保本粘住"]: p[3] = p[3] or (可 and m >= 1 + rf[k])
            else: p[3] = 可 and m >= 1 + rf[k]
        eq[d] = v; prev = v; 在场[d] = 1 - cash / v if v > 0 else 0
    return eq, 进了, 在场, 拦, rf


def 一组(nm, seg, o):
    t, a, b, 平, ret, P, rf0, dates = 读单子(nm, seg); n = len(dates); yrs = (dates[-1] - dates[0]).days / 365.25; rows = []
    for cap in CAPS:
        eq, 进, 在场, 拦, rf = 跑(t, a, b, 平, ret, P, rf0, n, cap, o)
        进 = np.array(进, int); 平进 = 进[平[进]] if len(进) else 进
        Rk = ret / rf if o["名义风险重算R"] else t.r_multiple_net.to_numpy(float)
        rows.append(dict(策略=nm, 段="2015-2021" if seg == "一" else "2005-2014", 总风险上限="不设" if cap is None else f"{cap:g}R",
                         每年赚=round((eq[-1] ** (1 / yrs) - 1) * 100, 2), 最深亏损=round((eq / np.maximum.accumulate(eq) - 1).min() * 100, 1),
                         笔数=len(平进), 每笔R_中位=round(float(np.median(Rk[平进])), 3) if len(平进) else None,
                         因上限没开=拦, 平均在场资金pct=round(float(在场.mean()) * 100, 1)))
    return rows


if __name__ == "__main__":
    want = sys.argv[1].split(",") if len(sys.argv) > 1 else list(读法)
    names = sorted({os.path.basename(f)[5:-4] for f in glob.glob(os.path.join(A, "流水_一_*.csv"))} - {"buy_and_hold"})
    for 名 in want:
        o = {**默认, **读法[名]}; f = os.path.join(OUT, f"重写_{名}{os.environ.get('TAG', '')}.csv")
        done = set(map(tuple, pd.read_csv(f)[["策略", "段"]].values)) if os.path.exists(f) else set()
        for seg in ("一", "二"):
            for nm in names:
                if (nm, "2015-2021" if seg == "一" else "2005-2014") in done: continue
                pd.DataFrame(一组(nm, seg, o)).to_csv(f, mode="a", header=not os.path.exists(f), index=False)
        print(名, "done", flush=True)
