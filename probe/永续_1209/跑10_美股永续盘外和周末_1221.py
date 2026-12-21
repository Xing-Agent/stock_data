"""永续卡草稿用：币安美股永续（2026 年上线，数据到 12-11），盘外和周末走多少、一天最大不利、资金费。
时段按美东时间：常规 09:30–16:00；盘前盘后 04:00–09:30、16:00–20:00；其余为夜里；周六周日全天算周末。"""
import pandas as pd, numpy as np, json
B = 'market_ext_1105/币安美股永续_1212/'
out = {}
for s in ['QQQ', 'TQQQ', 'SOXL', 'NVDA', 'TSLA']:
    d = pd.read_csv(B + f'{s}/15m.csv.gz')
    d['t'] = pd.to_datetime(d.open_time, unit='ms', utc=True).dt.tz_convert('America/New_York')
    d = d.set_index('t')
    r = np.log(d.close / d.open)
    hm = d.index.hour * 60 + d.index.minute; wd = d.index.dayofweek
    seg = np.where(wd >= 5, '周末', np.where((hm >= 570) & (hm < 960), '常规', np.where((hm >= 240) & (hm < 1200), '盘前盘后', '夜里')))
    var = (r ** 2).groupby(seg).sum(); share = (var / var.sum() * 100).round(0).to_dict()
    # 周末：周五 16:00 收盘 → 周一 09:30 开盘
    wk = []
    for fri in d.index[(wd == 4) & (hm == 945)]:
        mon = fri.normalize() + pd.Timedelta(days=3, hours=9, minutes=30)
        if mon in d.index: wk.append(d.open[mon] / d.close[fri] - 1)
    wk = pd.Series(wk)
    # 一天（美东自然日）里离开盘最多往下、往上
    g = d.groupby(d.index.date)
    dn = (g.low.min() / g.open.first() - 1); up = (g.high.max() / g.open.first() - 1)
    f = pd.read_csv(B + f'{s}/资金费.csv.gz'); fr = f.last_funding_rate.astype(float)
    days = (f.calc_time.iloc[-1] - f.calc_time.iloc[0]) / 86400000
    out[s] = dict(从=str(d.index[0].date()), 到=str(d.index[-1].date()), 波动占比pct=share,
                  周末跳空次数=len(wk), 周末跳空绝对值中位pct=round(wk.abs().median() * 100, 2), 周末跳空九成pct=round(wk.abs().quantile(.9) * 100, 2),
                  周末跳空最大pct=round(wk.abs().max() * 100, 2),
                  一天里最深下探_九成pct=round(-dn.quantile(.1) * 100, 1), 一天里最深下探_最大pct=round(-dn.min() * 100, 1),
                  一天里最高上冲_九成pct=round(up.quantile(.9) * 100, 1), 一天里最高上冲_最大pct=round(up.max() * 100, 1),
                  资金费_多头一年付pct=round(fr.sum() / days * 365 * 100, 1) if days > 0 else None, 资金费为0的占比pct=round((fr == 0).mean() * 100))
    print(s, out[s])
json.dump(out, open('probe/永续_1209/out/美股永续盘外和周末_1221.json', 'w'), ensure_ascii=False, indent=1)
