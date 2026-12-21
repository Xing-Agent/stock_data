"""《1267》跑 5 = Gemini 次序表 P1（《1266》）：「做多只挑动量前 30%」排雷。
国内 26 品种逐合约，两段 2019–2021 / 2022–2026-11；出场 A（我们默认），也报 B。
 ① 撮合：一字板那天买不进、卖不出（引擎 lock=True）；开盘跳空过止损按开盘价（原本就有）。
 ② 删贵金属（AU、AG）：品种池和单子都不要它们，重排名、重跑。
 ③ 参数周边：回看 45 / 70 / 100 天 × 前 20% / 30% / 45%。
 ④ 日历随机：每笔真单子，换成同一段日子（信号日前后 5 个交易日内）别的品种的突破单，重复 2000 次，看真单子排第几。
通过标准（Gemini 给的）：删贵金属后第二段每笔 > +0.25R；相邻档位差不超过 25%；日历随机 ≥ 80 分位。
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 引擎_商品版_1213 as E

OUT = 'probe/商品_1213/out/'
SEGS = [('2019–2021', '2019-01-01', '2021-12-31'), ('2022–2026-11', '2022-01-01', '2026-11-30')]
D0 = pd.read_pickle(f'{OUT}主力_带远月_1216.pkl')


def all_trades(D, mode, side=1):
    T = []
    for v, d in D.items():
        t = E.trades(d, side, mode, 0.5, cost=lambda px, tk=E.TICK.get(v, (1, 10))[0]: 2 * tk + 1e-4 * abs(px), lock=True)
        if len(t):
            t['品种'] = v; T.append(t)
    return pd.concat(T).reset_index(drop=True)


def gate(D, T, look, top):
    mom = pd.DataFrame({v: d.ret.rolling(look).sum() for v, d in D.items()})
    days = mom.index
    reb = days[pd.Series(days.month, index=days).diff().fillna(1).ne(0).values]
    sets, keys = {}, []
    for t in reb:
        k = days.get_loc(t)
        if k == 0: continue
        a = mom.iloc[k - 1].dropna()
        if len(a) < 8: continue
        r = a.rank(pct=True); sets[t] = set(r[r > 1 - top].index); keys.append(t)
    keys = np.array(keys, dtype='datetime64[ns]')
    def ok(v, t):
        i = np.searchsorted(keys, np.datetime64(t), side='right') - 1
        return i >= 0 and v in sets[pd.Timestamp(keys[i])]
    return pd.Series([ok(v, t) for v, t in zip(T.品种, T.sig)], index=T.index)


def cal_random(T, mask, seg, rng, n=2000, win=5):
    """日历随机：每笔真单子换成信号日 ±win 个交易日内、别的品种的单子。"""
    a, b = seg
    real = T[mask & (T.fill >= a) & (T.fill <= b)]
    pool = T[(T.fill >= a) & (T.fill <= b)].sort_values('sig').reset_index(drop=True)
    sig = pool.sig.values.astype('datetime64[D]')
    cands = []
    for r in real.itertuples():
        t = np.datetime64(r.sig, 'D')
        lo, hi = np.searchsorted(sig, t - np.timedelta64(win * 7 // 5, 'D')), np.searchsorted(sig, t + np.timedelta64(win * 7 // 5, 'D'), side='right')
        idx = [i for i in range(lo, hi) if pool.品种.iat[i] != r.品种]
        cands.append(np.array(idx) if idx else np.arange(len(pool)))
    R = pool.R_mult.values
    sims = np.array([np.mean([R[rng.choice(c)] for c in cands]) for _ in range(n)])
    return round(float((sims < real.R_mult.mean()).mean() * 100), 1), round(float(sims.mean()), 3)


if __name__ == '__main__':
    rng = np.random.default_rng(1221)
    rows = []
    for pool_name, D in [('全部 26 个', D0), ('删贵金属（24 个）', {v: d for v, d in D0.items() if v not in ('AU', 'AG')})]:
        for mode in 'AB':
            T = all_trades(D, mode)
            for look in (45, 70, 100):
                for top in (0.20, 0.30, 0.45):
                    m = gate(D, T, look, top)
                    for seg, a, b in SEGS:
                        x = T[m & (T.fill >= a) & (T.fill <= b)]
                        base = T[(T.fill >= a) & (T.fill <= b)]
                        s = E.summarize(x)
                        row = dict(品种池=pool_name, 出场=mode, 回看=look, 前百分之=int(top * 100), 段=seg,
                                   不挑每笔R=round(base.R_mult.mean(), 3), **s)
                        # 去掉最赚的 3 笔还剩多少
                        row['去掉最赚3笔每笔R'] = round(x.R_mult.sort_values().iloc[:-3].mean(), 3) if len(x) > 5 else None
                        if look == 70 and top == 0.30:
                            row['日历随机分位'], row['随机平均R'] = cal_random(T, m, (a, b), rng)
                            row.update(E.account(x))
                        rows.append(row)
                        print(pool_name, mode, look, top, seg, s.get('笔数'), s.get('每笔R'), row.get('日历随机分位'))
    R = pd.DataFrame(rows)
    R.to_csv(f'{OUT}跑5_P1排雷.csv', index=False, encoding='utf-8-sig')
