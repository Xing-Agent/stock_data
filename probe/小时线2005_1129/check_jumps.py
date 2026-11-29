#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《857》小时线：折完以后还剩的大跳空，逐处看像不像「漏记的拆股」。
看两样：
  1. 跳的幅度是不是正好一个简单比例(1/2、1/3、1/4、2/3、3/2、2、3、4 …),误差不到 2%;
  2. 成交股数有没有跟着反向变：拆股以后股数多了，日均成交股数会按比例变大，成交金额基本不变。
     取跳空后第 6–45 个交易日 vs 跳空前第 6–45 个交易日(避开消息当天前后的放量)。
两样都像 → 「像漏记拆股」;只有比例像 → 「比例像、量不太像，要人看」(拆股后关注度上来，成交量常常不止按比例变);都不像 → 「真行情」。
只列判断，不改数据。
用法:python3 check_jumps.py OUT_DIR"""
import csv, sys, glob
import numpy as np, pandas as pd
OUT = sys.argv[1]
info = list(csv.DictReader(open(f'{OUT}/说明_每只票.csv', encoding='utf-8-sig')))
want = {r['代码']: r for r in info if r['折完还剩的大跳空']}
D = pd.concat([pd.read_parquet(f, columns=['symbol', 'time_utc', 'open_adj', 'close_adj', 'volume', 'adj_factor'],
                               filters=[('symbol', 'in', list(want))]) for f in sorted(glob.glob(f'{OUT}/20*.parquet'))])
D['d'] = D.time_utc.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
FR = [1 / 2, 1 / 3, 1 / 4, 1 / 5, 2 / 3, 3 / 4, 2, 3, 4, 5, 3 / 2, 4 / 3, 1 / 10, 10]
rows = []
for sym, p in D.groupby('symbol'):
    day = p.groupby('d').agg(o=('open_adj', 'first'), c=('close_adj', 'last'), v=('volume', 'sum')).reset_index()
    day['dv'] = day.v * day.c
    ds = day.d.tolist()
    for item in want[sym]['折完还剩的大跳空'].split(';'):
        item = item.split(' …')[0].strip()
        if not item: continue
        d, j = item.split(); j = float(j)
        if d not in ds: continue
        i = ds.index(d); jump = day.o[i] / day.c[i - 1]
        fr = min(FR, key=lambda f: abs(np.log(jump / f))); err = abs(jump / fr - 1)
        pre = day.iloc[max(0, i - 45):max(0, i - 5)]; post = day.iloc[i + 5:i + 45]
        if len(pre) < 10 or len(post) < 10: vr = dr = None
        else: vr = post.v.mean() / pre.v.mean(); dr = post.dv.mean() / pre.dv.mean()
        like_r = err < 0.02
        like_v = vr is not None and 0.7 < vr * jump < 1.45
        lab = '像漏记拆股' if like_r and like_v else ('比例像、量不太像，要人看' if like_r else '真行情')
        if vr is None: lab += '(前后天数不够，量没法比)'
        rows.append(dict(代码=sym, 当时代码=want[sym]['当时代码'], 日期=d, 开盘除以前收=round(jump, 3), 最近的简单比例=f'{fr:.4g}', 差=f'{err:.1%}',
                         成交股数前后比=None if vr is None else round(vr, 2), 成交金额前后比=None if dr is None else round(dr, 2), 判断=lab))
# 11-29 逐条查过公司消息的
CHK = {('HGSI', '2012-04-19'): '真行情:葛兰素史克出价收购，股价翻倍',
       ('KNDL', '2009-04-21'): '真行情:一季度预告很差(项目取消),股价腰斩',
       ('PALM', '2007-10-25'): '特别分红：每股派 9 美元现金(私募入股时的资本重组),不是拆股;按拆股口径不折',
       ('SIRF', '2008-02-05'): '真行情:2008 年指引大幅下调，股价腰斩',
       ('CHTP', '2012-07-03'): '真行情:FDA 对 Northera 的意见不利，股价大跌',
       ('CYPB', '2005-09-29'): '真行情:纤维肌痛三期试验失败',
       ('ELN', '2005-02-28'): '真行情:Tysabri 停售',
       ('ITMN', '2010-12-17'): '真行情:吡非尼酮在欧洲拿到正面意见'}
for r in rows: r['人工核过'] = CHK.get((r['代码'], r['日期']), '')
rows.sort(key=lambda r: (r['判断'] != '像漏记拆股', r['代码'], r['日期']))
with open(f'{OUT}/大跳空逐处看.csv', 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
from collections import Counter
print(len(rows), Counter(r['判断'] for r in rows))
for r in rows:
    if r['判断'].startswith('像') or r['判断'].startswith('比例'): print(r)
