#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""池子票小时线 vs 研究库日线逐日对价：每天最后一根小时线的收盘(原始价)和日线收盘比，差超过 3% 的天数。
用来抓「代码当时指的是另一只证券」或「那段 Polygon 用的是别的代码」这类问题。
用法:python3 check_vs_daily.py OUT_DIR"""
import sys, glob, os, json, gzip, csv
import pandas as pd
R = '/home/claude/stock_data'; OUT = sys.argv[1]
H = pd.concat([pd.read_parquet(f, columns=['symbol', 'time_utc', 'close', 'volume']) for f in sorted(glob.glob(f'{OUT}/20*.parquet'))])
H['d'] = H.time_utc.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
last = H.sort_values('time_utc').groupby(['symbol', 'd']).agg(c=('close', 'last'), v=('volume', 'sum')).reset_index()
rows = []
for sym, p in last.groupby('symbol'):
    D = {}
    for q in (f'{R}/market_ext_1105/{sym}/daily.json.gz', f'{R}/exam_pre2016_1107/{sym}/daily.json.gz', f'{R}/exam_1042/{sym}/daily.json'):
        if os.path.exists(q):
            J = json.load(gzip.open(q)) if q.endswith('gz') else json.load(open(q)); J = J['data'] if isinstance(J, dict) else J
            for x in J:
                if '2005' <= x['date'][:4] <= '2014': D[x['date']] = (x['close'], x.get('volume'), x.get('source_ticker'))
    if not D: rows.append(dict(代码=sym, 对得上的天=0, 对不上的天=0, 日线有小时线没有的天=0, 说明='研究库没有日线')); continue
    m = p[p.d.isin(D)]
    bad = m[[abs(c / D[d][0] - 1) > 0.03 if D[d][0] else True for c, d in zip(m.c, m.d)]]
    nohour = sorted(set(D) - set(p.d))
    rows.append(dict(代码=sym, 对得上的天=len(m) - len(bad), 对不上的天=len(bad), 对不上举例=';'.join(f'{d}:{c:g}vs{D[d][0]:g}' for d, c in zip(bad.d[:5], bad.c[:5])),
                     日线有小时线没有的天=len(nohour), 没有的举例=';'.join(nohour[:6]) + (f'…{nohour[-1]}' if len(nohour) > 6 else '')))
out = pd.DataFrame(rows).sort_values(['对不上的天', '日线有小时线没有的天'], ascending=False)
out.to_csv(f'{OUT}/和研究库日线对价.csv', index=False, encoding='utf-8-sig')
print(len(out), '有对不上的', (out.对不上的天 > 0).sum(), '有缺天的', (out.日线有小时线没有的天 > 0).sum())
print(out.head(25).to_string())
