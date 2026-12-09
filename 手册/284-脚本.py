# 284：试《283》待拍板第 1 条（Lin 12-09 同意照倾向办）
# 「多年大箱子底部、日线跌破箱底又收回来」之后，多半只回到箱子里，很少直接突破往上大涨？
# 数据：美股个股 market_ext_1105（含退市）+ exam_1042 / exam_pre2016_1107，原始价按 split_coefficient 往前复权；
#       指数和行业 ETF（market_ext_1105/ETF和币_1120/日线）；只用到 2021-12-31（2022 以后封存不读）。
#       BTC、ETH（Coinbase 日线，2017 起到现在）。
# 单进程，只用 numpy / pandas。
import json, gzip, os, sys, glob
import numpy as np, pandas as pd

R = '/home/claude/stock_data/'
END = '2021-12-31'
FWD = 126          # 之后看 126 个交易日（约 6 个月）
RECLAIM = 5        # 跌破后几天内收回
GAP = 60           # 同一只票两次事件至少隔 60 天

def adj_from_rows(rows):
    d = pd.DataFrame(rows)
    if d.empty: return None
    d = d[['date', 'open', 'high', 'low', 'close', 'split_coefficient']].copy()
    d['split_coefficient'] = d['split_coefficient'].fillna(1.0).replace(0, 1.0)
    d = d.dropna(subset=['open', 'high', 'low', 'close'])
    # 第 i 天的价 ÷ i 之后所有拆股系数的乘积
    f = d['split_coefficient'].values[::-1].cumprod()[::-1]
    f = np.r_[f[1:], 1.0]
    for c in ('open', 'high', 'low', 'close'):
        d[c] = d[c].values / f
    d['raw_close'] = d['close'].values * f
    return d

def load_stock(p):
    op = gzip.open if p.endswith('.gz') else open
    with op(p, 'rt') as fh: return json.load(fh)['data']

def stocks():
    for p in sorted(glob.glob(R + 'market_ext_1105/*/daily.json.gz')):
        yield 'S', os.path.basename(os.path.dirname(p)), load_stock(p)
    for p in sorted(glob.glob(R + 'exam_1042/*/daily.json')):
        s = os.path.basename(os.path.dirname(p))
        pre = R + f'exam_pre2016_1107/{s}/daily.json.gz'
        rows = (load_stock(pre) if os.path.exists(pre) else []) + load_stock(p)
        yield 'S', s, rows

def etfs():
    for p in sorted(glob.glob(R + 'market_ext_1105/ETF和币_1120/日线/*_日线.csv')):
        t = os.path.basename(p).split('_')[0]
        if t in ('TQQQ', 'SQQQ', 'SOXL', 'SOXS', 'SH', 'PSQ'): continue   # 杠杆和反向的不算
        x = pd.read_csv(p).drop(columns=['open', 'high', 'low', 'close'])
        x = x.rename(columns={'open_adj': 'open', 'high_adj': 'high', 'low_adj': 'low', 'close_adj': 'close'})
        x['raw_close'] = x['close']
        yield 'E', t, x[['date', 'open', 'high', 'low', 'close', 'raw_close']]

def coins():
    for t in ('BTC', 'ETH'):
        x = pd.read_csv(R + f'market_tech_exam_1118/{t}_日线_Coinbase.csv')
        x['date'] = pd.to_datetime(x['time']).dt.strftime('%Y-%m-%d')
        x['raw_close'] = x['close']
        yield 'C', t, x[['date', 'open', 'high', 'low', 'close', 'raw_close']]

def events(kind, sym, d, YEARS, MAXR, MINR=1.3):
    L = int(252 * YEARS) if kind != 'C' else int(365 * YEARS)
    fwd = FWD if kind != 'C' else int(FWD * 365 / 252)
    d = d.reset_index(drop=True)
    if kind != 'C':
        d = d[d['date'] <= END].reset_index(drop=True)
    n = len(d)
    if n < L + 20: return [], []
    c = d['close'].values; h = d['high'].values; lo = d['low'].values; rc = d['raw_close'].values
    dates = d['date'].values
    # 箱子：前 L 天（截到 10 天前）的收盘最高 / 最低
    cs = pd.Series(c)
    bh = cs.shift(10).rolling(L - 10).max().values
    bl = cs.shift(10).rolling(L - 10).min().values
    ratio = np.where(bl > 0, bh / np.where(bl > 0, bl, 1), np.nan)
    ok = (ratio >= MINR) & (ratio <= MAXR)
    if kind == 'S': ok &= rc >= 2
    idx = np.arange(n)
    # 对照：在箱子下面 20% 里、没跌破的日子，每 20 天抽一天
    bmask = ok & (idx % 20 == 0) & (c >= bl) & (c <= bl + 0.2 * (bh - bl)) & (idx + fwd < n)
    base = [dict(date=dates[i], **outcome(c, h, lo, i, bl[i], bh[i], lo[max(0, i - 5):i + 1].min(), fwd)) for i in np.where(bmask)[0]]
    ev = []; last = -10**9
    for i in np.where(ok & (c < bl))[0]:
        if i - last <= GAP: continue
        ref = bl[i]; top = bh[i]; last = i
        for j in range(i + 1, min(i + 1 + RECLAIM, n)):
            if c[j] >= ref:
                last = j
                if j + fwd < n:
                    o = outcome(c, h, lo, j, ref, top, lo[i:j + 1].min(), fwd)
                    ev.append(dict(kind=kind, sym=sym, date=dates[j], ratio=round(float(ratio[i]), 2), **o))
                break
    return ev, base

def outcome(c, h, lo, j, bot, top, brk_low, fwd):
    mid = (bot + top) / 2
    s, e = j + 1, j + 1 + fwd
    hh = h[s:e]; ll = lo[s:e]; cc = c[s:e]
    def first(mask):
        k = np.argmax(mask) if mask.any() else -1
        return k if mask.any() else 10**9
    t_mid = first(hh >= mid); t_top = first(hh >= top); t_stop = first(ll < brk_low)
    # 站稳箱顶：连续 10 天收盘在箱顶之上
    above = cc > top
    held = False
    run = 0
    for v in above:
        run = run + 1 if v else 0
        if run >= 10: held = True; break
    return dict(mid=t_mid < 10**9, top=t_top < 10**9, held=held, stop=t_stop < 10**9,
                top_before_stop=t_top < t_stop, mid_before_stop=t_mid < t_stop,
                ret=cc[-1] / c[j] - 1)

TIERS = [(3, 2.5), (2, 2.5), (4, 2.5), (3, 2.0), (3, 3.0)]

if __name__ == '__main__':
    out = R + '手册/284-输出/'
    os.makedirs(out, exist_ok=True)
    EV = {t: [] for t in TIERS}; BS = {t: [] for t in TIERS}
    k = 0
    for gen in (stocks(), etfs(), coins()):
        for kind, sym, rows in gen:
            k += 1
            try:
                d = adj_from_rows(rows) if kind == 'S' else rows
                if d is None: continue
                for t in TIERS:
                    ev, base = events(kind, sym, d, t[0], t[1])
                    EV[t] += ev; BS[t] += [dict(kind=kind, sym=sym, **b) for b in base]
            except Exception as ex:
                print('skip', sym, ex, file=sys.stderr)
            if k % 500 == 0: print(k, flush=True)
    for t in TIERS:
        tag = f'{t[0]}年_{t[1]}倍'
        pd.DataFrame(EV[t]).to_csv(out + f'事件_{tag}.csv', index=False)
        pd.DataFrame(BS[t]).to_csv(out + f'对照_{tag}.csv', index=False)
        print(tag, len(EV[t]), len(BS[t]))
