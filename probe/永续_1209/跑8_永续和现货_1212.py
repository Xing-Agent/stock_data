"""《1042》第 1 件（预备-永续）：永续和现货结合四样。BTC、ETH 分开，2019 年永续上线起到数据末尾（现货 Coinbase 到 2026-11-22）。
永-4 持币的人用永续做保护：周线收盘跌破 N 周线且 N 周线向下 → 下一根开空单（对冲 50% / 100%），转好平掉。N = 20 / 30 / 40
永-5 现货 + 永续吃资金费：1 份现货 + 空 1 份永续，永续保证金 1 / 2 / 3 倍，定期把两边拉回一样大（每天 / 每周 / 每月，我们填的三档）
永-6 用永续代替现货：《1142》那批单子用现货、2 倍、3 倍永续各做一遍
永-7 价差当情绪表：永续 ÷ 现货 − 1，日均，按过去 90 / 180 天排分位；格式照《1147》
费用：Binance 普通用户 现货 0.1%、永续 0.05%（吃单），另各 5 个基点滑点。维持保证金率 0.4%（OKX、Bitget 第一档）。
"""
import glob, json, importlib.util
import numpy as np, pandas as pd

D = 'market_ext_1105/币_15分钟线和资金费_1122/'
N2 = 'market_ext_1105/币_永续补_1209/'
OUT = 'probe/永续_1209/out/'
FS, FP, SLIP, MMR = 0.001, 0.0005, 0.0005, 0.004
spec = importlib.util.spec_from_file_location('p6', 'probe/永续_1209/跑6_位置x费率_1210.py'); p6 = importlib.util.module_from_spec(spec); spec.loader.exec_module(p6)


def load(sym):
    sp = pd.concat([pd.read_parquet(f)[['time_utc', 'open', 'high', 'low', 'close']] for f in sorted(glob.glob(f'{D}现货15分钟_Coinbase/{sym}_*.parquet'))])
    pp = pd.concat([pd.read_parquet(f)[['time_utc', 'open', 'high', 'low', 'close']] for f in sorted(glob.glob(f'{D}永续15分钟_Binance/{sym}_*.parquet'))])
    sp = sp.drop_duplicates('time_utc').set_index('time_utc').sort_index()
    全现货收盘 = sp.close.copy()      # 周线均线要用永续上线以前的现货历史（那时候就知道）
    pp = pp.drop_duplicates('time_utc').set_index('time_utc').sort_index()
    st = pd.Timestamp('2019-09-15', tz='UTC') if sym == 'BTC' else pd.Timestamp('2019-12-01', tz='UTC')   # 避开上线头几天永续价钉死在 10000 的那几根
    end = min(sp.index.max(), pp.index.max())
    idx = pp.loc[st:end].index.intersection(sp.loc[st:end].index)
    sp, pp = sp.reindex(idx), pp.reindex(idx)
    f = pd.read_csv(f'{D}资金费_Binance/{sym}USDT_资金费.csv'); f['t'] = pd.to_datetime(f.time_utc, utc=True, format='ISO8601')
    f = f[(f.t > st) & (f.t <= end)][['t', 'funding_rate', 'mark_price']].reset_index(drop=True)
    mk = pd.read_csv(f'{N2}{sym}USDT_标记价格15分钟_Binance.csv', usecols=['time_utc', 'high'])
    mk['time_utc'] = pd.to_datetime(mk.time_utc, utc=True, format='ISO8601')
    pp['mark_high'] = mk.set_index('time_utc').high.reindex(idx).fillna(pp.high)   # 交易所按标记价格强平；缺的用成交价
    sp.attrs['全现货收盘'] = 全现货收盘
    return sp, pp, f


def 年份背景(sp):
    y = sp.close.resample('YE').last(); y0 = sp.close.iloc[0]
    r = (y / y.shift(1).fillna(y0) - 1) * 100
    return {str(k.year): round(v, 0) for k, v in r.items()}


# ---------------------------------------------------------------- 永-4
def 永4(sym, sp, pp, f):
    wk = sp.attrs['全现货收盘'].loc[:sp.index[-1]].resample('W-SUN').last()
    rows, cases = [], []
    base_eq = sp.close / sp.close.iloc[0]
    def dd(e): return float((e / e.cummax() - 1).min())
    res_unhedged = dict(最终倍数=round(float(base_eq.iloc[-1]), 2), 最深亏损pct=round(dd(base_eq) * 100, 1))
    for N in (20, 30, 40):
        ma = wk.rolling(N, min_periods=N).mean()
        bad = (wk < ma) & (ma < ma.shift(1))
        # resample 的标签是周日 00:00，但这一周要到周日 23:45 那根收完才知道 → 标签挪到周一 00:00，从那一根开盘动手
        bad.index = bad.index + pd.Timedelta(days=1)
        sig = bad.astype(float).reindex(sp.index, method='ffill').fillna(0).astype(bool)
        for h in (0.5, 1.0):
            cash = 0.0; pos = 0.0; entry = None; t0 = None
            eq = np.empty(len(sp)); fr_net = 0.0; nfund_idx = 0
            ft = f.t.values; frr = f.funding_rate.values; fm = f.mark_price.values
            T = sp.index.values; PO = pp.open.values; PC = pp.close.values; SC = sp.close.values
            sigv = sig.values; k = 0; case_fund = 0.0
            for i in range(len(sp)):
                want = h if sigv[i] else 0.0
                if want != pos:
                    px = PO[i]
                    if pos > 0:    # 平空
                        exitp = px * (1 + SLIP)
                        cash += pos * (entry - exitp) - pos * exitp * FP
                        cases[-1].update(平=str(pd.Timestamp(T[i]).date()), 天数=round((T[i] - t0) / np.timedelta64(1, 'D'), 0),
                                         平价=round(exitp, 1), 对冲盈亏占进场时持仓pct=round((entry - exitp) / entry * 100 * pos, 1),
                                         资金费占进场时持仓pct=round(case_fund / entry * 100, 2),
                                         这段现货涨跌pct=round((SC[i] / cases[-1]['_spot0'] - 1) * 100, 1))
                    if want > 0:
                        entry = px * (1 - SLIP); t0 = T[i]; cash -= want * entry * FP; case_fund = 0.0
                        cases.append(dict(N周=N, 对冲比例=h, 开=str(pd.Timestamp(T[i]).date()), 开价=round(entry, 1), _spot0=SC[i]))
                    pos = want
                # 资金费：这一根里结算的（时间落在 (上一根, 这一根]）
                while k < len(ft) and ft[k] <= T[i]:
                    if pos > 0:
                        m = fm[k] if np.isfinite(fm[k]) else PC[i]
                        g = frr[k] * pos * m; cash += g; fr_net += g; case_fund += g
                    k += 1
                unreal = pos * (entry - PC[i]) if pos > 0 else 0.0
                eq[i] = SC[i] + cash + unreal
            if pos > 0:
                cases[-1].update(平='还开着', 天数=round((T[-1] - t0) / np.timedelta64(1, 'D'), 0), 这段现货涨跌pct=round((SC[-1] / cases[-1]['_spot0'] - 1) * 100, 1),
                                 对冲盈亏占进场时持仓pct=round((entry - PC[-1]) / entry * 100 * pos, 1), 资金费占进场时持仓pct=round(case_fund / entry * 100, 2))
            e = pd.Series(eq, index=sp.index) / SC[0]
            yr = e.resample('YE').last(); yr = (yr / yr.shift(1).fillna(1.0) - 1) * 100
            n = [c for c in cases if c['N周'] == N and c['对冲比例'] == h]
            rows.append(dict(币=sym, N周=N, 对冲比例=h, 最终倍数=round(float(e.iloc[-1]), 2), 最深亏损pct=round(dd(e) * 100, 1),
                             不对冲最终倍数=res_unhedged['最终倍数'], 不对冲最深亏损pct=res_unhedged['最深亏损pct'],
                             资金费合计占起始币价pct=round(fr_net / SC[0] * 100, 1), 对冲次数=len(n),
                             对冲天数中位=float(np.median([c['天数'] for c in n])) if n else None,
                             对冲天数合计=float(sum(c['天数'] for c in n)) if n else 0,
                             每年pct={str(k.year): round(v, 1) for k, v in yr.items()}))
    for c in cases: c.pop('_spot0', None)
    return rows, cases


# ---------------------------------------------------------------- 永-5
def 永5(sym, sp, pp, f):
    rows = []
    ft = f.t.values; frr = f.funding_rate.values; fm = f.mark_price.values
    T = sp.index.values; SC = sp.close.values; PC = pp.close.values; PH = pp.mark_high.values; PO = pp.open.values; SO = sp.open.values
    # 负费率连续最长（按结算次数 → 天）
    neg = (f.funding_rate < 0).astype(int).values; best = cur = 0; bi = None
    for i, v in enumerate(neg):
        cur = cur + 1 if v else 0
        if cur > best: best, bi = cur, i
    neg_run = dict(次数=int(best), 约天数=round(best / 3, 1), 结束于=str(f.t.iloc[bi].date()) if bi is not None else None)
    for 频 in ('D', 'W', 'ME'):
        reb = pd.Series(sp.index, index=sp.index).resample({'D': '1D', 'W': 'W-MON', 'ME': 'MS'}[频]).first().dropna()
        rset = set(pd.DatetimeIndex(reb.values).values)
        for L in (1, 2, 3):
            q = 0.0; pentry = None; cash = SO[0]; liq_px = None; k = 0
            eq = np.empty(len(T)); n_liq = 0; liq_dates = []; fund_sum = 0.0; fee_sum = 0.0; alive = False
            for i in range(len(T)):
                if T[i] in rset or i == 0:
                    if alive:
                        cash += q * (pentry - PO[i])          # 永续浮盈亏落袋（保证金本来就算在现金里）
                    E = q * SO[i] + cash                       # 这一刻的总资产
                    q_new = E / (SO[i] * (1 + 1.0 / L))        # 现货 q、永续空 q，保证金 = q×价 ÷ 倍数
                    dq_s = abs(q_new - q); dq_p = abs(q_new - (q if alive else 0.0))
                    fee = dq_s * SO[i] * (FS + SLIP) + dq_p * PO[i] * (FP + SLIP)
                    cash = E - q_new * SO[i] - fee; q = q_new; pentry = PO[i]
                    fee_sum += fee; alive = True
                    liq_px = pentry * (1 + 1.0 / L - MMR)
                if alive and PH[i] >= liq_px:
                    # 强平：保证金没了（按强平价算，亏掉 q*(liq-entry)，再扣 0.4% 清算费），永续那边没了，现货不对冲拿到下次调仓
                    loss = q * (liq_px - pentry) + q * liq_px * MMR
                    cash -= loss; alive = False; n_liq += 1; liq_dates.append(str(pd.Timestamp(T[i]).date()))
                while k < len(ft) and ft[k] <= T[i]:
                    if alive:
                        m = fm[k] if np.isfinite(fm[k]) else PC[i]
                        g = frr[k] * q * m; cash += g; fund_sum += g
                    k += 1
                eq[i] = q * SC[i] + cash + (q * (pentry - PC[i]) if alive else 0.0)
            e = pd.Series(eq, index=sp.index)
            yr = e.resample('YE').last(); yr = (yr / yr.shift(1).fillna(e.iloc[0]) - 1) * 100
            mo = e.resample('ME').last(); mo = mo / mo.shift(1).fillna(e.iloc[0]) - 1
            yrs = (sp.index[-1] - sp.index[0]).days / 365.25
            rows.append(dict(币=sym, 调仓=频, 保证金倍数=L, 每年净赚pct=round(((e.iloc[-1] / e.iloc[0]) ** (1 / yrs) - 1) * 100, 1),
                             最差一个月pct=round(float(mo.min()) * 100, 1), 最差那个月=str(mo.idxmin().date())[:7],
                             最深亏损pct=round(float((e / e.cummax() - 1).min()) * 100, 1),
                             收到资金费占起始pct=round(fund_sum / SC[0] * 100, 1), 手续费滑点占起始pct=round(fee_sum / SC[0] * 100, 1),
                             被强平次数=n_liq, 强平日期=liq_dates[:20], 每年pct={str(k.year): round(v, 1) for k, v in yr.items()}))
    return rows, neg_run


# ---------------------------------------------------------------- 永-6
def 永6():
    x = pd.read_csv(OUT + '逐笔.csv')
    mk = pd.concat([pd.read_csv(f) for f in glob.glob(OUT + '标记价格_逐笔_*.csv')])[['sym', 'side', 't_in', 'adverse_mark_pct']]
    x = x.merge(mk, on=['sym', 'side', 't_in'], how='left')
    rows = []
    for (sym, side), g in x.groupby(['sym', 'side']):
        r = dict(币=sym, 方向=side, 笔数=len(g))
        # 现货版：没有资金费，手续费每边 0.1%（永续 0.05%），只能做多
        if side == '多':
            spot_R = g.R_gross - (2 * (FS - FP)) / g.stop_pct
            r.update(现货版每笔平均R=round(spot_R.mean(), 3), 现货版合计R=round(spot_R.sum(), 1))
        else:
            r.update(现货版='现货做不了空')
        r.update(永续版扣费前每笔平均R=round(g.R_gross.mean(), 3), 永续版扣资金费后每笔平均R=round(g.R_net.mean(), 3),
                 资金费合计R=round(-g.fund_R.sum(), 2), 资金费每笔平均R=round(-g.fund_R.mean(), 3),
                 手续费比现货省的合计R=round((2 * (FS - FP) / g.stop_pct).sum(), 1) if side == '多' else None)
        for L in (1, 2, 3):
            liqd = 1 / L - MMR
            adv = g.adverse_mark_pct.fillna(g.adverse_pct)
            hit = (adv >= liqd) & (g.stop_pct < liqd)       # 止损在强平线里面，却先碰到强平线（插针）
            beyond = g.stop_pct >= liqd
            notional = (0.01 / g.stop_pct).clip(upper=1.0)   # 每笔亏 1% 账户倒推出的仓位（最多满仓）
            r[f'{L}倍_止损在强平线外'] = int(beyond.sum()); r[f'{L}倍_插针先打到强平'] = int(hit.sum())
            r[f'{L}倍_省下的保证金占账户pct_中位'] = round(float((notional * (1 - 1 / L)).median() * 100), 1)
        r['仓位占账户pct_中位'] = round(float((0.01 / g.stop_pct).clip(upper=1).median() * 100), 1)
        rows.append(r)
    return rows


# ---------------------------------------------------------------- 永-7
def 永7(sym):
    s = pd.read_parquet(f'{D}现货与永续价差/{sym}_价差_15分钟.parquet').set_index('time_utc')
    st = pd.Timestamp('2019-09-15', tz='UTC') if sym == 'BTC' else pd.Timestamp('2019-12-01', tz='UTC')
    s = s.loc[st:]
    dsp = s['价差_bp'].resample('1D').mean()
    d = pd.read_csv(f'{OUT}位置x费率_日表_{sym}.csv', index_col=0, parse_dates=True)
    d = d.loc[st:]
    d['spread'] = dsp.reindex(d.index)
    for n in (90, 180):
        d[f's{n}'] = p6.bucket(p6.pct_rank(d.spread, n))
    P = p6.positions(d)
    rows, ev_rows = [], []
    allmask = pd.Series(True, index=d.index)
    for pname, pm in [('全部日子', allmask)] + [(k, P[k]) for k in ('底部_中', '顶部_中', '下跌_中')]:
        rows.append(dict(币=sym, 位置=pname, 分法='不分', 档='全部', **p6.summarize(d, p6.events(pm))))
        for col in ('s90', 's180', 'b90', 'b180'):
            for lab in p6.BUCK:
                ev = p6.events(pm & (d[col] == lab))
                rows.append(dict(币=sym, 位置=pname, 分法=col, 档=lab, **p6.summarize(d, ev)))
                if col == 's90' and lab in ('很高(>90%)', '很低(<10%)') and pname != '全部日子':
                    for t in ev:
                        ev_rows.append(dict(币=sym, 位置=pname, 档=lab, 日期=str(t.date()), 价差bp=round(d.spread[t], 1),
                                            费率年化pct=round(d.f3ann[t] * 100, 1), 费率档=d.b90[t],
                                            之后7天pct=round(d.ret7[t] * 100, 1) if pd.notna(d.ret7[t]) else None,
                                            之后30天pct=round(d.ret30[t] * 100, 1) if pd.notna(d.ret30[t]) else None))
    cor = dict(价差和费率_水平=round(d.spread.corr(d.f3), 2),
               价差和费率_分位90=round(p6.pct_rank(d.spread, 90).corr(p6.pct_rank(d.f3, 90)), 2),
               同一档的日子占比_90天比=round(float((d.s90.astype(str) == d.b90.astype(str))[d.s90.notna() & d.b90.notna()].mean()) * 100, 0),
               价差很高的日子里费率也在最高三成的占比=round(float(d.b90[d.s90 == '很高(>90%)'].isin(['偏高(70~90%)', '很高(>90%)']).mean()) * 100, 0),
               价差很低的日子里费率也在最低三成的占比=round(float(d.b90[d.s90 == '很低(<10%)'].isin(['很低(<10%)', '偏低(10~30%)']).mean()) * 100, 0),
               价差日均bp_中位=round(float(d.spread.median()), 1), 价差日均bp_一成=round(float(d.spread.quantile(.1)), 1),
               价差日均bp_九成=round(float(d.spread.quantile(.9)), 1))
    cor_y = {str(y): round(g.spread.corr(g.f3), 2) for y, g in d.groupby(d.index.year)}
    return rows, ev_rows, cor, cor_y


def main():
    rep = {}
    r4, c4, r5, r7, e7 = [], [], [], [], []
    for sym in ('BTC', 'ETH'):
        sp, pp, f = load(sym)
        rep[f'{sym}_范围'] = f'{sp.index[0]} ~ {sp.index[-1]}'
        rep[f'{sym}_每年涨跌pct'] = 年份背景(sp)
        a, b = 永4(sym, sp, pp, f); r4 += a; c4 += [dict(币=sym, **c) for c in b]
        a, neg = 永5(sym, sp, pp, f); r5 += a; rep[f'{sym}_负费率连续最长'] = neg
        a, ev, cor, cy = 永7(sym); r7 += a; e7 += ev; rep[f'{sym}_价差和费率'] = cor; rep[f'{sym}_价差和费率_分年相关'] = cy
        print(sym, 'done', flush=True)
    r6 = 永6()
    pd.DataFrame(r4).to_csv(OUT + '永4_汇总.csv', index=False, encoding='utf-8-sig')
    pd.DataFrame(c4).to_csv(OUT + '永4_逐次.csv', index=False, encoding='utf-8-sig')
    pd.DataFrame(r5).to_csv(OUT + '永5_汇总.csv', index=False, encoding='utf-8-sig')
    pd.DataFrame(r6).to_csv(OUT + '永6_汇总.csv', index=False, encoding='utf-8-sig')
    pd.DataFrame(r7).to_csv(OUT + '永7_汇总.csv', index=False, encoding='utf-8-sig')
    pd.DataFrame(e7).to_csv(OUT + '永7_逐次.csv', index=False, encoding='utf-8-sig')
    rep.update(永4=r4, 永5=r5, 永6=r6)
    json.dump(rep, open(OUT + '永4到7_汇总_1212.json', 'w'), ensure_ascii=False, indent=1, default=str)


if __name__ == '__main__':
    main()
