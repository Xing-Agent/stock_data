#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""手册 853 / 857:2005–2014 个股 1 小时线(只要常规时段)。
原料:Polygon 30 分钟线，原始价(adjusted=false),取数时已只留美东 09:30–16:00。
切法和《318》1119 全量一样(常规时段那一段):
  09:30–10:30 … 14:30–15:30,15:30–16:00 是半根;一天 7 根。
  半日交易日(13:00 收盘)到 12:30–13:00 为止,13:00 以后零星的成交(收盘后的补报)丢掉。
  哪些天是半日，从数据里认:13:30 以后的成交量不到全天一成的交易日(正常日是三成多，半日几乎为零，分得很开)。
  (不用 13:00 当界：半日那天 13:00 那根里有收盘集合竞价的成交，有时会超过一成。)
折算(拆股 / 并股):
  · 池子里本来就有的票：研究库日线的 split_coefficient(和 1119 一样);
  · 池子里缺的退市票：研究库没有日线，用 Polygon 自己的拆股记录(/v3/reference/splits),只认落在这只票取数区间里的;
  · 每条拆股都拿价格核：生效日前最后一根收盘 ÷ 生效日第一根开盘，应约等于 旧股数 ÷ 新股数。
      对得上 → 折;记录那天没跳、前后 5 个交易日里有一天对得上 → 挪到那天折;
      那天价格根本没跳 → 不折;跳了但幅度对不上 → 照记录折，标「要人看」。
  折算价 = 原始价 ÷ adj_factor,折算量 = 原始量 × adj_factor,adj_factor = 这根之后所有拆股的(新股数 ÷ 旧股数)之积。
  折完以后隔夜开盘比前收涨过 60% 或跌过 40% 的，列在说明里(可能是漏记的拆股，也可能是真行情)。
省内存的做法：三步走，每步只拿一部分进内存。
  1. 扫一遍原料，算每天 13:00 以后的成交量占比 → 认半日交易日;
  2. 每个原料文件单独拼成 1 小时线(原始价),写中间文件;
  3. 按代码分组读回中间文件，折算、核拆股、写说明，再按年合并。
用法:python3 build_853.py JOBS_JSON SPLITS_CSV_GZ OUT_DIR WORK_DIR raw1.json.gz raw2.json.gz ...
  JOBS_JSON:[[symbol, polygon_ticker, from, to], ...]
"""
import csv, gzip, json, os, re, sys, glob, gc
from collections import defaultdict
import numpy as np, pandas as pd
import pyarrow as pa, pyarrow.parquet as pq, pyarrow.dataset as ds

R = '/home/claude/stock_data'
JOBS, SPL, OUT, WORK = sys.argv[1:5]; RAWS = sys.argv[5:]
os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True)
TO = {(s, t, a): b for s, t, a, b in json.load(open(JOBS))}
PS = defaultdict(list)
for l in gzip.open(SPL, 'rt'):
    t, d, f, to = l.strip().split(','); PS[t].append((d, float(to) / float(f)))
KEY = re.compile(r'"([^"|]+)\|([^"|]+)\|(\d{4}-\d\d-\d\d)":\[')


def entries(fp):
    """一个键一个键地读，不把整份 JSON 变成 Python 对象"""
    txt = gzip.open(fp, 'rt').read()
    ms = list(KEY.finditer(txt))
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(txt)
        body = txt[m.end() - 1:end].rstrip().rstrip(',').rstrip('}').rstrip()
        arr = np.array(json.loads(body), dtype='float64').reshape(-1, 7)
        yield m.group(1), m.group(2), m.group(3), arr
    del txt


def et_frame(s, t, a, arr):
    b = TO.get((s, t, a))
    if b is None: print('不在 jobs 里', s, t, a); return None
    df = pd.DataFrame(arr, columns=['m', 'o', 'h', 'l', 'c', 'v', 'n'])
    df['dt'] = pd.to_datetime(df['m'].astype('int64') * 60, unit='s', utc=True).dt.tz_convert('America/New_York')
    df['d'] = df['dt'].dt.strftime('%Y-%m-%d')
    df = df[(df['d'] >= a) & (df['d'] <= b)].copy()
    df['mins'] = df['dt'].dt.hour * 60 + df['dt'].dt.minute
    return df


# ---- 1. 半日交易日 ----
ef = f'{WORK}/半日交易日.json'
if os.path.exists(ef): EARLY = json.load(open(ef))
else:
    tot = defaultdict(float); late = defaultdict(float); cnt = defaultdict(int)
    for fp in RAWS:
        for s, t, a, arr in entries(fp):
            df = et_frame(s, t, a, arr)
            if df is None or df.empty: continue
            g = df.groupby('d')['v'].sum(); gl = df[df.mins >= 810].groupby('d')['v'].sum(); gc_ = df.groupby('d').size()
            for d, v in g.items(): tot[d] += v; cnt[d] += gc_[d]
            for d, v in gl.items(): late[d] += v
        gc.collect()
    EARLY = sorted(d for d in tot if late[d] < 0.1 * tot[d] and cnt[d] > 50)
    json.dump(EARLY, open(ef, 'w'))
print('半日交易日', len(EARLY), EARLY)
ES = set(EARLY)

# ---- 2. 每个原料文件拼成 1 小时线(原始价) ----
for fp in RAWS:
    of = f'{WORK}/h_{os.path.basename(fp).split(".")[0]}.parquet'
    if os.path.exists(of): continue
    parts = []
    for s, t, a, arr in entries(fp):
        df = et_frame(s, t, a, arr)
        if df is None or df.empty: continue
        df = df[~(df['d'].isin(ES) & (df.mins >= 780))]
        k = (df.mins - 570) // 60
        df['start'] = df['dt'].dt.normalize() + pd.to_timedelta(570 + 60 * k, unit='m')
        g = df.sort_values('m').groupby('start', sort=True)
        H = g.agg(open=('o', 'first'), high=('h', 'max'), low=('l', 'min'), close=('c', 'last'), volume=('v', 'sum'), trades=('n', 'sum'),
                  bars30=('o', 'size')).reset_index()
        H['symbol'] = s; H['source_ticker'] = t; H['seg_from'] = a; H['seg_to'] = TO[(s, t, a)]
        H['time_utc'] = H['start'].dt.tz_convert('UTC'); H['date_et'] = H['start'].dt.strftime('%Y-%m-%d')
        parts.append(H.drop(columns='start'))
    P = pd.concat(parts, ignore_index=True)
    P['trades'] = P['trades'].astype('int64'); P['bars30'] = P['bars30'].astype('int32')
    P.to_parquet(of, index=False); print('中间文件', of, len(P), P.symbol.nunique()); del P, parts; gc.collect()


# ---- 3. 按代码折算 ----
# 研究库日线的拆股系数：2016 以前在 exam_pre2016_1107,2016 以后在 exam_1042,其余票在 market_ext_1105,三处合起来
# 再加上《417》《142》日线核查里定成「漏记拆股」的(研究库源头还没改，先在这里补;系数是「之前价格乘几」,拆股比例 = 1 ÷ 系数)
PATCH = defaultdict(list)
for f in ('优先核的47处_1123.csv', '剩下的142处_1129.csv'):
    for x in csv.DictReader(open(f'{R}/market_ext_1105/日线修正_1123/{f}', encoding='utf-8-sig')):
        if x['结论'] == '漏记拆股' and x['系数']: PATCH[x['代码']].append((x['日期'], round(1 / float(x['系数']), 6)))
# Yahoo 拆股记录(《562》扫过的 1,514 只):只用整比例的(比例不整的是分拆折算，不在这里折)
YS = {}
_y = json.load(gzip.open(os.path.join(os.path.dirname(SPL), 'yahoo_splits_562.json.gz')))['YS2']
for t, L in _y.items():
    YS[t] = [(d, n / dd) for d, n, dd in L if max(n, dd) <= 20 and n != dd]


def lib_splits(sym):
    ev = []; found = False
    for p in (f'{R}/market_ext_1105/{sym}/daily.json.gz', f'{R}/exam_pre2016_1107/{sym}/daily.json.gz', f'{R}/exam_1042/{sym}/daily.json'):
        if os.path.exists(p):
            found = True
            D = json.load(gzip.open(p)) if p.endswith('gz') else json.load(open(p)); D = D['data'] if isinstance(D, dict) else D
            ev += [(x['date'], float(x['split_coefficient'])) for x in D if x.get('split_coefficient') not in (None, 1, 1.0)]
    if not found: return None, None
    src = '研究库日线'
    if PATCH.get(sym): ev += PATCH[sym]; src += ' + 日线核查补的'
    return sorted(set(ev)), src


# 人工核过、Polygon 拆股记录里漏了的拆股(《857》大跳空逐处核：比例正好、公司公告查得到)
MANUAL = {'SPF': [('2005-08-30', 2.0)],    # Standard Pacific 1 拆 2(ISE 期权调整公告 2005-138)
          'HANS': [('2006-07-10', 4.0)],   # Hansen Natural 1 拆 4(2006-06-12 的 8-K)
          'LIFE': [('2008-05-28', 2.0)],   # 当时叫 Invitrogen(IVGN), 1 拆 2(公司公告)
          'USTR': [('2011-06-01', 2.0)],   # United Stationers 1 拆 2(2011-03-01 公告)
          'RKT__201507': [('2014-08-28', 2.0)],  # Rock-Tenn 1 拆 2(2014-07-28 公告)
          'VMED': [('2006-04-03', 2.5)],   # 当时叫 NTL(NTLI):和 Telewest 合并，每股老 NTL 换 2.5 股(ISE 期权调整公告 2006-040);价格在这天跳
          # 池子里的票，研究库日线和 Polygon 都没记(研究库日线也该补，已列给主 chat)
          'ANTM': [('2005-06-01', 2.0)],   # 当时叫 WellPoint(WLP),1 拆 2(2005 年 8-K)
          'NVRI': [('2007-03-27', 2.0)],   # 当时叫 Harsco(HSC),1 拆 2(2007 年 8-K)
          'TTE': [('2006-05-23', 2.0)],
          'ECA': [('2005-05-23', 2.0)],    # EnCana 1 拆 2(ISE 期权调整公告 2005-61)
          'SWM': [('2012-08-22', 2.0)],    # Schweitzer-Mauduit 1 拆 2(2012 年公告)
          'TECK': [('2007-05-11', 2.0)],   # 当时叫 Teck Cominco(TCK),1 拆 2(2007 年 6-K)
          'UA': [('2012-07-10', 2.0)],     # Under Armour 1 拆 2(2012 年 8-K:6-25 登记，7-09 派股)
          'LCII': [('2005-09-08', 2.0)],   # 当时叫 Drew Industries(DW),1 拆 2(2005 年 8-K)
          'WKC': [('2005-02-16', 2.0), ('2009-12-08', 2.0)],  # 当时叫 World Fuel(INT),两次 1 拆 2(CME 公告 2009-12-08)
          'TDS': [('2005-05-16', 2.0)],    # TDS 每股派 1 股特别普通股(TDS.S),相当于 1 拆 2(2005 年 8-K)
          'NCS': [('2010-03-08', 0.2)]}    # NCI Building Systems 5 并 1(2010 年 8-K)    # 当时叫 Total(TOT),ADR 1 拆 2(普通股 1 拆 4 时 ADR 比例跟着改，F-6 申报)
# 代码当时指的是别的公司的那几段，丢掉(换成当时真正的代码另取):
#   WEX 2013-04-15 以前的 WEX 是 Winland Electronics,真正的 WEX(Wright Express)那时叫 WXS
#   MS 2006-01-17 以前的 MS 是别的证券，摩根士丹利那时叫 MWD(和日线修正《三只票的修正》一致)
#   T 2005-12-01 以前的 T 是老 AT&T 公司，现在的 AT&T 那时叫 SBC
#   MGM 2005-05-02 以前的 MGM 是米高梅电影公司，美高梅那时叫 MGG
#   RBC 用 ROLL 取到的是 RBC Bearings,池子里的 RBC 是 Regal Beloit(当时代码就是 RBC)
WRONG = {'WEX': ('WEX', '2013-04-15'), 'MS': ('MS', '2006-01-17'), 'T': ('T', '2005-12-01'), 'MGM': ('MGM', '2005-05-02'), 'RBC': ('ROLL', '9999')}
# 不认的拆股记录(核过是重复记的)
BLOCK = {('ETFC', '2010-06-30')}   # 1 并 10 只有一次(2010-06-02),Polygon/Yahoo 又记了一条 06-30
# 和池子里重复的(同一只证券，池子里用的是后来的代码),这里不出，以池子那份为准
DROP = set(json.load(open(f'{WORK}/drop.json'))) if os.path.exists(f'{WORK}/drop.json') else set()
spy = json.load(gzip.open(f'{R}/market_etf_1106/SPY/daily.json.gz'))['data']
CAL = [x['date'] for x in spy if '2005-01-01' <= x['date'] <= '2014-12-31']
mids = sorted(glob.glob(f'{WORK}/h_*.parquet'))
dset = ds.dataset(mids)
syms = sorted(set(pa.concat_arrays([pq.read_table(f, columns=['symbol'])['symbol'].combine_chunks() for f in mids]).to_pylist()))
# 改名重复：老代码那段并到新代码名下(同一家公司换了代码),当时代码一列会写成 老→新
MERGE = json.load(open(f'{WORK}/merge.json')) if os.path.exists(f'{WORK}/merge.json') else {}
OLD = defaultdict(list)
for a, b in MERGE.items(): OLD[b].append(a)
syms = sorted({MERGE.get(x, x) for x in syms} - DROP)
print('只数', len(syms), '去掉和池子重复的', len(DROP), '改名并过去的', len(MERGE))
info = []; CH = 150
cols = ['symbol', 'time_utc', 'session', 'open', 'high', 'low', 'close', 'volume', 'open_adj', 'high_adj', 'low_adj', 'close_adj', 'volume_adj',
        'adj_factor', 'trades', 'bars30', 'source_ticker']
for ci in range(0, len(syms), CH):
    chunk = syms[ci:ci + CH]
    T = dset.to_table(filter=ds.field('symbol').isin(chunk + [o for c in chunk for o in OLD.get(c, [])])).to_pandas()
    T['symbol'] = T['symbol'].map(lambda x: MERGE.get(x, x))
    outs = []
    for sym, part in T.groupby('symbol', sort=True):
        if sym in WRONG:
            wt, wd = WRONG[sym]; part = part[~((part.source_ticker == wt) & (part.date_et < wd))]
        part = part.sort_values('time_utc').drop_duplicates('time_utc').reset_index(drop=True)
        tick = part[['source_ticker', 'seg_from', 'seg_to']].drop_duplicates()
        ev, src = lib_splits(sym)
        # Polygon 拆股记录：用这只票(含改名前)第一天到最后一天的整段(取数只取了够流动性的年份，中间可能有空档，空档里的拆股也要折)
        lo_all, hi_all = part['date_et'].iloc[0], part['date_et'].iloc[-1]
        pev = [(d, r) for t in tick['source_ticker'].unique() for d, r in PS.get(t, []) if lo_all < d <= hi_all]
        for d, r in YS.get(sym, []):   # Yahoo 的(按研究库代码对)
            if lo_all < d <= hi_all and not any(abs(r / r2 - 1) < 0.02 and abs((pd.Timestamp(d) - pd.Timestamp(d2)).days) <= 15 for d2, r2 in pev): pev.append((d, r))
        if ev is None: ev, src = pev, 'Polygon 拆股记录'
        else:
            # 池子里的票：研究库日线的拆股系数为主，Polygon 记录里有、研究库前后 15 天内没有同比例的，也拿来核
            add = [(d, r) for d, r in pev if not any(abs(r / r2 - 1) < 0.02 and abs((pd.Timestamp(d) - pd.Timestamp(d2)).days) <= 15 for d2, r2 in ev)]
            # 2014 年以后的拆股也折(和 1119 一样折到今天的股数，两段才接得上)
            ev = [(d, r) for d, r in ev if lo_all < d] + add
            if add: src += ' + Polygon/Yahoo 补的'
        ev = [(d, r) for d, r in ev if 0.01 < r < 100 and (sym, d) not in BLOCK]   # 比例离谱的记录(比如 MOVE 2012-08-29 记成 500 并 1)不认
        if sym in MANUAL: ev += MANUAL[sym]; src += ' + 人工核过的补记'
        ev = sorted(set(ev))
        dts = part['date_et'].values; opn = part['open'].values; cls = part['close'].values
        ud = np.unique(dts); first = {d: i for i, d in reversed(list(enumerate(dts)))}
        def gap_at(d):
            i = first.get(d)
            return None if i is None or i == 0 else opn[i] / cls[i - 1]
        chk = []; use = []
        for d, r in ev:
            i0 = int(np.searchsorted(ud, d)); exp = 1 / r
            if i0 >= len(ud): use.append((d, r)); chk.append(f'{d}×{r:g}(在这段数据以后，照研究库折)'); continue
            if i0 == 0: use.append((d, r)); chk.append(f'{d}×{r:g}(在区间边上，核不了，照记录折)'); continue
            if (pd.Timestamp(ud[i0]) - pd.Timestamp(ud[i0 - 1])).days > 20:
                use.append((d, r)); chk.append(f'{d}×{r:g}(落在取数空档里，核不了，照记录折)'); continue
            gap = gap_at(ud[i0])
            if 0.75 < gap / exp < 1.33: use.append((ud[i0], r)); chk.append(f'{d}×{r:g}(跳 {gap:.3f},应 {exp:.3f})'); continue
            alt = None
            for x in ud[max(1, i0 - 5): i0 + 6]:
                g2 = gap_at(x)
                if g2 and 0.75 < g2 / exp < 1.33 and not any(u == x and abs(r2 / r - 1) < 0.02 for u, r2 in use): alt = (x, g2); break
            if alt: use.append((alt[0], r)); chk.append(f'{d}×{r:g}(记录那天没跳;{alt[0]} 跳 {alt[1]:.3f},应 {exp:.3f} → 日期挪到 {alt[0]})')
            elif 0.85 < gap < 1.18: chk.append(f'{d}×{r:g}(跳 {gap:.3f},应 {exp:.3f} ← 对不上:价格那天没跳，没折)')
            else: use.append((d, r)); chk.append(f'{d}×{r:g}(跳 {gap:.3f},应 {exp:.3f} ← 对不上:照记录折了，要人看)')
        fac = np.ones(len(part))
        for d, r in use: fac[dts < d] *= r
        part['adj_factor'] = fac
        for c in ('open', 'high', 'low', 'close'): part[c + '_adj'] = part[c] / fac
        part['volume_adj'] = part['volume'] * fac; part['session'] = 'regular'
        op = opn / fac; cl = cls / fac
        jj = np.where(dts[1:] != dts[:-1])[0] + 1
        big = [f'{dts[j]} {op[j] / cl[j - 1]:.2f}' for j in jj if not (0.6 < op[j] / cl[j - 1] < 1.6)]
        lo, hi = ud[0], ud[-1]; SD = set(ud); miss = [d for d in CAL if lo <= d <= hi and d not in SD]
        info.append(dict(代码=sym, 当时代码='→'.join(dict.fromkeys(tick['source_ticker'])), 起=lo, 止=hi, 行数=len(part), 有K线的交易日=len(ud),
                         缺的交易日数=len(miss), 缺天举例=';'.join(miss[:10]), 折算来源=src if ev else '', 拆股折算=';'.join(chk),
                         折完还剩的大跳空=';'.join(big[:8]) + (f' …共{len(big)}处' if len(big) > 8 else '')))
        part['y'] = part['date_et'].str[:4]
        outs.append(part[cols + ['y']])
    O = pd.concat(outs, ignore_index=True)
    for y, p in O.groupby('y'):
        os.makedirs(f'{WORK}/adj/y={y}', exist_ok=True)
        p[cols].to_parquet(f'{WORK}/adj/y={y}/c{ci:05d}.parquet', index=False)
    print('折算', ci, len(O)); del T, O, outs; gc.collect()

# 按年合并
for yd in sorted(glob.glob(f'{WORK}/adj/y=*')):
    y = yd.split('=')[-1]
    t = ds.dataset(sorted(glob.glob(f'{yd}/*.parquet'))).to_table().sort_by([('symbol', 'ascending'), ('time_utc', 'ascending')])
    pq.write_table(t, f'{OUT}/{y}.parquet', compression='zstd'); print(y, t.num_rows, len(set(t['symbol'].to_pylist())))
with open(f'{OUT}/说明_每只票.csv', 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.DictWriter(fh, fieldnames=list(info[0])); w.writeheader(); w.writerows(info)
json.dump(EARLY, open(f'{OUT}/半日交易日.json', 'w'))
bad = [r for r in info if '对不上' in r['拆股折算']]
print('只数', len(info), '有拆股', sum(1 for r in info if r['拆股折算']), '对不上', len(bad))
for r in bad[:30]: print(r['代码'], r['拆股折算'])
bj = [r for r in info if r['折完还剩的大跳空']]
print('还剩大跳空的票', len(bj))
for r in bj[:60]: print(r['代码'], r['折完还剩的大跳空'])
