"""《1145》照 Gemini（《1144》）给的中心值，相邻三档重跑（2026-12-10，北京时间）
A 最高杠杆 = min( 1 ÷（止损 + 插针余量 + 维持保证金 + 强平清算费 + 两边手续费）, X ÷ 止损, 10 倍天花板 )
   插针余量：BTC max(1.2%, 1.5×15分钟ATR14)，ETH max(1.8%, 1.8×15分钟ATR14) —— 三档 ×0.75 / ×1 / ×1.25
   X（一次止损最多亏保证金的比例）：25% / 35% / 45%
   按这个杠杆开，持仓期间标记价格有没有先碰强平线；每笔能开几倍
B 资金费折成 R：预计天数 T = max(1, ⌈1.5 × 第一目标距离 ÷ 日线ATR14%⌉)，预扣 = T × 3 × 最近 3 天平均 8 小时费率 ÷ 止损距离
   跳过门槛三档 0.20 / 0.30 / 0.45 R（Gemini 中心 0.30）；预扣和实际扣的对比
C 拥挤红灯（多头）：币本位持仓量 7 天 >+12%、费率 3 天年化 >15%、7 天涨幅 >1.5×周线ATR —— 三条同时满足；
   触发后冷却 7 天才算下一次（不重叠），看之后 7 天
   相邻三档：持仓量 9/12/15%，费率 10/15/20%（同时挪）
"""
import sys, json, glob
sys.path.insert(0, 'probe/永续_1209')
import numpy as np, pandas as pd
import importlib.util
spec = importlib.util.spec_from_file_location('p1', 'probe/永续_1209/跑_1209.py'); p1 = importlib.util.module_from_spec(spec); spec.loader.exec_module(p1)

OUT = 'probe/永续_1209/out/'
MMR, LIQFEE, FEE2 = 0.004, 0.004, 0.001   # 维持保证金第一档（OKX/Bitget）；强平清算费按 Gemini 说的约等于 MMR，待核；两边 taker
BUF0 = {'BTC': (0.012, 1.5), 'ETH': (0.018, 1.8)}


def atr15(b):
    pc = b.close.shift()
    tr = pd.concat([b.high - b.low, (b.high - pc).abs(), (b.low - pc).abs()], axis=1).max(axis=1)
    return pd.Series((tr.rolling(14).mean() / b.close).values, index=b.time_utc)


def main():
    rep = {}
    allx = []
    for sym in ['BTC', 'ETH']:
        b, f = p1.load(sym)
        d = p1.daily(b)
        a15 = atr15(b)
        for side in ['多', '空']:
            x = pd.read_csv(f'{OUT}标记价格_逐笔_{sym}_{side}.csv')
            x['t_in'] = pd.to_datetime(x.t_in, utc=True); x['sig'] = pd.to_datetime(x.sig, utc=True)
            # 进场前最后一根 15 分钟线的 ATR%（进场那一刻已知）
            x['atr15'] = [a15.loc[:t - pd.Timedelta(minutes=15)].iloc[-1] for t in x.t_in]
            # 信号日日线 ATR%（挂单那一刻已知）
            x['atrd'] = [d.loc[s, 'atr'] / d.loc[s, 'close'] for s in x.sig]
            allx.append(x)
            k = f'{sym}_{side}'
            rep[k] = {'A_杠杆': [], 'B_费率预扣': []}
            # A
            for bm in [0.75, 1.0, 1.25]:
                for X in [0.25, 0.35, 0.45]:
                    lo, m = BUF0[sym]
                    buf = np.maximum(lo, m * x.atr15) * bm
                    L1 = np.floor(1 / (x.stop_pct + buf + MMR + LIQFEE + FEE2))
                    L2 = np.floor(X / x.stop_pct)
                    L = np.minimum(np.minimum(L1, L2), 10).clip(lower=1)
                    liqd = 1 / L - MMR
                    liq = (x.adverse_mark_pct >= liqd) & (x.stop_pct >= liqd)
                    liq_any = x.adverse_mark_pct >= liqd   # 价格走到过强平线（不管止损在哪）
                    rep[k]['A_杠杆'].append(dict(余量倍数=bm, X=X, 笔数=len(x), 杠杆中位=float(L.median()),
                                               杠杆最小=float(L.min()), 杠杆最大=float(L.max()),
                                               被哪条卡住_强平式子=int((L1 < np.minimum(L2, 10)).sum()),
                                               被哪条卡住_X=int((L2 <= np.minimum(L1, 10)).sum()),
                                               被哪条卡住_10倍=int(((L == 10)).sum()),
                                               止损在强平线外=int((x.stop_pct >= liqd).sum()),
                                               先被强平=int(liq.sum()), 持仓中碰过强平线=int(liq_any.sum())))
            # B
            T = np.maximum(1, np.ceil(1.5 * (1.5 * x.stop_pct) / x.atrd))
            sgn = 1 if side == '多' else -1
            rate8 = x.fund_known_ann / (3 * 365)
            pre = sgn * T * 3 * rate8 / x.stop_pct    # 正 = 预计要付
            x['T预计'] = T; x['预扣R'] = pre
            act = -x.fund_R
            for th in [0.20, 0.30, 0.45]:
                skip = pre > th
                kept = x[~skip]
                rep[k]['B_费率预扣'].append(dict(门槛R=th, 跳过=int(skip.sum()),
                                              跳过的那些每笔平均R=round(float(x[skip].R_net.mean()), 3) if skip.any() else None,
                                              不过滤合计R=round(float(x.R_net.sum()), 2), 过滤后合计R=round(float(kept.R_net.sum()), 2)))
            rep[k]['B_预计天数vs实际'] = dict(预计中位=float(T.median()), 实际中位=round(float(x.days.median()), 1),
                                         预扣R中位=round(float(pre.median()), 3), 实扣R中位=round(float(act.median()), 3),
                                         预扣R最大=round(float(pre.max()), 2), 实扣R最大=round(float(act.max()), 2),
                                         实扣超过预扣的笔数=int((act > pre + 0.05).sum()))
            x.to_csv(f'{OUT}Gemini口径_逐笔_{k}.csv', index=False, encoding='utf-8-sig')
        # C
        o = pd.read_parquet(f'{p1.OI}{sym}USDT_1小时.parquet')[['time_utc', 'open_interest_coin']].set_index('time_utc').resample('1D').last()
        c = d.close
        wk = b.set_index('time_utc').resample('W').agg({'high': 'max', 'low': 'min', 'close': 'last'})
        wtr = pd.concat([wk.high - wk.low, (wk.high - wk.close.shift()).abs(), (wk.low - wk.close.shift()).abs()], axis=1).max(axis=1)
        watr = (wtr.rolling(14).mean() / wk.close).shift().reindex(c.index, method='ffill')  # 上一周收完的周线 ATR%
        ff = f.set_index('t').funding_rate.resample('1D').mean()
        df = pd.DataFrame({'close': c, 'oi': o.open_interest_coin, 'f3': ff.rolling(3).mean() * 3 * 365, 'watr': watr}).dropna()
        df['oi7'] = df.oi / df.oi.shift(7) - 1
        df['up7'] = df.close / df.close.shift(7) - 1
        df['ret7'] = df.close.shift(-7) / df.close - 1
        df = df.dropna()
        base = dict(天数=len(df), 之后7天平均=round(df.ret7.mean() * 100, 2), 上涨占比=round((df.ret7 > 0).mean() * 100, 1))
        rows = []
        for oi_th, f_th in [(0.09, 0.10), (0.12, 0.15), (0.15, 0.20)]:
            hit = (df.oi7 > oi_th) & (df.f3 > f_th) & (df.up7 > 1.5 * df.watr)
            ev, last = [], None
            for t in df.index[hit]:
                if last is None or (t - last).days >= 7:
                    ev.append(t); last = t
            r = df.loc[ev, 'ret7']
            rows.append(dict(持仓量7天超=oi_th, 费率年化超=f_th, 红灯天数=int(hit.sum()), 不重叠事件=len(ev),
                             之后7天平均=round(r.mean() * 100, 2) if len(r) else None,
                             中位=round(r.median() * 100, 2) if len(r) else None,
                             上涨占比=round((r > 0).mean() * 100, 1) if len(r) else None,
                             事件日期=[t.strftime('%Y-%m-%d') for t in ev]))
        rep[f'{sym}_拥挤红灯'] = dict(全部日子=base, 三档=rows)
    json.dump(rep, open(OUT + '汇总3_Gemini口径_1210.json', 'w'), ensure_ascii=False, indent=1, default=str)
    print(json.dumps(rep, ensure_ascii=False, indent=0, default=str)[:12000])


if __name__ == '__main__':
    main()
