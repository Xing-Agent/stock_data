#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""手册 862:FRED 上四条长历史利率(WBAA、WGS10YR、BAA、GS10),外加 1953 年以前能接上的长期国债利率 LTGOVTBD。
每条一个 csv,两列 date,value_pct,和 BAA10Y_FRED 同格式;取到最新(2022 以后的也留着，你们自己截)。
另算两样方便用的：Baa 减 10 年国债(周 / 月),以及 GS10 和 LTGOVTBD 重叠段的差。
用法:python3 build_862.py fred_862.json OUT_DIR"""
import csv, json, sys, os
F = json.load(open(sys.argv[1])); OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
S = {}
for k, t in F.items():
    rows = [r for r in csv.reader(t.strip().splitlines())][1:]
    S[k] = {a: float(b) for a, b in rows if b not in ('', '.')}
    with open(f'{OUT}/{k}_FRED.csv', 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['date', 'value_pct']); w.writerows(sorted(S[k].items()))
    print(k, len(S[k]), min(S[k]), max(S[k]))
for nm, a, b in (('Baa减10年国债_周', 'WBAA', 'WGS10YR'), ('Baa减10年国债_月', 'BAA', 'GS10')):
    with open(f'{OUT}/{nm}.csv', 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['date', 'value_pct']); w.writerows((d, round(S[a][d] - S[b][d], 2)) for d in sorted(set(S[a]) & set(S[b])))
ov = sorted(set(S['GS10']) & set(S['LTGOVTBD']))
dif = [S['LTGOVTBD'][d] - S['GS10'][d] for d in ov]
import statistics as st
print('GS10 vs LTGOVTBD 重叠', ov[0], ov[-1], len(ov), '平均差', round(st.mean(dif), 3), '中位', round(st.median(dif), 3), '最大绝对', round(max(abs(x) for x in dif), 2))
first5 = [(d, S['LTGOVTBD'][d], S['GS10'][d]) for d in ov[:6]]; print(first5)
