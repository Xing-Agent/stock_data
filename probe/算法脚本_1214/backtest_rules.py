# -*- coding: utf-8 -*-
"""《1073》跑批-5：进场规则的现成样式 + 策略库里几条的进场。

只管「哪些天是信号」，不管怎么买卖算账（那是 backtest_core.py 的事）。
每条规则只吃日线 bars（[{date, open, high, low, close, volume}, ...]，旧的在前）和几个数，
吐出和 bars 一样长的 True / False：True = 这一天收盘后信号成立（第二天开盘买由底座处理）。

三种用法：
  1. 给底座：signals(bars, "down_streak", n=3) → [False, ..., True, ...]
     （backtest_core._get_signals 会按这个名字来找）
  2. 给卡：main(data, {"rule": "down_streak", "rule_args": {"n": 3}}) → 列出信号日期和一段「中文」。
     接口照 tool_calc.py：data 里是平台取到的日线，用 key_levels.py 的 K._as_data / K._as_params / K.adjust_for_splits。
  3. 策略库那几条还带「原著怎么卖」：strategy_exit(name) → 能交给底座的出场参数 + 底座做不了、要照实说的那部分。

写死的口径（每次都在「中文」里交代）：
  · 只用当天收盘及以前的数，不偷看。信号是「事件」：条件从不成立变成成立的那一天才算一次，
    连着成立的后几天不再算（和我们回测引擎 engine/matrices.py 的 _event_only 一样）。
    例外写在各条里（比如「连跌 N 天」只在第 N 天算一次，连跌第 N+1 天不算）。
  · 均线 = 简单平均，含当天。RSI = 威尔德的算法（和 engine/signals.py 的 rsi 一样）。
  · 「今天」= 数据里最后一根 K 线。不用随机数、不用电脑时间，同样的输入永远同样的输出。
  · 策略库那几条的参数照 engine/configs/ 里那一版的 yaml，一个数都不另编；各条注明出自哪个文件。
"""
import os, sys, datetime as _dt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
_K = None


def _k():
    global _K
    if _K is None:
        import importlib.util
        p = os.path.join(ROOT, "skills_v2", "xing-ta-master", "scripts", "key_levels.py")
        sp = importlib.util.spec_from_file_location("key_levels_for_rules", p)
        _K = importlib.util.module_from_spec(sp); sp.loader.exec_module(_K)
    return _K


# ================================================================ 小工具（全部纯 Python，结果和机器、版本无关）
def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _col(bars, k):
    return [_f(b.get(k)) for b in bars]


def _sma(xs, n):
    out = [None] * len(xs); s = 0.0; bad = 0
    for i, x in enumerate(xs):
        if x is None: bad += 1
        else: s += x
        if i >= n:
            y = xs[i - n]
            if y is None: bad -= 1
            else: s -= y
        if i >= n - 1 and bad == 0:
            out[i] = s / n
    return out


def _rsi(c, n):
    """威尔德 RSI：涨跌幅用 1/n 的指数平均（adjust=False），前 n 根不出数。和 engine/signals.py 同一个写法。"""
    out = [None] * len(c); au = ad = None; k = 0
    for i in range(1, len(c)):
        if c[i] is None or c[i - 1] is None:
            au = ad = None; k = 0; continue
        d = c[i] - c[i - 1]; up = max(d, 0.0); dn = max(-d, 0.0); a = 1.0 / n
        if au is None:
            au, ad = up, dn
        else:
            au = au + a * (up - au); ad = ad + a * (dn - ad)
        k += 1
        if k >= n:
            out[i] = 100.0 if ad == 0 and au > 0 else (None if ad == 0 else 100.0 - 100.0 / (1.0 + au / ad))
    return out


def _event(state):
    out = []; prev = False
    for s in state:
        s = bool(s); out.append(s and not prev); prev = s
    return out


def _roll_max(xs, n, i):
    w = xs[i - n:i]
    return None if len(w) < n or any(x is None for x in w) else max(w)


def _roll_min(xs, n, i):
    w = xs[i - n:i]
    return None if len(w) < n or any(x is None for x in w) else min(w)


def _date(b):
    return str(b.get("date") or "")[:10]


# ================================================================ 一、通用样式（用户嘴里的说法）
def down_streak(bars, n=3):
    """连跌 N 天：收盘比前一天低，连着第 N 天那天算一次（连跌第 N+1 天不再算，要先断了再重新数）。"""
    n = int(n); c = _col(bars, "close"); out = [False] * len(c); run = 0
    for i in range(1, len(c)):
        run = run + 1 if (c[i] is not None and c[i - 1] is not None and c[i] < c[i - 1]) else 0
        out[i] = run == n
    return out


def up_streak(bars, n=3):
    """连涨 N 天：收盘比前一天高，连着第 N 天那天算一次。"""
    n = int(n); c = _col(bars, "close"); out = [False] * len(c); run = 0
    for i in range(1, len(c)):
        run = run + 1 if (c[i] is not None and c[i - 1] is not None and c[i] > c[i - 1]) else 0
        out[i] = run == n
    return out


def big_drop(bars, pct=5):
    """单日跌超 X%：收盘比前一天收盘跌 X% 或更多，每次都算。"""
    p = float(pct) / 100; c = _col(bars, "close")
    return [False] + [c[i] is not None and c[i - 1] and c[i] / c[i - 1] - 1 <= -p for i in range(1, len(c))]


def big_rise(bars, pct=5):
    """单日涨超 X%：收盘比前一天收盘涨 X% 或更多，每次都算。"""
    p = float(pct) / 100; c = _col(bars, "close")
    return [False] + [c[i] is not None and c[i - 1] and c[i] / c[i - 1] - 1 >= p for i in range(1, len(c))]


def new_high(bars, n=20):
    """创 N 日新高：收盘高过之前 N 天（不含当天）的最高收盘。连着几天都新高只算第一天。"""
    n = int(n); c = _col(bars, "close"); st = [False] * len(c)
    for i in range(n, len(c)):
        m = _roll_max(c, n, i); st[i] = m is not None and c[i] is not None and c[i] > m
    return _event(st)


def new_low(bars, n=20):
    """创 N 日新低：收盘低过之前 N 天（不含当天）的最低收盘。连着几天都新低只算第一天。"""
    n = int(n); c = _col(bars, "close"); st = [False] * len(c)
    for i in range(n, len(c)):
        m = _roll_min(c, n, i); st[i] = m is not None and c[i] is not None and c[i] < m
    return _event(st)


def above_ma(bars, n=50):
    """站上 N 日均线：前一天收盘在均线下面（或贴着），今天收盘在均线上面。"""
    n = int(n); c = _col(bars, "close"); m = _sma(c, n)
    return _event([m[i] is not None and c[i] is not None and c[i] > m[i] for i in range(len(c))])


def below_ma(bars, n=50):
    """跌破 N 日均线：前一天收盘在均线上面（或贴着），今天收盘在均线下面。"""
    n = int(n); c = _col(bars, "close"); m = _sma(c, n)
    return _event([m[i] is not None and c[i] is not None and c[i] < m[i] for i in range(len(c))])


def ma_cross_up(bars, fast=50, slow=200):
    """短均线上穿长均线（金叉）：短的从不高于长的变成高于长的那一天。"""
    c = _col(bars, "close"); a = _sma(c, int(fast)); b = _sma(c, int(slow))
    return _event([a[i] is not None and b[i] is not None and a[i] > b[i] for i in range(len(c))])


def ma_cross_down(bars, fast=50, slow=200):
    """短均线下穿长均线（死叉）：短的从不低于长的变成低于长的那一天。"""
    c = _col(bars, "close"); a = _sma(c, int(fast)); b = _sma(c, int(slow))
    return _event([a[i] is not None and b[i] is not None and a[i] < b[i] for i in range(len(c))])


def pullback_ma(bars, n=20, tol_pct=1, above_days=5):
    """回踩 N 日均线收在线上：之前 above_days 天收盘都在均线上方；今天最低价碰到均线（或离均线不到 tol_pct%），收盘仍在均线上方。"""
    n = int(n); tol = float(tol_pct) / 100; k = int(above_days)
    c = _col(bars, "close"); lo = _col(bars, "low"); m = _sma(c, n); out = [False] * len(c)
    for i in range(max(n + k, 1), len(c)):
        if m[i] is None or c[i] is None or lo[i] is None: continue
        prior = all(m[j] is not None and c[j] is not None and c[j] > m[j] for j in range(i - k, i))
        out[i] = prior and lo[i] <= m[i] * (1 + tol) and c[i] > m[i]
    return out


def rsi_below(bars, period=14, level=30):
    """RSI 低于某个数：RSI 从不低于变成低于的那一天。"""
    r = _rsi(_col(bars, "close"), int(period)); lv = float(level)
    return _event([x is not None and x < lv for x in r])


def rsi_above(bars, period=14, level=70):
    """RSI 高于某个数：RSI 从不高于变成高于的那一天。"""
    r = _rsi(_col(bars, "close"), int(period)); lv = float(level)
    return _event([x is not None and x > lv for x in r])


def far_below_ma(bars, n=20, pct=10):
    """收盘在 N 日均线下方 X% 以上：从不到变成到的那一天。"""
    n = int(n); p = float(pct) / 100; c = _col(bars, "close"); m = _sma(c, n)
    return _event([m[i] is not None and c[i] is not None and c[i] <= m[i] * (1 - p) for i in range(len(c))])


def far_above_ma(bars, n=20, pct=10):
    """收盘在 N 日均线上方 X% 以上：从不到变成到的那一天。"""
    n = int(n); p = float(pct) / 100; c = _col(bars, "close"); m = _sma(c, n)
    return _event([m[i] is not None and c[i] is not None and c[i] >= m[i] * (1 + p) for i in range(len(c))])


def volume_surge(bars, n=20, ratio=2):
    """放量：当天成交量是之前 N 天（不含当天）平均量的 ratio 倍或以上，每次都算。"""
    n = int(n); r = float(ratio); v = _col(bars, "volume"); out = [False] * len(v)
    for i in range(n, len(v)):
        w = v[i - n:i]
        if v[i] is None or any(x is None for x in w): continue
        a = sum(w) / n; out[i] = a > 0 and v[i] >= r * a
    return out


def volume_dry(bars, n=20, ratio=0.5):
    """缩量：当天成交量只有之前 N 天平均量的 ratio 倍或更少，每次都算。"""
    n = int(n); r = float(ratio); v = _col(bars, "volume"); out = [False] * len(v)
    for i in range(n, len(v)):
        w = v[i - n:i]
        if v[i] is None or any(x is None for x in w): continue
        a = sum(w) / n; out[i] = a > 0 and v[i] <= r * a
    return out


def gap_up(bars, pct=3):
    """跳空高开：开盘比前一天收盘高 X% 或以上，每次都算。"""
    p = float(pct) / 100; o = _col(bars, "open"); c = _col(bars, "close")
    return [False] + [o[i] is not None and c[i - 1] and o[i] / c[i - 1] - 1 >= p for i in range(1, len(o))]


def gap_down(bars, pct=3):
    """跳空低开：开盘比前一天收盘低 X% 或以上，每次都算。"""
    p = float(pct) / 100; o = _col(bars, "open"); c = _col(bars, "close")
    return [False] + [o[i] is not None and c[i - 1] and o[i] / c[i - 1] - 1 <= -p for i in range(1, len(o))]


# ================================================================ 二、策略库里的几条（参数照 engine/configs/）
def turtle_20(bars, lookback=20):
    """技-1 海龟系统一（engine/configs/技-1.yaml）：收盘高过之前 20 天（不含当天）的最高收盘，第一天算。"""
    return new_high(bars, int(lookback))


def turtle_55(bars, lookback=55):
    """技-1 海龟系统二（技-1.yaml 注明 runner 另跑 55 日）：收盘高过之前 55 天的最高收盘，第一天算。"""
    return new_high(bars, int(lookback))


def _month_ends(bars):
    """日历月里最后一个交易日。数据最后一根不当月末（那个月可能还没走完）。"""
    d = [_date(b) for b in bars]
    return [i < len(d) - 1 and d[i][:7] != d[i + 1][:7] for i in range(len(d))]


def faber_10m(bars, months=10):
    """技-2 法伯月线（engine/configs/技-2.yaml）：月末收盘高过最近 10 个月末收盘的平均（含本月），
    从「在线下」变成「在线上」的那个月末算一次。月中不判断。"""
    n = int(months); c = _col(bars, "close"); me = _month_ends(bars); out = [False] * len(c)
    mc = []; prev = None
    for i in range(len(c)):
        if not me[i] or c[i] is None: continue
        mc.append(c[i])
        if len(mc) >= n:
            st = c[i] > sum(mc[-n:]) / n
            out[i] = st and prev is False
            prev = st
        else:
            prev = None if prev is None else prev
    return out


def _weeks(bars):
    """按 ISO 周把日线并成周线：每周最后一个交易日代表这一周。数据最后一周如果最后一根不是周五，当作还没走完，不出信号。"""
    keys = []
    for b in bars:
        y, m, dd = map(int, _date(b).split("-")); iso = _dt.date(y, m, dd).isocalendar(); keys.append((iso[0], iso[1]))
    groups = []; cur = None
    for i, k in enumerate(keys):
        if k != cur:
            groups.append([i, i]); cur = k
        else:
            groups[-1][1] = i
    last_ok = True
    if groups:
        y, m, dd = map(int, _date(bars[-1]).split("-"))
        last_ok = _dt.date(y, m, dd).weekday() == 4
    return groups, last_ok


def weinstein_stage2(bars, base_weeks=13, volume_multiple=2.0, volume_avg_weeks=4):
    """技-3 温斯坦第二阶段突破·原著周线版（engine/configs/技-3-原著.yaml）：
    这一周的周收盘高过之前 13 周的最高价，并且这一周的成交量是之前 4 周周均量的 2 倍以上；信号挂在这一周最后一个交易日。"""
    bw = int(base_weeks); vm = float(volume_multiple); va = int(volume_avg_weeks)
    groups, last_ok = _weeks(bars); out = [False] * len(bars)
    H = []; C = []; V = []
    for a, b in groups:
        hs = [_f(x["high"]) for x in bars[a:b + 1]]; vs = [_f(x.get("volume")) for x in bars[a:b + 1]]
        H.append(max(hs) if all(x is not None for x in hs) else None); C.append(_f(bars[b]["close"]))
        V.append(sum(vs) if all(x is not None for x in vs) else None)
    for w in range(max(bw, va), len(groups)):
        if w == len(groups) - 1 and not last_ok: continue
        ph = H[w - bw:w]; pv = V[w - va:w]
        if C[w] is None or V[w] is None or any(x is None for x in ph + pv): continue
        if C[w] > max(ph) and V[w] >= vm * (sum(pv) / va):
            out[groups[w][1]] = True
    return out


def weinstein_xing(bars, bars_n=25, max_range_pct=0.20, ma_period=150, slope_lookback=20):
    """技-3 温斯坦·XING 版（engine/configs/技-3-XING.yaml）：之前 25 天是窄箱子（最高减最低不超过这 25 天平均收盘的 20%），
    今天收盘突破那 25 天的最高价，而且 150 日均线比 20 天前不低。第一天算。"""
    n = int(bars_n); r = float(max_range_pct); c = _col(bars, "close"); h = _col(bars, "high"); l = _col(bars, "low")
    m = _sma(c, int(ma_period)); lb = int(slope_lookback); st = [False] * len(c)
    for i in range(n, len(c)):
        hi = _roll_max(h, n, i); lo = _roll_min(l, n, i); w = c[i - n:i]
        if hi is None or lo is None or any(x is None for x in w) or c[i] is None: continue
        narrow = (hi - lo) / (sum(w) / n) <= r
        slope = i - lb >= 0 and m[i] is not None and m[i - lb] is not None and m[i] >= m[i - lb]
        st[i] = narrow and c[i] > hi and slope
    return _event(st)


def oneil_cup(bars, cup_depth_min=0.15, cup_depth_max=0.33, handle_max_depth=0.12, cup_min_bars=35, cup_max_bars=325,
              handle_min_bars=5, handle_max_bars=25, pivot_offset_abs=0.1, vol_period=50, vol_multiple=1.5):
    """技-4 欧奈尔杯柄突破·原著版（engine/configs/技-4-原著.yaml，算法照 engine/pat6_ops.py 的 _cup_one）：
    在之前最多 325 天里找杯子：杯底 = 最低点；杯左沿 = 杯底之前的最高价；柄高 = 杯底之后的最高价。
    要求：杯深 15%~33%；从左沿到柄高至少 35 天；柄 5~25 天、柄里回撤不超过 12%；柄高在整个底部的上半截。
    今天收盘高过「柄高 + 0.1 美元」，并且当天成交量是前一天为止 50 天均量的 1.5 倍以上。第一天算。"""
    hi = _col(bars, "high"); lo = _col(bars, "low"); c = _col(bars, "close"); v = _col(bars, "volume"); n = len(c)
    cmin, cmax, hbmin, hbmax = int(cup_min_bars), int(cup_max_bars), int(handle_min_bars), int(handle_max_bars)
    vs = _sma(v, int(vol_period)); st = [False] * n
    for t in range(min(cmax + 2, n), n):
        w0 = t - cmax
        if c[t] is None or any(x is None for x in lo[w0:t]) or any(x is None for x in hi[w0:t]): continue
        seg = lo[w0:t]; ilo = w0 + seg.index(min(seg))
        if ilo - w0 < 2 or t - ilo < hbmin + 2: continue
        lh = hi[w0:ilo]; ilp = w0 + lh.index(max(lh)); lp = hi[ilp]
        rh = hi[ilo + 1:t]; iph = ilo + 1 + rh.index(max(rh)); ph = hi[iph]
        hl = (t - 1) - iph
        if not (hbmin <= hl <= hbmax) or iph - ilp < cmin: continue
        hlow = min(lo[iph:t])
        if ph <= 0 or (ph - hlow) / ph > float(handle_max_depth) or lp <= 0: continue
        depth = (lp - lo[ilo]) / lp
        if not (float(cup_depth_min) <= depth <= float(cup_depth_max)): continue
        if ph < 0.5 * (lp + lo[ilo]): continue
        vok = t >= 1 and vs[t - 1] is not None and v[t] is not None and v[t] >= float(vol_multiple) * vs[t - 1]
        st[t] = c[t] > ph + float(pivot_offset_abs) and vok
    return _event(st)


def darvas_box(bars, confirm_days=3):
    """技-6 达瓦斯箱体·原著版（engine/configs/技-6-原著.yaml，算法照 engine/pat6_ops.py 的 _darvas_one）：
    箱顶 = 创出后连着 3 天没被突破的最高价；箱底 = 箱顶定了以后、连着 3 天没被跌破的最低价；
    箱子定了以后，收盘高过箱顶那天算一次（收盘跌破箱底就作废，重新找）。"""
    cd = int(confirm_days); h = _col(bars, "high"); l = _col(bars, "low"); c = _col(bars, "close"); n = len(c)
    out = [False] * n; phase = "seek_top"; cand = None; cnt = 0; top = bot = None
    for i in range(n):
        if h[i] is None or l[i] is None or c[i] is None: continue
        if phase == "seek_top":
            if cand is None or h[i] > cand: cand, cnt = h[i], 0
            else:
                cnt += 1
                if cnt >= cd: top = cand; phase, cand, cnt = "seek_bottom", None, 0
        elif phase == "seek_bottom":
            if h[i] > top:
                phase, cand, cnt, top = "seek_top", h[i], 0, None; continue
            if cand is None or l[i] < cand: cand, cnt = l[i], 0
            else:
                cnt += 1
                if cnt >= cd: bot = cand; phase, cand, cnt = "in_box", None, 0
        if phase == "in_box":
            if c[i] > top: out[i] = True
            if c[i] > top or c[i] < bot:
                phase, cand, cnt, top, bot = "seek_top", h[i], 0, None, None
    return out


def darvas_xing(bars, bars_n=25, max_range_pct=0.20):
    """技-6 达瓦斯·XING 版（engine/configs/技-6-XING.yaml）：之前 25 天是窄箱子（最高减最低不超过平均收盘的 20%），今天收盘突破那 25 天的最高价。第一天算。"""
    n = int(bars_n); r = float(max_range_pct); c = _col(bars, "close"); h = _col(bars, "high"); l = _col(bars, "low"); st = [False] * len(c)
    for i in range(n, len(c)):
        hi = _roll_max(h, n, i); lo = _roll_min(l, n, i); w = c[i - n:i]
        if hi is None or lo is None or any(x is None for x in w) or c[i] is None: continue
        st[i] = (hi - lo) / (sum(w) / n) <= r and c[i] > hi
    return _event(st)


def turtle_soup(bars, lookback=20, min_bars_before=4):
    """技-10 海龟汤（engine/configs/技-10.yaml，算法照 engine/ops_a0.py turtle_soup_entry，要求收盘确认那一版）：
    第一天：最低价跌破之前 20 天的最低价（那个低点至少是 4 天前创的，取最近一次创出的那天），收盘又收回到那个低点上面；
    第二天：收盘高过第一天的最高价 → 第二天算信号（第三天开盘买）。"""
    lb = int(lookback); mb = int(min_bars_before); l = _col(bars, "low"); h = _col(bars, "high"); c = _col(bars, "close"); n = len(c)
    setup = [False] * n
    for t in range(lb, n):
        w = l[t - lb:t]
        if any(x is None for x in w) or l[t] is None or c[t] is None: continue
        sl = min(w); age = None
        for k in range(1, lb + 1):
            if l[t - k] == sl: age = k; break
        setup[t] = age >= mb and l[t] < sl and c[t] > sl
    return [False] + [setup[i - 1] and c[i] is not None and h[i - 1] is not None and c[i] > h[i - 1] for i in range(1, n)]


def connors_rsi2(bars, period=2, threshold=5.0, ma=200):
    """技-12 康纳斯（engine/configs/技-12.yaml）：两日 RSI 跌到 5 以下（从不在下面变成在下面的那天），而且当天收盘在 200 日均线上方。"""
    c = _col(bars, "close"); r = _rsi(c, int(period)); m = _sma(c, int(ma))
    ev = _event([x is not None and x < float(threshold) for x in r])
    return [ev[i] and m[i] is not None and c[i] is not None and c[i] > m[i] for i in range(len(c))]


def td_setup9(bars, count=9, ref_lag=4):
    """技-13 TD 买入准备 9（engine/configs/技-13.yaml）：连着 9 天收盘都低于 4 天前的收盘，第 9 天那天算（第 10 天还在数也不再算）。"""
    k = int(count); lag = int(ref_lag); c = _col(bars, "close"); out = [False] * len(c); run = 0
    for i in range(len(c)):
        ok = i >= lag and c[i] is not None and c[i - lag] is not None and c[i] < c[i - lag]
        run = run + 1 if ok else 0; out[i] = run == k
    return out


# ================================================================ 登记表：名字、中文名、别名、默认参数、策略原著怎么卖
RULES = {
    # 代号: (函数, 中文名, 其他叫法, 默认参数, 一句话怎么算)
    "down_streak":   (down_streak, "连跌 N 天", ["连跌", "连续下跌", "连阴"], {"n": 3}, "收盘比前一天低，连着第 {n} 天那天算一次"),
    "up_streak":     (up_streak, "连涨 N 天", ["连涨", "连续上涨", "连阳"], {"n": 3}, "收盘比前一天高，连着第 {n} 天那天算一次"),
    "big_drop":      (big_drop, "单日跌超 X%", ["大跌", "暴跌", "单日跌"], {"pct": 5}, "收盘比前一天跌 {pct}% 或更多，每次都算"),
    "big_rise":      (big_rise, "单日涨超 X%", ["大涨", "暴涨", "单日涨"], {"pct": 5}, "收盘比前一天涨 {pct}% 或更多，每次都算"),
    "new_high":      (new_high, "创 N 日新高", ["新高", "突破新高"], {"n": 20}, "收盘高过之前 {n} 天的最高收盘，连着新高只算第一天"),
    "new_low":       (new_low, "创 N 日新低", ["新低"], {"n": 20}, "收盘低过之前 {n} 天的最低收盘，连着新低只算第一天"),
    "above_ma":      (above_ma, "站上 N 日均线", ["站上均线", "上穿均线", "突破均线"], {"n": 50}, "前一天收盘不在 {n} 日均线上方，今天收盘在上方"),
    "below_ma":      (below_ma, "跌破 N 日均线", ["跌破均线", "下穿均线"], {"n": 50}, "前一天收盘不在 {n} 日均线下方，今天收盘在下方"),
    "ma_cross_up":   (ma_cross_up, "短均线上穿长均线", ["金叉", "均线金叉"], {"fast": 50, "slow": 200}, "{fast} 日均线从不高于变成高于 {slow} 日均线那天"),
    "ma_cross_down": (ma_cross_down, "短均线下穿长均线", ["死叉", "均线死叉"], {"fast": 50, "slow": 200}, "{fast} 日均线从不低于变成低于 {slow} 日均线那天"),
    "pullback_ma":   (pullback_ma, "回踩 N 日均线收在线上", ["回踩均线", "回调到均线", "回踩"], {"n": 20, "tol_pct": 1, "above_days": 5},
                      "之前 {above_days} 天收盘都在 {n} 日均线上方，今天最低价碰到均线（或离均线不到 {tol_pct}%），收盘仍在线上"),
    "rsi_below":     (rsi_below, "RSI 低于某个数", ["RSI超卖", "超卖"], {"period": 14, "level": 30}, "{period} 日 RSI 从不低于 {level} 变成低于 {level} 那天"),
    "rsi_above":     (rsi_above, "RSI 高于某个数", ["RSI超买", "超买"], {"period": 14, "level": 70}, "{period} 日 RSI 从不高于 {level} 变成高于 {level} 那天"),
    "far_below_ma":  (far_below_ma, "离均线下方超过 X%", ["偏离均线", "乖离", "跌离均线"], {"n": 20, "pct": 10}, "收盘在 {n} 日均线下方 {pct}% 以上，从不到变成到那天"),
    "far_above_ma":  (far_above_ma, "离均线上方超过 X%", ["涨离均线"], {"n": 20, "pct": 10}, "收盘在 {n} 日均线上方 {pct}% 以上，从不到变成到那天"),
    "volume_surge":  (volume_surge, "放量到均量的几倍", ["放量", "爆量"], {"n": 20, "ratio": 2}, "成交量是之前 {n} 天均量的 {ratio} 倍或以上，每次都算"),
    "volume_dry":    (volume_dry, "缩量到均量的几成", ["缩量", "地量"], {"n": 20, "ratio": 0.5}, "成交量只有之前 {n} 天均量的 {ratio} 倍或更少，每次都算"),
    "gap_up":        (gap_up, "跳空高开超 X%", ["高开", "跳空高开"], {"pct": 3}, "开盘比前一天收盘高 {pct}% 或以上，每次都算"),
    "gap_down":      (gap_down, "跳空低开超 X%", ["低开", "跳空低开"], {"pct": 3}, "开盘比前一天收盘低 {pct}% 或以上，每次都算"),
    # 策略库
    "turtle_20":        (turtle_20, "技-1 海龟（20 日突破）", ["海龟", "海龟交易法", "唐奇安突破"], {"lookback": 20}, "收盘高过之前 {lookback} 天的最高收盘，第一天算"),
    "turtle_55":        (turtle_55, "技-1 海龟系统二（55 日突破）", ["海龟55", "海龟系统二"], {"lookback": 55}, "收盘高过之前 {lookback} 天的最高收盘，第一天算"),
    "faber_10m":        (faber_10m, "技-2 法伯月线", ["法伯", "十个月线", "月线择时"], {"months": 10}, "月末收盘从不在 {months} 个月均线上方变成在上方的那个月末"),
    "weinstein_stage2": (weinstein_stage2, "技-3 温斯坦第二阶段突破（原著周线版）", ["温斯坦", "第二阶段", "阶段二"], {"base_weeks": 13, "volume_multiple": 2.0, "volume_avg_weeks": 4},
                         "周收盘高过之前 {base_weeks} 周的最高价，这周成交量是之前 {volume_avg_weeks} 周周均量的 {volume_multiple} 倍以上，挂在这周最后一个交易日"),
    "weinstein_xing":   (weinstein_xing, "技-3 温斯坦（XING 版）", ["温斯坦XING版"], {"bars_n": 25, "max_range_pct": 0.20, "ma_period": 150, "slope_lookback": 20},
                         "之前 {bars_n} 天是窄箱子，今天收盘突破箱顶，150 日均线比 20 天前不低"),
    "oneil_cup":        (oneil_cup, "技-4 欧奈尔杯柄突破（原著版）", ["欧奈尔", "杯柄", "CANSLIM", "欧奈尔突破"], {}, "杯深 15%~33%、柄 5~25 天回撤不超过 12%，收盘过柄高加 0.1 美元，放量到 50 天均量 1.5 倍"),
    "darvas_box":       (darvas_box, "技-6 达瓦斯箱体（原著版）", ["达瓦斯", "箱体", "箱体突破"], {"confirm_days": 3}, "箱顶、箱底各要连着 {confirm_days} 天没破才算定了，收盘过箱顶那天算"),
    "darvas_xing":      (darvas_xing, "技-6 达瓦斯（XING 版）", ["达瓦斯XING版", "窄箱突破"], {"bars_n": 25, "max_range_pct": 0.20}, "之前 {bars_n} 天是窄箱子，今天收盘突破箱顶"),
    "turtle_soup":      (turtle_soup, "技-10 海龟汤", ["海龟汤", "假跌破"], {"lookback": 20, "min_bars_before": 4},
                         "第一天跌破 {lookback} 日低点又收回（低点至少 {min_bars_before} 天前），第二天收盘过第一天最高价"),
    "connors_rsi2":     (connors_rsi2, "技-12 康纳斯两日 RSI", ["康纳斯", "RSI2", "两日RSI"], {"period": 2, "threshold": 5.0, "ma": 200}, "{period} 日 RSI 跌到 {threshold} 以下那天，收盘在 {ma} 日均线上方"),
    "td_setup9":        (td_setup9, "技-13 TD 买入准备 9", ["TD", "TD序列", "神奇九转", "狄马克"], {"count": 9, "ref_lag": 4}, "连着 {count} 天收盘低于 {ref_lag} 天前的收盘，第 {count} 天算"),
}

#: 策略库那几条原著怎么卖：能交给 backtest_core 的部分（exit_rule） + 底座做不了、要照实说的部分。照 engine/configs/ 那一版。
STRATEGY_EXIT = {
    "turtle_20":        ({"stop_atr": 2.0}, "原著：止损 2N（N = 20 日 ATR；底座用的是 14 日 ATR，略有出入），收盘跌破 10 日最低价离场。底座没有「跌破 N 日最低价」这一样，这一条没照做。", "技-1.yaml"),
    "turtle_55":        ({"stop_atr": 2.0}, "原著系统二：止损 2N，收盘跌破 20 日最低价离场（底座没有这一样，没照做）。", "技-1.yaml"),
    "faber_10m":        ({}, "原著：月末收盘跌破 10 个月均线，第二天卖；没有止损。底座没有「月末」判断，这一条没照做。", "技-2.yaml"),
    "weinstein_stage2": ({"exit_below_ma": 145}, "原著：收盘跌破 30 周线（我们折成 145 个交易日）卖；初始止损 = 进场前 20 天最低价（底座没有这一样，没照做）。", "技-3-原著.yaml"),
    "weinstein_xing":   ({"exit_below_ma": 145}, "同原著：跌破 145 日均线卖；初始止损 = 20 天最低价（底座没有这一样，没照做）。", "技-3-XING.yaml"),
    "oneil_cup":        ({"stop_pct": 8, "exit_below_ma": 50}, "原著：跌 8% 止损，收盘跌破 50 日均线卖。两样底座都有，照做了。", "技-4-原著.yaml"),
    "darvas_box":       ({}, "原著：收盘跌破当时的箱底卖；初始止损 = 20 天最低价。底座没有这两样，没照做。", "技-6-原著.yaml"),
    "darvas_xing":      ({}, "同原著：跌破箱底卖、20 天最低价止损，底座没有，没照做。", "技-6-XING.yaml"),
    "turtle_soup":      ({}, "原著：止损放在假跌破那几天（3 天）的最低价，跌破就卖；没有止盈。底座没有「几天最低价」止损，没照做。", "技-10.yaml"),
    "connors_rsi2":     ({}, "原著：收盘站上 5 日均线第二天开盘卖；没有止损。底座只有「跌破均线卖」，没有「站上均线卖」，没照做。", "技-12.yaml"),
    "td_setup9":        ({}, "原著：止损放在这 9 天的最低价，跌破就卖。底座没有这一样，没照做。", "技-13.yaml"),
}

#: 策略库里没写进来的几条，以及为什么
NOT_DONE = {
    "技-5 米奈尔维尼 VCP": "进场要先认出 2~4 次收缩、每次幅度递减、量缩到一半——形态识别分好几层，今天来不及照引擎一一搬过来，先不放；",
    "技-8 高紧旗形": "要 4~8 周翻倍，个股上一年也碰不到几次，单只票几年的数据基本出不了信号；",
    "技-11 威科夫弹簧": "要先分 1/2/3 号弹簧，分法有好几版，今天先不放；",
    "技-14 布林带 W 底背离": "要找分形低点再配 MFI 背离，今天先不放；",
    "技-7、技-9、状-x、基-x": "要财报、上市日或全市场排名，单只票的日线算不了。",
}


# ================================================================ 三、策略原著的卖出信号（底座现在只有「跌破均线」等几样；原著要的卖法在这里按天算好）
def exit_signals(bars, rule):
    """返回和 bars 一样长的 True / False：True = 这天收盘看到卖出条件（第二天开盘卖）。
    只给原著离场能按天算的几条；底座要加一个「exit_signal」入口才能接（已在任务板请跑批-6）。没有的返回 None。"""
    k = _find(rule); c = _col(bars, "close"); l = _col(bars, "low"); n = len(c)
    if k in ("turtle_20", "turtle_55"):
        lb = 10 if k == "turtle_20" else 20                      # 技-1.yaml：系统一 10 日、系统二 20 日反向通道
        return [i >= lb and c[i] is not None and _roll_min(l, lb, i) is not None and c[i] < _roll_min(l, lb, i) for i in range(n)]
    if k == "faber_10m":
        me = _month_ends(bars); out = [False] * n; mc = []
        for i in range(n):
            if me[i] and c[i] is not None:
                mc.append(c[i])
                out[i] = len(mc) >= 10 and c[i] < sum(mc[-10:]) / 10
        return out
    if k in ("weinstein_stage2", "weinstein_xing"):
        m = _sma(c, 145); return [m[i] is not None and c[i] is not None and c[i] < m[i] for i in range(n)]
    if k == "oneil_cup":
        m = _sma(c, 50); return [m[i] is not None and c[i] is not None and c[i] < m[i] for i in range(n)]
    if k == "connors_rsi2":
        m = _sma(c, 5); return [m[i] is not None and c[i] is not None and c[i] > m[i] for i in range(n)]
    if k in ("darvas_box", "darvas_xing"):
        # 收盘跌破「最近一次确认的箱底」（照 3 日规则逐日找箱子；箱子被向上突破后，箱底一直用到下一个箱子确认为止）
        h = _col(bars, "high"); out = [False] * n; phase = "seek_top"; cand = None; cnt = 0; top = None; last_bot = None
        for i in range(n):
            if h[i] is None or l[i] is None or c[i] is None: continue
            if phase == "seek_top":
                if cand is None or h[i] > cand: cand, cnt = h[i], 0
                else:
                    cnt += 1
                    if cnt >= 3: top = cand; phase, cand, cnt = "seek_bottom", None, 0
            elif phase == "seek_bottom":
                if h[i] > top: phase, cand, cnt, top = "seek_top", h[i], 0, None
                elif cand is None or l[i] < cand: cand, cnt = l[i], 0
                else:
                    cnt += 1
                    if cnt >= 3: last_bot = cand; phase, cand, cnt = "in_box", None, 0
            elif phase == "in_box" and (c[i] > top or c[i] < last_bot):
                phase, cand, cnt, top = "seek_top", h[i], 0, None
            out[i] = last_bot is not None and c[i] < last_bot
        return out
    return None


# ================================================================ 入口
def _find(name):
    s = str(name or "").strip()
    if s in RULES: return s
    low = s.lower().replace(" ", "")
    for k, v in RULES.items():
        if low == v[1].lower().replace(" ", "") or any(low == a.lower() for a in v[2]): return k
    best = None; bl = 0                      # 说法里包含别名的，取最长的那个别名（「海龟汤」不会被「海龟」抢走）
    for k, v in RULES.items():
        for a in v[2]:
            if a.lower() in low and len(a) > bl: best, bl = k, len(a)
    return best


def describe(name, **args):
    k = _find(name)
    fn, zh, _, dflt, how = RULES[k]; p = dict(dflt, **{a: b for a, b in args.items() if b is not None})
    return "%s：%s" % (zh, how.format(**{a: (("%g" % b) if isinstance(b, float) else b) for a, b in p.items()}))


def signals(bars, rule, **args):
    """给 backtest_core 用：按规则名算信号，返回和 bars 一样长的 True / False。"""
    k = _find(rule)
    if k is None:
        raise KeyError("不认识的规则：%s" % rule)
    fn, zh, _, dflt, _ = RULES[k]
    bad = [a for a in args if a not in dflt]
    if bad:
        raise ValueError("规则「%s」不认识参数 %s。它认的参数是：%s。正确的写法例如：%s" % (
            zh, "、".join(bad), "、".join(dflt) if dflt else "（这条不收参数）", _example(k)))
    p = dict(dflt, **{a: b for a, b in args.items() if b is not None})
    return fn(bars, **p)


def _example(k):
    import json
    return json.dumps({"rule": k, "rule_args": RULES[k][3]}, ensure_ascii=False)


def strategy_exit(rule):
    k = _find(rule)
    if k in STRATEGY_EXIT:
        ex, note, src = STRATEGY_EXIT[k]
        return {"exit_rule": dict(ex), "原著怎么卖": note, "参数出处": "engine/configs/" + src}
    return None


#: main 顶层认的参数名（规则自己的参数也可以直接放在顶层）。别的名字一律报错。
TOP_KEYS = {"rule", "rule_args", "as_of", "list_rules", "symbol", "ticker", "tool"}
FIXED_LINE = "以上由固定脚本计算，同样的问题每次结果相同。"


def _main(data, params):
    K = _k(); p = K._as_params(params); d = K._as_data(data)
    mk = d.get("market") or {}
    if not mk.get("bars"):
        return {"error": "没有日线", "怎么办": "先取这只票的日线（至少 30 根；用均线、新高这类要多取一些），放在 data 的 market 里。"}
    bars, _sp = K.adjust_for_splits(mk["bars"], mk.get("actions"))
    bars = [b for b in bars if b.get("close") not in (None, "") and float(b["close"]) > 0]
    if p.get("as_of"):
        bars = [b for b in bars if _date(b) <= str(p["as_of"])[:10]]
    seen = {}
    for b in bars: seen[_date(b)] = b                    # 同一天重复的只留最后一根（和底座一样）
    bars = [seen[k] for k in sorted(seen)]
    if p.get("list_rules"):
        return {"算出来的": {"规则": {k: v[1] for k, v in RULES.items()}, "没写的": NOT_DONE},
                "中文": "能用的进场规则 %d 条：%s。%s" % (len(RULES), "、".join(v[1] for v in RULES.values()), FIXED_LINE), "English": "%d entry rules available." % len(RULES)}
    k = _find(p.get("rule"))
    if k is None:
        return {"error": "不认识的进场规则：%s" % p.get("rule"), "怎么办": "传 rule = 规则代号或中文名（list_rules=true 可以列出全部）；用户的说法怎么对，见《backtest_rules 对照表》。"}
    if len(bars) < 30:
        return {"error": "日线不够（只有 %d 根）" % len(bars), "怎么办": "至少取 30 根日线；均线、新高这类要再多取一些（比如 200 日均线要 200 根以上）。"}
    args = p.get("rule_args") or {}
    if isinstance(args, str):
        import json
        try: args = json.loads(args)
        except Exception:
            return {"error": "rule_args 不是合法的 JSON：%s" % args, "怎么办": "照这个样子写：%s" % _example(k)}
    dflt = RULES[k][3]
    top = {a: b for a, b in p.items() if a in dflt}                 # 规则的参数直接放在顶层也认
    args = dict(top, **args)
    unknown = [a for a in p if a not in TOP_KEYS and a not in dflt and not str(a).startswith("_")]
    unknown += [a for a in args if a not in dflt and a not in unknown]
    if unknown:
        return {"error": "不认识的参数名：%s（不会悄悄用默认值，免得同一个问题算出不同结果）" % "、".join(map(str, unknown)),
                "怎么办": "顶层认的是：%s；规则「%s」自己的参数是：%s。正确的写法例如：%s" % (
                    "、".join(sorted(TOP_KEYS)), RULES[k][1], "、".join(dflt) if dflt else "（这条不收参数）", _example(k))}
    sig = signals(bars, k, **args)
    idx = [i for i, s in enumerate(sig) if s]
    fn, zh, _, dflt, how = RULES[k]; pp = dict(dflt, **args)
    g = lambda x: ("%g" % x) if isinstance(x, float) else str(x)
    if "n" in pp: zh = zh.replace("N ", g(pp["n"]) + " ")
    if "pct" in pp: zh = zh.replace("X%", g(pp["pct"]) + "%")
    if "level" in pp: zh = zh.replace("某个数", g(pp["level"]))
    if k == "volume_surge": zh = "放量到均量的 %s 倍" % g(pp["ratio"])
    if k == "volume_dry": zh = "缩量到均量的 %s 倍以下" % g(pp["ratio"])
    if k in ("ma_cross_up", "ma_cross_down"): zh = "%s 日均线%s %s 日均线" % (g(pp["fast"]), "上穿" if k == "ma_cross_up" else "下穿", g(pp["slow"]))
    last = [_date(bars[i]) for i in idx[-30:]]
    num = {"规则": zh, "参数": pp, "怎么算": describe(k, **args), "从": _date(bars[0]), "到": _date(bars[-1]), "信号几次": len(idx),
           "最近的信号日（最多 30 个）": last, "最后一根 K 线今天有没有信号": bool(sig[-1]) if sig else False}
    ex = strategy_exit(k)
    if ex: num["原著怎么卖"] = ex
    zh_txt = "进场规则「%s」（%s 到 %s）：%s。这段时间一共出了 %d 次信号%s。" % (
        zh, num["从"], num["到"], describe(k, **args).split("：", 1)[1], len(idx),
        "，最近几次在 " + "、".join(last[-5:]) if last else "")
    zh_txt += "最后一根 K 线（%s）%s。" % (num["到"], "正好有信号" if num["最后一根 K 线今天有没有信号"] else "没有信号")
    zh_txt += "（口径：只用当天收盘及以前的数；条件连着几天成立只算第一天，个别规则另有说明；信号当天收盘定，买卖由回测底座按第二天开盘算。）"
    if ex: zh_txt += " " + ex["原著怎么卖"]
    if 0 < len(idx) < 20: zh_txt += " 信号只有 %d 次，拿来回测的话次数太少，只能当参考。" % len(idx)
    if not idx: zh_txt += " 这段时间一次都没有，换长一点的数据或放宽一点参数试试。"
    zh_txt += " " + FIXED_LINE
    return {"算出来的": num, "中文": zh_txt, "English": "Entry rule %s (%s to %s): %d signals. Computed by a fixed script; the same question always gives the same result." % (zh, num["从"], num["到"], len(idx))}


def main(data, params=None):
    try:
        return _main(data, params or {})
    except Exception as e:  # 不让异常冒出去
        return {"error": "%s: %s" % (type(e).__name__, e), "怎么办": "检查 rule 和 rule_args 的写法；日线要有 date、open、high、low、close、volume。"}


if __name__ == "__main__":
    import json
    a = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else {}
    b = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    print(json.dumps(main(a, b), ensure_ascii=False, indent=1))
