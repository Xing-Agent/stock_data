#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《417》剩下 142 处跳变：先在面板里算几样「指纹」,给后面下结论用。
  收盘比、开盘比、量比(当天 ÷ 前 20 天中位)、第二天收盘 ÷ 当天收盘、前后 5 天收盘、同一天面板里还有几只跳。
用法:python3 feat.py 面板目录 待核.csv 47处.csv OUT.json"""
import csv, gzip, json, sys, statistics as st
from collections import Counter
P, F, F47, OUT = sys.argv[1:5]
L47 = {(x['代码'], x['日期']) for x in csv.DictReader(open(F47, encoding='utf-8-sig'))}
R = [x for x in csv.DictReader(open(F, encoding='utf-8-sig')) if x['结论'].startswith('待核') and (x['代码'], x['日期']) not in L47]
alld = Counter(x['日期'] for x in csv.DictReader(open(F, encoding='utf-8-sig')))
out = []
for x in R:
    D = json.load(gzip.open(f'{P}/{x["代码"]}/daily.json.gz'))['data']
    i = [k for k, y in enumerate(D) if y['date'] == x['日期']][0]
    p, c = D[i - 1], D[i]; n = D[i + 1] if i + 1 < len(D) else None
    vm = st.median([y['volume'] for y in D[max(0, i - 21):i - 1] if y['volume']] or [0])
    out.append(dict(t=x['代码'], d=x['日期'], pc=p['close'], o=c['open'], h=c['high'], l=c['low'], c=c['close'], v=c['volume'],
                    cr=round(c['close'] / p['close'], 4), orr=round(c['open'] / p['close'], 4), vr=round(c['volume'] / vm, 1) if vm else None,
                    nr=round(n['close'] / c['close'], 4) if n else None, gap_days=(int(c['date'][:4]) - int(p['date'][:4])) * 366 + 0,
                    pdate=p['date'], ratio=x['最接近的整比例'], same_day=alld[x['日期']],
                    w=[(y['date'], y['close']) for y in D[max(0, i - 3):i + 4]]))
json.dump(out, open(OUT, 'w'), ensure_ascii=False)
for o in out: print(o['t'], o['d'], o['pdate'], 'cr', o['cr'], 'or', o['orr'], 'vr', o['vr'], 'nr', o['nr'], o['ratio'], 'same', o['same_day'])
