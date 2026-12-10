"""《1019》预备-永续 · 拿到《1141》的数以后重算（2026-12-10，北京时间）
① 「先被强平」改用标记价格（交易所按标记价格强平），维持保证金率换成分档表第一档 0.4%（OKX、Bitget 一致）
② 股票类永续的资金费率：每个合约年化多少、多久结算一次、多头一年付多少
单子沿用 跑_1209.py 的逐笔（默认做法币版），不重新生成。
"""
import glob, json
import numpy as np, pandas as pd

N = 'market_ext_1105/币_永续补_1209/'
OUT = 'probe/永续_1209/out/'
LEVS = [3, 5, 10, 20, 50]


def mark(sym):
    m = pd.read_csv(f'{N}{sym}USDT_标记价格15分钟_Binance.csv', usecols=['time_utc', 'high', 'low'])
    m['t'] = pd.to_datetime(m.time_utc, utc=True)
    return m.set_index('t')[['high', 'low']]


def liq(x, col, mmr):
    rows = []
    for L in LEVS:
        d = 1 / L - mmr
        A = x.stop_pct >= d
        B = A & (x[col] >= d)
        rows.append(dict(杠杆=L, 维持保证金率=mmr, 强平距离pct=round(d * 100, 2), 笔数=len(x),
                         止损在强平线外=int(A.sum()), 其中真被强平=int(B.sum()),
                         占比pct=round(B.sum() / max(len(x), 1) * 100, 1)))
    return rows


def main():
    x = pd.read_csv(OUT + '逐笔.csv')
    x['t_in'] = pd.to_datetime(x.t_in, utc=True); x['t_out'] = pd.to_datetime(x.t_out, utc=True)
    rep = {}
    for sym in ['BTC', 'ETH']:
        m = mark(sym)
        for side in ['多', '空']:
            s = x[(x.sym == sym) & (x.side == side) & (x.t_in >= pd.Timestamp('2020-01-01', tz='UTC'))].copy()
            mk = []
            for _, r in s.iterrows():
                w = m.loc[(m.index >= r.t_in.floor('15min')) & (m.index <= r.t_out)]
                if side == '多':
                    mk.append((r.E - w.low.min()) / r.E)
                else:
                    mk.append((w.high.max() - r.E) / r.E)
            s['adverse_mark_pct'] = mk
            k = f'{sym}_{side}'
            rep[k] = dict(
                笔数_2020起=len(s),
                成交价_旧MMR05=liq(s, 'adverse_pct', 0.005),
                成交价_MMR04=liq(s, 'adverse_pct', 0.004),
                标记价格_MMR04=liq(s, 'adverse_mark_pct', 0.004),
                最不利幅度_成交价比标记价格多几个点_中位=round(float((s.adverse_pct - s.adverse_mark_pct).median() * 100), 3),
                最大=round(float((s.adverse_pct - s.adverse_mark_pct).max() * 100), 2))
            s.to_csv(f'{OUT}标记价格_逐笔_{k}.csv', index=False, encoding='utf-8-sig')

    # 股票类永续资金费
    st = []
    for f in sorted(glob.glob(N + '*_资金费_*.csv')):
        name = f.split('/')[-1].replace('.csv', '')
        if name.startswith(('BTC', 'ETH', 'SPX', 'SPYM')):
            continue  # SPX 是币不是标普；SPYM 只有 3 行
        d = pd.read_csv(f)
        d['t'] = pd.to_datetime(d.time_utc, utc=True)
        d = d.sort_values('t')
        r = d.funding_rate.astype(float)
        gap_h = d.t.diff().dt.total_seconds().median() / 3600
        per_year = 365 * 24 / gap_h
        ann = r * per_year
        wk = d.t.dt.dayofweek >= 5
        st.append(dict(合约=name, 从=d.t.iloc[0].strftime('%Y-%m-%d'), 到=d.t.iloc[-1].strftime('%Y-%m-%d'), 次数=len(d),
                       几小时一次=round(gap_h, 1),
                       年化中位pct=round(ann.median() * 100, 1), 年化平均pct=round(ann.mean() * 100, 1),
                       多头一年付pct=round(r.sum() / ((d.t.iloc[-1] - d.t.iloc[0]).days + 1e-9) * 365 * 100, 1),
                       单次年化超30占比pct=round((ann > 0.3).mean() * 100, 1),
                       为负占比pct=round((r < 0).mean() * 100, 1),
                       单次年化最高pct=round(ann.max() * 100, 0), 单次年化最低pct=round(ann.min() * 100, 0),
                       周末平均年化pct=round(ann[wk].mean() * 100, 1) if wk.any() else None,
                       平日平均年化pct=round(ann[~wk].mean() * 100, 1)))
    st = pd.DataFrame(st)
    st.to_csv(OUT + '股票类永续_资金费.csv', index=False, encoding='utf-8-sig')
    rep['股票类永续'] = st.to_dict('records')
    json.dump(rep, open(OUT + '汇总2_1210.json', 'w'), ensure_ascii=False, indent=1, default=str)
    for k, v in rep.items():
        if k == '股票类永续':
            print(st.to_string()); continue
        print('==', k, v['笔数_2020起'], v['最不利幅度_成交价比标记价格多几个点_中位'], v['最大'])
        for a, b, c in zip(v['成交价_旧MMR05'], v['成交价_MMR04'], v['标记价格_MMR04']):
            print(a['杠杆'], a['止损在强平线外'], a['其中真被强平'], '|', b['止损在强平线外'], b['其中真被强平'], '|', c['止损在强平线外'], c['其中真被强平'])


if __name__ == '__main__':
    main()
