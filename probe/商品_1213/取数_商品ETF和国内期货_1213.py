"""《1261》预备-商品 · 取数（在 Lin 那台电脑上跑，只用 Python 自带的库，不用装东西）

跑法（在仓库根目录）：
    git pull
    export POLYGON_PROXY_KEY=你的key      # 只有第一部分要；key 只放环境变量，不写进文件
    python3 probe/商品_1213/取数_商品ETF和国内期货_1213.py
    git add market_ext_1105/商品_1213 && git commit -m "商品 ETF + 国内期货逐合约日线" && git push

拉两样（跑过的会跳过，断了重跑接着拉）：
 1. 商品 ETF 日线（Polygon，和 market_etf_1106 同一个入口）：2004 起，拆股前后两套价格 + 拆股、分红记录。
 2. 国内商品期货：每个合约单独一条的日线（新浪公开接口，不用钥匙），24 个品种、2005~2027 年每个月份都试一遍，
    取不到的跳过；另拉新浪拼好的连续合约（品种代码后加 0）当对照。
大约 30~60 分钟，主要花在第 2 部分（每个请求之间停 0.4 秒，别把接口打限流）。
"""
import csv, gzip, json, os, sys, time, urllib.parse, urllib.request, datetime as dt

OUT = 'market_ext_1105/商品_1213/'
TODAY = dt.date.today().isoformat()
LOG = []

ETFS = ['GLD', 'IAU', 'SLV', 'PPLT', 'PALL', 'USO', 'BNO', 'UNG', 'UGA', 'DBC', 'GSG', 'PDBC',
        'DBA', 'DBB', 'DBE', 'DBO', 'DBP', 'CPER', 'CORN', 'SOYB', 'WEAT']

# 品种：代码 → (中文名, 交易所)。郑商所（CZCE）新浪上可能是 4 位或 3 位年月，两种都试。
VARS = {'AU': ('沪金', 'SHFE'), 'AG': ('沪银', 'SHFE'), 'CU': ('沪铜', 'SHFE'), 'AL': ('沪铝', 'SHFE'),
        'ZN': ('沪锌', 'SHFE'), 'RB': ('螺纹钢', 'SHFE'), 'HC': ('热卷', 'SHFE'), 'RU': ('橡胶', 'SHFE'),
        'FU': ('燃料油', 'SHFE'), 'SC': ('原油', 'INE'),
        'I': ('铁矿石', 'DCE'), 'J': ('焦炭', 'DCE'), 'JM': ('焦煤', 'DCE'), 'M': ('豆粕', 'DCE'),
        'Y': ('豆油', 'DCE'), 'P': ('棕榈油', 'DCE'), 'C': ('玉米', 'DCE'), 'A': ('豆一', 'DCE'),
        'L': ('塑料', 'DCE'), 'PP': ('聚丙烯', 'DCE'),
        'SR': ('白糖', 'CZCE'), 'CF': ('棉花', 'CZCE'), 'TA': ('PTA', 'CZCE'), 'MA': ('甲醇', 'CZCE'),
        'RM': ('菜粕', 'CZCE'), 'OI': ('菜油', 'CZCE')}
YEARS = range(2005, 2028)


def http(url, headers=None, tries=4, raw=False):
    err = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', **(headers or {})})
            with urllib.request.urlopen(req, timeout=40) as r:
                b = r.read()
                return b.decode('utf-8', 'replace') if raw else json.loads(b)
        except Exception as e:
            err = e
            time.sleep(2 + 3 * k)
    LOG.append(f'失败 {url.split("apiKey")[0]} {err}')
    return None


# ---------------- 1. 商品 ETF（Polygon） ----------------
def part1():
    key = os.environ.get('POLYGON_PROXY_KEY')
    if not key:
        print('没设 POLYGON_PROXY_KEY，跳过第 1 部分（ETF）'); LOG.append('第 1 部分跳过：没设 key'); return
    base = os.environ.get('POLYGON_PROXY_BASE', 'http://44.219.45.87:8081')
    hd = {'X-API-KEY': key, 'Authorization': f'Bearer {key}'}

    def pg(path, params):
        url = f'{base}{path}?' + urllib.parse.urlencode({**params, 'apiKey': key})
        out = []
        while url:
            j = http(url, hd)
            if not j:
                return None
            out += j.get('results') or []
            nx = j.get('next_url')
            url = (nx + ('&' if '?' in nx else '?') + 'apiKey=' + urllib.parse.quote(key)) if nx else None
        return out

    d = OUT + 'ETF_Polygon/'
    os.makedirs(d, exist_ok=True)
    for t in ETFS:
        f = f'{d}{t}.json.gz'
        if os.path.exists(f):
            print('已有', t); continue
        rec = {'symbol': t, 'retrieved_at': TODAY, 'source': 'Polygon /v2/aggs 日线'}
        for adj in ('false', 'true'):
            rec[f'bars_adjusted_{adj}'] = pg(f'/v2/aggs/ticker/{t}/range/1/day/2004-01-01/{TODAY}',
                                             {'adjusted': adj, 'sort': 'asc', 'limit': 50000})
        rec['splits'] = pg('/v3/reference/splits', {'ticker': t, 'limit': 1000})
        rec['dividends'] = pg('/v3/reference/dividends', {'ticker': t, 'limit': 1000})
        n = len(rec['bars_adjusted_false'] or [])
        with gzip.open(f, 'wt', encoding='utf-8') as g:
            json.dump(rec, g, ensure_ascii=False)
        print(t, n, '根')
        LOG.append(f'ETF {t}: {n} 根, 拆股 {len(rec["splits"] or [])} 次')


# ---------------- 2. 国内期货（新浪） ----------------
SINA = 'https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20_{s}{t}=/InnerFuturesNewService.getDailyKLine'


def sina(sym):
    t = dt.date.today().strftime('%Y_%m_%d')
    txt = http(SINA.format(s=sym, t=t) + '?' + urllib.parse.urlencode({'symbol': sym, 'type': t}), raw=True)
    time.sleep(0.4)
    if not txt or '(' not in txt:
        return []
    body = txt[txt.find('(') + 1: txt.rfind(')')]
    try:
        j = json.loads(body)
    except Exception:
        return []
    return j if isinstance(j, list) else []


def save(path, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['date', 'open', 'high', 'low', 'close', 'volume', 'open_interest', 'settle'])
        for r in rows:
            w.writerow([r.get('d'), r.get('o'), r.get('h'), r.get('l'), r.get('c'), r.get('v'), r.get('p'), r.get('s')])


def part2():
    summary = []
    for v, (name, ex) in VARS.items():
        d = f'{OUT}国内期货_新浪/{v}/'
        os.makedirs(d, exist_ok=True)
        got = 0
        # 新浪拼好的连续（对照用，不拿它算盈亏）
        c0 = f'{d}{v}0_新浪连续.csv'
        if not os.path.exists(c0):
            save(c0, sina(f'{v}0'))
        for y in YEARS:
            for m in range(1, 13):
                code = f'{v}{y % 100:02d}{m:02d}'
                f = f'{d}{code}.csv'
                if os.path.exists(f) or os.path.exists(f + '.none'):
                    got += os.path.exists(f); continue
                rows = sina(code)
                if not rows and ex == 'CZCE':
                    rows = sina(f'{v}{y % 10}{m:02d}')
                    # 3 位写法分不清 2005 还是 2015：只认最后交易日落在这一年左右的
                    if rows and not str(rows[-1].get('d', ''))[:4] in (str(y), str(y - 1)):
                        rows = []
                if rows:
                    save(f, rows); got += 1
                else:
                    open(f + '.none', 'w').close()   # 记下「试过、没有」，重跑不再试
        summary.append(f'{v} {name}（{ex}）：{got} 个合约')
        print(summary[-1])
    LOG.extend(summary)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    part1()
    part2()
    with open(OUT + '取数记录.txt', 'w', encoding='utf-8') as f:
        f.write(f'取数日期 {TODAY}\n' + '\n'.join(LOG) + '\n')
    print('完成。记录在', OUT + '取数记录.txt')
