# 1330：试《1328》待拍板——大周期在跌时，1 小时反弹只到布林中轨就回头（没扫前高），后面是不是比「先扫前高再收回」跌得更多
# 照 Lin 的前提 / 照 Gemini 的定义 / 去掉一条 / 最宽 / 随便哪天 对照。
# 数据：币安美股永续 TQQQ、SOXL、QQQ 1 小时线（2026）；现货 TQQQ、SOXL、QQQ 2016-2021 常规时段 5 分钟线拼成 1 小时线；
#       Coinbase BTC、ETH 15 分钟线拼成 1 小时线（2017-2026）。单进程 pandas。
import pandas as pd, numpy as np, os, glob
OUT = '手册/1330-输出/'; os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)

def perp(s):
    d = pd.read_csv(f'market_ext_1105/币安美股永续_1212/{s}/1h.csv.gz')
    d['t'] = pd.to_datetime(d.open_time, unit='ms', utc=True)
    return d[['t', 'open', 'high', 'low', 'close', 'volume']].sort_values('t').reset_index(drop=True)

def spot(s):
    fs = sorted(glob.glob('market_ext_1105/盘中线_2016_2021_1209/五分钟_*.parquet'))
    x = pd.concat([pd.read_parquet(f, filters=[('ticker', '==', s)]) for f in fs])
    x['t'] = pd.to_datetime(x.date.astype(str) + ' ' + x.time_et)
    x = x.sort_values('t').reset_index(drop=True)
    # 拆股：REST 段已折到下载那天、flat 段是原价 —— 用隔夜跳空比例找出拆股，往前折
    day = x.groupby('date').agg(o=('open', 'first'), c=('close', 'last')).reset_index()
    r = (day.o / day.c.shift()).values
    fac = np.ones(len(day))
    for i in range(len(day) - 1, 0, -1):
        k = r[i]
        if k > 1.6 or k < 0.6: fac[:i] *= k        # 跳空这么大只会是拆股或两段口径接缝，把前面的价折到后面的口径
    day['fac'] = fac
    x = x.merge(day[['date', 'fac']], on='date')
    for c in ['open', 'high', 'low', 'close']: x[c] = x[c] * x.fac
    mins = x.t.dt.hour * 60 + x.t.dt.minute
    x['hb'] = x.date.astype(str) + '_' + ((mins - 570) // 60).astype(str)
    h = x.groupby('hb', sort=False).agg(t=('t', 'first'), open=('open', 'first'), high=('high', 'max'),
                                        low=('low', 'min'), close=('close', 'last'), volume=('volume', 'sum')).reset_index(drop=True)
    return h.sort_values('t').reset_index(drop=True)

def coin(s):
    fs = sorted(glob.glob(f'market_ext_1105/币_15分钟线和资金费_1122/现货15分钟_Coinbase/{s}_*.parquet'))
    c = pd.concat([pd.read_parquet(f) for f in fs]).drop_duplicates('time_utc').sort_values('time_utc')
    c = c.set_index('time_utc')
    h = c.resample('1h').agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'}).dropna()
    return h.reset_index().rename(columns={'time_utc': 't'})

def signals(d):
    o, h, l, c, v = [d[k].values for k in ['open', 'high', 'low', 'close', 'volume']]
    n = len(d)
    cs = pd.Series(c)
    mid = cs.rolling(20).mean().values
    tr = np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))
    atr = pd.Series(np.r_[np.nan, tr]).rolling(14).mean().values
    # 大周期在跌（约等于 4 小时线 EMA20 < EMA50 且 EMA20 往下）：1 小时上用 EMA80 < EMA200，EMA80 比 20 根前低
    e80 = cs.ewm(span=80, adjust=False).mean().values; e200 = cs.ewm(span=200, adjust=False).mean().values
    big_down = (e80 < e200) & (e80 < np.r_[np.full(20, np.nan), e80[:-20]]) & (c < e200)
    # 前高：左右各 3 根的摆动高点，确认要等右边 3 根走完
    sh = np.zeros(n, bool)
    for i in range(3, n - 3):
        if h[i] == h[i - 3:i + 4].max(): sh[i] = True
    vol20 = pd.Series(v).rolling(20).mean().values
    out = []; last = -999
    for i in range(220, n - 50):
        if np.isnan(atr[i]) or np.isnan(mid[i]): continue
        # L0：20 根新低、在中轨下面
        if not (l[i] == l[i - 19:i + 1].min() and c[i] < mid[i]): continue
        if i - last < 15: continue
        a = atr[i]
        # 前高：L0 之前 40 根里、L0 前已确认的最近一个摆动高点
        cand = [j for j in range(i - 40, i - 3) if sh[j]]
        if not cand: continue
        hp = h[cand[-1]]
        # 反弹窗口：L0 后 15 根
        w = range(i + 1, min(i + 16, n - 50))
        mx = -1; jm = None; kind = None; entry = None
        for j in w:
            if l[j] < l[i]: break                      # 先创了新低，这次反弹作废
            if h[j] > mx: mx = h[j]; jm = j
            # B：刺过前高（不超过 1.5 ATR），3 根内收回前高下面
            if h[j] > hp + 0.05 * a:
                if h[j] > hp + 1.5 * a: kind = 'C真突破'; entry = j; break
                for k in range(j, min(j + 4, n - 50)):
                    if c[k] < hp: kind = 'B扫前高收回'; entry = k; break
                if kind is None: kind = 'C真突破'; entry = j
                break
            # A：碰到中轨附近（±0.5 ATR）、没到前高，3 根内收出跌回中轨下面的阴线
            if mid[j] - 0.5 * a <= h[j] <= mid[j] + 0.5 * a and h[j] < hp - 0.1 * a:
                for k in range(j, min(j + 4, n - 50)):
                    if c[k] < mid[k] and c[k] < o[k]: kind = 'A只到中轨'; entry = k; break
                if kind: break
        if kind is None or entry is None: continue
        if mx < l[i] + 0.8 * a and kind == 'A只到中轨': continue     # 反弹太小，不算一次反弹
        e = c[entry]; ae = atr[entry]
        rec = dict(t=d.t.iloc[entry], kind=kind, big_down=bool(big_down[i]),
                   hp_gap=(hp - mid[i]) / a, rebound=(mx - l[i]) / a,
                   vol_ratio=np.nanmean(v[i + 1:entry + 1]) / vol20[i] if vol20[i] > 0 else np.nan,
                   entry_above_L0=(e - l[i]) / ae)
        for M in (12, 24, 48):
            seg_l = l[entry + 1:entry + 1 + M].min(); seg_h = h[entry + 1:entry + 1 + M].max()
            rec[f'跌深{M}'] = (e - seg_l) / ae                 # 从进场往下最深（做空最多赚多少）
            rec[f'反抽{M}'] = (seg_h - e) / ae                 # 进场后往上最多（做空最多扛多少）
            rec[f'到期{M}'] = (e - c[entry + M]) / ae          # 做空到期赚多少（ATR）
            rec[f'破L0_{M}'] = seg_l < l[i]
            rec[f'L0下{M}'] = max(0, (l[i] - seg_l) / ae)      # 跌破 L0 多深
        out.append(rec); last = i
    # 随便哪天：大周期在跌的任意一根收盘做空
    rnd = []
    idx = [i for i in range(220, n - 50) if big_down[i] and not np.isnan(atr[i])]
    for i in rng.choice(idx, size=min(3000, len(idx)), replace=False) if idx else []:
        rec = dict(kind='随便哪天（大周期在跌）', big_down=True)
        for M in (12, 24, 48):
            rec[f'跌深{M}'] = (c[i] - l[i + 1:i + 1 + M].min()) / atr[i]
            rec[f'反抽{M}'] = (h[i + 1:i + 1 + M].max() - c[i]) / atr[i]
            rec[f'到期{M}'] = (c[i] - c[i + M]) / atr[i]
        rnd.append(rec)
    return pd.DataFrame(out), pd.DataFrame(rnd)

sets = {'美股永续2026': [('TQQQ', perp), ('SOXL', perp), ('QQQ', perp)],
        '美股现货2016-2021': [('TQQQ', spot), ('SOXL', spot), ('QQQ', spot)],
        '币2017-2026': [('BTC', coin), ('ETH', coin)]}
allsig = []; allrnd = []
for grp, lst in sets.items():
    for s, fn in lst:
        try:
            d = fn(s)
        except Exception as ex:
            print('读不到', grp, s, ex); continue
        sg, rd = signals(d)
        sg['票'] = s; sg['组'] = grp; rd['票'] = s; rd['组'] = grp
        allsig.append(sg); allrnd.append(rd)
        print(grp, s, len(d), '根', sg.kind.value_counts().to_dict() if len(sg) else {})
S = pd.concat(allsig, ignore_index=True); R = pd.concat(allrnd, ignore_index=True)
S.to_csv(OUT + '信号.csv', index=False)

def row(y, label, grp):
    if len(y) == 0: return dict(数据=grp, 口径=label, 次数=0)
    r = dict(数据=grp, 口径=label, 次数=len(y))
    for M in (24,):
        r[f'往下最深_ATR中位'] = round(y[f'跌深{M}'].median(), 2)
        r[f'往上反抽_ATR中位'] = round(y[f'反抽{M}'].median(), 2)
        r[f'24根后做空赚_ATR均值'] = round(y[f'到期{M}'].mean(), 2)
        r['24根后做空赚的占比'] = f"{(y[f'到期{M}'] > 0).mean():.0%}"
        if f'破L0_{M}' in y and y[f'破L0_{M}'].notna().any():
            r['24根内跌破反弹起点'] = f"{y[f'破L0_{M}'].astype(float).mean():.0%}"
    r['12根后赚_均值'] = round(y['到期12'].mean(), 2); r['48根后赚_均值'] = round(y['到期48'].mean(), 2)
    return r

tab = []
for grp in list(sets) + ['美股合并（永续+现货）']:
    if grp.startswith('美股合并'):
        s = S[S.组 != '币2017-2026']; r = R[R.组 != '币2017-2026']
    else:
        s = S[S.组 == grp]; r = R[R.组 == grp]
    if len(s) == 0: continue
    A = s.kind == 'A只到中轨'; B = s.kind == 'B扫前高收回'; bd = s.big_down
    sep = s.hp_gap >= 0.3
    tab += [row(s[A & bd], '照 Lin 的前提：A 只到中轨（大周期在跌）', grp),
            row(s[B & bd], '照 Lin 的前提：B 扫前高收回（大周期在跌）', grp),
            row(s[A & bd & sep], '照 Gemini 的定义：A（前高比中轨高 0.3ATR 以上）', grp),
            row(s[B & bd & sep], '照 Gemini 的定义：B（同上）', grp),
            row(s[A & bd & sep & (s.vol_ratio < 0.8)], 'Gemini 加缩量：A（反弹量 < 0.8 倍）', grp),
            row(s[A], '去掉「大周期在跌」：A', grp),
            row(s[B], '去掉「大周期在跌」：B', grp),
            row(s[(s.kind == 'C真突破') & bd], '参照：C 刺过前高没收回（大周期在跌）', grp),
            row(r, '随便哪天（大周期在跌，任一根收盘空）', grp)]
T = pd.DataFrame(tab); T.to_csv(OUT + '对照表.csv', index=False)
pd.set_option('display.width', 250); print(T.to_string())
# 按年（美股现货 + 币）A、B 到期 24 根均值
S['年'] = pd.to_datetime(S.t, utc=True, errors='coerce').dt.year
yr = S[S.big_down & S.kind.isin(['A只到中轨', 'B扫前高收回'])].groupby(['组', '年', 'kind'])['到期24'].agg(['count', 'mean']).round(2)
yr.to_csv(OUT + '按年.csv'); print(yr.to_string())
