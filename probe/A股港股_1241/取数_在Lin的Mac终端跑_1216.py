"""《1241》A 股、港股第一批（数据-1 写，2026-12-16）

在 Lin 的 Mac「终端」里跑（要国内网络：BaoStock 和东方财富只有国内网络连得上）。
    pip3 install --user baostock pandas requests
    python3 取数_在Lin的Mac终端跑_1216.py
输出放到 ~/Downloads/market_cn_1213/，跑完数据-1 自己拿走、推仓库，Lin 不用管 git。
断了重跑同一行，已取到的跳过。A 股在美国连 BaoStock 慢（一只约 20 秒），用分片并行：
    for k in 0 1 2 3 4 5 6 7 8 9; do python3 取数_在Lin的Mac终端跑_1216.py a $k/10 & done; python3 取数_在Lin的Mac终端跑_1216.py hk; wait

取什么：
  A 股（BaoStock）：名单（含退市）、每只日线 2004 起【不复权】+ 停牌、ST、换手率，另一份复权因子；5 个指数日线；3 只票 60 分钟线试一下
  港股（东方财富公开接口）：名单（只有现在在交易的）、每只日线【不复权】、恒指和恒生科技日线
"""
import os, sys, time, json, datetime as dt
import pandas as pd

OUT = os.path.expanduser('~/Downloads/market_cn_1213/')
TODAY = dt.date.today().isoformat()
for d in ['a_daily', 'a_adjfactor', 'a_index', 'a_60min_试', 'hk_daily', 'hk_index']:
    os.makedirs(OUT + d, exist_ok=True)
LOG = open(OUT + '取数记录.txt', 'a', encoding='utf-8')


def log(s):
    print(s); LOG.write(s + '\n'); LOG.flush()


# ---------------- A 股：BaoStock ----------------
def part_a():
    import baostock as bs
    lg = bs.login()
    if lg.error_code != '0':
        log(f'BaoStock 登录失败：{lg.error_msg}'); return

    def q(rs):
        rows = []
        while rs.error_code == '0' and rs.next():
            rows.append(rs.get_row_data())
        return pd.DataFrame(rows, columns=rs.fields), rs.error_code, rs.error_msg

    SH = [a for a in sys.argv[1:] if '/' in a]
    # 1) 名单（含退市）：type 1=股票 2=指数；status 1=上市 0=退市
    lst, ec, em = q(bs.query_stock_basic())
    lst.to_csv(OUT + 'a_list_baostock原样.csv', index=False, encoding='utf-8-sig')
    st = lst[lst['type'] == '1'].copy()
    st = st[st['code'].str[:2].isin(['sh', 'sz'])]
    def board(c):
        n = c[3:]
        if n.startswith(('688', '689')): return '科创板'
        if n.startswith(('300', '301')): return '创业板'
        return '主板'
    st['板块'] = st['code'].map(board)
    st = st.rename(columns={'code': '代码', 'code_name': '名字', 'ipoDate': '上市日', 'outDate': '退市日'})
    st[['代码', '名字', '上市日', '退市日', '板块']].to_csv(OUT + 'a_list.csv', index=False, encoding='utf-8-sig')
    log(f'A 股名单：{len(st)} 只，其中已退市 {(st["退市日"] != "").sum()} 只')

    # 2) 每只日线（不复权）+ 停牌 + ST；复权因子
    F = 'date,code,open,high,low,close,preclose,volume,amount,turn,tradestatus,pctChg,isST'
    codes = st['代码'].tolist()
    SH = [a for a in sys.argv[1:] if '/' in a]          # 分片：python3 脚本 a 3/8 → 只取第 3 片（共 8 片）
    if SH:
        k, n = map(int, SH[0].split('/'))
        codes = codes[k::n]
    fail = []
    for i, c in enumerate(codes):
        f = f'{OUT}a_daily/{c}.csv'
        if not os.path.exists(f):
            for k in range(3):
                df, ec, em = q(bs.query_history_k_data_plus(c, F, start_date='2004-01-01', end_date=TODAY, frequency='d', adjustflag='3'))
                if ec == '0': break
                time.sleep(3)
            if ec != '0':
                fail.append((c, 'daily', em)); continue
            df.to_csv(f, index=False)
        fa = f'{OUT}a_adjfactor/{c}.csv'
        if not os.path.exists(fa):
            df, ec, em = q(bs.query_adjust_factor(code=c, start_date='1990-01-01', end_date=TODAY))
            if ec == '0': df.to_csv(fa, index=False)
            else: fail.append((c, 'adjfactor', em))
        if i % 100 == 0: log(f'A 股 {SH[0] if SH else ""} {i}/{len(codes)}')
    log(f'A 股日线完成，失败 {len(fail)} 只：{fail[:30]}')

    if SH and not SH[0].startswith('0/'):
        bs.logout(); return
    # 3) 指数
    IDX = {'sh.000300': '沪深300', 'sh.000905': '中证500', 'sh.000852': '中证1000', 'sh.000001': '上证综指', 'sz.399006': '创业板指'}
    for c, n in IDX.items():
        df, ec, em = q(bs.query_history_k_data_plus(c, 'date,code,open,high,low,close,preclose,volume,amount,pctChg', start_date='1990-01-01', end_date=TODAY, frequency='d'))
        df.to_csv(f'{OUT}a_index/{c}_{n}.csv', index=False)
        log(f'指数 {n}：{len(df)} 天，{df["date"].min() if len(df) else "-"} 起')

    # 4) 60 分钟线试 3 只
    for c in ['sh.600519', 'sz.300750', 'sz.000979']:
        df, ec, em = q(bs.query_history_k_data_plus(c, 'date,time,code,open,high,low,close,volume,amount', start_date='1999-01-01', end_date=TODAY, frequency='60', adjustflag='3'))
        df.to_csv(f'{OUT}a_60min_试/{c}.csv', index=False)
        log(f'60 分钟线 {c}：{len(df)} 根，{df["date"].min() if len(df) else "-"} ~ {df["date"].max() if len(df) else "-"}，{ec} {em}')
    bs.logout()


# ---------------- 港股：东方财富 ----------------
def part_hk():
    import requests
    S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0'
    def get(url, params):
        for k in range(4):
            try:
                r = S.get(url, params=params, timeout=30)
                if r.ok: return r.json()
            except Exception as e:
                pass
            time.sleep(3 + 5 * k)
        return None
    # 名单（东方财富只给现在在交易的；退市的港股免费接口没有）
    rows = []
    for pn in range(1, 40):
        j = get('https://push2.eastmoney.com/api/qt/clist/get', {'pn': pn, 'pz': 100, 'po': 1, 'np': 1, 'fltt': 2, 'invt': 2,
                 'fs': 'm:128 t:3,m:128 t:4,m:128 t:1,m:128 t:2', 'fields': 'f12,f14'})
        d = (j or {}).get('data') or {}
        if not d.get('diff'): break
        rows += [(x['f12'], x['f14']) for x in d['diff']]
        time.sleep(0.5)
    hk = pd.DataFrame(rows, columns=['代码', '名字']).drop_duplicates('代码')
    hk.to_csv(OUT + 'hk_list.csv', index=False, encoding='utf-8-sig')
    log(f'港股名单：{len(hk)} 只（只有现在在交易的）')
    K = 'https://push2his.eastmoney.com/api/qt/stock/kline/get'
    P = {'klt': 101, 'fqt': 0, 'beg': '20040101', 'end': '20500101', 'lmt': 1000000, 'fields1': 'f1,f2,f3',
         'fields2': 'f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61'}
    cols = ['date', 'open', 'close', 'high', 'low', 'volume', 'amount', 'amplitude', 'pct_chg', 'chg', 'turnover']
    fail = []
    for i, c in enumerate(hk['代码']):
        f = f'{OUT}hk_daily/{c}.csv'
        if os.path.exists(f): continue
        j = get(K, {**P, 'secid': f'116.{c}'})
        k = ((j or {}).get('data') or {}).get('klines')
        if k is None: fail.append(c); continue
        pd.DataFrame([x.split(',') for x in k], columns=cols).to_csv(f, index=False)
        time.sleep(0.5)
        if i % 200 == 0: log(f'港股 {i}/{len(hk)}')
    log(f'港股日线完成，失败 {len(fail)} 只：{fail[:30]}')
    for sid, n in [('100.HSI', '恒生指数'), ('124.HSTECH', '恒生科技')]:
        j = get(K, {**P, 'secid': sid, 'fqt': 0})
        k = ((j or {}).get('data') or {}).get('klines') or []
        pd.DataFrame([x.split(',') for x in k], columns=cols).to_csv(f'{OUT}hk_index/{n}.csv', index=False)
        log(f'{n}：{len(k)} 天，{k[0][:10] if k else "-"} 起')


if __name__ == '__main__':
    log(f'==== 开始 {dt.datetime.now()} ====')
    if 'hk' not in sys.argv[1:]: part_a()
    if 'a' not in sys.argv[1:]: part_hk()
    log(f'==== 结束 {dt.datetime.now()}，结果在 {OUT} ====')
