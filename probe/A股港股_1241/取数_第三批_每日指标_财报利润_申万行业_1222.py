# 1241 第三批（预备-A股港股 12-21 17:10 提）：
#  ① daily_basic 每日指标（换手率、市值、市盈率、市净率…），2005 起，按交易日取，含退市股；
#  ② 财报：利润表归母净利润（income_vip）+ 扣非净利润（fina_indicator_vip），带公告日，2004 起，按报告期取；
#  ③ 申万 2021 行业分类及历史变更（index_classify + index_member_all，is_new=Y/N 都取）。
# Tushare 数据，经 000666.site 转售接口；token 用环境变量 TS_TOKEN 传，不进仓库。输出 market_cn_第三批_1222/。
import os, time, requests, pandas as pd
T = os.environ['TS_TOKEN']; HOST = 'http://data.000666.download/dataapi'
OUT = 'market_cn_第三批_1222/'; GAP = float(os.environ.get('TS_GAP', '0.26'))
for d in ['daily_basic', 'fin']: os.makedirs(OUT + d, exist_ok=True)
LOG = open(OUT + '取数记录.txt', 'a', encoding='utf-8')
def log(m): print(m, flush=True); LOG.write(m + '\n'); LOG.flush()
_last = [0.0]
def call(api, params, fields=''):
    for i in range(8):
        w = GAP - (time.time() - _last[0])
        if w > 0: time.sleep(w)
        _last[0] = time.time()
        try:
            j = requests.post(HOST, json={'api_name': api, 'token': T, 'params': params, 'fields': fields}, headers={'Accept-Encoding': 'gzip'}, timeout=120).json()
            if j.get('code') == 0:
                d = j['data']; return pd.DataFrame(d['items'], columns=d['fields'])
            if j.get('code') == 40203: time.sleep(15); continue
            log(f'   {api} {params} {j.get("code")} {j.get("msg","")[:80]}')
        except Exception as e: log(f'   {api} {params} 异常 {e}')
        time.sleep(3 * (i + 1))
    raise RuntimeError(f'{api} {params} 8 次失败')
def paged(api, params, fields='', page=4000):
    parts, off = [], 0
    while True:
        df = call(api, {**params, 'limit': page, 'offset': off}, fields)
        parts.append(df)
        if len(df) < page: break
        off += page
    return pd.concat(parts, ignore_index=True)

# ① 每日指标：按交易日，每年一个文件
cal = pd.concat([call('trade_cal', {'exchange': 'SSE', 'start_date': f'{y}0101', 'end_date': f'{y}1231'}) for y in range(2005, 2027)])
days = sorted(cal[cal.is_open.astype(int) == 1].cal_date.astype(str)); days = [d for d in days if d <= time.strftime('%Y%m%d')]
for y in range(2005, 2027):
    f = f'{OUT}daily_basic/{y}.csv.gz'
    if os.path.exists(f): continue
    df = pd.concat([paged('daily_basic', {'trade_date': d}) for d in days if d[:4] == str(y)], ignore_index=True)
    df.to_csv(f, index=False, compression='gzip'); log(f'daily_basic {y}: {len(df)} 行，{df.trade_date.nunique()} 天，{df.ts_code.nunique()} 只')

# ② 财报：按报告期（每季末），2004 起
periods = [f'{y}{md}' for y in range(2004, 2027) for md in ('0331', '0630', '0930', '1231') if f'{y}{md}' <= time.strftime('%Y%m%d')]
fi = f'{OUT}fin/income_归母净利润.csv.gz'
if not os.path.exists(fi):
    df = pd.concat([paged('income_vip', {'period': p}, 'ts_code,ann_date,f_ann_date,end_date,report_type,comp_type,update_flag,n_income_attr_p,n_income') for p in periods], ignore_index=True)
    df.to_csv(fi, index=False, compression='gzip'); log(f'income_vip: {len(df)} 行，{df.ts_code.nunique()} 只，报告期 {df.end_date.min()}~{df.end_date.max()}')
ff = f'{OUT}fin/fina_indicator_扣非净利润.csv.gz'
if not os.path.exists(ff):
    df = pd.concat([paged('fina_indicator_vip', {'period': p}, 'ts_code,ann_date,end_date,update_flag,profit_dedt,netprofit_yoy,dt_netprofit_yoy,roe') for p in periods], ignore_index=True)
    df.to_csv(ff, index=False, compression='gzip'); log(f'fina_indicator_vip: {len(df)} 行，{df.ts_code.nunique()} 只，报告期 {df.end_date.min()}~{df.end_date.max()}')

# ③ 申万 2021 行业
fc = f'{OUT}sw2021_行业表.csv'
cls = pd.concat([call('index_classify', {'level': lv, 'src': 'SW2021'}) for lv in ('L1', 'L2', 'L3')], ignore_index=True)
cls.to_csv(fc, index=False)
mem = []
for code in cls[cls.level == 'L1'].index_code:
    for nw in ('Y', 'N'): mem.append(paged('index_member_all', {'l1_code': code, 'is_new': nw}))
mem = pd.concat(mem, ignore_index=True).drop_duplicates()
mem.to_csv(f'{OUT}sw2021_成分及历史变更.csv.gz', index=False, compression='gzip')
log(f'申万2021：行业 {len(cls)} 个（L1 {sum(cls.level=="L1")}），成分记录 {len(mem)} 行，{mem.ts_code.nunique()} 只，其中已调出的 {(mem.is_new=="N").sum()} 行')
log('==== 第三批完 ====')
