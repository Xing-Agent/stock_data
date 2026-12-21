"""《1266》跑 4：时间序列动量组合（每个品种只看自己过去涨没涨，多空都做，按波动配仓）
默认值等 Gemini（《1266》）给了再填进 CFG；先用 MOP 2012 原著（12 个月涨跌、每个品种目标波动 40%、每月调）当第一档。

一个品种的仓位 = 信号 × (目标波动 / 这个品种过去 vol_win 天的年化波动)
  信号：'sign' = 过去 L 天涨就 +1、跌就 −1；多个回看期就平均；'scaled' = 过去 L 天收益 / 波动，截在 ±1（看强弱）
组合：所有品种等权相加后，整体再缩放到目标年化波动（只用过去 60 天组合波动，下单那一刻知道的）；板块上限：同一板块仓位绝对值合计不超过 sector_cap（占总仓位）。
调仓：每 reb 个交易日；成本按换手 × 每边 2 跳 + 万一。只用前一天收盘以前的数定仓、当天起生效。
数据：国内逐合约拼主力（2019–2026-11，两段）、新浪连续对照（2006–2024，两段；换月跳空没扣）、商品 ETF（2006–2021，两段，只能做多 → long_only）。
"""
import os, sys, glob
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 引擎_商品版_1213 as E

OUT = 'probe/商品_1213/out/'


def returns_futures(kind):
    R, PX, TK, SEC = {}, {}, {}, {}
    if kind == '逐合约':
        D = pd.read_pickle(f'{OUT}主力_带远月_1216.pkl')
        for v, d in D.items():
            R[v] = d.ret; PX[v] = d.px
    elif kind == '连续':
        for v in sorted(os.listdir(f'{E.ROOT}国内期货_新浪')):
            try:
                d = E.load_cont(v)
            except Exception:
                continue
            r = d.close.pct_change()
            r[(r.abs() > 0.15)] = 0.0     # 换月跳空粗略剔掉（单日超 15% 当成换月缺口），只作对照
            R[v] = r; PX[v] = d.close
    else:
        for f in sorted(glob.glob(f'{E.ROOT}ETF_Polygon/*.json.gz')):
            t = os.path.basename(f).split('.')[0]
            d = E.load_etf(t); R[t] = d.close.pct_change(); PX[t] = d.close
    R = pd.DataFrame(R); PX = pd.DataFrame(PX)
    tick = pd.Series({v: E.TICK.get(v, (0.01, 1))[0] for v in R.columns})
    sec = pd.Series({v: E.SECTOR.get(v, 'ETF') for v in R.columns})
    return R, PX, tick, sec


def run(R, PX, tick, sec, look=(252,), sig='sign', inst_vol=0.40, port_vol=0.10, vol_win=60, reb=21,
        sector_cap=1.0, long_only=False, etf_cost=False):
    vol = R.rolling(vol_win, min_periods=40).std() * np.sqrt(252)
    s = 0
    for L in look:
        cum = np.log1p(R.fillna(0)).rolling(L, min_periods=int(L * 0.8)).sum()
        if sig == 'sign':
            s = s + np.sign(cum)
        else:
            s = s + (cum / (vol * np.sqrt(L / 252))).clip(-1, 1)
    s = s / len(look)
    if long_only:
        s = s.clip(lower=0)
    w = (s * inst_vol / vol).replace([np.inf, -np.inf], np.nan)
    n = w.notna().sum(axis=1).replace(0, np.nan)
    w = w.div(n, axis=0).fillna(0)
    # 板块上限
    if sector_cap < 1.0:
        gross = w.abs().sum(axis=1).replace(0, np.nan)
        for g in sec.unique():
            cols = sec[sec == g].index
            share = w[cols].abs().sum(axis=1) / gross
            f = (sector_cap / share).clip(upper=1).fillna(1)
            w[cols] = w[cols].mul(f, axis=0)
    # 只在调仓日换，前一天收盘定、当天生效
    mask = np.zeros(len(w), bool); mask[::reb] = True
    w = w.where(pd.Series(mask, index=w.index), np.nan).ffill().shift(1).fillna(0)
    raw = (w * R.fillna(0)).sum(axis=1)
    pv = raw.rolling(60, min_periods=40).std().shift(1) * np.sqrt(252)
    lev = (port_vol / pv).clip(upper=5).fillna(0)
    lev = lev.where(pd.Series(mask, index=lev.index)).ffill().fillna(0)
    W = w.mul(lev, axis=0)
    if etf_cost:
        cost = (W.diff().abs() * 0.0005).sum(axis=1)
    else:
        cost = (W.diff().abs() * (2 * tick / PX + 1e-4)).sum(axis=1)
    return (W * R.fillna(0)).sum(axis=1) - cost.fillna(0), W


def report(pr, segs, name):
    rows = []
    for seg, a, b in segs:
        x = pr[(pr.index >= a) & (pr.index <= b)]
        x = x[x.ne(0).cumsum() > 0]
        if len(x) < 100:
            continue
        eq = (1 + x).cumprod(); yrs = len(x) / 252
        by = x.groupby(x.index.year).sum()
        rows.append(dict(做法=name, 段=seg, 每年=round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 1),
                         夏普=round(x.mean() / x.std() * np.sqrt(252), 2) if x.std() > 0 else None,
                         最深回撤=round((eq / eq.cummax() - 1).min() * 100, 1),
                         逐年='  '.join(f'{y}:{v * 100:+.0f}%' for y, v in by.items())))
    return rows


SEG = {'逐合约': [('2019–2021', '2019-01-01', '2021-12-31'), ('2022–2026-11', '2022-01-01', '2026-11-30')],
       '连续': [('2006–2014', '2006-01-01', '2014-12-31'), ('2015–2024', '2015-01-01', '2024-12-31')],
       'ETF': [('2006–2014', '2006-01-01', '2014-12-31'), ('2015–2021', '2015-01-01', '2021-12-31')]}

# 第一档：MOP 2012 原著。Gemini 给了默认值后在这里加行。
CFG = [('原著：12 个月涨跌，每月调', dict(look=(252,), sig='sign', reb=21)),
       ('三个回看期平均（1/3/12 月），看强弱，每周调', dict(look=(21, 63, 252), sig='scaled', reb=5))]

if __name__ == '__main__':
    rows = []
    for kind in ['逐合约', '连续', 'ETF']:
        R, PX, tick, sec = returns_futures(kind)
        for name, kw in CFG:
            pr, _ = run(R, PX, tick, sec, long_only=(kind == 'ETF'), etf_cost=(kind == 'ETF'), **kw)
            rows += [dict(数据=kind, **r) for r in report(pr, SEG[kind], name)]
    T = pd.DataFrame(rows)
    T.to_csv(f'{OUT}跑4_时间序列动量.csv', index=False, encoding='utf-8-sig')
    pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 120)
    print(T.to_string())
