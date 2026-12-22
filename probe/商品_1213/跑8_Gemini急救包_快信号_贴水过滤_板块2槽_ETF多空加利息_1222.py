"""《1270》跑 8 = Gemini《1268》建议的三步。
 一、拆多空：P2 默认档多空版，多头、空头各自每年赚亏（国内逐合约）。
 二、急救包（国内逐合约 26 品种，涨跌全用当天真实合约价算，换月价差不算 → 不存在复权问题）：
     回看期 A = (4,16)(8,32)(16,64)、B = (8,32)(16,64)(32,128)，阈值 0.4、缓冲 0.15（Gemini 快档的门槛）；
     空单过滤：近月比下一个合约贵、折成一年超过 5%（逆着它做空每天付展期费）就不做空；
     每个板块最多 2 个品种（按信号强弱留最强的 2 个）；全池、删金银各一张表。
 三、P6 补：21 只商品 ETF 2007–2018，多空版；空仓的钱按 3 个月美国国债利息算（FRED DTB3）。
仓位、缩到一年 10% 波动、成本同跑 6。
"""
import os, sys, io, urllib.request
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 引擎_商品版_1213 as E
from importlib import import_module
P4 = import_module('跑4_时间序列动量组合_1221'); P6 = import_module('跑6_P2_EWMAC趋势信号_带不带贵金属_1221')
OUT = 'probe/商品_1213/out/'
SEG = P4.SEG['逐合约']


def build(R, PX, tick, pairs, thr, buf, short, carry=None, carry_max=None, sec=None, per_sector=None):
    S = P6.ewmac_S(R, pairs)
    pos = P6.positions(S, thr, buf, short)
    if carry is not None and carry_max is not None:
        pos = pos.where(~((pos < 0) & (carry.reindex_like(pos) > carry_max)), 0)
    if per_sector:
        absS = S.abs().where(pos != 0)
        keep = pd.DataFrame(False, index=pos.index, columns=pos.columns)
        for g in sec.unique():
            cols = list(sec[sec == g].index)
            rk = absS[cols].rank(axis=1, ascending=False, method='first')
            keep[cols] = rk <= per_sector
        pos = pos.where(keep, 0)
    vol = R.rolling(60, min_periods=40).std() * np.sqrt(252)
    w = (pos * 0.40 / vol).replace([np.inf, -np.inf], np.nan).fillna(0)
    w = w.div(R.notna().sum(axis=1).replace(0, np.nan), axis=0).fillna(0).shift(1).fillna(0)
    raw = (w * R.fillna(0)).sum(axis=1)
    lev = (0.10 / (raw.rolling(60, min_periods=40).std().shift(1) * np.sqrt(252))).clip(upper=5).fillna(0)
    W = w.mul(lev, axis=0)
    cost_each = W.diff().abs() * (2 * tick / PX + 1e-4) if tick is not None else W.diff().abs() * 0.0005
    pnl = W * R.fillna(0) - cost_each.fillna(0)
    return pnl, W


def side_split(pnl, W):
    return pnl.where(W > 0, 0).sum(axis=1), pnl.where(W < 0, 0).sum(axis=1)


if __name__ == '__main__':
    rows = []
    D = pd.read_pickle(f'{OUT}主力_带远月_1216.pkl')
    R0 = pd.DataFrame({v: d.ret for v, d in D.items()}); PX0 = pd.DataFrame({v: d.px for v, d in D.items()})
    C0 = pd.DataFrame({v: d.carry for v, d in D.items()})
    tick0 = pd.Series({v: E.TICK[v][0] for v in R0.columns}); sec0 = pd.Series({v: E.SECTOR[v] for v in R0.columns})

    # 一、拆多空（默认档）
    pairs, thr, buf = P6.TIERS['默认档']
    for pool, drop in [('全部', []), ('删金银', ['AU', 'AG'])]:
        cols = [c for c in R0.columns if c not in drop]
        pnl, W = build(R0[cols], PX0[cols], tick0[cols], pairs, thr, buf, True)
        lo, sh = side_split(pnl, W)
        for name, x in [('默认档多空：多头那一半', lo), ('默认档多空：空头那一半', sh)]:
            rows += [dict(步='一 拆多空', 品种池=pool, **r) for r in P4.report(x, SEG, name)]

    # 二、急救包
    variants = []
    for gname, pairs in [('A 很快 (4,16)(8,32)(16,64)', [(4, 16), (8, 32), (16, 64)]),
                         ('B 快 (8,32)(16,64)(32,128)', [(8, 32), (16, 64), (32, 128)])]:
        variants += [(f'{gname} 只做多', dict(pairs=pairs, short=False)),
                     (f'{gname} 多空', dict(pairs=pairs, short=True)),
                     (f'{gname} 多空+贴水过滤', dict(pairs=pairs, short=True, carry_max=0.05)),
                     (f'{gname} 多空+贴水过滤+每板块2个', dict(pairs=pairs, short=True, carry_max=0.05, per_sector=2)),
                     (f'{gname} 只做多+每板块2个', dict(pairs=pairs, short=False, per_sector=2))]
    for pool, drop in [('全部', []), ('删金银', ['AU', 'AG'])]:
        cols = [c for c in R0.columns if c not in drop]
        R, PX, tk, sc, C = R0[cols], PX0[cols], tick0[cols], sec0[cols], C0[cols]
        bh = R.fillna(0).mean(axis=1)
        bh = bh * (0.10 / (bh.rolling(60, min_periods=40).std().shift(1) * np.sqrt(252))).clip(upper=5).fillna(0)
        rows += [dict(步='二 急救包', 品种池=pool, **r) for r in P4.report(bh, SEG, '对照：等权一直拿多')]
        for name, kw in variants:
            pnl, W = build(R, PX, tk, kw['pairs'], 0.40, 0.15, kw['short'], carry=C, carry_max=kw.get('carry_max'),
                           sec=sc, per_sector=kw.get('per_sector'))
            pr = pnl.sum(axis=1)
            rows += [dict(步='二 急救包', 品种池=pool, **r) for r in P4.report(pr, SEG, name)]
            if kw['short']:
                lo, sh = side_split(pnl, W)
                rows += [dict(步='二 急救包', 品种池=pool, **r) for r in P4.report(sh, SEG, name + '：空头那一半')]
            print(pool, name, flush=True)

    # 三、ETF 多空 + 国债利息
    txt = urllib.request.urlopen('https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3', timeout=30).read().decode()
    tb = pd.read_csv(io.StringIO(txt)); tb.columns = ['date', 'r']; tb['date'] = pd.to_datetime(tb.date)
    tb = pd.to_numeric(tb.set_index('date').r, errors='coerce').ffill() / 100 / 252
    Re, PXe, _, _ = P4.returns_futures('ETF')
    segs = [('2007–2012', '2007-01-01', '2012-12-31'), ('2013–2018', '2013-01-01', '2018-12-31')]
    pairs, thr, buf = P6.TIERS['默认档']
    rf = tb.reindex(Re.index).ffill().fillna(0)
    bh = Re.fillna(0).mean(axis=1)
    bh = bh * (0.10 / (bh.rolling(60, min_periods=40).std().shift(1) * np.sqrt(252))).clip(upper=5).fillna(0)
    rows += [dict(步='三 ETF', 品种池='21 只', **r) for r in P4.report(bh, segs, '对照：等权一直拿多')]
    for short in (False, True):
        pnl, W = build(Re, PXe, None, pairs, thr, buf, short)
        idle = (1 - W.abs().sum(axis=1)).clip(lower=0)              # 没用到的钱放国债
        pr = pnl.sum(axis=1) + idle * rf
        nm = '默认档 ' + ('多空' if short else '只做多') + ' + 空仓吃国债利息'
        rows += [dict(步='三 ETF', 品种池='21 只', **r) for r in P4.report(pr, segs, nm)]
    T = pd.DataFrame(rows)
    T.to_csv(f'{OUT}跑8_急救包.csv', index=False, encoding='utf-8-sig')
    pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 60)
    print(T.drop(columns=['逐年']).to_string())
