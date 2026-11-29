# 《264》待拍板第 1、3 条，Lin 11-29 拍板「照倾向办」→ 先拿历史试。
# 数据：market_tech_exam_1119 的 QQQ / TQQQ / SOXL 1 小时线（2020-01 ~ 2026-11，拆股折算），
#       只留美东 9:00~15:00 开头的 7 根（9:00 那根混了盘前半小时，照 README 说明）。没扣成本。
# 试一：破位追空，三种出场比：A 只等硬止损 / B 收盘站回颈线就走（卡 v0.43）/ C 反抽到这段跌幅 0.5 就走 / C2 收盘站上 0.382 就走
# 试三：第一次碰到阻力后，是直接冲过去多还是先横一段再过去多；两种进法（追第一根站上 vs 横盘走完再进）比
import pandas as pd, numpy as np, json, sys
from zoneinfo import ZoneInfo
D = 'market_tech_exam_1119/'
ET = ZoneInfo('America/New_York')
OUT = 'probe/Gemini拍板试_1129/'

def load(sym):
    h = pd.read_csv(D + f'{sym}_1h_含盘前盘后_拆股折算.csv')
    t = pd.to_datetime(h.time, utc=True).dt.tz_convert(ET)
    h = h[(t.dt.hour >= 9) & (t.dt.hour <= 15)].copy()
    h['t'] = t[h.index]
    h = h.reset_index(drop=True)
    tr = np.maximum(h.high - h.low, np.maximum((h.high - h.close.shift()).abs(), (h.low - h.close.shift()).abs()))
    h['atr'] = tr.rolling(14).mean()
    d = pd.read_csv(D + f'{sym}_日线_拆股折算.csv')
    d['date'] = pd.to_datetime(d.time, utc=True).dt.date
    d['m20'] = d.close.rolling(20).mean(); d['m50'] = d.close.rolling(50).mean()
    d['down'] = (d.close < d.m20) & (d.m20 < d.m50) & (d.m20 < d.m20.shift(3))
    d['up'] = (d.close > d.m20) & (d.m20 > d.m50) & (d.m20 > d.m20.shift(3))
    # 用前一天收盘的日线状态（不偷看当天）
    d['down_prev'] = d.down.shift(); d['up_prev'] = d.up.shift()
    h['date'] = h.t.dt.date
    h = h.merge(d[['date', 'down_prev', 'up_prev']], on='date', how='left')
    return h

def stats(rs):
    rs = np.array(rs, float)
    if len(rs) == 0: return dict(n=0)
    return dict(n=int(len(rs)), avgR=round(rs.mean(), 3), win=round((rs > 0).mean() * 100, 1),
                medR=round(float(np.median(rs)), 3), sumR=round(rs.sum(), 1))

# ---------------- 试一 ----------------
def test1(h, sym, N=20, TGT=2.0, TMAX=35):
    o, hi, lo, c, a = h.open.values, h.high.values, h.low.values, h.close.values, h.atr.values
    down = h.down_prev.values
    rows = []; i = N + 15; n = len(h)
    while i < n - 1:
        lvl = lo[i - N:i].min()
        if not (c[i] < lvl and c[i - 1] >= lvl and a[i] > 0):
            i += 1; continue
        entry = c[i]; H0 = hi[i - 5:i + 1].max()
        stop = H0 + 0.5 * a[i]; R = stop - entry
        if R <= 0: i += 1; continue
        tgt = entry - TGT * R
        res = {}
        for m in 'A', 'B', 'C', 'C2':
            L = lo[i]; out = None
            for j in range(i + 1, min(i + 1 + TMAX, n)):
                # 先看止损（同一根里先算坏的）
                if hi[j] >= stop:
                    px = max(o[j], stop); out = (j, px, '止损'); break
                if m == 'C':
                    lv5 = L + 0.5 * (H0 - L)
                    if hi[j] >= lv5 and L < entry:
                        px = max(o[j], lv5); out = (j, px, '0.5撤'); break
                if lo[j] <= tgt:
                    px = min(o[j], tgt); out = (j, px, '目标'); break
                L = min(L, lo[j])
                if m == 'B' and c[j] > lvl:
                    out = (j, c[j], '站回颈线'); break
                if m == 'C2' and L < entry and c[j] > L + 0.382 * (H0 - L):
                    out = (j, c[j], '站上0.382'); break
            if out is None:
                j = min(i + TMAX, n - 1); out = (j, c[j], '到时间')
            res[m] = ((entry - out[1]) / R, out[2], out[0])
        rows.append(dict(sym=sym, t=str(h.t[i]), down=bool(down[i]) if down[i] == down[i] else False,
                         entry=entry, stop=stop, **{f'R_{m}': round(res[m][0], 4) for m in res},
                         **{f'how_{m}': res[m][1] for m in res}))
        i = res['A'][2] + 1  # 一次只拿一笔（按 A 的出场算下一笔）
    return rows

# ---------------- 试三 ----------------
def test3(h, sym, N=60, TMAX=30, TGT=2.0):
    o, hi, lo, c, a = h.open.values, h.high.values, h.low.values, h.close.values, h.atr.values
    n = len(h); rows = []; i = N + 15; last_touch = -999
    while i < n - TMAX - 1:
        R0 = hi[i - N:i - 5].max()  # 阻力：前 60 根里（去掉最近 5 根）的最高
        A = a[i]
        near_before = hi[i - 10:i].max() >= R0 - 0.25 * A
        if not (A > 0 and hi[i] >= R0 - 0.25 * A and c[i] <= R0 and not near_before and i - last_touch > 10):
            i += 1; continue
        last_touch = i
        # 结局分类
        brk = None; fail = None
        for j in range(i + 1, i + 1 + TMAX):
            if c[j] > R0: brk = j; break
            if lo[j] < R0 - 2 * A: fail = j; break
        if brk is None:
            kind = '先回落2ATR' if fail else '30根内没突破也没回落'
        else:
            kind = '3根内直接突破' if brk - i <= 3 else '先横一段再突破'
        # 进法一：追第一根收盘站上（止损 = 阻力下方 1×ATR，卡里箱体突破 1~1.5×ATR）
        def run(entry_j, entry, stop):
            R = entry - stop
            if R <= 0: return None
            tgt = entry + TGT * R
            for j in range(entry_j + 1, min(entry_j + 1 + 35, n)):
                if lo[j] <= stop: return (min(o[j], stop) - entry) / R
                if hi[j] >= tgt: return (max(o[j], tgt) - entry) / R
            j = min(entry_j + 35, n - 1); return (c[j] - entry) / R
        r1 = run(brk, c[brk], R0 - 1.0 * A) if brk else None
        # 进法二：碰阻力后，至少横 5 根（这 5 根最高最低差 ≤ 1.5×ATR、最低不低于阻力下 1.5×ATR），
        #         然后收盘站上横盘最高 → 进；止损 = 横盘最低 − 0.5×ATR
        r2 = None; e2 = None
        for j in range(i + 5, i + 1 + TMAX):
            win = slice(j - 5, j)
            bh, bl = hi[win].max(), lo[win].min()
            if bh - bl <= 1.5 * A and bl >= R0 - 1.5 * A and c[j] > max(bh, R0) and c[j - 1] <= max(bh, R0):
                e2 = j; r2 = run(j, c[j], bl - 0.5 * A); break
            if lo[j] < R0 - 2 * A: break
        rows.append(dict(sym=sym, t=str(h.t[i]), kind=kind, up=bool(h.up_prev[i]) if h.up_prev[i] == h.up_prev[i] else False,
                         R_追第一根=None if r1 is None else round(r1, 4), R_横完再进=None if r2 is None else round(r2, 4)))
        i += 1
    return rows

t1, t3 = [], []
for s in 'QQQ', 'TQQQ', 'SOXL':
    h = load(s)
    t1 += test1(h, s); t3 += test3(h, s)
T1 = pd.DataFrame(t1); T3 = pd.DataFrame(t3)
T1.to_csv(OUT + '试一_破位追空_逐笔.csv', index=False); T3.to_csv(OUT + '试三_碰阻力_逐次.csv', index=False)

summ = {'试一': {}, '试三': {}}
for name, sub in [('全部', T1), ('日线下跌时', T1[T1.down])] + [(s, T1[T1.sym == s]) for s in ('QQQ', 'TQQQ', 'SOXL')]:
    d = {m: stats(sub[f'R_{m}']) for m in ('A', 'B', 'C', 'C2')}
    # 误杀：A 打到 2R 目标的单子，被 B / C / C2 提前平掉的有几笔
    big = sub[sub.how_A == '目标']
    d['A打到目标的笔数'] = int(len(big))
    for m in 'B', 'C', 'C2':
        d[f'{m}把其中几笔提前平了'] = int((big[f'how_{m}'] != '目标').sum())
    losers = sub[sub.R_A < 0]
    d['A亏钱那些单'] = {m: stats(losers[f'R_{m}']) for m in ('A', 'B', 'C', 'C2')}
    summ['试一'][name] = d
for name, sub in [('全部', T3), ('日线上涨时', T3[T3.up])] + [(s, T3[T3.sym == s]) for s in ('QQQ', 'TQQQ', 'SOXL')]:
    k = sub.kind.value_counts().to_dict()
    b = k.get('3根内直接突破', 0) + k.get('先横一段再突破', 0)
    summ['试三'][name] = dict(碰阻力次数=int(len(sub)), 结局={kk: int(v) for kk, v in k.items()},
                            突破里先横的占比=round(k.get('先横一段再突破', 0) / b * 100, 1) if b else None,
                            追第一根=stats(sub.R_追第一根.dropna()), 横完再进=stats(sub.R_横完再进.dropna()))
json.dump(summ, open(OUT + '汇总.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(summ, ensure_ascii=False, indent=1))
