# 1321：试《1320》待拍板——「币（BTC、ETH）比美股先走一步」，Lin 12-23：多半是阶段性的
# 先问了 Gemini 怎么定义（要点见《1321》第二节），照它的定义和我们的定义各测一次。
# 数据：现货 QQQ 1 小时线 2016-2021（含盘前盘后，按美东时间切；2022 以后不读）、Coinbase BTC/ETH 15 分钟线；
#       2026 年另用币安美股永续 QQQ、TQQQ 1 小时线（4~12 月）对一次。单进程 pandas。
import pandas as pd, numpy as np, os, glob, pyarrow.parquet as pq
OUT = '手册/1321-输出/'; os.makedirs(OUT, exist_ok=True)
H = 'market_ext_1105/小时线_1119/全量_2015_2025/'
CB = 'market_ext_1105/币_15分钟线和资金费_1122/现货15分钟_Coinbase/'
ET = 'America/New_York'

def load_qqq():
    fs = [f for f in sorted(glob.glob(H + '*.parquet')) if os.path.basename(f)[:4] in ('2016','2017','2018','2019','2020','2021')]
    d = pd.concat([pq.read_table(f, filters=[('symbol', '=', 'QQQ')]).to_pandas() for f in fs])
    d = d[d.session == 'regular'].copy()
    d['et'] = d.time_utc.dt.tz_convert(ET); d['day'] = d.et.dt.date
    return d.sort_values('time_utc')

def load_coin(sym, years):
    fs = [CB + f'{sym}_{y}.parquet' for y in years if os.path.exists(CB + f'{sym}_{y}.parquet')]
    c = pd.concat([pq.read_table(f).to_pandas() for f in fs]).sort_values('time_utc')
    s = pd.Series(c.close.values, index=c.time_utc + pd.Timedelta(minutes=15))  # 这根收盘 = 这根结束时刻的价
    return s[~s.index.duplicated()]

def px(s, t):  # t 时刻（或之前最近）的价
    i = s.index.searchsorted(t, side='right') - 1
    return s.iloc[i] if i >= 0 else np.nan

def us_days(q):
    rows = []
    for day, g in q.groupby('day'):
        g = g.sort_values('time_utc')
        rows.append(dict(day=pd.Timestamp(day), t_open=g.time_utc.iloc[0], o=g.open_adj.iloc[0],
                         c1=g.close_adj.iloc[0], t_c1=g.time_utc.iloc[0] + pd.Timedelta(hours=1),
                         c=g.close_adj.iloc[-1], t_close=g.time_utc.iloc[-1] + pd.Timedelta(minutes=30),
                         t_lasthr=g.time_utc.iloc[-1] - pd.Timedelta(minutes=30), c_pre_last=g.close_adj.iloc[-2] if len(g) > 1 else np.nan))
    d = pd.DataFrame(rows).sort_values('day').reset_index(drop=True)
    d['pc'] = d.c.shift(1); d['t_pc'] = d.t_close.shift(1)
    d['gap'] = d.o / d.pc - 1; d['h1'] = d.c1 / d.o - 1; d['intra'] = d.c / d.o - 1; d['rest'] = d.c / d.c1 - 1
    d['lasthr'] = d.c / d.c_pre_last - 1
    # 节假日：前后一天是休市（工作日跳了一天以上）；圣诞到元旦这一段
    gapdays = d.day.diff().dt.days; wd = d.day.dt.weekday
    after = ((gapdays > 1) & ~((wd == 0) & (gapdays == 3)))
    before = after.shift(-1, fill_value=False)
    d['holiday_adj'] = after | before
    md = d.day.dt.month * 100 + d.day.dt.day
    d['xmas'] = (md >= 1215) | (md <= 105)
    d['monday'] = wd == 0
    return d.dropna(subset=['pc']).reset_index(drop=True)

def add_coin(d, s, tag):
    d[f'{tag}_G'] = [px(s, b) / px(s, a) - 1 for a, b in zip(d.t_pc, d.t_open)]                      # Gemini：前一天收盘 → 今天开盘
    d[f'{tag}_G4'] = [px(s, b) / px(s, b - pd.Timedelta(hours=4)) - 1 for b in d.t_open]            # Gemini：开盘前 4 小时
    d[f'{tag}_L'] = [px(s, t + pd.Timedelta(hours=12)) / px(s, t) - 1 for t in d.day.dt.tz_localize('UTC')]  # 我们：北京时间 08:00→20:00（UTC 0~12 点）
    d[f'{tag}_intra'] = [px(s, b) / px(s, a) - 1 for a, b in zip(d.t_open, d.t_close)]               # 同一段美股盘中，算相关、分阶段用
    d[f'{tag}_after'] = [px(s, a + pd.Timedelta(hours=4)) / px(s, a) - 1 for a in d.t_close]         # 反着看：美股收盘后 4 小时
    return d

def hit(sig, tgt):
    m = sig.notna() & tgt.notna() & (sig != 0) & (tgt != 0)
    s, t = np.sign(sig[m]), np.sign(tgt[m]); n = int(m.sum())
    if n == 0: return dict(n=0)
    h = (s == t).mean(); pu, ps = (t > 0).mean(), (s > 0).mean()
    base = pu * ps + (1 - pu) * (1 - ps)          # 两边不相干时该有的同向率
    z = (h - base) / np.sqrt(base * (1 - base) / n)
    return dict(n=n, 同向率=round(h * 100, 1), 不相干该有=round(base * 100, 1), 多出=round((h - base) * 100, 1), z=round(z, 2),
                相关=round(np.corrcoef(sig[m], tgt[m])[0, 1], 3))

def ols_t(y, X):  # 返回最后一个自变量的系数和 t
    m = np.isfinite(y) & np.isfinite(X).all(1); y, X = y[m], X[m]
    X = np.column_stack([np.ones(len(y)), X]); b, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ b; s2 = e @ e / (len(y) - X.shape[1]); cov = s2 * np.linalg.inv(X.T @ X)
    # 稳健一点：用 HC1
    XtXi = np.linalg.inv(X.T @ X); meat = (X * e[:, None] ** 2).T @ X
    covr = XtXi @ meat @ XtXi * len(y) / (len(y) - X.shape[1])
    return b[-1], b[-1] / np.sqrt(covr[-1, -1]), len(y)

def ccf(q, s, ks=range(-3, 4)):
    # 美股盘中每个整点小时（09:30~15:30 的 6 根整根）对 BTC 往前或往后错开 k 小时的那一小时；k>0 = 币在前
    full = q[q.et.dt.minute == 30].copy(); full = full[full.et.dt.hour < 15]
    full = full[full.close_adj.notna()]
    r = (full.close_adj / full.open_adj - 1).values; t0 = full.time_utc.values
    out = {}
    for k in ks:
        a = pd.to_datetime(t0, utc=True) - pd.Timedelta(hours=k)
        b = a + pd.Timedelta(hours=1)
        rb = np.array([px(s, y) / px(s, x) - 1 for x, y in zip(a, b)])
        m = np.isfinite(rb); out[k] = round(np.corrcoef(rb[m], r[m])[0, 1], 3)
    return out

def main():
    q = load_qqq(); d = us_days(q)
    btc = load_coin('BTC', range(2015, 2022)); eth = load_coin('ETH', range(2016, 2022))
    d = add_coin(d, btc, 'BTC'); d = add_coin(d, eth, 'ETH')
    d = d[d.day >= '2016-06-01'].reset_index(drop=True)      # ETH 2016-05 才有
    # 阶段：过去 60 个交易日盘中同一段的相关（用到昨天为止）
    d['rho60'] = d.BTC_intra.rolling(60).corr(d.intra).shift(1)
    d['regime'] = pd.cut(d.rho60, [-1, 0.2, 0.5, 1], labels=['低（<0.2）', '中（0.2~0.5）', '高（>0.5）'])
    thr = d.BTC_G.abs().rolling(250, min_periods=120).quantile(0.8).shift(1)
    d['bigmove'] = d.BTC_G.abs() > thr
    d.to_csv(OUT + '每天.csv', index=False)

    rows = []
    def add(name, mask, sig, tgt):
        r = hit(d.loc[mask, sig], d.loc[mask, tgt]); r.update(分组=name, 信号=sig, 目标=tgt); rows.append(r)
    allm = pd.Series(True, index=d.index)
    for sig in ['BTC_G', 'BTC_G4', 'BTC_L', 'ETH_G', 'ETH_L']:
        for tgt in ['gap', 'h1', 'intra', 'rest']:
            add('全部', allm, sig, tgt)
    for tgt in ['h1', 'intra']:
        add('全部', allm, 'gap', tgt)                       # 对照：美股自己的隔夜（开盘跳空）
    d['prev_intra'] = d.intra.shift(1)
    for tgt in ['h1', 'intra']:
        add('全部', allm, 'prev_intra', tgt)                # 对照：美股自己前一天盘中
    add('全部', allm, 'lasthr', 'BTC_after')                 # 反着：美股最后一小时 → 收盘后 4 小时币
    add('全部', allm, 'intra', 'BTC_after')                  # 反着：美股盘中 → 收盘后 4 小时币
    for sig in ['BTC_G', 'BTC_L']:
        for tgt in ['gap', 'h1', 'intra']:
            for g in d.regime.cat.categories:
                add('阶段 ' + g, d.regime == g, sig, tgt)
            add('大波动日（BTC 隔夜涨跌在过去一年前 20%）', d.bigmove, sig, tgt)
            add('周一（含周末）', d.monday, sig, tgt)
            add('周二到周五', ~d.monday, sig, tgt)
            add('节假日前后一天', d.holiday_adj, sig, tgt)
            add('12-15 到 01-05', d.xmas, sig, tgt)
            for y in range(2016, 2022):
                for hh, (m1, m2) in enumerate([(1, 6), (7, 12)]):
                    mk = (d.day.dt.year == y) & d.day.dt.month.between(m1, m2)
                    add(f'{y}{"上" if hh == 0 else "下"}半年', mk, sig, tgt)
    res = pd.DataFrame(rows)[['分组', '信号', '目标', 'n', '同向率', '不相干该有', '多出', 'z', '相关']]
    res.to_csv(OUT + '同向率.csv', index=False)

    # 回归：美股盘中 = a + b1*开盘跳空 + b2*币隔夜（Gemini 说要拿美股自己的隔夜当控制）
    reg = []
    for tgt in ['h1', 'intra', 'rest']:
        for sig in ['BTC_G', 'BTC_L', 'ETH_G']:
            for name, mk in [('全部', allm), ('高相关阶段', d.regime == '高（>0.5）'), ('大波动日', d.bigmove)]:
                sub = d[mk]
                b, t, n = ols_t(sub[tgt].values, sub[['gap', sig]].values)
                reg.append(dict(目标=tgt, 信号=sig, 分组=name, n=n, 币的系数=round(b, 4), t=round(t, 2)))
    pd.DataFrame(reg).to_csv(OUT + '回归.csv', index=False)

    # 小时级错开相关（k>0 币在前；k<0 美股在前），全部和按年
    cc = []
    for y in [None] + list(range(2016, 2022)):
        qq = q if y is None else q[q.et.dt.year == y]
        c = ccf(qq[qq.et >= pd.Timestamp('2016-06-01', tz=ET)], btc); c['年'] = '全部' if y is None else y; cc.append(c)
    pd.DataFrame(cc).to_csv(OUT + '小时错开相关.csv', index=False)
    print(res.head(30).to_string()); print(pd.DataFrame(reg).to_string()); print(pd.DataFrame(cc).to_string())

if __name__ == '__main__':
    main()
