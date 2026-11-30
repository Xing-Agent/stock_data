# 《266》待拍板第 1 条，Lin 11-30 回「同意」= 照倾向办 → 先拿历史试。
# 问题：下跌趋势里，反抽碰同一条阻力，第 1、2、3 次「刺穿前高又收回」（假突破）进空，第三次是不是更好？
# 数据：market_tech_exam_1119 的 QQQ / TQQQ / SOXL 1 小时线（2020-01 ~ 2026-11，拆股折算），
#       只留美东 9:00~15:00 开头的 7 根（同《265》）。没扣成本。日线状态用前一天收盘的。
# 阻力：前 60 根里（去掉最近 5 根）的最高点 L。
# 碰：这根最高点到 L 下方 0.25×ATR 以内；前 10 根都没碰过同一条线才算新的一次。同一条线 = 和上一次碰的 L 相差不到 0.25×ATR。
# 假突破（扳机）：这根最高点 > L、收盘 < L。收盘进空。
# 硬止损：这根最高点 + 0.5×ATR。目标 2 倍风险，最多拿 35 根，到时间按收盘平。同一根里先算止损。一次只拿一笔。
# 另记：35 根内最深往下走了几倍风险（不管有没有先止损），和先碰止损之前最深走了几倍。
import pandas as pd, numpy as np, json, sys
sys.path.insert(0, 'probe/Gemini拍板试_1129')
from zoneinfo import ZoneInfo
D = 'market_tech_exam_1119/'; ET = ZoneInfo('America/New_York'); OUT = 'probe/Gemini拍板试_1130/'

def load(sym):
    h = pd.read_csv(D + f'{sym}_1h_含盘前盘后_拆股折算.csv')
    t = pd.to_datetime(h.time, utc=True).dt.tz_convert(ET)
    h = h[(t.dt.hour >= 9) & (t.dt.hour <= 15)].copy(); h['t'] = t[h.index]; h = h.reset_index(drop=True)
    tr = np.maximum(h.high - h.low, np.maximum((h.high - h.close.shift()).abs(), (h.low - h.close.shift()).abs()))
    h['atr'] = tr.rolling(14).mean()
    d = pd.read_csv(D + f'{sym}_日线_拆股折算.csv'); d['date'] = pd.to_datetime(d.time, utc=True).dt.date
    d['m20'] = d.close.rolling(20).mean(); d['m50'] = d.close.rolling(50).mean()
    d['down'] = (d.close < d.m20) & (d.m20 < d.m50) & (d.m20 < d.m20.shift(3))
    d['down_prev'] = d.down.shift().fillna(False).astype(bool)
    h['date'] = h.t.dt.date
    return h.merge(d[['date', 'down_prev']], on='date', how='left')

def run(h, sym, N=60, TGT=2.0, TMAX=35, GAP=10, SPAN=120):
    # 第一版按「L 不变才算同一条线」数，刺穿后 L 自己会跟着变高，数不出第 2、3 次（117 笔里 112 笔是第 1 次）。
    # 这版：第一次碰时把线定住（lv），之后 SPAN 根以内、隔了 GAP 根以上再碰到「lv 下方 0.5×ATR 到上方 1.5×ATR」算同一条线的下一次。
    # 刺穿前高 = 这一次的最高点超过「lv 和之前几次碰时的最高点」里最高的那个（ref），收盘又收回 ref 下面。只看每一次碰的前 3 根。
    o, hi, lo, c, a = h.open.values, h.high.values, h.low.values, h.close.values, h.atr.values
    n = len(h); rows = []; last_touch = -999; lv = None; first = -999; k = 0; ref = None; ep_start = -999; busy_until = -1; ep_hi = None
    for i in range(N + 15, n - 1):
        if not a[i] > 0: continue
        L = hi[i - N:i - 5].max()
        same = lv is not None and i - first <= SPAN and lv - 0.5 * a[i] <= hi[i] <= lv + 1.5 * a[i]
        touch = same or hi[i] >= L - 0.25 * a[i]
        if not touch: continue
        if i - last_touch > GAP:          # 新的一次
            if same: ref = max(ref, ep_hi); k += 1
            else: lv = L; first = i; k = 1; ref = L
            ep_start = i; ep_hi = hi[i]
        else:
            ep_hi = max(ep_hi, hi[i]) if ep_hi is not None else hi[i]
        last_touch = i
        if i - ep_start > 2: continue
        if not (hi[i] > ref and c[i] < ref): continue
        if i <= busy_until: continue
        entry = c[i]; stop = hi[i] + 0.5 * a[i]; R = stop - entry
        if R <= 0: continue
        tgt = entry - TGT * R; out = None; mfe = 0.0; mfe_pre = None
        for j in range(i + 1, min(i + 1 + TMAX, n)):
            if hi[j] >= stop and out is None:
                out = (j, max(o[j], stop), '止损'); mfe_pre = mfe
            if out is None and lo[j] <= tgt: out = (j, min(o[j], tgt), '目标')
            mfe = max(mfe, (entry - lo[j]) / R)
        if out is None: j = min(i + TMAX, n - 1); out = (j, c[j], '到时间')
        if mfe_pre is None: mfe_pre = mfe
        busy_until = out[0]
        rows.append(dict(sym=sym, t=str(h.t[i]), k=k, down=bool(h.down_prev[i]), R=round((entry - out[1]) / R, 4),
                         how=out[2], mfe35=round(mfe, 3), mfe_before_stop=round(mfe_pre, 3)))
    return rows

def st(x):
    x = np.asarray(x, float)
    if len(x) == 0: return dict(n=0)
    return dict(n=len(x), avgR=round(x.mean(), 3), t=round(x.mean() / (x.std(ddof=1) / np.sqrt(len(x))), 2) if len(x) > 2 and x.std(ddof=1) > 0 else None,
                win=round((x > 0).mean() * 100, 1))
def diff(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 3 or len(b) < 3: return None
    d = a.mean() - b.mean(); se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return dict(diff=round(d, 3), t=round(d / se, 2))

rows = []
for s in ['QQQ', 'TQQQ', 'SOXL']: rows += run(load(s), s)
df = pd.DataFrame(rows); df['kk'] = df.k.clip(upper=3)
df['yr'] = np.where(df.t.str[:4] <= '2022', '2020-2022', '2023-2026')
df.to_csv(OUT + '逐笔.csv', index=False)
summ = {}
for name, sub in [('全部', df), ('日线下跌时', df[df.down]), ('2020-2022', df[df.yr == '2020-2022']), ('2023-2026', df[df.yr == '2023-2026'])] + \
                 [(s, df[df.sym == s]) for s in ['QQQ', 'TQQQ', 'SOXL']]:
    g = {f'第{k}次' if k < 3 else '第3次及以后': dict(**st(sub[sub.kk == k].R), 最深_倍风险_中位=round(float(sub[sub.kk == k].mfe35.median()), 2) if (sub.kk == k).any() else None)
         for k in [1, 2, 3]}
    g['第3次比第1次'] = diff(sub[sub.kk == 3].R, sub[sub.kk == 1].R)
    g['第3次比第1、2次'] = diff(sub[sub.kk == 3].R, sub[sub.kk < 3].R)
    summ[name] = g
json.dump(summ, open(OUT + '汇总.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(summ, ensure_ascii=False, indent=1))
