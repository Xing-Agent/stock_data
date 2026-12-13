"""《1261》第 4 步 · 跑 1：美股默认做法原样搬（A）对 Gemini 纯跟踪止损（B）
ETF：2006–2014 / 2015–2021（封存规矩），只做多。
国内期货：2006–2014 / 2015–2024，多、空分开，止损 0.5 / 1 / 1.5 / 2 倍 ATR。
每格：笔数、每笔 R、胜率、利润因子、最差一笔、按行情三组、随机分位；账户：每年、最深回撤、最差一年。
跑法：python3 probe/商品_1213/跑1_原样搬和Gemini出场_1213.py [--quick]
"""
import os, sys, glob, json
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 引擎_商品版_1213 as E

OUT = 'probe/商品_1213/out/'
QUICK = '--quick' in sys.argv
NR = 30 if QUICK else 200
SEG_ETF = [('2006–2014', '2006-01-01', '2014-12-31'), ('2015–2021', '2015-01-01', '2021-12-31')]
# 新浪逐合约只有 2019-03 以后到期的，逐合约拼主力只能从 2018 年中起；2006 起的两段改用新浪连续当对照
SEG_FUT = [('2019–2021', '2019-01-01', '2021-12-31'), ('2022–2026-11', '2022-01-01', '2026-11-30')]
SEG_CONT = [('2006–2014', '2006-01-01', '2014-12-31'), ('2015–2024', '2015-01-01', '2024-12-31')]


def cut(t, a, b):
    return t[(t.fill >= a) & (t.fill <= b)] if len(t) else t


def row(name, seg, side, mode, k, t, rank):
    s = E.summarize(t)
    g = t.groupby('regime').R_mult.agg(['count', 'mean']) if len(t) else pd.DataFrame()
    reg = {f'{r}': f'{int(g.loc[r, "count"])}笔 {g.loc[r, "mean"]:+.2f}R' if r in g.index else '0笔' for r in ['涨', '跌', '横盘']}
    return dict(品种=name, 段=seg, 方向='多' if side == 1 else '空', 出场=mode, 止损ATR=k, **s, **reg, 随机分位=rank)


def main():
    os.makedirs(OUT, exist_ok=True)
    rows, acct, allt = [], [], []
    # ---- ETF ----
    for f in sorted(glob.glob(f'{E.ROOT}ETF_Polygon/*.json.gz')):
        tk = os.path.basename(f).split('.')[0]
        d = E.prep(E.load_etf(tk))
        for mode in 'AB':
            t = E.trades(d, 1, mode, 0.5)
            t['品种'] = tk; t['出场'] = mode; t['类'] = 'ETF'
            allt.append(t)
            for seg, a, b in SEG_ETF:
                tt = cut(t, a, b)
                rk = E.random_rank(d[(d.index >= a) & (d.index <= b)], tt, 1, mode, 0.5, None, NR) if len(tt) >= 5 else None
                rows.append(row(tk, seg, 1, mode, 0.5, tt, rk))
    # ---- 国内期货 ----
    for v in sorted(os.listdir(f'{E.ROOT}国内期货_新浪')) if os.path.isdir(f'{E.ROOT}国内期货_新浪') else []:
        m, rolls = E.build_main(v, start='2018-06-01')
        if m is None or len(m) < 300:
            continue
        pd.DataFrame(rolls).to_csv(f'{OUT}换月记录_{v}.csv', index=False, encoding='utf-8-sig')
        d = E.prep(m)
        tick = E.TICK.get(v, (1, 10))[0]
        cost = lambda px, tick=tick: 2 * tick + 1e-4 * px          # 每边：2 跳 + 万一（价格单位）
        cost_frac = lambda px, tick=tick: (2 * tick + 1e-4 * abs(px))
        for side in (1, -1):
            for mode in 'AB':
                for k in ([0.5] if QUICK else [0.5, 1.0, 1.5, 2.0]):
                    t = E.trades(d, side, mode, k, cost=lambda px: cost_frac(px))
                    t['品种'] = v; t['出场'] = mode; t['类'] = '期货'; t['止损ATR'] = k
                    if k in (0.5, 1.0):
                        allt.append(t)
                    for seg, a, b in SEG_FUT:
                        tt = cut(t, a, b)
                        rk = E.random_rank(d[(d.index >= a) & (d.index <= b)], tt, side, mode, k, lambda px: cost_frac(px), NR) \
                            if len(tt) >= 5 and k in (0.5, 1.0) else None
                        rows.append(row(v, seg, side, mode, k, tt, rk))
    # ---- 国内期货：新浪连续（对照，2006 起）----
    for v in sorted(os.listdir(f'{E.ROOT}国内期货_新浪')) if os.path.isdir(f'{E.ROOT}国内期货_新浪') else []:
        try:
            d = E.prep(E.load_cont(v))
        except Exception:
            continue
        tick = E.TICK.get(v, (1, 10))[0]
        cf = lambda px, tick=tick: (2 * tick + 1e-4 * abs(px))
        for side in (1, -1):
            for mode in 'AB':
                for k in (0.5, 1.0):
                    t = E.trades(d, side, mode, k, cost=cf)
                    t['品种'] = v; t['出场'] = mode; t['类'] = '连续对照'; t['止损ATR'] = k
                    allt.append(t)
                    for seg, a, b in SEG_CONT:
                        tt = cut(t, a, b)
                        rows.append(row(v + '连续', seg, side, mode, k, tt, None))
    R = pd.DataFrame(rows)
    R.to_csv(f'{OUT}跑1_逐品种.csv', index=False, encoding='utf-8-sig')
    T = pd.concat(allt) if allt else pd.DataFrame()
    T.to_csv(f'{OUT}跑1_逐笔.csv', index=False, encoding='utf-8-sig')
    # 合起来：每类 × 出场 × 方向 × 段
    for cls, segs in [('ETF', SEG_ETF), ('期货', SEG_FUT), ('连续对照', SEG_CONT)]:
        for mode in 'AB':
            for side in (1, -1):
                for k in ([0.5] if cls == 'ETF' else [0.5, 1.0]):
                    x = T[(T.get('类') == cls) & (T.出场 == mode) & (T.side == side)] if len(T) else T
                    if cls != 'ETF' and len(x):
                        x = x[x.止损ATR == k]
                    for seg, a, b in segs:
                        xx = cut(x, a, b)
                        if len(xx) == 0:
                            continue
                        acct.append(dict(类=cls, 出场=mode, 方向='多' if side == 1 else '空', 止损ATR=k, 段=seg,
                                         **E.summarize(xx), **E.account(xx)))
    pd.DataFrame(acct).to_csv(f'{OUT}跑1_合起来.csv', index=False, encoding='utf-8-sig')
    print(pd.DataFrame(acct).to_string())


if __name__ == '__main__':
    main()
