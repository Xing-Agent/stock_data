"""《1147》Lin 12-10 补的：资金费率在关键位置有没有用（BTC、ETH，2019-09 ~ 2026-12-08）
位置（都只用当天收盘及以前的 K 线）：
  底部 = 从一年内最高价跌了 ≥ a，且收盘在最近 60 天最低价上方 b 以内     三档 (a,b) = (25%,15%) / (30%,10%) / (35%,5%)
  顶部 = 收盘在一年内最高价下方 c 以内                                    三档 c = 15% / 10% / 5%
  下跌行情 = 收盘在 200 日线下方，且 200 日线比 k 天前低                   三档 k = 10 / 20 / 40
费率：最近 3 天平均（9 次结算）。
  相对分法：和它自己过去 N 天（不含当天）比排第几分位，N = 90 / 180 / 365；五档 <10% / 10~30% / 30~70% / 70~90% / >90%
  固定分法（对照）：年化 < −10% / −10~0 / 0~10% / 10~30% / > 30%
事件：同一格里冷却 7 天才算下一次。看之后 7 天、30 天的涨跌（收盘到收盘）。
费率数据：Binance 到 2026-11-30，12-01 起接 OKX（只影响最后几天）。
"""
import glob, json
import numpy as np, pandas as pd

D = 'market_ext_1105/币_15分钟线和资金费_1122/'
N2 = 'market_ext_1105/币_永续补_1209/'
OUT = 'probe/永续_1209/out/'
BUCK = ['很低(<10%)', '偏低(10~30%)', '中间(30~70%)', '偏高(70~90%)', '很高(>90%)']
FIXB = ['<−10%', '−10~0%', '0~10%', '10~30%', '>30%']


def load(sym):
    fs = sorted(glob.glob(f'{D}永续15分钟_Binance/{sym}_*.parquet'))
    b = pd.concat([pd.read_parquet(f)[['time_utc', 'open', 'high', 'low', 'close']] for f in fs])
    b2 = pd.read_csv(f'{N2}{sym}USDT_永续15分钟_Binance_补1122起.csv')
    b2['time_utc'] = pd.to_datetime(b2.time_utc, utc=True, format='ISO8601')
    b = pd.concat([b, b2[['time_utc', 'open', 'high', 'low', 'close']]]).drop_duplicates('time_utc').sort_values('time_utc')
    d = b.set_index('time_utc').resample('1D').agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
    f1 = pd.read_csv(f'{D}资金费_Binance/{sym}USDT_资金费.csv')[['time_utc', 'funding_rate']]
    f2 = pd.read_csv(f'{N2}{sym}USDT_资金费_Binance_补1122起.csv')[['time_utc', 'funding_rate']]
    f3 = pd.read_csv(f'{N2}{sym}-USDT-SWAP_资金费_OKX.csv')
    f3 = f3.rename(columns={f3.columns[0]: 'time_utc', f3.columns[1]: 'funding_rate'})[['time_utc', 'funding_rate']]
    f = pd.concat([f1, f2]); f['t'] = pd.to_datetime(f.time_utc, utc=True, format='ISO8601')
    f3['t'] = pd.to_datetime(f3.time_utc, utc=True, format='ISO8601'); f3 = f3[f3.t > f.t.max()]
    f = pd.concat([f, f3]).drop_duplicates('t').sort_values('t')
    f['r'] = f.funding_rate.astype(float)
    fd = f.set_index('t').r.resample('1D').mean()
    d['f3'] = fd.rolling(3).mean().reindex(d.index)          # 当天收盘时已结算完的最近 3 天平均
    d['f3ann'] = d.f3 * 3 * 365
    return d


def pct_rank(s, n):
    v = s.values; out = np.full(len(v), np.nan)
    for i in range(len(v)):
        if i < n or np.isnan(v[i]): continue
        w = v[i - n:i]; w = w[~np.isnan(w)]
        if len(w) < n * 0.8: continue
        out[i] = (w < v[i]).mean()
    return pd.Series(out, index=s.index)


def bucket(p):
    return pd.cut(p, [-0.01, 0.1, 0.3, 0.7, 0.9, 1.01], labels=BUCK)


def fixb(a):
    return pd.cut(a, [-99, -0.1, 0, 0.1, 0.3, 99], labels=FIXB)


def positions(d):
    hi = d.high.rolling(365, min_periods=300).max(); lo60 = d.low.rolling(60).min()
    ma = d.close.rolling(200).mean()
    P = {}
    for k, (a, b) in zip(['松', '中', '紧'], [(0.25, 0.15), (0.30, 0.10), (0.35, 0.05)]):
        P[f'底部_{k}'] = (d.close <= (1 - a) * hi) & (d.close <= (1 + b) * lo60)
    for k, c in zip(['松', '中', '紧'], [0.15, 0.10, 0.05]):
        P[f'顶部_{k}'] = d.close >= (1 - c) * hi
    for k, n in zip(['松', '中', '紧'], [10, 20, 40]):
        P[f'下跌_{k}'] = (d.close < ma) & (ma < ma.shift(n))
    return P


def events(mask):
    ev, last = [], None
    for t in mask.index[mask.fillna(False).values]:
        if last is None or (t - last).days >= 7:
            ev.append(t); last = t
    return ev


def summarize(d, ev):
    r7 = d.ret7.reindex(ev).dropna(); r30 = d.ret30.reindex(ev).dropna()
    return {'事件': len(ev), '之后7天平均': round(r7.mean() * 100, 1) if len(r7) else None,
            '7天上涨占比': round((r7 > 0).mean() * 100) if len(r7) else None,
            '之后30天平均': round(r30.mean() * 100, 1) if len(r30) else None,
            '30天上涨占比': round((r30 > 0).mean() * 100) if len(r30) else None,
            '30天中位': round(r30.median() * 100, 1) if len(r30) else None}


def main():
    rep, rows, evrows = {}, [], []
    for sym in ['BTC', 'ETH']:
        d = load(sym)
        d['ret7'] = d.close.shift(-7) / d.close - 1
        d['ret30'] = d.close.shift(-30) / d.close - 1
        for n in [90, 180, 365]:
            d[f'b{n}'] = bucket(pct_rank(d.f3, n))
        d['bfix'] = fixb(d.f3ann)
        d.to_csv(f'{OUT}位置x费率_日表_{sym}.csv', encoding='utf-8-sig')
        P = positions(d)
        for pname, pm in P.items():
            base = summarize(d, events(pm))
            rows.append(dict(币=sym, 位置=pname, 分法='不分费率', 档='全部', **base))
            for col, labs in [('b90', BUCK), ('b180', BUCK), ('b365', BUCK), ('bfix', FIXB)]:
                for lab in labs:
                    ev = events(pm & (d[col] == lab))
                    rows.append(dict(币=sym, 位置=pname, 分法=col, 档=lab, **summarize(d, ev)))
                    for t in ev:
                        evrows.append(dict(币=sym, 位置=pname, 分法=col, 档=lab, 日期=t.strftime('%Y-%m-%d'),
                                           收盘=round(d.close[t], 2), 费率年化pct=round(d.f3ann[t] * 100, 1),
                                           之后7天pct=round(d.ret7[t] * 100, 1) if pd.notna(d.ret7[t]) else None,
                                           之后30天pct=round(d.ret30[t] * 100, 1) if pd.notna(d.ret30[t]) else None))
        rep[sym] = dict(从=str(d.index[0].date()), 到=str(d.index[-1].date()), 天数=len(d))
    T = pd.DataFrame(rows); E = pd.DataFrame(evrows)
    T.to_csv(f'{OUT}位置x费率_汇总.csv', index=False, encoding='utf-8-sig')
    E.to_csv(f'{OUT}位置x费率_事件逐个.csv', index=False, encoding='utf-8-sig')

    # 默认做法的单子：进场（信号日收盘）时费率在哪一档
    x = pd.read_csv(f'{OUT}逐笔.csv'); x['sig'] = pd.to_datetime(x.sig, utc=True)
    tr = []
    for sym in ['BTC', 'ETH']:
        dd = pd.read_csv(f'{OUT}位置x费率_日表_{sym}.csv', index_col=0, parse_dates=True)
        xs = x[x.sym == sym].copy()
        for col in ['b90', 'b180', 'b365', 'bfix']:
            xs[col] = dd[col].reindex(xs.sig).values
        tr.append(xs)
    X = pd.concat(tr)
    trows = []
    for col, labs in [('b90', BUCK), ('b180', BUCK), ('b365', BUCK), ('bfix', FIXB)]:
        for side in ['多', '空']:
            for lab in labs:
                s = X[(X.side == side) & (X[col] == lab)]
                trows.append(dict(分法=col, 方向=side, 档=lab, 笔数=len(s),
                                  胜率=round((s.R_net > 0).mean() * 100) if len(s) else None,
                                  每笔平均R=round(s.R_net.mean(), 2) if len(s) else None,
                                  合计R=round(s.R_net.sum(), 1) if len(s) else None))
            s = X[(X.side == side) & X[col].isna()]
            trows.append(dict(分法=col, 方向=side, 档='没有分位(前面数据不够)', 笔数=len(s)))
    TR = pd.DataFrame(trows); TR.to_csv(f'{OUT}位置x费率_默认做法单子.csv', index=False, encoding='utf-8-sig')
    X.to_csv(f'{OUT}位置x费率_默认做法逐笔.csv', index=False, encoding='utf-8-sig')
    json.dump(rep, open(f'{OUT}位置x费率_范围.json', 'w'), ensure_ascii=False)
    print(rep)


if __name__ == '__main__':
    main()
