# -*- coding: utf-8 -*-
"""(数据-1)《1024》第一段/《1141》的替代跑法。
原脚本 取数_补到今天_1209.py 要直连 Binance、Bybit 的接口，我们能用的两台机器(云端容器、Lin 的 Mac)都连不上：
  Binance 接口回 451(所在地区受限),Bybit 回「CloudFront 封了这个国家」。
所以改成：
  · Binance 的数 → 走 Binance 官方公开数据站 data.binance.vision(按天 / 按月的打包文件，内容就是同一份历史);
  · Bybit 的那几样(杠杆分档、股票类永续、资金费)→ 换成能连上的 OKX 和 Bitget;
  · OKX 原样照取。
浏览器里把文件取下来打成一个包(perp_1141_pack.bin),这里拆包、拼成 CSV。
用法:python3 拼永续补_数据1_1209.py 拆好的目录 输出目录"""
import os, sys, csv, json, glob, datetime as dt
SRC, OUT = sys.argv[1:3]; os.makedirs(OUT, exist_ok=True); LOG = []


def iso(m): return dt.datetime.fromtimestamp(int(m) / 1000, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def rows_of(fp):
    L = [l.strip().split(',') for l in open(fp) if l.strip()]
    return L[1:] if L and not L[0][0][:1].isdigit() else L


def write(name, header, rows, note=''):
    rows = sorted(rows, key=lambda r: r[0])
    with open(os.path.join(OUT, name), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    LOG.append(f'`{name}`:{len(rows)} 行' + (f',{rows[0][0]} ~ {rows[-1][0]}' if rows else '') + (f'({note})' if note else ''))


for s in ['BTCUSDT', 'ETHUSDT']:
    fr = []
    for fp in sorted(glob.glob(f'{SRC}/fundingRate/{s}/*.csv')):
        fr += [[iso(r[0]), r[2], ''] for r in rows_of(fp) if iso(r[0]) >= '2026-11-22']
    write(f'{s}_资金费_Binance_补1122起.csv', ['time_utc', 'funding_rate', 'mark_price'], fr,
          'Binance 按月打包，12 月的要等月底才出;12 月这几天看 OKX 那份')
    kl = []
    for fp in sorted(glob.glob(f'{SRC}/klines/{s}/*.csv')):
        kl += [[iso(r[0]), r[1], r[2], r[3], r[4], r[5]] for r in rows_of(fp)]
    write(f'{s}_永续15分钟_Binance_补1122起.csv', ['time_utc', 'open', 'high', 'low', 'close', 'volume'], kl, '按天打包，到昨天为止')
    mp = {}
    for fp in sorted(glob.glob(f'{SRC}/markPriceKlines/{s}/*.csv')):
        for r in rows_of(fp): mp[iso(r[0])] = [iso(r[0]), r[1], r[2], r[3], r[4], '']
    write(f'{s}_标记价格15分钟_Binance.csv', ['time_utc', 'open', 'high', 'low', 'close', 'unused'], list(mp.values()),
          '数据站最早只有 2020-01 起的')

J = json.load(open(f'{SRC}/okx_bitget.json'))
write('杠杆分档_OKX_Bitget.csv', ['交易所', '合约', '这一档的上限(OKX=张数;Bitget=USDT金额)', '最多几倍', '维持保证金率', '起始保证金率'],
      J['tiers'], 'Bybit 连不上，换成 Bitget')
for fam in ('OKX|BTC-USDT-SWAP', 'OKX|ETH-USDT-SWAP'):
    write(f'{fam.split("|")[1]}_资金费_OKX.csv', ['time_utc', 'funding_rate', 'realized_rate'],
          [[iso(a), b, c] for a, b, c in J['fund'][fam]], 'OKX 只给最近 3 个月左右;用来补 Binance 12 月那几天')
found = [['Binance', s, 'PERPETUAL', '(数据站上有资金费文件)', ''] for s in J['binance_stock']] + J['found']
for r in found:
    if r[4] and str(r[4]).isdigit(): r[4] = iso(r[4])
write('股票类永续_摸底.csv', ['交易所', '合约', '类型', '状态', '上线时间'], found,
      'Binance 的接口连不上，名单取自数据站里有哪些资金费文件夹;SPXUSDT 在 Binance、OKX、Bitget 上都是一只叫 SPX6900 的币，不是标普 500')
for s in J['binance_stock']:
    fr = []
    for fp in sorted(glob.glob(f'{SRC}/fundingRate/{s}/*.csv')): fr += [[iso(r[0]), r[2], ''] for r in rows_of(fp)]
    write(f'{s}_资金费_Binance.csv', ['time_utc', 'funding_rate', 'mark_price'], fr)
for k, v in J['fund'].items():
    ex, sym = k.split('|')
    if sym in ('BTC-USDT-SWAP', 'ETH-USDT-SWAP'): continue
    write(f'{sym}_资金费_{ex}.csv', ['time_utc', 'funding_rate', 'realized_rate'], [[iso(a), b, c] for a, b, c in v])
with open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8') as f:
    f.write(f'''# 永续合约补的几样 · 数据-1 · 取于 {J["fetched_utc"][:16].replace("T", " ")} UTC(回《1024》第一段 /《1141》)

> **三秒版：五样都取到了，只有两处和原脚本不一样。**
> 1. **Binance、Bybit 的接口在我们能用的机器上都连不上**(Binance 回「所在地区受限」,Bybit 回「这个国家被封」)。
>    - Binance 的数改从 Binance 官方公开数据站 data.binance.vision 取，内容是同一份历史;
>    - Bybit 的那几样换成 Bitget(OKX 照取)。
> 2. **Binance 的资金费按月打包，12 月要等月底才出**,所以 Binance 的 BTC、ETH 资金费只到 2026-11-30。12 月这几天先用 OKX 的(交易所不同，费率会有差别)。

- 标记价格 15 分钟线：数据站最早只有 **2020-01 起**的(原脚本想从 2019-09 / 2019-11 上线那天起),前面 4 个月没有。
- 杠杆分档：OKX、Bitget 两家，没有 Bybit。
- 股票类永续:Binance、OKX、Bitget 上都有 QQQ、SPY、TQQQ、SQQQ、NVDA、TSLA 的 U 本位永续;OKX 还有 US100、US500,Bitget 还有 NDX100。
  - **注意 SPXUSDT / SPX-USDT-SWAP 不是标普 500**,是一只叫 SPX6900 的币。
- 时间一律 UTC。只做内部研究。

## 文件
''' + '\n'.join('- ' + x for x in LOG) + '\n\n脚本:`probe/永续_1209/数据1/拼永续补_数据1_1209.py`(拼)。浏览器里取文件的那段写在脚本开头的说明里。\n')
print('\n'.join(LOG))
