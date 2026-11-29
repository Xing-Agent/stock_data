#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""手册 600 第 3 样：补 4 段缺数据。
大白话：面板缺的那几周，那只票其实在交易，只是代码临时多了个尾巴 D(纳斯达克对刚做完并股 / 换股的票会挂 20 个交易日的「D」),
所以按原代码查不到。Polygon 按 ETFCD、PBCTD、DISAD 查，正好各 20 天，把缺口补满。
CIT 那段补不了，也不用补：老股 2009-11-02 后作废，新股 2009-12-10 才上市，中间两只都没有正常交易，当成两只票、中间停牌即可。
不改研究库源头，只出补丁文件。
用法:python3 build_gaps.py raw.json OUT.csv"""
import csv, json, sys
R = json.load(open(sys.argv[1]))
NOTE = {'ETFC': '2010-06-02 起是 1 并 10 之后的价格(那天起按新股数交易)',
        'PBCT': '2007-04-16 起是二次转换之后的新股(老股 1 换 2.1)',
        'DISCA': '2008-09-18 起是 DHC 重组成 Discovery 后的 A 股;价格和 09-17 接得上，不用折'}
rows = []
for t, (src, bars) in R.items():
    for d, o, h, l, c, v, n in bars:
        rows.append(dict(代码=t, date=d, open=o, high=h, low=l, close=c, volume=v, trades=n, source_ticker=src, 来源='Polygon 日线(原始价)',
                         备注=NOTE[t] + (';这天收盘就是最低价、盘中最高 21.05,像开盘第一天的零散成交，收盘别太当真' if (t, d) == ('DISCA', '2008-09-18') else '')))
with open(sys.argv[2], 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(rows))
