# 1329：试《1327》待拍板——美股永续在美股开盘前（北京时间白天）是不是更窄、方向多半等开盘才走出来
# 前提（Lin 12-28）：价格在一个被测过的支撑附近、盘前试了跌不下去。
# 数据：币安美股永续 TQQQ、SOXL、QQQ 15 分钟线（2026，到 12-11）；现货 QQQ 1 小时线 2016-2021（只有 04:00 起的盘前）。
# 时段一律按美东时间切（夏令时自动处理）。单进程 pandas。
import pandas as pd, numpy as np, os, json, pyarrow.parquet as pq
OUT = '手册/1329-输出/'; os.makedirs(OUT, exist_ok=True)
P = 'market_ext_1105/币安美股永续_1212/'
ET = 'America/New_York'
rng = np.random.default_rng(1)

def load_perp(s):
    d = pd.read_csv(P + f'{s}/15m.csv.gz')
    d['t'] = pd.to_datetime(d.open_time, unit='ms', utc=True).dt.tz_convert(ET)
    return d[['t', 'open', 'high', 'low', 'close', 'volume']].sort_values('t').reset_index(drop=True)

def load_spot_qqq():
    H = 'market_ext_1105/小时线_1119/全量_2015_2025/'
    fs = [H + n for n in ['2016.parquet', '2017.parquet', '2018.parquet', '2019.parquet', '2020_H1.parquet', '2020_H2.parquet', '2021_H1.parquet', '2021_H2.parquet']]
    d = pd.concat([pq.read_table(f, filters=[('symbol', '=', 'QQQ')]).to_pandas() for f in fs])
    d = d[d.session.isin(['pre', 'regular'])].copy()
    d['t'] = d.time_utc.dt.tz_convert(ET)
    d = d.rename(columns={'open_adj': 'o', 'high_adj': 'h', 'low_adj': 'l', 'close_adj': 'c'})
    d = d[['t', 'o', 'h', 'l', 'c', 'volume']].rename(columns={'o': 'open', 'h': 'high', 'l': 'low', 'c': 'close'})
    return d.sort_values('t').reset_index(drop=True)

def day_rows(d, obs_start_prev_evening):
    """每个美股交易日：观察窗（盘前）、开盘首小时、全天常规时段的高低开收。
    永续：观察窗 = 前一天 20:00 ~ 当天 09:30（分两段：夜里 20:00-04:00、盘前 04:00-09:30）。
    现货 QQQ：只有 04:00-09:30。"""
    d = d.copy(); d['date'] = d.t.dt.date; d['hm'] = d.t.dt.hour * 60 + d.t.dt.minute
    wk = d.t.dt.weekday
    rth = d[(d.hm >= 570) & (d.hm < 960) & (wk < 5)]
    days = sorted(rth.date.unique())
    rows = []
    for i, day in enumerate(days):
        g = rth[rth.date == day]
        if len(g) < 3: continue
        prev = days[i - 1] if i > 0 else None
        if prev is None: continue
        day_ts = pd.Timestamp(day).tz_localize(ET)
        if obs_start_prev_evening:
            s0 = pd.Timestamp(prev).tz_localize(ET) + pd.Timedelta(hours=20)
        else:
            s0 = day_ts + pd.Timedelta(hours=4)
        obs = d[(d.t >= s0) & (d.t < day_ts + pd.Timedelta(hours=9, minutes=30))]
        pre = d[(d.t >= day_ts + pd.Timedelta(hours=4)) & (d.t < day_ts + pd.Timedelta(hours=9, minutes=30))]
        h1 = g[g.hm < 630]
        if len(obs) < 4 or len(h1) == 0: continue
        rows.append(dict(date=day, prev=prev,
                         obs_h=obs.high.max(), obs_l=obs.low.min(), obs_o=obs.open.iloc[0], obs_c=obs.close.iloc[-1],
                         pre_h=pre.high.max() if len(pre) else np.nan, pre_l=pre.low.min() if len(pre) else np.nan,
                         obs_vol=obs.volume.sum() / max(len(obs), 1),
                         h1_h=h1.high.max(), h1_l=h1.low.min(), h1_o=h1.open.iloc[0], h1_c=h1.close.iloc[-1],
                         rth_h=g.high.max(), rth_l=g.low.min(), rth_o=g.open.iloc[0], rth_c=g.close.iloc[-1],
                         obs_bars=len(obs)))
    x = pd.DataFrame(rows)
    # 日线 ATR(14)：只用前一天及以前的常规时段
    tr = pd.concat([x.rth_h - x.rth_l, (x.rth_h - x.rth_c.shift()).abs(), (x.rth_l - x.rth_c.shift()).abs()], axis=1).max(axis=1)
    x['atr'] = tr.rolling(14).mean().shift()
    # 支撑：前 20 个交易日常规时段的日低点里，≥2 次落在同一价带（±0.3 ATR）、而且之后没被收盘跌破超过 0.5 ATR 的最高那个（在观察窗开盘价以下）
    sup = []
    for i in range(len(x)):
        if i < 20 or np.isnan(x.atr.iloc[i]): sup.append(np.nan); continue
        a = x.atr.iloc[i]; lows = x.rth_l.iloc[i - 20:i].values; closes = x.rth_c.iloc[i - 20:i].values
        ref = x.obs_o.iloc[i]; best = np.nan
        for j, L in enumerate(lows):
            if L > ref + 0.3 * a: continue
            hits = [k for k in range(len(lows)) if abs(lows[k] - L) <= 0.3 * a]
            if len(hits) < 2 or max(hits) - min(hits) < 2: continue
            after = closes[min(hits):]
            if (after < L - 0.5 * a).any(): continue
            if np.isnan(best) or L > best: best = L
        sup.append(best)
    x['sup'] = sup
    a = x.atr
    x['touch'] = x.obs_l <= x.sup + 0.25 * a              # 盘前跌到支撑附近（离支撑 0.25 ATR 以内或刺下去）
    x['hold'] = x.obs_c >= x.sup - 0.1 * a                # 到 09:30 收回在支撑上面（没收破）
    x['broke'] = x.touch & ~x.hold
    x['mid'] = x.obs_l > x.sup + 0.75 * a                 # 盘前离支撑远（在中间晃）
    x['obs_rng'] = (x.obs_h - x.obs_l) / a
    x['h1_rng'] = (x.h1_h - x.h1_l) / a
    x['rth_rng'] = (x.rth_h - x.rth_l) / a
    x['rth_move'] = (x.rth_c - x.rth_o) / a
    # 「方向等开盘才走出来」：常规时段收盘离开 09:30 价超过 0.5 ATR，且收盘在观察窗区间之外
    x['dir_after'] = (x.rth_move.abs() > 0.5) & ((x.rth_c > x.obs_h) | (x.rth_c < x.obs_l))
    x['up_after'] = x.rth_c > x.rth_o
    # 开盘先往下扫：开盘首小时跌破观察窗低点再收回观察窗低点上面
    x['sweep'] = (x.h1_l < x.obs_l) & (x.rth_c > x.obs_l)
    return x.dropna(subset=['atr', 'sup'])

def summarize(x, name):
    groups = {
        '照 Lin 的前提（碰支撑、守住）': x[x.touch & x.hold],
        '碰了支撑、收破了': x[x.broke],
        '在中间晃（离支撑远）': x[x.mid],
        '随便哪天': x,
    }
    out = []
    for g, y in groups.items():
        if len(y) == 0: out.append(dict(票=name, 组=g, 次数=0)); continue
        out.append(dict(票=name, 组=g, 次数=len(y),
                        盘前振幅_ATR中位=round(y.obs_rng.median(), 2),
                        开盘首小时振幅_ATR中位=round(y.h1_rng.median(), 2),
                        首小时比盘前=round((y.h1_rng / y.obs_rng).median(), 2),
                        开盘后走出方向占比=f'{y.dir_after.mean():.0%}',
                        收红占比=f'{y.up_after.mean():.0%}',
                        首小时先扫低点再收回=f'{y.sweep.mean():.0%}'))
    return out

def perm_p(a, b, n=5000):
    # 中位数差（a 比 b 小）的置换检验
    a = np.asarray(a); b = np.asarray(b); obs = np.median(a) - np.median(b)
    pool = np.concatenate([a, b]); c = 0
    for _ in range(n):
        rng.shuffle(pool)
        if np.median(pool[:len(a)]) - np.median(pool[len(a):]) <= obs: c += 1
    return c / n

res = []; tests = []
for s in ['TQQQ', 'SOXL', 'QQQ']:
    x = day_rows(load_perp(s), True)
    x.to_csv(OUT + f'永续_{s}_每天.csv', index=False)
    res += summarize(x, f'{s} 永续 2026')
    lin = x[x.touch & x.hold]
    if len(lin) >= 3:
        tests.append(dict(票=f'{s} 永续', 对照='在中间晃', p_盘前更窄=perm_p(lin.obs_rng, x[x.mid].obs_rng)))
        tests.append(dict(票=f'{s} 永续', 对照='随便哪天', p_盘前更窄=perm_p(lin.obs_rng, x.obs_rng)))
q = day_rows(load_spot_qqq(), False)
q.to_csv(OUT + '现货QQQ_2016_2021_每天.csv', index=False)
res += summarize(q, 'QQQ 现货 2016-2021（盘前 04:00 起）')
lin = q[q.touch & q.hold]
tests.append(dict(票='QQQ 现货', 对照='在中间晃', p_盘前更窄=perm_p(lin.obs_rng, q[q.mid].obs_rng)))
tests.append(dict(票='QQQ 现货', 对照='随便哪天', p_盘前更窄=perm_p(lin.obs_rng, q.obs_rng)))
# 现货按年
yr = []
for y_, g in q.groupby(pd.to_datetime(q.date).dt.year):
    l = g[g.touch & g.hold]; m = g[g.mid]
    yr.append(dict(年=y_, 前提次数=len(l), 前提盘前振幅=round(l.obs_rng.median(), 2) if len(l) else None,
                   中间晃盘前振幅=round(m.obs_rng.median(), 2) if len(m) else None, 随便哪天=round(g.obs_rng.median(), 2)))
pd.DataFrame(res).to_csv(OUT + '分组.csv', index=False)
pd.DataFrame(tests).to_csv(OUT + '置换检验.csv', index=False)
pd.DataFrame(yr).to_csv(OUT + '现货按年.csv', index=False)
print(pd.DataFrame(res).to_string()); print(pd.DataFrame(tests).to_string()); print(pd.DataFrame(yr).to_string())
