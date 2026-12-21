# 1241 第二批追加（12-21 预备-A股港股/Lin 同意）：A 股全市场 60 分钟线，含退市股，2009 年起（数据源最早 2009-01）。
# Tushare stk_mins，经 000666.site 转售接口；token 用环境变量 TS_TOKEN 传，不进仓库。
# 每次最多 8,000 行（约 6 年），所以每只票按 6 年一段取；先存每只一个临时文件（scratchpad），最后按年拼成 parquet。
import os, sys, time, requests, pandas as pd
T = os.environ['TS_TOKEN']; HOST = 'http://data.000666.download/dataapi'
TMP = os.environ['TMP60']; OUT = 'market_cn_60分钟_1221/'; GAP = float(os.environ.get('TS_GAP', '0.26'))
os.makedirs(TMP, exist_ok=True); os.makedirs(OUT, exist_ok=True)
LOG = open(OUT + '取数记录.txt', 'a', encoding='utf-8')
def log(m): print(m, flush=True); LOG.write(m + '\n'); LOG.flush()
_last = [0.0]
def call(api, params):
    for i in range(8):
        w = GAP - (time.time() - _last[0])
        if w > 0: time.sleep(w)
        _last[0] = time.time()
        try:
            j = requests.post(HOST, json={'api_name': api, 'token': T, 'params': params, 'fields': ''}, headers={'Accept-Encoding': 'gzip'}, timeout=120).json()
            if j.get('code') == 0:
                d = j['data']; return pd.DataFrame(d['items'], columns=d['fields'])
            if j.get('code') == 40203: time.sleep(15); continue
            log(f'   {params} {j.get("code")} {j.get("msg","")[:80]}')
        except Exception as e: log(f'   {params} 异常 {e}')
        time.sleep(3 * (i + 1))
    raise RuntimeError(f'{params} 8 次失败')

a = pd.read_csv('market_cn_1213/a_list.csv', dtype=str)
today = time.strftime('%Y%m%d'); n = 0; empty = []
for _, r in a.iterrows():
    c = r.ts_code; f = f'{TMP}/{c}.csv.gz'; n += 1
    if os.path.exists(f): continue
    y0 = max(2009, int(r.list_date[:4])); y1 = int((r.delist_date if isinstance(r.delist_date, str) and r.delist_date else today)[:4])
    if y1 < 2009: pd.DataFrame().to_csv(f, index=False, compression='gzip'); empty.append(c); continue
    parts = []
    for ys in range(y0, y1 + 1, 6):
        try: df = call('stk_mins', {'ts_code': c, 'freq': '60min', 'start_date': f'{ys}-01-01 09:00:00', 'end_date': f'{min(ys + 5, y1)}-12-31 15:00:00'})
        except Exception as e: log(f'{c} {ys} 失败 {e}'); parts = None; break
        if len(df) >= 8000: log(f'   {c} {ys} 满 8000 行，可能截断')
        if len(df): parts.append(df)
    if parts is None: continue
    df = pd.concat(parts).drop_duplicates('trade_time') if parts else pd.DataFrame()
    if len(df) == 0: empty.append(c)
    df.to_csv(f, index=False, compression='gzip')
    if n % 250 == 0: log(f'进度 {n}/{len(a)}')
log(f'取完：{n} 只，没有 60 分钟线的 {len(empty)} 只')

# 按年拼成 parquet
import glob
frames = [pd.read_csv(f) for f in glob.glob(f'{TMP}/*.csv.gz') if os.path.getsize(f) > 30]
allf = pd.concat([x for x in frames if len(x)]); allf['y'] = allf.trade_time.str[:4]
for y, g in allf.groupby('y'):
    g.drop(columns='y').sort_values(['ts_code', 'trade_time']).to_parquet(f'{OUT}{y}.parquet', index=False, compression='zstd')
    log(f'{y}: {len(g)} 根，{g.ts_code.nunique()} 只')
log('==== 完 ====')
