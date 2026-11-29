#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""手册 857 第 2 样：核「池子里缺的 1,469 只」有没有重复、有没有不是普通股的。
  · 改名重复：A 最后一个交易日后 7 天内 B 开始交易，B 第一天收盘和 A 最后收盘差 8% 以内，再人工看公司名确认是同一家(改名 / 换代码)。
  · 和池子重复：去掉 __年月 尾巴后代码在《要取小时线的名单》里，而且是同一家。
  · 不是普通股：ETF 类、SPAC 单位(普通股 + 认股权证打包)、优先股 ADR。外国公司 ADR、MLP / 信托单位是股权类，留着但标出来。
用法:python3 dedupe_1129.py 缺的名单.csv 退市总表.csv OUT.csv"""
import csv, re, sys
L = list(csv.DictReader(open(sys.argv[1], encoding='utf-8-sig')))
T = {r['代码']: r for r in csv.DictReader(open(sys.argv[2], encoding='utf-8-sig'))}
REN = {'FHRX': 'SCRX', 'LIZ': 'FNP', 'BMHC': 'BLG', 'HOMS': 'MOVE', 'SAXN': 'SAX', 'QSC': 'QCOR', 'TTPY': 'TOMO', 'MXRE': 'MXGL', 'MXGL': 'ALTE',
       'VCLK': 'CNVR', 'SGR': 'SHAW', 'WRNC': 'WRC', 'WGII': 'WNG', 'UNA': 'IN', 'NTLI': 'VMED', 'PLMO': 'PALM', 'LTXX': 'LTXC', 'SRP': 'NVE',
       'PEC': 'PIKE', 'WPI': 'ACT', 'MDZ': 'NDZ', 'IVGN': 'LIFE', 'SWBT': 'ABNK', 'RDK': 'HTSI'}
POOL = {'CIT__200911': '老 CIT 2005-01 ~ 2009-01 这段，池子里的 CIT 已经有(池子把新老 CIT 接成了一条)'}
NOT_COMMON = {'UCR': 'ETF 类(MacroShares 石油做多份额)', 'BPW.U': 'SPAC 单位(1 股 + 1 份认股权证)', 'FYR.U': 'SPAC 单位(1 股 + 1 份认股权证)',
              'TRO': '优先股 ADR', 'TNE': '优先股 ADR', 'ABV': '优先股 ADR(后来换成普通股 ADR)'}
adr = re.compile(r'\b(ADR|ADS|AMERICAN DEPOSITARY|SPON)\b', re.I); unit = re.compile(r'(UNIT|L\.?P\.?\b|PARTNERS|TRUST|TR UTS)', re.I)
rows = []
for r in L:
    s = r['symbol']; n = T[s]['公司名']
    if s in REN: v, why = '改名重复(并到后一个代码)', f'和 {REN[s]} 是同一家，换了代码'
    elif s in POOL: v, why = '和池子重复', POOL[s]
    elif s in NOT_COMMON: v, why = '不是普通股', NOT_COMMON[s]
    elif adr.search(n or ''): v, why = '保留(外国公司 ADR)', ''
    elif unit.search(n or '') and 'INC' not in (n or '').upper(): v, why = '保留(MLP / 信托单位)', ''
    else: v, why = '保留', ''
    rows.append(dict(symbol=s, 公司名=n, 够流动性起=r['min'], 够流动性止=r['max'], 结论=v, 说明=why))
with open(sys.argv[3], 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
from collections import Counter
c = Counter(r['结论'] for r in rows); print(len(rows), c)
print('去重后(普通股类、不同公司)', sum(v for k, v in c.items() if k.startswith('保留')))
