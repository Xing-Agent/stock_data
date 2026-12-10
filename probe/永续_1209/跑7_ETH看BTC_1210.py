"""《1148》Lin 12-10 17:40：以太坊看比特币 —— 费率以 BTC 为主、ETH 只当参考。在《1147》底子上加跑：
1 ETH 之后怎么走，按 BTC 的格子（BTC 位置 × BTC 费率档）分 vs 按 ETH 自己的格子分
2 两边费率档打架时（高 = 最高三成，低 = 最低三成）ETH 之后怎么走
3 ETH「底部 × 很高」「底部 × 很低」每一次旁边标上当天 BTC 的位置和费率档
顺带：ETH、BTC 日涨跌相关（全段、分年）；BTC 在不在下跌行情时 ETH 之后 30 天上涨占比
位置、费率档定义照《1147》（跑6）。只用当天收盘及以前的数。
"""
import importlib.util, json
import numpy as np, pandas as pd
spec = importlib.util.spec_from_file_location('p6', 'probe/永续_1209/跑6_位置x费率_1210.py'); p6 = importlib.util.module_from_spec(spec); spec.loader.exec_module(p6)
OUT = 'probe/永续_1209/out/'
HI = ['偏高(70~90%)', '很高(>90%)']; LO = ['很低(<10%)', '偏低(10~30%)']


def day(sym):
    d = pd.read_csv(f'{OUT}位置x费率_日表_{sym}.csv', index_col=0, parse_dates=True)
    P = p6.positions(d)
    for k in ['底部_中', '顶部_中', '下跌_中']:
        d[k] = P[k]
    return d


def summ(ret7, ret30, ev):
    r7 = ret7.reindex(ev).dropna(); r30 = ret30.reindex(ev).dropna()
    return {'事件': len(ev), '7天平均': round(r7.mean() * 100, 1) if len(r7) else None,
            '30天平均': round(r30.mean() * 100, 1) if len(r30) else None,
            '30天上涨占比': round((r30 > 0).mean() * 100) if len(r30) else None}


def main():
    B, E = day('BTC'), day('ETH')
    idx = E.index.intersection(B.index)
    B, E = B.loc[idx], E.loc[idx]
    rep = {}
    # 1 按谁的格子分
    rows = []
    for pos in ['底部_中', '顶部_中', '下跌_中']:
        for col in ['b90', 'b180']:
            for who, src in [('按ETH自己', E), ('按BTC', B)]:
                base = p6.events(src[pos])
                rows.append(dict(位置=pos, 比法=col, 按谁=who, 档='全部', **summ(E.ret7, E.ret30, base)))
                for lab in p6.BUCK:
                    ev = p6.events(src[pos] & (src[col] == lab))
                    rows.append(dict(位置=pos, 比法=col, 按谁=who, 档=lab, **summ(E.ret7, E.ret30, ev)))
    T1 = pd.DataFrame(rows); T1.to_csv(f'{OUT}ETH看BTC_1_按谁的格子.csv', index=False, encoding='utf-8-sig')
    # 分得开不开：五档 30 天平均的最大减最小、按事件数加权的离散
    spr = []
    for (pos, col, who), g in T1[T1.档 != '全部'].groupby(['位置', '比法', '按谁']):
        g = g.dropna(subset=['30天平均'])
        w = g.事件 / g.事件.sum(); m = (w * g['30天平均']).sum()
        spr.append(dict(位置=pos, 比法=col, 按谁=who, 五档30天平均最高减最低=round(g['30天平均'].max() - g['30天平均'].min(), 1),
                        按次数加权的离散=round(float(np.sqrt((w * (g['30天平均'] - m) ** 2).sum())), 1)))
    S1 = pd.DataFrame(spr)
    # 2 打架
    rows2 = []
    for col in ['b90', 'b180']:
        bh, bl = B[col].isin(HI), B[col].isin(LO); eh, el = E[col].isin(HI), E[col].isin(LO)
        cats = {'同向很高': bh & eh, '同向很低': bl & el, 'BTC高ETH低': bh & el, 'BTC低ETH高': bl & eh, '全部日子': pd.Series(True, index=idx)}
        for name, m in cats.items():
            rows2.append(dict(比法=col, 类=name, 天数=int(m.sum()), **summ(E.ret7, E.ret30, p6.events(m))))
    T2 = pd.DataFrame(rows2); T2.to_csv(f'{OUT}ETH看BTC_2_两边打架.csv', index=False, encoding='utf-8-sig')
    # 3 ETH 那几格逐次标 BTC
    rows3 = []
    for lab in ['很高(>90%)', '很低(<10%)']:
        for t in p6.events(E['底部_中'] & (E['b90'] == lab)):
            bpos = '底部' if B.loc[t, '底部_中'] else ('顶部' if B.loc[t, '顶部_中'] else ('下跌' if B.loc[t, '下跌_中'] else '都不是'))
            if B.loc[t, '底部_中'] and B.loc[t, '下跌_中']: bpos = '底部+下跌'
            rows3.append(dict(ETH格子=f'底部×{lab}', 日期=t.strftime('%Y-%m-%d'), ETH收盘=round(E.close[t], 1),
                              ETH费率年化pct=round(E.f3ann[t] * 100, 1), BTC位置=bpos, BTC费率档_90天=B.loc[t, 'b90'],
                              BTC费率档_180天=B.loc[t, 'b180'], BTC费率年化pct=round(B.f3ann[t] * 100, 1),
                              ETH之后7天pct=round(E.ret7[t] * 100, 1) if pd.notna(E.ret7[t]) else None,
                              ETH之后30天pct=round(E.ret30[t] * 100, 1) if pd.notna(E.ret30[t]) else None,
                              BTC之后30天pct=round(B.ret30[t] * 100, 1) if pd.notna(B.ret30[t]) else None))
    T3 = pd.DataFrame(rows3); T3.to_csv(f'{OUT}ETH看BTC_3_逐次标BTC.csv', index=False, encoding='utf-8-sig')
    # 顺带
    rb, re = B.close.pct_change(), E.close.pct_change()
    cor = {'全段': round(rb.corr(re), 2)}
    for y in sorted(set(idx.year)):
        m = idx.year == y; cor[str(y)] = round(rb[m].corr(re[m]), 2)
    dn = B['下跌_中']
    base = {}
    for name, m in [('BTC在下跌行情', dn), ('BTC不在下跌行情', ~dn)]:
        r = E.ret30[m].dropna(); ev = p6.events(m)
        base[name] = dict(天数=int(m.sum()), ETH之后30天上涨占比_逐日=round((r > 0).mean() * 100),
                          ETH之后30天平均_逐日=round(r.mean() * 100, 1), **{('冷却7天_' + k): v for k, v in summ(E.ret7, E.ret30, ev).items()})
    rep = dict(范围=f'{idx[0].date()} ~ {idx[-1].date()}', 分得开不开=S1.to_dict('records'), 相关=cor, BTC下跌行情=base)
    json.dump(rep, open(f'{OUT}ETH看BTC_汇总.json', 'w'), ensure_ascii=False, indent=1, default=str)
    pd.set_option('display.width', 250)
    print(rep['范围']); print(S1.to_string(index=False)); print(cor); print(json.dumps(base, ensure_ascii=False))
    print(T1[T1.比法.isin(['b90', 'b180'])].to_string(index=False)); print(T2.to_string(index=False)); print(T3.to_string(index=False))


if __name__ == '__main__':
    main()
