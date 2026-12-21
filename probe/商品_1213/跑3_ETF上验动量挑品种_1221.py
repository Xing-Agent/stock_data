"""《1266》跑 3：把「做多只挑过去 70 天涨得最多的前三成」放到 21 只商品 ETF 上验（2006–2014 含 2008 大熊 / 2015–2021）。
IAU 和 GLD 几乎一样、PDBC 2014 才有，照样放进排名（同涨同跌只会让挑法更难，不会更好看）。
其余同跑 1：20 天箱体突破挂回踩、0.5 ATR 止损、出场 A / B；随机抽同样笔数 2000 次对照。"""
import os, sys, glob
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 引擎_商品版_1213 as E
SEGS = [('2006–2014', '2006-01-01', '2014-12-31'), ('2015–2021', '2015-01-01', '2021-12-31')]
D = {}
for f in sorted(glob.glob(f'{E.ROOT}ETF_Polygon/*.json.gz')):
    t = os.path.basename(f).split('.')[0]
    d = E.prep(E.load_etf(t)); d['mom'] = d.close.pct_change(70); D[t] = d
mom = pd.DataFrame({t: d.mom for t, d in D.items()})
days = mom.index
reb = days[pd.Series(days.month, index=days).diff().fillna(1).ne(0).values]
sets = {}
for t in reb:
    k = days.get_loc(t)
    if k == 0: continue
    a = mom.iloc[k - 1].dropna()
    if len(a) < 8: continue
    r = a.rank(pct=True); sets[t] = set(r[r >= 0.7].index)
keys = sorted(sets)
def act(t):
    i = np.searchsorted(keys, t, side='right') - 1
    return sets[keys[i]] if i >= 0 else set()
rng = np.random.default_rng(11); rows = []
for mode in 'AB':
    T = []
    for tk, d in D.items():
        x = E.trades(d, 1, mode, 0.5)
        if len(x): x['品种'] = tk; T.append(x)
    T = pd.concat(T).reset_index(drop=True)
    m = pd.Series([r.品种 in act(r.sig) for r in T.itertuples()], index=T.index)
    for seg, a, b in SEGS:
        s = (T.fill >= a) & (T.fill <= b)
        for g, mask in [('不挑', s), ('只挑动量前三成', s & m)]:
            x = T[mask]
            rk = None
            if g != '不挑':
                sims = [T[s].R_mult.sample(len(x), random_state=int(q)).mean() for q in rng.integers(0, 1e9, 2000)]
                rk = round((np.array(sims) < x.R_mult.mean()).mean() * 100, 1)
            yr = x.groupby(x.fill.dt.year).R_mult.agg(['count', 'mean']).round(2)
            rows.append(dict(出场=mode, 段=seg, 门槛=g, **E.summarize(x), **E.account(x), 随机分位=rk))
            if g != '不挑' and seg == '2006–2014':
                print(mode, '逐年（挑过的）', yr.to_dict('index'))
R = pd.DataFrame(rows); R.to_csv('probe/商品_1213/out/跑3_ETF动量挑品种.csv', index=False, encoding='utf-8-sig')
print(R.to_string())
