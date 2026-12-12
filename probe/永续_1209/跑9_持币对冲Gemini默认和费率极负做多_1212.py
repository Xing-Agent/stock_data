"""主-策略 12-12 12:40 派给预备-永续两样（照 Gemini《1220》）：
甲 持币对冲照 Gemini 的默认再跑：
   对冲一半（另跑 30% / 75%）；空单 2 倍逐仓（保证金 = 空单价值 ÷ 2，标记价格涨到强平线就算强平）；
   资金费连续 2 期低于 −0.03% → 平掉空单，改卖同样多的现货（等对冲信号结束再买回来）。
   进出信号两种：
     A 我们的：周线收盘跌破 30 周线且 30 周线向下（《1150》同一个）
     B Gemini 的：日线收盘跌破 EMA50 进；日线收盘站回 EMA21 出，或资金费连续 3 期低于 −0.02% 出
       （它还要「4 小时弱势反抽确认」「4 小时走出更高的高点和低点」，写不成机械规则，没装）
乙 费率极负时反着做多（Gemini 补的第 5 样，它没给细则，我们照它自己的门槛填）：
   资金费连续 K 期低于 X → 下一根开盘买；拿 7 天 / 30 天两种；另跑一版加止损（进场价 − 2 倍日线 ATR）。
   (X, K) 三档：(−0.01%, 3) / (−0.02%, 3) / (−0.03%, 2)。触发后 7 天内不重复算。
费用同《1150》：现货 0.1%、永续 0.05%、各 5 个基点滑点，维持保证金 0.4%。
"""
import importlib.util, json
import numpy as np, pandas as pd
spec = importlib.util.spec_from_file_location('p8', 'probe/永续_1209/跑8_永续和现货_1212.py'); p8 = importlib.util.module_from_spec(spec); spec.loader.exec_module(p8)
OUT = p8.OUT; FS, FP, SLIP, MMR = p8.FS, p8.FP, p8.SLIP, p8.MMR


def 日线(sp):
    d = sp.attrs['全现货收盘'].loc[:sp.index[-1]].resample('1D').last().dropna()
    return d


def 信号A(sp):
    wk = sp.attrs['全现货收盘'].loc[:sp.index[-1]].resample('W-SUN').last()
    ma = wk.rolling(30, min_periods=30).mean()
    bad = (wk < ma) & (ma < ma.shift(1)); bad.index = bad.index + pd.Timedelta(days=1)   # 周日收完才知道 → 周一 00:00 起
    return bad.astype(float).reindex(sp.index, method='ffill').fillna(0).astype(bool).values, None


def 信号B(sp, f):
    d = 日线(sp)
    e50, e21 = d.ewm(span=50, adjust=False).mean(), d.ewm(span=21, adjust=False).mean()
    进 = (d < e50); 出 = (d > e21)
    st = np.zeros(len(d), bool); on = False
    for i in range(len(d)):
        if not on and 进.iloc[i]: on = True
        elif on and 出.iloc[i]: on = False
        st[i] = on
    s = pd.Series(st, index=d.index + pd.Timedelta(days=1))      # 日线收完 → 下一天 00:00 起
    sig = s.astype(float).reindex(sp.index, method='ffill').fillna(0).astype(bool).values
    # 资金费连续 3 期 < −0.02% → 出（信号这一段剩下的时间都不对冲，等下一次「进」）
    return sig, 'B'


def 模拟(sym, sp, pp, f, sig, h, 用B费率出=False):
    T = sp.index.values; SO = sp.open.values; SC = sp.close.values; PO = pp.open.values; PC = pp.close.values; MH = pp.mark_high.values
    ft = f.t.values; fr = f.funding_rate.values; fm = f.mark_price.values
    coins = 1.0; cash = 0.0; mode = 0          # 0 不对冲；1 空单；2 已改卖现货
    q = 0.0; entry = None; margin = 0.0; liq = None; k = 0; neg2 = 0; neg3 = 0; 封住 = False
    eq = np.empty(len(T)); cases = []; cur = None; fund_sum = 0.0
    prev_sig = False
    for i in range(len(T)):
        s = bool(sig[i])
        if s and not prev_sig: 封住 = False
        want = s and not 封住
        # ---- 开 / 关
        if want and mode == 0 and (cur is None or cur.get('平')):
            q = h * coins; entry = PO[i] * (1 - SLIP); margin = q * entry / 2; cash -= q * entry * FP
            liq = entry * (1 + 0.5 - MMR); mode = 1; neg2 = neg3 = 0
            cur = dict(币=sym, 开=str(pd.Timestamp(T[i]).date()), 开价=round(entry, 1), 改卖现货=None, 强平=None, 资金费=0.0, _v0=SC[i] * coins, _s0=SC[i]); cases.append(cur)
        elif (not want) and mode != 0:
            if mode == 1:
                px = PO[i] * (1 + SLIP); cash += q * (entry - px) - q * px * FP
            elif mode == 2:
                px = SO[i] * (1 + SLIP); cash -= q * px * (1 + FS); coins += q      # 买回现货
            mode = 0
            cur.update(平=str(pd.Timestamp(T[i]).date()))
        # ---- 强平
        if mode == 1 and MH[i] >= liq:
            cash -= margin + q * liq * MMR; mode = 0; 封住 = True
            cur.update(强平=str(pd.Timestamp(T[i]).date()), 平=str(pd.Timestamp(T[i]).date()))
        # ---- 资金费
        while k < len(ft) and ft[k] <= T[i]:
            r = fr[k]
            neg2 = neg2 + 1 if r < -0.0003 else 0
            neg3 = neg3 + 1 if r < -0.0002 else 0
            if mode == 1:
                m = fm[k] if np.isfinite(fm[k]) else PC[i]
                g = r * q * m; cash += g; fund_sum += g; cur['资金费'] += g
                if neg2 >= 2:      # 连续 2 期 < −0.03%：平空单，改卖现货
                    px = PO[min(i + 1, len(T) - 1)] * (1 + SLIP)
                    cash += q * (entry - px) - q * px * FP
                    sp_px = SO[min(i + 1, len(T) - 1)] * (1 - SLIP); cash += q * sp_px * (1 - FS); coins -= q
                    mode = 2; cur['改卖现货'] = str(pd.Timestamp(T[i]).date())
                elif 用B费率出 and neg3 >= 3:
                    px = PO[min(i + 1, len(T) - 1)] * (1 + SLIP); cash += q * (entry - px) - q * px * FP
                    mode = 0; 封住 = True; cur.update(平=str(pd.Timestamp(T[i]).date()) + '(费率出)')
            k += 1
        unreal = q * (entry - PC[i]) if mode == 1 else 0.0
        eq[i] = coins * SC[i] + cash + unreal
        prev_sig = s
    e = pd.Series(eq, index=sp.index) / SC[0]
    for c in cases:
        c.pop('_v0', None); s0 = c.pop('_s0'); c['资金费占开时持仓pct'] = round(c.pop('资金费') / (s0 * h) * 100, 2)
        end = pd.Timestamp(str(c.get('平', '')).split('(')[0]) if c.get('平') else sp.index[-1].tz_localize(None)
        c['天数'] = (end - pd.Timestamp(c['开'])).days
        c['这段现货涨跌pct'] = round((sp.close.asof(end.tz_localize('UTC')) / s0 - 1) * 100, 1)
        c.setdefault('平', '还开着')
    yr = e.resample('YE').last(); yr = (yr / yr.shift(1).fillna(1.0) - 1) * 100
    return dict(最终倍数=round(float(e.iloc[-1]), 2), 最深亏损pct=round(float((e / e.cummax() - 1).min()) * 100, 1),
                资金费合计占起始pct=round(fund_sum / SC[0] * 100, 1), 对冲次数=len(cases),
                改卖现货次数=sum(1 for c in cases if c.get('改卖现货')), 强平次数=sum(1 for c in cases if c.get('强平')),
                每年pct={str(k.year): round(v, 1) for k, v in yr.items()}), cases


def 反着做多(sym, sp, pp, f):
    d = 日线(sp); hi = sp.attrs['全现货收盘']
    D = pp.close.resample('1D').last(); H = pp.high.resample('1D').max(); L = pp.low.resample('1D').min()
    pc = D.shift(); atr = pd.concat([H - L, (H - pc).abs(), (L - pc).abs()], axis=1).max(axis=1).rolling(14).mean()
    PO = pp.open; PL = pp.low.values; PCv = pp.close.values; T = pp.index
    rows, ev = [], []
    for X, K in ((-0.0001, 3), (-0.0002, 3), (-0.0003, 2)):
        run = 0; last = None; trades = []
        for j in range(len(f)):
            run = run + 1 if f.funding_rate.iloc[j] < X else 0
            if run >= K:
                t = f.t.iloc[j]
                if last is not None and (t - last).days < 7: continue
                i = T.searchsorted(t, side='right')                       # 结算之后的下一根 15 分钟开盘买
                if i >= len(T): continue
                last = t; e0 = PO.iloc[i] * (1 + SLIP)
                a = atr.reindex([t.normalize() - pd.Timedelta(days=1)]).iloc[0]   # 前一天收完的 ATR
                stop = e0 - 2 * a if np.isfinite(a) else np.nan
                rec = dict(币=sym, 门槛=f'{X*100:.2f}%×{K}期', 日期=str(t.date()), 进价=round(e0, 1))
                for n in (7, 30):
                    j2 = T.searchsorted(T[i] + pd.Timedelta(days=n))
                    if j2 >= len(T): rec[f'拿{n}天pct'] = None; rec[f'拿{n}天带止损pct'] = None; continue
                    x = PCv[j2] * (1 - SLIP); rec[f'拿{n}天pct'] = round((x / e0 - 1 - 2 * FP) * 100, 1)
                    hit = np.flatnonzero(PL[i:j2] <= stop) if np.isfinite(stop) else []
                    xs = stop * (1 - SLIP) if len(hit) else x
                    rec[f'拿{n}天带止损pct'] = round((xs / e0 - 1 - 2 * FP) * 100, 1)
                rec['止损距离pct'] = round((1 - stop / e0) * 100, 1) if np.isfinite(stop) else None
                trades.append(rec)
        tr = pd.DataFrame(trades); ev += trades
        r = dict(币=sym, 门槛=f'{X*100:.2f}%×{K}期', 次数=len(tr))
        for c in ('拿7天pct', '拿30天pct', '拿7天带止损pct', '拿30天带止损pct'):
            s = tr[c].dropna() if len(tr) else pd.Series(dtype=float)
            r[c + '_平均'] = round(s.mean(), 1) if len(s) else None
            r[c + '_赚的占比'] = round((s > 0).mean() * 100) if len(s) else None
        r['每年次数'] = tr.日期.str[:4].value_counts().sort_index().to_dict() if len(tr) else {}
        rows.append(r)
    # 对照：随便哪天买、拿 7 / 30 天（每天一次）
    base = {}
    for n in (7, 30):
        rr = D.shift(-n) / D - 1 - 2 * FP - 2 * SLIP
        base[f'随便哪天买拿{n}天_平均pct'] = round(float(rr.mean()) * 100, 1); base[f'随便哪天买拿{n}天_赚的占比'] = round(float((rr.dropna() > 0).mean()) * 100)
    return rows, ev, base


def main():
    rep = {}; allc = []; r乙 = []; e乙 = []
    for sym in ('BTC', 'ETH'):
        sp, pp, f = p8.load(sym)
        sA, _ = 信号A(sp); sB, _ = 信号B(sp, f)
        rep[sym] = {}
        for 名, sig, B出 in (('A 30周线', sA, False), ('B Gemini日线EMA', sB, True)):
            for h in (0.3, 0.5, 0.75):
                r, c = 模拟(sym, sp, pp, f, sig, h, B出)
                rep[sym][f'{名}|对冲{int(h*100)}%'] = r
                if h == 0.5: allc += [dict(信号=名, **x) for x in c]
        a, ev, base = 反着做多(sym, sp, pp, f); r乙 += a; e乙 += ev; rep[sym]['乙_对照'] = base
        print(sym, 'done', flush=True)
    pd.DataFrame(allc).to_csv(OUT + '对冲Gemini默认_逐次.csv', index=False, encoding='utf-8-sig')
    pd.DataFrame(r乙).to_csv(OUT + '费率极负做多_汇总.csv', index=False, encoding='utf-8-sig')
    pd.DataFrame(e乙).to_csv(OUT + '费率极负做多_逐次.csv', index=False, encoding='utf-8-sig')
    rep['乙'] = r乙
    json.dump(rep, open(OUT + '对冲Gemini默认和费率极负做多_1212.json', 'w'), ensure_ascii=False, indent=1, default=str)


if __name__ == '__main__':
    main()
