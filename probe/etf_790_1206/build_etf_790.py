#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""手册 790 取数单:EFA、AGG、BIL、GDX 日线，格式同 指数ETF长历史_1120(build_etf_1120.py 的口径原样搬过来)。
  · 主体:Polygon 原始价(adjusted=false)+ Polygon 分红 / 拆股记录
  · Polygon 分红记录 2007 年才开始：更早的(和后来漏的)用 Yahoo 补,Yahoo 的金额是按之后拆股折过的，先换回原始每股金额;
    Polygon 前后 10 天内已有金额差 5% 以内的，算同一次，不重复补
  · EFA 2003-01-02 ~ 2003-09-09:Polygon 没有(最早 2003-09-10),用 Yahoo 的价补;Yahoo 价按 2005 年 1 拆 3 折过，换回原始价(价 ×3、量 ÷3),
    data_source 列标 Yahoo
  · GDX:Polygon 上 2006-05-22 以前的 GDX 是别的证券(代码重用),只从 2006-05-22(上市日)起
  · 多了一列 data_source(Polygon / Yahoo),其余列和 1120 一样
用法:python3 build_etf_790.py polygon_790_etf.json yahoo_790_etf.json OUT_DIR"""
import csv, json, os, sys
from datetime import datetime, date
from zoneinfo import ZoneInfo
ET = ZoneInfo('America/New_York')
P = json.load(open(sys.argv[1])); Y = json.load(open(sys.argv[2])); out = sys.argv[3]
START = {'EFA': '2003-01-01', 'AGG': '2003-01-01', 'BIL': '2003-01-01', 'GDX': '2006-05-22'}
END = '2025-12-31'


def near(divs, ex, amt):
    e = date.fromisoformat(ex)
    return any(abs((date.fromisoformat(d) - e).days) <= 10 and abs(a - amt) <= 0.05 * max(a, amt) for d, a in divs.items())


summ, ADD = [], []
for t in ['EFA', 'AGG', 'BIL', 'GDX']:
    rows = {}; divs = {}; spl = {}
    for ts, o, h, l, c, v in P[t]['d']:
        d = datetime.fromtimestamp(ts / 1000, ET).date().isoformat()
        if d < START[t] or d > END: continue
        rows[d] = dict(date=d, open=o, high=h, low=l, close=c, volume=v, source_ticker=t, data_source='Polygon')
    for ex, amt, pay, typ, fr in P[t]['div']:
        if ex <= END: divs[ex] = divs.get(ex, 0) + float(amt)
    for ex, f, to in P[t]['spl']: spl[ex] = to / f
    y = Y[t]
    ysp = [(datetime.fromtimestamp(x, ET).date().isoformat(), n / dn) for x, n, dn in y['spl']]
    def raw_f(d):   # Yahoo 价格折过的倍数(之后所有拆股的 新/旧 之积)
        f = 1.0
        for e, k in ysp:
            if d < e: f *= k
        return f
    # EFA 2003-09-10 以前用 Yahoo 补价
    first_pg = min(rows)
    for i, x in enumerate(y['ts']):
        d = datetime.fromtimestamp(x, ET).date().isoformat()
        if d >= first_pg or d < START[t] or y['c'][i] is None: continue
        f = raw_f(d)
        rows[d] = dict(date=d, open=round(y['o'][i] * f, 4), high=round(y['h'][i] * f, 4), low=round(y['l'][i] * f, 4), close=round(y['c'][i] * f, 4),
                       volume=round(y['v'][i] / f), source_ticker=t, data_source='Yahoo')
    ds = sorted(rows)
    for x, amt in y['div']:
        ex = datetime.fromtimestamp(x, ET).date().isoformat(); a = round(amt * raw_f(ex), 6)
        if ex not in divs and ds[0] <= ex <= ds[-1] and not near(divs, ex, a): divs[ex] = a; ADD.append((t, ex, a))
    for d in ds:
        rows[d]['dividend_amount'] = 0.0; rows[d]['split_coefficient'] = spl.get(d, 1.0)
    for ex, amt in divs.items():
        if ds[0] <= ex <= ds[-1]:
            k = ex if ex in rows else next(x for x in ds if x > ex)
            rows[k]['dividend_amount'] = round(rows[k]['dividend_amount'] + amt, 6)
    f_split, f_tr = 1.0, 1.0
    for i in range(len(ds) - 1, -1, -1):
        r = rows[ds[i]]
        r['adj_factor'] = f_split
        for k in ('open', 'high', 'low', 'close'): r[k + '_adj'] = round(r[k] / f_split, 6)
        r['volume_adj'] = round(r['volume'] * f_split, 2)
        r['adjusted_close'] = round(r['close'] / f_split * f_tr, 6)
        f_split *= r['split_coefficient']
        if r['dividend_amount'] and i > 0:
            f_tr *= (1 - r['dividend_amount'] / rows[ds[i - 1]]['close'])
    cols = ['date', 'open', 'high', 'low', 'close', 'volume', 'dividend_amount', 'split_coefficient', 'open_adj', 'high_adj', 'low_adj', 'close_adj',
            'volume_adj', 'adj_factor', 'adjusted_close', 'source_ticker', 'data_source']
    with open(f'{out}/{t}_日线.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(rows[d] for d in ds)
    divd = sorted(d for d in ds if rows[d]['dividend_amount'])
    # 核对：和 Yahoo 的复权收盘比总回报(两边都从同一天起算)
    yac = {datetime.fromtimestamp(x, ET).date().isoformat(): v for x, v in zip(y['ts'], y['ac']) if v}
    common = [d for d in ds if d in yac]
    a0, a1 = common[0], common[-1]
    ours = rows[a1]['adjusted_close'] / rows[a0]['adjusted_close'] - 1; theirs = yac[a1] / yac[a0] - 1
    # 逐日收盘对 Yahoo(Yahoo 收盘按拆股折过，换回原始)
    yc = {datetime.fromtimestamp(x, ET).date().isoformat(): c for x, c in zip(y['ts'], y['c']) if c}
    bad = [d for d in ds if d in yc and abs(rows[d]['close'] / (yc[d] * raw_f(d)) - 1) > 0.005]
    gaps = [d for d in yc if ds[0] <= d <= ds[-1] and d not in rows]
    summ.append(dict(代码=t, 起=ds[0], 止=ds[-1], 行数=len(ds), Yahoo补价的天数=sum(1 for d in ds if rows[d]['data_source'] == 'Yahoo'),
                     分红次数=len(divd), 分红最早=divd[0] if divd else '', 拆股=';'.join(f'{d}×{spl[d]:g}' for d in sorted(spl)),
                     总回报_我们=f'{ours:.1%}', 总回报_Yahoo=f'{theirs:.1%}', 核对区间=f'{a0}~{a1}',
                     收盘和Yahoo差过半个百分点的天数=len(bad), Yahoo有我们没有的天数=len(gaps)))
    print(summ[-1], bad[:5], gaps[:5])
with open(f'{out}/说明_790补的4只.csv', 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.DictWriter(fh, fieldnames=list(summ[0])); w.writeheader(); w.writerows(summ)
with open(f'{out}/分红补自Yahoo_790.csv', 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.writer(fh); w.writerow(['代码', '除息日', '每股分红(原始股数)']); w.writerows(sorted(ADD))
print('Yahoo 补分红', len(ADD))
