# 1241 第二批：港股复权因子（合股/供股/拆股都在里面）、港股通南向名单、A 股 60 分钟线试 3 只。
# Tushare 数据，经 000666.site 转售接口。token 用环境变量 TS_TOKEN 传，不进仓库。
# 输出到 market_cn_第二批_1221/（第一批 market_cn_1213/ 不动）。已有的文件跳过，断了重跑接着来。
import os, time, requests, pandas as pd
T = os.environ['TS_TOKEN']; HOST = 'http://data.000666.download/dataapi'
OUT = 'market_cn_第二批_1221/'; GAP = float(os.environ.get('TS_GAP', '0.26'))
for d in ['hk_adjfactor', 'hk_ggt', 'a_60min']: os.makedirs(OUT + d, exist_ok=True)
LOG = open(OUT + '取数记录.txt', 'a', encoding='utf-8')
def log(m): print(m, flush=True); LOG.write(m + '\n'); LOG.flush()
_last = [0.0]
def call(api, params, fields=''):
    for i in range(8):
        w = GAP - (time.time() - _last[0])
        if w > 0: time.sleep(w)
        _last[0] = time.time()
        try:
            j = requests.post(HOST, json={'api_name': api, 'token': T, 'params': params, 'fields': fields}, headers={'Accept-Encoding': 'gzip'}, timeout=90).json()
            if j.get('code') == 0:
                d = j['data']; return pd.DataFrame(d['items'], columns=d['fields'])
            if j.get('code') == 40203: time.sleep(15); continue
            log(f'   {api} {params} {j.get("code")} {j.get("msg","")[:80]}')
        except Exception as e: log(f'   {api} {params} 异常 {e}')
        time.sleep(3 * (i + 1))
    raise RuntimeError(f'{api} {params} 8 次失败')

# 1) 港股复权因子：每只一个文件（3,536 只，含退市）
hk = pd.read_csv('market_cn_1213/hk_list.csv', dtype=str)
n_ok = n_empty = 0
for c in hk.ts_code:
    f = f'{OUT}hk_adjfactor/{c}.csv'
    if os.path.exists(f): n_ok += 1; continue
    try: df = call('hk_adjfactor', {'ts_code': c})
    except Exception as e: log(f'hk_adjfactor {c} 失败 {e}'); continue
    df.to_csv(f, index=False); n_ok += 1
    if len(df) == 0: n_empty += 1
    if n_ok % 300 == 0: log(f'hk_adjfactor 进度 {n_ok}/{len(hk)}')
log(f'hk_adjfactor 完：{n_ok} 只，其中空的 {n_empty} 只')

# 2) 港股通南向名单：按港股交易日，沪 SH_HK、深 SZ_HK 各一次
cal = pd.concat([call('hk_tradecal', {'start_date': f'{y}0101', 'end_date': f'{y}1231'}) for y in (2025, 2026)])
days = sorted(cal[cal.is_open.astype(int) == 1].cal_date.astype(str))
days = [d for d in days if '20250501' <= d <= time.strftime('%Y%m%d')]
first = None
for d in days:
    f = f'{OUT}hk_ggt/{d}.csv'
    if os.path.exists(f): first = first or d; continue
    df = pd.concat([call('stock_hsgt', {'type': t, 'trade_date': d}) for t in ('SH_HK', 'SZ_HK')])
    if len(df) == 0 and first is None: continue
    first = first or d; df.to_csv(f, index=False)
log(f'港股通南向名单：{first} 起，{len(os.listdir(OUT + "hk_ggt"))} 天')

# 3) A 股 60 分钟线试 3 只：茅台、平安银行、宁德时代；按年取，取到能取的最早
for c in ['600519.SH', '000001.SZ', '300750.SZ']:
    f = f'{OUT}a_60min/{c}.csv.gz'
    if os.path.exists(f): continue
    parts = []
    for y in range(2005, 2027):
        df = call('stk_mins', {'ts_code': c, 'freq': '60min', 'start_date': f'{y}-01-01 09:00:00', 'end_date': f'{y}-12-31 15:00:00'})
        if len(df): parts.append(df)
    df = pd.concat(parts).drop_duplicates('trade_time').sort_values('trade_time') if parts else pd.DataFrame()
    df.to_csv(f, index=False, compression='gzip')
    log(f'60分钟 {c}: {len(df)} 根，{df.trade_time.min() if len(df) else "-"} 起')
log('==== 第二批完 ====')
