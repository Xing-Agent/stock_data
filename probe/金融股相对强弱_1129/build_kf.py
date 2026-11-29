#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""手册 865 第 3 条：美国金融股相对强弱(Ken French 行业组合，1926-07 起)。
原料(Ken French 数据库，按 CRSP 全部上市公司算，市值加权，没有幸存者偏差):
  12_Industry_Portfolios(_Daily).csv 里的 Money(金融)
  49_Industry_Portfolios(_Daily).csv 里的 Banks、Insur、RlEst、Fin(银行、保险、地产、其他金融)
  F-F_Research_Data_Factors(_daily).csv 的 Mkt-RF + RF = 全市场
做法：每天(每月)的收益率连乘成指数(第一天 = 1),相对强弱 = 金融指数 ÷ 全市场指数。往上走 = 金融跑赢大盘。
用法:python3 build_kf.py 原料目录 OUT_DIR"""
import csv, os, sys
SRC, OUT = sys.argv[1:3]; os.makedirs(OUT, exist_ok=True)


def block(fn, title):
    """读 French 文件里某一段(比如 'Average Value Weighted Returns -- Daily')"""
    L = open(os.path.join(SRC, fn), encoding='latin-1').read().splitlines()
    i = next(k for k, l in enumerate(L) if title in l) if title else next(k for k, l in enumerate(L) if l.startswith(',Mkt-RF')) - 1
    head = [h.strip() for h in L[i + 1].split(',')]
    rows = {}
    for l in L[i + 2:]:
        p = [x.strip() for x in l.split(',')]
        if len(p) < 2 or not p[0].isdigit(): break
        rows[p[0]] = dict(zip(head[1:], [float(x) for x in p[1:]]))
    return rows


def ds(k): return f'{k[:4]}-{k[4:6]}-{k[6:8]}' if len(k) == 8 else f'{k[:4]}-{k[4:6]}'


for freq, s12, s49, ff, t in (('日', '12_Industry_Portfolios_Daily.csv', '49_Industry_Portfolios_Daily.csv', 'F-F_Research_Data_Factors_daily.csv', 'Daily'),
                               ('月', '12_Industry_Portfolios.csv', '49_Industry_Portfolios.csv', 'F-F_Research_Data_Factors.csv', 'Monthly')):
    A = block(s12, f'Average Value Weighted Returns -- {t}'); B = block(s49, f'Average Value Weighted Returns -- {t}'); F = block(ff, None)
    keys = sorted(set(A) & set(B) & set(F))
    lv = {k: 1.0 for k in ('mkt', 'Money', 'Banks', 'Insur', 'RlEst', 'Fin')}
    out = []
    for k in keys:
        r = {'mkt': F[k]['Mkt-RF'] + F[k]['RF'], 'Money': A[k]['Money']}
        for c in ('Banks', 'Insur', 'RlEst', 'Fin'): r[c] = B[k][c] if B[k][c] > -99 else 0.0
        for c in lv: lv[c] *= 1 + r[c] / 100
        out.append((ds(k), r, dict(lv)))
    with open(f'{OUT}/明细_{freq}度.csv', 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.writer(fh)
        w.writerow(['date', '全市场收益_pct', '金融收益_pct(12行业Money)', '银行收益_pct', '保险收益_pct', '地产收益_pct', '其他金融收益_pct',
                    '全市场指数', '金融指数', '银行指数', '金融相对强弱', '银行相对强弱'])
        for d, r, v in out:
            w.writerow([d, round(r['mkt'], 2), r['Money'], r['Banks'], r['Insur'], r['RlEst'], r['Fin'], round(v['mkt'], 6), round(v['Money'], 6),
                        round(v['Banks'], 6), round(v['Money'] / v['mkt'], 6), round(v['Banks'] / v['mkt'], 6)])
    for nm, f in (('金融相对强弱', lambda v: v['Money'] / v['mkt']), ('银行相对强弱', lambda v: v['Banks'] / v['mkt'])):
        with open(f'{OUT}/{nm}_{freq}度.csv', 'w', newline='') as fh:
            w = csv.writer(fh); w.writerow(['date', 'value']); w.writerows((d, round(f(v), 6)) for d, r, v in out)
    print(freq, len(out), out[0][0], out[-1][0])
    for d0 in ('1929-09', '1932-06', '1937-03', '2000-03', '2007-02', '2009-03', '2020-02'):
        x = next((o for o in out if o[0] >= d0), None)
        if x: print(' ', x[0], '金融相对强弱', round(x[2]['Money'] / x[2]['mkt'], 3))
