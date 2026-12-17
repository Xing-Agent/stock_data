"""《1241》A 股、港股第一批：走 Tushare 数据的第三方转售接口（000666），在云端跑。
令牌不进仓库：从环境变量 TS_TOKEN 读。输出 market_cn_1213/。按交易日一天一次取全市场，断了重跑会跳过已取的年份。"""
import os, sys, json, gzip, time, urllib.request
import pandas as pd
TK = os.environ['TS_TOKEN']; HOST = 'data.000666.download'
OUT = 'market_cn_1213/'
_last=[0.0]
GAP=float(os.environ.get('TS_GAP','0.26'))  # 两次请求最少隔多久（秒），套餐有每分钟上限
def call(api, params, fields=''):
    for k in range(8):
        w=GAP-(time.time()-_last[0])
        if w>0: time.sleep(w)
        _last[0]=time.time()
        try:
            req = urllib.request.Request(f'http://{HOST}/dataapi', data=json.dumps({'api_name': api, 'token': TK, 'params': params, 'fields': fields}).encode(),
                                         headers={'Content-Type': 'application/json', 'Accept-Encoding': 'gzip'})
            b = urllib.request.urlopen(req, timeout=120).read()
            if b[:2] == b'\x1f\x8b': b = gzip.decompress(b)
            j = json.loads(b)
            if j.get('code') == 0:
                d = j['data']; return pd.DataFrame(d['items'], columns=d['fields'])
            print('  ', api, params, j.get('code'), j.get('msg')); time.sleep(15 if j.get('code')==40203 else 5 * (k + 1))
        except Exception as e:
            print('  ', api, params, str(e)[:100]); time.sleep(5 * (k + 1))
    raise RuntimeError(f'{api} {params} 失败')
def log(s):
    print(s, flush=True); open(OUT + '取数记录.txt', 'a', encoding='utf-8').write(s + '\n')
for d in ['a_daily', 'a_adjfactor', 'a_suspend', 'a_limit', 'a_index', 'hk_daily', 'hk_index']: os.makedirs(OUT + d, exist_ok=True)
TODAY = time.strftime('%Y%m%d')

# 名单
a = pd.concat([call('stock_basic', {'list_status': s}, 'ts_code,symbol,name,area,industry,market,exchange,list_status,list_date,delist_date') for s in 'LDP'])
a = a[a.exchange.isin(['SSE', 'SZSE'])]
a.to_csv(OUT + 'a_list.csv', index=False, encoding='utf-8-sig')
log(f'A 股名单：{len(a)} 只（上市 {(a.list_status=="L").sum()}，退市 {(a.list_status=="D").sum()}，暂停 {(a.list_status=="P").sum()}）')
if not os.path.exists(OUT + 'a_namechange.csv'):
    nc = []
    for i, c in enumerate(a.ts_code):
        nc.append(call('namechange', {'ts_code': c}, 'ts_code,name,start_date,end_date,ann_date,change_reason'))
    pd.concat(nc).to_csv(OUT + 'a_namechange.csv', index=False, encoding='utf-8-sig')
    log('A 股改名记录（看 ST）：取完')
h = pd.concat([call('hk_basic', {'list_status': s}) for s in 'LDP'])
h.to_csv(OUT + 'hk_list.csv', index=False, encoding='utf-8-sig')
log(f'港股名单：{len(h)} 只（上市 {(h.list_status=="L").sum()}，退市 {(h.list_status=="D").sum()}），带每手股数 trade_unit')

cal = call('trade_cal', {'exchange': 'SSE', 'start_date': '20040101', 'end_date': TODAY, 'is_open': '1'})
dates = sorted(cal.cal_date)
hcal = pd.concat([call('hk_tradecal', {'start_date': f'{y}0101', 'end_date': f'{y}1231', 'is_open': '1'}) for y in range(2004, int(TODAY[:4]) + 1)])
hdates = sorted(set(hcal.cal_date[hcal.cal_date <= TODAY]))
log(f'交易日：A 股 {len(dates)} 天，港股 {len(hdates)} 天')

def by_year(folder, api, ds, extra=None):
    for y in sorted({d[:4] for d in ds}):
        f = f'{OUT}{folder}/{y}.csv.gz'
        if os.path.exists(f): continue
        parts = []
        for d in [x for x in ds if x[:4] == y]:
            parts.append(call(api, {'trade_date': d, **(extra or {})}))
        df = pd.concat(parts); df.to_csv(f, index=False, compression='gzip')
        log(f'{folder} {y}: {len(df)} 行')
by_year('a_daily', 'daily', dates)
by_year('a_adjfactor', 'adj_factor', dates)
by_year('a_suspend', 'suspend_d', dates)
by_year('a_limit', 'stk_limit', dates)
by_year('hk_daily', 'hk_daily', hdates)
# 指数按 5 年一段取再拼起来（1217 晚补：index_global 每次最多 4000 行，一次取会把早年截掉）
def by_chunk(api, code):
    parts = [call(api, {'ts_code': code, 'start_date': f'{y}0101', 'end_date': f'{y+4}1231'}) for y in range(1965, 2030, 5)]
    df = pd.concat([p for p in parts if len(p)]).drop_duplicates('trade_date').sort_values('trade_date')
    return df
for c, n in [('000300.SH', '沪深300'), ('000905.SH', '中证500'), ('000852.SH', '中证1000'), ('000001.SH', '上证综指'), ('399006.SZ', '创业板指')]:
    df = by_chunk('index_daily', c); df.to_csv(f'{OUT}a_index/{c}_{n}.csv', index=False); log(f'{n}: {len(df)} 天，{df.trade_date.min()} 起')
for c, n in [('HSI', '恒生指数'), ('HKTECH', '恒生科技')]:
    try:
        df = by_chunk('index_global', c); df.to_csv(f'{OUT}hk_index/{n}.csv', index=False); log(f'{n}: {len(df)} 天，{df.trade_date.min() if len(df) else "-"} 起')
    except Exception as e: log(f'{n}: 取不到 {e}')
log('==== 完 ====')
