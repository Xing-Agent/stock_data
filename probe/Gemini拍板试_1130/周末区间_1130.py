# 顺带核《266》里 Gemini 第 145 轮「周末看 1 小时布林上下轨，上轨是顶、下轨是底」：
# 用美股永续的 1 小时线（Binance，market_tech_exam_1119），每个周末取美东周五 16:00 前最后一根收线时的 1 小时布林（20 根、2 倍），
# 看周五 16:00 到周日 18:00 之间最高 / 最低有没有出框、出框多少。只是描述，没扣成本、不做交易。
import pandas as pd, numpy as np, json
from zoneinfo import ZoneInfo
ET = ZoneInfo('America/New_York'); D = 'market_tech_exam_1119/'
res = {}
for s in ['QQQ', 'TQQQ', 'SOXL', 'SPY', 'NVDA']:
    h = pd.read_csv(D + f'永续_{s}_1h_Binance.csv'); h['t'] = pd.to_datetime(h.time, utc=True).dt.tz_convert(ET)
    h['mb'] = h.close.rolling(20).mean(); sd = h.close.rolling(20).std(ddof=0); h['ub'] = h.mb + 2 * sd; h['lb'] = h.mb - 2 * sd
    rows = []
    for fri in sorted(set(h.t[h.t.dt.weekday == 4].dt.date)):
        f16 = pd.Timestamp(fri, tz=ET) + pd.Timedelta(hours=16); s18 = f16 + pd.Timedelta(hours=50)
        pre = h[h.t < f16]
        if len(pre) < 25 or not (h.t >= s18).any(): continue
        b = pre.iloc[-1]; w = h[(h.t >= f16) & (h.t < s18)]
        if len(w) < 30 or not b.ub > 0: continue
        width = b.ub - b.lb
        up = max(0, w.high.max() - b.ub); dn = max(0, b.lb - w.low.min())
        rows.append(dict(fri=str(fri), 出上轨=up > 0, 出下轨=dn > 0, 出框最多_框宽倍=round(max(up, dn) / width, 2),
                         周末振幅_框宽倍=round((w.high.max() - w.low.min()) / width, 2)))
    df = pd.DataFrame(rows)
    res[s] = dict(周末数=len(df), 两边都没出框=int((~df.出上轨 & ~df.出下轨).sum()), 出过框=int((df.出上轨 | df.出下轨).sum()),
                  出框最多_框宽倍_中位=float(df.出框最多_框宽倍.median()), 周末振幅_框宽倍_中位=float(df.周末振幅_框宽倍.median()),
                  起止=f'{df.fri.min()}~{df.fri.max()}')
json.dump(res, open('probe/Gemini拍板试_1130/周末区间_汇总.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
