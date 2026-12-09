"""《1141》取数：永续合约要补的几样（在 Lin 那台电脑上跑，只用 Python 自带的库，不用装东西）

跑法（在仓库根目录）：
    python3 probe/永续_1209/取数_补到今天_1209.py
跑完把 market_ext_1105/币_永续补_1209/ 推到 GitHub。全程只读交易所的公开接口，不用登录、不用钥匙。

拉五样：
 1. BTC、ETH 资金费：Binance，从 2026-11-22 接着补到现在
 2. BTC、ETH 永续 15 分钟线：同上（接上 币_15分钟线和资金费_1122）
 3. BTC、ETH 标记价格 15 分钟线：Binance，从上线起（交易所按标记价格算强平，不是按成交价）
 4. 杠杆分档表（每档最多开几倍、维持保证金率）：Bybit、OKX 的公开接口（Binance 这张表要登录才给）
 5. 股票类永续摸底：Binance、Bybit、OKX、Bitget 上名字里带纳指 / QQQ / TQQQ / 标普的 U 本位永续有哪些；
    找到的再拉资金费历史（Binance、Bybit 两家能拉）
持仓量（OI）不在这里拉：data.binance.vision 的 metrics 每天一个文件，数据组 11-23 的脚本接着补就行。
"""
import json, os, re, time, csv, urllib.request, urllib.parse, datetime as dt

OUT = 'market_ext_1105/币_永续补_1209/'
os.makedirs(OUT, exist_ok=True)
LOG = []


def get(url, params=None, tries=4):
    if params:
        url = url + '?' + urllib.parse.urlencode(params)
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            err = e
            time.sleep(2 + 3 * k)
    LOG.append(f'失败 {url} {err}')
    return None


def ms(s):
    return int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)


def iso(m):
    return dt.datetime.fromtimestamp(m / 1000, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def write(name, header, rows):
    with open(OUT + name, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    LOG.append(f'{name}: {len(rows)} 行' + (f'，{rows[0][0]} ~ {rows[-1][0]}' if rows else ''))


def binance_funding(sym, start):
    rows, t = [], ms(start)
    while True:
        d = get('https://fapi.binance.com/fapi/v1/fundingRate', dict(symbol=sym, startTime=t, limit=1000))
        if not d: break
        rows += [[iso(x['fundingTime']), x['fundingRate'], x.get('markPrice', '')] for x in d]
        if len(d) < 1000: break
        t = d[-1]['fundingTime'] + 1; time.sleep(0.3)
    return rows


def binance_klines(path, sym, start, interval='15m'):
    rows, t = [], ms(start)
    now = int(time.time() * 1000)
    while t < now:
        d = get(f'https://fapi.binance.com/fapi/v1/{path}', dict(symbol=sym, interval=interval, startTime=t, limit=1500))
        if not d: break
        rows += [[iso(x[0]), x[1], x[2], x[3], x[4], x[5]] for x in d]
        if len(d) < 1500: break
        t = d[-1][0] + 1; time.sleep(0.25)
    return rows


# 1、2 资金费和永续 15 分钟线，接着 11-22 补
for s in ['BTCUSDT', 'ETHUSDT']:
    write(f'{s}_资金费_Binance_补1122起.csv', ['time_utc', 'funding_rate', 'mark_price'], binance_funding(s, '2026-11-22T00:00:00'))
    write(f'{s}_永续15分钟_Binance_补1122起.csv', ['time_utc', 'open', 'high', 'low', 'close', 'volume'],
          binance_klines('klines', s, '2026-11-22T00:00:00'))

# 3 标记价格 15 分钟线，从上线起
for s, st in [('BTCUSDT', '2019-09-08T00:00:00'), ('ETHUSDT', '2019-11-27T00:00:00')]:
    write(f'{s}_标记价格15分钟_Binance.csv', ['time_utc', 'open', 'high', 'low', 'close', 'unused'],
          binance_klines('markPriceKlines', s, st))

# 4 杠杆分档表
tiers = []
for s in ['BTCUSDT', 'ETHUSDT']:
    d = get('https://api.bybit.com/v5/market/risk-limit', dict(category='linear', symbol=s))
    for x in ((d or {}).get('result') or {}).get('list', []):
        tiers.append(['Bybit', s, x.get('riskLimitValue'), x.get('maxLeverage'), x.get('maintenanceMargin'), x.get('initialMargin')])
for fam in ['BTC-USDT', 'ETH-USDT']:
    d = get('https://www.okx.com/api/v5/public/position-tiers', dict(instType='SWAP', tdMode='isolated', instFamily=fam))
    for x in (d or {}).get('data', []):
        tiers.append(['OKX', fam, x.get('maxSz'), x.get('maxLever'), x.get('mmr'), x.get('imr')])
write('杠杆分档_Bybit_OKX.csv', ['交易所', '合约', '这一档的上限(Bybit=USDT金额;OKX=张数)', '最多几倍', '维持保证金率', '起始保证金率'], tiers)

# 5 股票类永续摸底
PAT = re.compile(r'(QQQ|TQQQ|NDX|NAS100|NASDAQ|US100|USTEC|SPX|SPY|US500|NVDA|TSLA)', re.I)
found = []
d = get('https://fapi.binance.com/fapi/v1/exchangeInfo')
for x in (d or {}).get('symbols', []):
    if PAT.search(x['symbol']) or PAT.search(x.get('baseAsset', '')):
        found.append(['Binance', x['symbol'], x.get('contractType'), x.get('status'), x.get('onboardDate')])
cur = ''
while True:
    d = get('https://api.bybit.com/v5/market/instruments-info', dict(category='linear', limit=1000, cursor=cur))
    r = (d or {}).get('result') or {}
    for x in r.get('list', []):
        if PAT.search(x['symbol']):
            found.append(['Bybit', x['symbol'], x.get('contractType'), x.get('status'), x.get('launchTime')])
    cur = r.get('nextPageCursor') or ''
    if not cur: break
d = get('https://www.okx.com/api/v5/public/instruments', dict(instType='SWAP'))
for x in (d or {}).get('data', []):
    if PAT.search(x['instId']):
        found.append(['OKX', x['instId'], x.get('ctType'), x.get('state'), x.get('listTime')])
d = get('https://api.bitget.com/api/v2/mix/market/contracts', dict(productType='USDT-FUTURES'))
for x in (d or {}).get('data', []):
    if PAT.search(x.get('symbol', '')):
        found.append(['Bitget', x['symbol'], x.get('symbolType'), x.get('symbolStatus'), x.get('launchTime')])
write('股票类永续_摸底.csv', ['交易所', '合约', '类型', '状态', '上线时间'], found)

for ex, sym, *_ in found:
    if ex == 'Binance':
        write(f'{sym}_资金费_Binance.csv', ['time_utc', 'funding_rate', 'mark_price'], binance_funding(sym, '2019-01-01T00:00:00'))
    elif ex == 'Bybit':
        rows, end = [], int(time.time() * 1000)
        for _ in range(200):
            d = get('https://api.bybit.com/v5/market/funding/history', dict(category='linear', symbol=sym, endTime=end, limit=200))
            lst = ((d or {}).get('result') or {}).get('list', [])
            if not lst: break
            rows += [[iso(int(x['fundingRateTimestamp'])), x['fundingRate'], ''] for x in lst]
            end = int(lst[-1]['fundingRateTimestamp']) - 1
            if len(lst) < 200: break
            time.sleep(0.3)
        write(f'{sym}_资金费_Bybit.csv', ['time_utc', 'funding_rate', 'mark_price'], sorted(rows))

with open(OUT + 'README.md', 'w', encoding='utf-8') as f:
    f.write('# 永续合约补的几样 · 取数 ' + dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC') + '（回《1141》）\n\n')
    f.write('脚本：`probe/永续_1209/取数_补到今天_1209.py`。时间一律 UTC。只做内部研究。\n\n## 拉到了什么\n')
    f.write('\n'.join('- ' + x for x in LOG) + '\n')
print('\n'.join(LOG))
