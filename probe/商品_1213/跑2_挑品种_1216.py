"""《1264》预备-商品 · 跑 2：挑品种（动量 + 近远月价差 + 周线方向）
数据：国内 26 个品种逐合约拼主力（新浪，2019 起），两段 2019–2021 / 2022–2026-11。

每月第一个交易日，用前一天收盘以前的数排名：
  动量  = 过去 70 个交易日涨了多少（按真实合约价算每天涨跌再加起来，换月跳空不算）
  近远月 = (主力价 − 下一个合约价) / 下一个合约价，折成一年（正 = 近月贵 = 现货紧，Gemini 说做多有利）
  打分  = 两样在当月品种里各排名再相加。前 30% 只准做多，后 30% 只准做空。
周线方向：信号那天 150 日均线向上且价在上 = 涨；反之 = 跌（同跑 1）。

两种用法：
 一、给跑 1 的突破单加门槛：G0 不挑 / G1 只看动量 / G2 动量 + 近远月 / G3 = G2 再要周线方向一致 / G4 只要周线方向一致
 二、不要突破信号，纯按排名每月换仓（Koijen 等 2018 的做法）：前 30% 做多、后 30% 做空，每个品种按波动配权
     （过去 60 天波动越大配得越少），月中不动。成本：每次换仓按换手 × 每边 2 跳算；换月成本没扣（每月一次、每次约 2 跳，影响小）。
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 引擎_商品版_1213 as E

OUT = 'probe/商品_1213/out/'
SEGS = [('2019–2021', '2019-01-01', '2021-12-31'), ('2022–2026-11', '2022-01-01', '2026-11-30')]
VARS = sorted(os.listdir(f'{E.ROOT}国内期货_新浪'))


def load_all():
    cache = f'{OUT}主力_带远月_1216.pkl'
    if os.path.exists(cache):
        return pd.read_pickle(cache)
    D = {}
    for v in VARS:
        m, _ = E.build_main(v, start='2018-06-01')
        if m is None or len(m) < 300:
            continue
        d = E.prep(m)
        d['ret'] = d.close.diff() / d.px.shift()
        d['mom'] = d.ret.rolling(70).sum()
        d['carry'] = (d.px - d.far_close) / d.far_close * 12 / d.far_months
        d['vol'] = d.ret.rolling(60).std()
        D[v] = d
        print(v, len(d))
    pd.to_pickle(D, cache)
    return D


def monthly_sets(D):
    mom = pd.DataFrame({v: d.mom for v, d in D.items()})
    car = pd.DataFrame({v: d.carry for v, d in D.items()})
    days = mom.index
    reb = days[pd.Series(days.month, index=days).diff().fillna(1).ne(0).values]   # 每月第一个交易日
    out = {}
    for t in reb:
        k = days.get_loc(t)
        if k == 0:
            continue
        a, b = mom.iloc[k - 1], car.iloc[k - 1]
        ok = a.notna() & b.notna()
        if ok.sum() < 10:
            continue
        r_m = a[ok].rank(pct=True)
        r_c = b[ok].rank(pct=True)
        both = (r_m + r_c).rank(pct=True)
        out[t] = dict(G1=(set(r_m[r_m >= 0.7].index), set(r_m[r_m <= 0.3].index)),
                      G2=(set(both[both >= 0.7].index), set(both[both <= 0.3].index)),
                      C=(set(r_c[r_c >= 0.7].index), set(r_c[r_c <= 0.3].index)))
    return out


def active(sets, t):
    ks = [k for k in sets if k <= t]
    return sets[ks[-1]] if ks else None


def stats(t):
    s = E.summarize(t)
    if len(t):
        s.update(E.account(t))
    return s


def part1(D, sets):
    rows = []
    for mode in 'AB':
        for side in (1, -1):
            allt = []
            for v, d in D.items():
                t = E.trades(d, side, mode, 0.5, cost=lambda px, tk=E.TICK.get(v, (1, 10))[0]: 2 * tk + 1e-4 * abs(px))
                if len(t):
                    t['品种'] = v
                    allt.append(t)
            T = pd.concat(allt).reset_index(drop=True)
            def ok(r, g):
                a = active(sets, r.sig)
                if a is None:
                    return False
                return r.品种 in a[g][0 if side == 1 else 1]
            want = '涨' if side == 1 else '跌'
            gates = {'G0 不挑': pd.Series(True, index=T.index),
                     'G1 只看动量': T.apply(lambda r: ok(r, 'G1'), axis=1),
                     'G2 动量+近远月': T.apply(lambda r: ok(r, 'G2'), axis=1),
                     'G4 只要周线方向一致': T.regime.eq(want)}
            gates['G3 动量+近远月+周线'] = gates['G2 动量+近远月'] & gates['G4 只要周线方向一致']
            for g, mask in gates.items():
                for seg, a, b in SEGS:
                    x = T[mask & (T.fill >= a) & (T.fill <= b)]
                    rows.append(dict(出场=mode, 方向='多' if side == 1 else '空', 门槛=g, 段=seg, **stats(x)))
    return pd.DataFrame(rows)


def part2(D, sets):
    ret = pd.DataFrame({v: d.ret for v, d in D.items()}).fillna(0)
    vol = pd.DataFrame({v: d.vol for v, d in D.items()})
    reg = pd.DataFrame({v: d.regime for v, d in D.items()})
    px = pd.DataFrame({v: d.px for v, d in D.items()})
    tick = pd.Series({v: E.TICK.get(v, (1, 10))[0] for v in D})
    rows, curves = [], {}
    for name, key, filt in [('只看动量', 'G1', False), ('只看近远月', 'C', False), ('动量+近远月', 'G2', False),
                            ('动量+近远月+周线', 'G2', True)]:
        w = pd.DataFrame(0.0, index=ret.index, columns=ret.columns)
        reb = sorted(sets)
        for i, t in enumerate(reb):
            end = reb[i + 1] if i + 1 < len(reb) else ret.index[-1] + pd.Timedelta(days=1)
            k = ret.index.get_loc(t)
            lo, sh = sets[t][key]
            iv = 1 / vol.iloc[k - 1]
            if filt:
                rg = reg.iloc[k - 1]
                lo = {v for v in lo if rg.get(v) == '涨'}
                sh = {v for v in sh if rg.get(v) == '跌'}
            ww = pd.Series(0.0, index=ret.columns)
            if lo:
                ww[list(lo)] = iv[list(lo)] / iv[list(lo)].sum() * 0.5
            if sh:
                ww[list(sh)] = -iv[list(sh)] / iv[list(sh)].sum() * 0.5
            w.loc[(w.index >= t) & (w.index < end)] = ww.fillna(0).values
        turn = w.diff().abs()
        cost = (turn * (2 * tick / px)).sum(axis=1).fillna(0)
        pr = (w * ret).sum(axis=1) - cost
        # 统一按年化波动 10% 放大缩小，方便比（只用整段波动，只影响量级、不影响好坏排序）
        for seg, a, b in SEGS:
            x = pr[(pr.index >= a) & (pr.index <= b)]
            x = x * (0.10 / (x.std() * np.sqrt(252))) if x.std() > 0 else x
            eq = (1 + x).cumprod()
            yrs = len(x) / 252
            by = x.groupby(x.index.year).sum()
            rows.append(dict(做法=name, 段=seg, 每年=round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 1),
                             夏普=round(x.mean() / x.std() * np.sqrt(252), 2), 最深回撤=round((eq / eq.cummax() - 1).min() * 100, 1),
                             最差一年=f'{by.idxmin()} {by.min() * 100:.1f}%', 最好一年=f'{by.idxmax()} {by.max() * 100:.1f}%',
                             平均持有品种=round((w.loc[x.index] != 0).sum(axis=1).mean(), 1)))
        curves[name] = pr
    return pd.DataFrame(rows), pd.DataFrame(curves)


if __name__ == '__main__':
    D = load_all()
    sets = monthly_sets(D)
    r1 = part1(D, sets); r1.to_csv(f'{OUT}跑2_一_突破加门槛.csv', index=False, encoding='utf-8-sig')
    print(r1.to_string())
    r2, cv = part2(D, sets); r2.to_csv(f'{OUT}跑2_二_纯排名月度换仓.csv', index=False, encoding='utf-8-sig')
    cv.to_csv(f'{OUT}跑2_二_每日收益.csv', encoding='utf-8-sig')
    print(r2.to_string())
