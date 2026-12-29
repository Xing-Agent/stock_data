# -*- coding: utf-8 -*-
"""回测成品 = 回测底座（backtest_core，跑批-6）+ 进场规则（backtest_rules，跑批-5）+ key_levels 取数小函数。

⚠ 这是打包脚本 probe/算法脚本_1214/打成单文件.py 生成的成品，不要手改；要改就改原文件，再重跑打包脚本。
自己一个文件就能跑：不用 key_levels.py，也不用别的文件。入口：main(data, params)，和原文件一样。
里面装了：key_levels 子集（_BTC_SYMS、_as_data、_as_params、_as_set、_clean、_from_tool_result、_rows、adjust_for_splits）、backtest_rules、backtest_core
原文件指纹（sha256 前 12 位）：skills_v2/xing-ta-master/scripts/key_levels.py 673250369a90；probe/算法脚本_1214/backtest_rules.py d24a7167f006；probe/算法脚本_1214/backtest_core.py 87e665fba82b
"""
import types as _types


def _装(名字, 代码, **注入):
    m = _types.ModuleType(名字)
    m.__dict__.update(注入)
    m.__file__ = __file__
    exec(compile(代码, "成品/" + 名字, "exec"), m.__dict__)
    return m


# ---- key_levels 子集：_BTC_SYMS、_as_data、_as_params、_as_set、_clean、_from_tool_result、_rows、adjust_for_splits
key_levels = _装("key_levels", '"""从 skills_v2/xing-ta-master/scripts/key_levels.py 原样抄出来的几个取数小函数（打包脚本自动抄，不改写）。"""\nimport hashlib\nimport json\n\n\ndef _clean(bars):\n    """平台给的每根 K 线字段名可能不一样（date / datetime / timestamp / time / t），统一成 date；缺价格的丢掉。"""\n    out = []\n    for b in bars or []:\n        if not isinstance(b, dict):\n            continue\n        d = b.get("date") or b.get("datetime") or b.get("timestamp") or b.get("time") or b.get("t")\n        try:\n            row = {"date": str(d), "open": float(b["open"]), "high": float(b["high"]), "low": float(b["low"]), "close": float(b["close"]), "volume": float(b.get("volume") or 0)}\n        except (KeyError, TypeError, ValueError):\n            continue\n        if d is not None:\n            out.append(row)\n    return out\n\n\ndef adjust_for_splits(bars, actions):\n    bars = sorted(_clean(bars), key=lambda b: b["date"])\n    splits = sorted(((str(e.get("effective_date")), float(e["split_coefficient"])) for e in (actions or [])\n                     if isinstance(e, dict) and e.get("action_type") == "split" and e.get("split_coefficient") and e.get("effective_date")), key=lambda x: x[0])\n    for day, ratio in splits:\n        if not ratio or ratio == 1:\n            continue\n        for b in bars:\n            if b["date"][:10] < day[:10]:\n                for k in ("open", "high", "low", "close"):\n                    b[k] = float(b[k]) / ratio\n                if b.get("volume") is not None:\n                    b["volume"] = float(b["volume"]) * ratio\n    for b in bars:\n        for k in ("open", "high", "low", "close"):\n            b[k] = float(b[k])\n        b["volume"] = float(b.get("volume") or 0)\n    return bars, [{"date": d, "ratio": r} for d, r in splits]\n\n\ndef _as_params(params):\n    """params 可能是 dict、JSON 字符串、或者一串小 dict：都收成一个 dict。"""\n    if isinstance(params, str):\n        try:\n            params = json.loads(params)\n        except Exception:\n            return {}\n    if isinstance(params, (list, tuple)):\n        out = {}\n        for x in params:\n            if isinstance(x, dict):\n                out.update(x)\n        return out\n    return params if isinstance(params, dict) else {}\n\n\ndef _as_set(x):\n    """一份数据集可能是 {"bars": [...]}，也可能直接是一串 K 线，或者换了名字的键：都收成 {"bars": [...], "actions": [...]}。"""\n    if isinstance(x, (list, tuple)):\n        return {"bars": list(x)}\n    if isinstance(x, dict):\n        if x.get("bars"):\n            return x\n        for k in ("data", "rows", "candles", "items", "prices", "results"):\n            if isinstance(x.get(k), (list, tuple)) and x.get(k):\n                y = dict(x); y["bars"] = list(x[k]); return y\n        return x\n    return {}\n\n\n_BTC_SYMS = {"IBIT", "BTC", "BTCUSD", "BTCUSDT", "BTC-USD"}\n\n\ndef _rows(x):\n    """{"data": [...]} 或直接一串 K 线 → 一串 K 线。"""\n    if isinstance(x, dict):\n        for k in ("data", "bars", "rows", "items"):\n            if isinstance(x.get(k), (list, tuple)):\n                return list(x[k])\n        return []\n    return list(x) if isinstance(x, (list, tuple)) else []\n\n\ndef _from_tool_result(v):\n    """平台「引用前面查好的行情」（tool_result_refs）给的形状：\n    {"status": ..., "results": [{"request_id": ..., "symbol": ..., "daily_bars": {"data": [...]}},\n                                {"request_id": ..., "intraday_bars": {"data": [...]}}], "summary": {...}}\n    挑出日线和盘中线；找不到就返回 None。"""\n    if not isinstance(v, dict):\n        return None\n    items = v.get("results") if isinstance(v.get("results"), (list, tuple)) else [v]\n    daily, intra, actions, btc = [], [], [], []\n    syms = {str(it.get("symbol") or "").upper() for it in items if isinstance(it, dict) and _rows(it.get("daily_bars"))}\n    split_btc = len(syms) > 1 and bool(syms & _BTC_SYMS)   # 同一份里既有别的票又有比特币：比特币只当参考\n    for it in items:\n        if not isinstance(it, dict):\n            continue\n        d, i = _rows(it.get("daily_bars")), _rows(it.get("intraday_bars"))\n        if split_btc and str(it.get("symbol") or "").upper() in _BTC_SYMS:\n            if d and len(d) > len(btc):\n                btc = d\n            continue\n        if d and len(d) > len(daily):\n            daily = d\n        if i and len(i) > len(intra):\n            intra = i\n        if isinstance(it.get("actions"), (list, tuple)):\n            actions = list(it["actions"])\n    if not daily and not intra:\n        return None\n    main_syms = [str(it.get("symbol") or "").upper() for it in items if isinstance(it, dict) and _rows(it.get("daily_bars"))\n                 and not (split_btc and str(it.get("symbol") or "").upper() in _BTC_SYMS)]\n    return {"market": {"bars": daily, "actions": actions, "symbol": main_syms[0] if main_syms else ""}, "intraday": {"bars": intra}, "btc": {"bars": btc}}\n\n\ndef _as_data(data):\n    """data 可能是 {"market": ...}，也可能是 [{"key": "market", ...}, ...]，或者直接是一串日线。"""\n    if isinstance(data, str):\n        try:\n            data = json.loads(data)\n        except Exception:\n            return {}\n    if isinstance(data, (list, tuple)):\n        if data and all(isinstance(x, dict) and ("key" in x or "name" in x) for x in data):\n            return {str(x.get("key") or x.get("name")): _as_set(x) for x in data}\n        return {"market": _as_set(data)}\n    if isinstance(data, dict):\n        if "market" not in data and data.get("bars"):\n            return {"market": _as_set(data)}\n        out = {}\n        for k, v in data.items():\n            tr = _from_tool_result(v)\n            if tr:   # 引用前面查好的行情：一份结果里可能同时带日线和盘中线\n                out["_from_refs"] = True\n                if tr["market"]["bars"] and not (out.get("market") or {}).get("bars"):\n                    out["market"] = tr["market"]\n                if tr["intraday"]["bars"] and not (out.get("intraday") or {}).get("bars"):\n                    out["intraday"] = tr["intraday"]\n                if tr["btc"]["bars"] and not (out.get("btc") or {}).get("bars"):\n                    out["btc"] = tr["btc"]\n            else:\n                st = _as_set(v)\n                if st.get("bars") or k not in out:\n                    out[k] = st\n        return out\n    return {}\n')
K = key_levels

# ---- backtest_rules（原文件 probe/算法脚本_1214/backtest_rules.py）
backtest_rules = _装("backtest_rules", '# -*- coding: utf-8 -*-\n"""《1073》跑批-5：进场规则的现成样式 + 策略库里几条的进场。\n\n只管「哪些天是信号」，不管怎么买卖算账（那是 backtest_core.py 的事）。\n每条规则只吃日线 bars（[{date, open, high, low, close, volume}, ...]，旧的在前）和几个数，\n吐出和 bars 一样长的 True / False：True = 这一天收盘后信号成立（第二天开盘买由底座处理）。\n\n三种用法：\n  1. 给底座：signals(bars, "down_streak", n=3) → [False, ..., True, ...]\n     （backtest_core._get_signals 会按这个名字来找）\n  2. 给卡：main(data, {"rule": "down_streak", "rule_args": {"n": 3}}) → 列出信号日期和一段「中文」。\n     接口照 tool_calc.py：data 里是平台取到的日线，用 key_levels.py 的 K._as_data / K._as_params / K.adjust_for_splits。\n  3. 策略库那几条还带「原著怎么卖」：strategy_exit(name) → 能交给底座的出场参数 + 底座做不了、要照实说的那部分。\n\n写死的口径（每次都在「中文」里交代）：\n  · 只用当天收盘及以前的数，不偷看。信号是「事件」：条件从不成立变成成立的那一天才算一次，\n    连着成立的后几天不再算（和我们回测引擎 engine/matrices.py 的 _event_only 一样）。\n    例外写在各条里（比如「连跌 N 天」只在第 N 天算一次，连跌第 N+1 天不算）。\n  · 均线 = 简单平均，含当天。RSI = 威尔德的算法（和 engine/signals.py 的 rsi 一样）。\n  · 「今天」= 数据里最后一根 K 线。不用随机数、不用电脑时间，同样的输入永远同样的输出。\n  · 策略库那几条的参数照 engine/configs/ 里那一版的 yaml，一个数都不另编；各条注明出自哪个文件。\n"""\nimport os, sys, datetime as _dt\n\nHERE = os.path.dirname(os.path.abspath(__file__))\nROOT = os.path.abspath(os.path.join(HERE, "..", ".."))\n_K = None\n\n\ndef _k():\n    return K   # 成品：用同一个文件里装好的 key_levels\n\n\n# ================================================================ 小工具（全部纯 Python，结果和机器、版本无关）\ndef _f(x):\n    try:\n        return float(x)\n    except (TypeError, ValueError):\n        return None\n\n\ndef _col(bars, k):\n    return [_f(b.get(k)) for b in bars]\n\n\ndef _sma(xs, n):\n    out = [None] * len(xs); s = 0.0; bad = 0\n    for i, x in enumerate(xs):\n        if x is None: bad += 1\n        else: s += x\n        if i >= n:\n            y = xs[i - n]\n            if y is None: bad -= 1\n            else: s -= y\n        if i >= n - 1 and bad == 0:\n            out[i] = s / n\n    return out\n\n\ndef _rsi(c, n):\n    """威尔德 RSI：涨跌幅用 1/n 的指数平均（adjust=False），前 n 根不出数。和 engine/signals.py 同一个写法。"""\n    out = [None] * len(c); au = ad = None; k = 0\n    for i in range(1, len(c)):\n        if c[i] is None or c[i - 1] is None:\n            au = ad = None; k = 0; continue\n        d = c[i] - c[i - 1]; up = max(d, 0.0); dn = max(-d, 0.0); a = 1.0 / n\n        if au is None:\n            au, ad = up, dn\n        else:\n            au = au + a * (up - au); ad = ad + a * (dn - ad)\n        k += 1\n        if k >= n:\n            out[i] = 100.0 if ad == 0 and au > 0 else (None if ad == 0 else 100.0 - 100.0 / (1.0 + au / ad))\n    return out\n\n\ndef _event(state):\n    out = []; prev = False\n    for s in state:\n        s = bool(s); out.append(s and not prev); prev = s\n    return out\n\n\ndef _roll_max(xs, n, i):\n    w = xs[i - n:i]\n    return None if len(w) < n or any(x is None for x in w) else max(w)\n\n\ndef _roll_min(xs, n, i):\n    w = xs[i - n:i]\n    return None if len(w) < n or any(x is None for x in w) else min(w)\n\n\ndef _date(b):\n    return str(b.get("date") or "")[:10]\n\n\n# ================================================================ 一、通用样式（用户嘴里的说法）\ndef down_streak(bars, n=3):\n    """连跌 N 天：收盘比前一天低，连着第 N 天那天算一次（连跌第 N+1 天不再算，要先断了再重新数）。"""\n    n = int(n); c = _col(bars, "close"); out = [False] * len(c); run = 0\n    for i in range(1, len(c)):\n        run = run + 1 if (c[i] is not None and c[i - 1] is not None and c[i] < c[i - 1]) else 0\n        out[i] = run == n\n    return out\n\n\ndef up_streak(bars, n=3):\n    """连涨 N 天：收盘比前一天高，连着第 N 天那天算一次。"""\n    n = int(n); c = _col(bars, "close"); out = [False] * len(c); run = 0\n    for i in range(1, len(c)):\n        run = run + 1 if (c[i] is not None and c[i - 1] is not None and c[i] > c[i - 1]) else 0\n        out[i] = run == n\n    return out\n\n\ndef big_drop(bars, pct=5):\n    """单日跌超 X%：收盘比前一天收盘跌 X% 或更多，每次都算。"""\n    p = float(pct) / 100; c = _col(bars, "close")\n    return [False] + [c[i] is not None and c[i - 1] and c[i] / c[i - 1] - 1 <= -p for i in range(1, len(c))]\n\n\ndef big_rise(bars, pct=5):\n    """单日涨超 X%：收盘比前一天收盘涨 X% 或更多，每次都算。"""\n    p = float(pct) / 100; c = _col(bars, "close")\n    return [False] + [c[i] is not None and c[i - 1] and c[i] / c[i - 1] - 1 >= p for i in range(1, len(c))]\n\n\ndef new_high(bars, n=20):\n    """创 N 日新高：收盘高过之前 N 天（不含当天）的最高收盘。连着几天都新高只算第一天。"""\n    n = int(n); c = _col(bars, "close"); st = [False] * len(c)\n    for i in range(n, len(c)):\n        m = _roll_max(c, n, i); st[i] = m is not None and c[i] is not None and c[i] > m\n    return _event(st)\n\n\ndef new_low(bars, n=20):\n    """创 N 日新低：收盘低过之前 N 天（不含当天）的最低收盘。连着几天都新低只算第一天。"""\n    n = int(n); c = _col(bars, "close"); st = [False] * len(c)\n    for i in range(n, len(c)):\n        m = _roll_min(c, n, i); st[i] = m is not None and c[i] is not None and c[i] < m\n    return _event(st)\n\n\ndef above_ma(bars, n=50):\n    """站上 N 日均线：前一天收盘在均线下面（或贴着），今天收盘在均线上面。"""\n    n = int(n); c = _col(bars, "close"); m = _sma(c, n)\n    return _event([m[i] is not None and c[i] is not None and c[i] > m[i] for i in range(len(c))])\n\n\ndef below_ma(bars, n=50):\n    """跌破 N 日均线：前一天收盘在均线上面（或贴着），今天收盘在均线下面。"""\n    n = int(n); c = _col(bars, "close"); m = _sma(c, n)\n    return _event([m[i] is not None and c[i] is not None and c[i] < m[i] for i in range(len(c))])\n\n\ndef ma_cross_up(bars, fast=50, slow=200):\n    """短均线上穿长均线（金叉）：短的从不高于长的变成高于长的那一天。"""\n    c = _col(bars, "close"); a = _sma(c, int(fast)); b = _sma(c, int(slow))\n    return _event([a[i] is not None and b[i] is not None and a[i] > b[i] for i in range(len(c))])\n\n\ndef ma_cross_down(bars, fast=50, slow=200):\n    """短均线下穿长均线（死叉）：短的从不低于长的变成低于长的那一天。"""\n    c = _col(bars, "close"); a = _sma(c, int(fast)); b = _sma(c, int(slow))\n    return _event([a[i] is not None and b[i] is not None and a[i] < b[i] for i in range(len(c))])\n\n\ndef pullback_ma(bars, n=20, tol_pct=1, above_days=5):\n    """回踩 N 日均线收在线上：之前 above_days 天收盘都在均线上方；今天最低价碰到均线（或离均线不到 tol_pct%），收盘仍在均线上方。"""\n    n = int(n); tol = float(tol_pct) / 100; k = int(above_days)\n    c = _col(bars, "close"); lo = _col(bars, "low"); m = _sma(c, n); out = [False] * len(c)\n    for i in range(max(n + k, 1), len(c)):\n        if m[i] is None or c[i] is None or lo[i] is None: continue\n        prior = all(m[j] is not None and c[j] is not None and c[j] > m[j] for j in range(i - k, i))\n        out[i] = prior and lo[i] <= m[i] * (1 + tol) and c[i] > m[i]\n    return out\n\n\ndef rsi_below(bars, period=14, level=30):\n    """RSI 低于某个数：RSI 从不低于变成低于的那一天。"""\n    r = _rsi(_col(bars, "close"), int(period)); lv = float(level)\n    return _event([x is not None and x < lv for x in r])\n\n\ndef rsi_above(bars, period=14, level=70):\n    """RSI 高于某个数：RSI 从不高于变成高于的那一天。"""\n    r = _rsi(_col(bars, "close"), int(period)); lv = float(level)\n    return _event([x is not None and x > lv for x in r])\n\n\ndef far_below_ma(bars, n=20, pct=10):\n    """收盘在 N 日均线下方 X% 以上：从不到变成到的那一天。"""\n    n = int(n); p = float(pct) / 100; c = _col(bars, "close"); m = _sma(c, n)\n    return _event([m[i] is not None and c[i] is not None and c[i] <= m[i] * (1 - p) for i in range(len(c))])\n\n\ndef far_above_ma(bars, n=20, pct=10):\n    """收盘在 N 日均线上方 X% 以上：从不到变成到的那一天。"""\n    n = int(n); p = float(pct) / 100; c = _col(bars, "close"); m = _sma(c, n)\n    return _event([m[i] is not None and c[i] is not None and c[i] >= m[i] * (1 + p) for i in range(len(c))])\n\n\ndef volume_surge(bars, n=20, ratio=2):\n    """放量：当天成交量是之前 N 天（不含当天）平均量的 ratio 倍或以上，每次都算。"""\n    n = int(n); r = float(ratio); v = _col(bars, "volume"); out = [False] * len(v)\n    for i in range(n, len(v)):\n        w = v[i - n:i]\n        if v[i] is None or any(x is None for x in w): continue\n        a = sum(w) / n; out[i] = a > 0 and v[i] >= r * a\n    return out\n\n\ndef volume_dry(bars, n=20, ratio=0.5):\n    """缩量：当天成交量只有之前 N 天平均量的 ratio 倍或更少，每次都算。"""\n    n = int(n); r = float(ratio); v = _col(bars, "volume"); out = [False] * len(v)\n    for i in range(n, len(v)):\n        w = v[i - n:i]\n        if v[i] is None or any(x is None for x in w): continue\n        a = sum(w) / n; out[i] = a > 0 and v[i] <= r * a\n    return out\n\n\ndef gap_up(bars, pct=3):\n    """跳空高开：开盘比前一天收盘高 X% 或以上，每次都算。"""\n    p = float(pct) / 100; o = _col(bars, "open"); c = _col(bars, "close")\n    return [False] + [o[i] is not None and c[i - 1] and o[i] / c[i - 1] - 1 >= p for i in range(1, len(o))]\n\n\ndef gap_down(bars, pct=3):\n    """跳空低开：开盘比前一天收盘低 X% 或以上，每次都算。"""\n    p = float(pct) / 100; o = _col(bars, "open"); c = _col(bars, "close")\n    return [False] + [o[i] is not None and c[i - 1] and o[i] / c[i - 1] - 1 <= -p for i in range(1, len(o))]\n\n\n# ================================================================ 二、策略库里的几条（参数照 engine/configs/）\ndef turtle_20(bars, lookback=20):\n    """技-1 海龟系统一（engine/configs/技-1.yaml）：收盘高过之前 20 天（不含当天）的最高收盘，第一天算。"""\n    return new_high(bars, int(lookback))\n\n\ndef turtle_55(bars, lookback=55):\n    """技-1 海龟系统二（技-1.yaml 注明 runner 另跑 55 日）：收盘高过之前 55 天的最高收盘，第一天算。"""\n    return new_high(bars, int(lookback))\n\n\ndef _month_ends(bars):\n    """日历月里最后一个交易日。数据最后一根不当月末（那个月可能还没走完）。"""\n    d = [_date(b) for b in bars]\n    return [i < len(d) - 1 and d[i][:7] != d[i + 1][:7] for i in range(len(d))]\n\n\ndef faber_10m(bars, months=10):\n    """技-2 法伯月线（engine/configs/技-2.yaml）：月末收盘高过最近 10 个月末收盘的平均（含本月），\n    从「在线下」变成「在线上」的那个月末算一次。月中不判断。"""\n    n = int(months); c = _col(bars, "close"); me = _month_ends(bars); out = [False] * len(c)\n    mc = []; prev = None\n    for i in range(len(c)):\n        if not me[i] or c[i] is None: continue\n        mc.append(c[i])\n        if len(mc) >= n:\n            st = c[i] > sum(mc[-n:]) / n\n            out[i] = st and prev is False\n            prev = st\n        else:\n            prev = None if prev is None else prev\n    return out\n\n\ndef _weeks(bars):\n    """按 ISO 周把日线并成周线：每周最后一个交易日代表这一周。数据最后一周如果最后一根不是周五，当作还没走完，不出信号。"""\n    keys = []\n    for b in bars:\n        y, m, dd = map(int, _date(b).split("-")); iso = _dt.date(y, m, dd).isocalendar(); keys.append((iso[0], iso[1]))\n    groups = []; cur = None\n    for i, k in enumerate(keys):\n        if k != cur:\n            groups.append([i, i]); cur = k\n        else:\n            groups[-1][1] = i\n    last_ok = True\n    if groups:\n        y, m, dd = map(int, _date(bars[-1]).split("-"))\n        last_ok = _dt.date(y, m, dd).weekday() == 4\n    return groups, last_ok\n\n\ndef weinstein_stage2(bars, base_weeks=13, volume_multiple=2.0, volume_avg_weeks=4):\n    """技-3 温斯坦第二阶段突破·原著周线版（engine/configs/技-3-原著.yaml）：\n    这一周的周收盘高过之前 13 周的最高价，并且这一周的成交量是之前 4 周周均量的 2 倍以上；信号挂在这一周最后一个交易日。"""\n    bw = int(base_weeks); vm = float(volume_multiple); va = int(volume_avg_weeks)\n    groups, last_ok = _weeks(bars); out = [False] * len(bars)\n    H = []; C = []; V = []\n    for a, b in groups:\n        hs = [_f(x["high"]) for x in bars[a:b + 1]]; vs = [_f(x.get("volume")) for x in bars[a:b + 1]]\n        H.append(max(hs) if all(x is not None for x in hs) else None); C.append(_f(bars[b]["close"]))\n        V.append(sum(vs) if all(x is not None for x in vs) else None)\n    for w in range(max(bw, va), len(groups)):\n        if w == len(groups) - 1 and not last_ok: continue\n        ph = H[w - bw:w]; pv = V[w - va:w]\n        if C[w] is None or V[w] is None or any(x is None for x in ph + pv): continue\n        if C[w] > max(ph) and V[w] >= vm * (sum(pv) / va):\n            out[groups[w][1]] = True\n    return out\n\n\ndef weinstein_xing(bars, bars_n=25, max_range_pct=0.20, ma_period=150, slope_lookback=20):\n    """技-3 温斯坦·XING 版（engine/configs/技-3-XING.yaml）：之前 25 天是窄箱子（最高减最低不超过这 25 天平均收盘的 20%），\n    今天收盘突破那 25 天的最高价，而且 150 日均线比 20 天前不低。第一天算。"""\n    n = int(bars_n); r = float(max_range_pct); c = _col(bars, "close"); h = _col(bars, "high"); l = _col(bars, "low")\n    m = _sma(c, int(ma_period)); lb = int(slope_lookback); st = [False] * len(c)\n    for i in range(n, len(c)):\n        hi = _roll_max(h, n, i); lo = _roll_min(l, n, i); w = c[i - n:i]\n        if hi is None or lo is None or any(x is None for x in w) or c[i] is None: continue\n        narrow = (hi - lo) / (sum(w) / n) <= r\n        slope = i - lb >= 0 and m[i] is not None and m[i - lb] is not None and m[i] >= m[i - lb]\n        st[i] = narrow and c[i] > hi and slope\n    return _event(st)\n\n\ndef oneil_cup(bars, cup_depth_min=0.15, cup_depth_max=0.33, handle_max_depth=0.12, cup_min_bars=35, cup_max_bars=325,\n              handle_min_bars=5, handle_max_bars=25, pivot_offset_abs=0.1, vol_period=50, vol_multiple=1.5):\n    """技-4 欧奈尔杯柄突破·原著版（engine/configs/技-4-原著.yaml，算法照 engine/pat6_ops.py 的 _cup_one）：\n    在之前最多 325 天里找杯子：杯底 = 最低点；杯左沿 = 杯底之前的最高价；柄高 = 杯底之后的最高价。\n    要求：杯深 15%~33%；从左沿到柄高至少 35 天；柄 5~25 天、柄里回撤不超过 12%；柄高在整个底部的上半截。\n    今天收盘高过「柄高 + 0.1 美元」，并且当天成交量是前一天为止 50 天均量的 1.5 倍以上。第一天算。"""\n    hi = _col(bars, "high"); lo = _col(bars, "low"); c = _col(bars, "close"); v = _col(bars, "volume"); n = len(c)\n    cmin, cmax, hbmin, hbmax = int(cup_min_bars), int(cup_max_bars), int(handle_min_bars), int(handle_max_bars)\n    vs = _sma(v, int(vol_period)); st = [False] * n\n    for t in range(min(cmax + 2, n), n):\n        w0 = t - cmax\n        if c[t] is None or any(x is None for x in lo[w0:t]) or any(x is None for x in hi[w0:t]): continue\n        seg = lo[w0:t]; ilo = w0 + seg.index(min(seg))\n        if ilo - w0 < 2 or t - ilo < hbmin + 2: continue\n        lh = hi[w0:ilo]; ilp = w0 + lh.index(max(lh)); lp = hi[ilp]\n        rh = hi[ilo + 1:t]; iph = ilo + 1 + rh.index(max(rh)); ph = hi[iph]\n        hl = (t - 1) - iph\n        if not (hbmin <= hl <= hbmax) or iph - ilp < cmin: continue\n        hlow = min(lo[iph:t])\n        if ph <= 0 or (ph - hlow) / ph > float(handle_max_depth) or lp <= 0: continue\n        depth = (lp - lo[ilo]) / lp\n        if not (float(cup_depth_min) <= depth <= float(cup_depth_max)): continue\n        if ph < 0.5 * (lp + lo[ilo]): continue\n        vok = t >= 1 and vs[t - 1] is not None and v[t] is not None and v[t] >= float(vol_multiple) * vs[t - 1]\n        st[t] = c[t] > ph + float(pivot_offset_abs) and vok\n    return _event(st)\n\n\ndef darvas_box(bars, confirm_days=3):\n    """技-6 达瓦斯箱体·原著版（engine/configs/技-6-原著.yaml，算法照 engine/pat6_ops.py 的 _darvas_one）：\n    箱顶 = 创出后连着 3 天没被突破的最高价；箱底 = 箱顶定了以后、连着 3 天没被跌破的最低价；\n    箱子定了以后，收盘高过箱顶那天算一次（收盘跌破箱底就作废，重新找）。"""\n    cd = int(confirm_days); h = _col(bars, "high"); l = _col(bars, "low"); c = _col(bars, "close"); n = len(c)\n    out = [False] * n; phase = "seek_top"; cand = None; cnt = 0; top = bot = None\n    for i in range(n):\n        if h[i] is None or l[i] is None or c[i] is None: continue\n        if phase == "seek_top":\n            if cand is None or h[i] > cand: cand, cnt = h[i], 0\n            else:\n                cnt += 1\n                if cnt >= cd: top = cand; phase, cand, cnt = "seek_bottom", None, 0\n        elif phase == "seek_bottom":\n            if h[i] > top:\n                phase, cand, cnt, top = "seek_top", h[i], 0, None; continue\n            if cand is None or l[i] < cand: cand, cnt = l[i], 0\n            else:\n                cnt += 1\n                if cnt >= cd: bot = cand; phase, cand, cnt = "in_box", None, 0\n        if phase == "in_box":\n            if c[i] > top: out[i] = True\n            if c[i] > top or c[i] < bot:\n                phase, cand, cnt, top, bot = "seek_top", h[i], 0, None, None\n    return out\n\n\ndef darvas_xing(bars, bars_n=25, max_range_pct=0.20):\n    """技-6 达瓦斯·XING 版（engine/configs/技-6-XING.yaml）：之前 25 天是窄箱子（最高减最低不超过平均收盘的 20%），今天收盘突破那 25 天的最高价。第一天算。"""\n    n = int(bars_n); r = float(max_range_pct); c = _col(bars, "close"); h = _col(bars, "high"); l = _col(bars, "low"); st = [False] * len(c)\n    for i in range(n, len(c)):\n        hi = _roll_max(h, n, i); lo = _roll_min(l, n, i); w = c[i - n:i]\n        if hi is None or lo is None or any(x is None for x in w) or c[i] is None: continue\n        st[i] = (hi - lo) / (sum(w) / n) <= r and c[i] > hi\n    return _event(st)\n\n\ndef turtle_soup(bars, lookback=20, min_bars_before=4):\n    """技-10 海龟汤（engine/configs/技-10.yaml，算法照 engine/ops_a0.py turtle_soup_entry，要求收盘确认那一版）：\n    第一天：最低价跌破之前 20 天的最低价（那个低点至少是 4 天前创的，取最近一次创出的那天），收盘又收回到那个低点上面；\n    第二天：收盘高过第一天的最高价 → 第二天算信号（第三天开盘买）。"""\n    lb = int(lookback); mb = int(min_bars_before); l = _col(bars, "low"); h = _col(bars, "high"); c = _col(bars, "close"); n = len(c)\n    setup = [False] * n\n    for t in range(lb, n):\n        w = l[t - lb:t]\n        if any(x is None for x in w) or l[t] is None or c[t] is None: continue\n        sl = min(w); age = None\n        for k in range(1, lb + 1):\n            if l[t - k] == sl: age = k; break\n        setup[t] = age >= mb and l[t] < sl and c[t] > sl\n    return [False] + [setup[i - 1] and c[i] is not None and h[i - 1] is not None and c[i] > h[i - 1] for i in range(1, n)]\n\n\ndef connors_rsi2(bars, period=2, threshold=5.0, ma=200):\n    """技-12 康纳斯（engine/configs/技-12.yaml）：两日 RSI 跌到 5 以下（从不在下面变成在下面的那天），而且当天收盘在 200 日均线上方。"""\n    c = _col(bars, "close"); r = _rsi(c, int(period)); m = _sma(c, int(ma))\n    ev = _event([x is not None and x < float(threshold) for x in r])\n    return [ev[i] and m[i] is not None and c[i] is not None and c[i] > m[i] for i in range(len(c))]\n\n\ndef td_setup9(bars, count=9, ref_lag=4):\n    """技-13 TD 买入准备 9（engine/configs/技-13.yaml）：连着 9 天收盘都低于 4 天前的收盘，第 9 天那天算（第 10 天还在数也不再算）。"""\n    k = int(count); lag = int(ref_lag); c = _col(bars, "close"); out = [False] * len(c); run = 0\n    for i in range(len(c)):\n        ok = i >= lag and c[i] is not None and c[i - lag] is not None and c[i] < c[i - lag]\n        run = run + 1 if ok else 0; out[i] = run == k\n    return out\n\n\n# ================================================================ 登记表：名字、中文名、别名、默认参数、策略原著怎么卖\nRULES = {\n    # 代号: (函数, 中文名, 其他叫法, 默认参数, 一句话怎么算)\n    "down_streak":   (down_streak, "连跌 N 天", ["连跌", "连续下跌", "连阴"], {"n": 3}, "收盘比前一天低，连着第 {n} 天那天算一次"),\n    "up_streak":     (up_streak, "连涨 N 天", ["连涨", "连续上涨", "连阳"], {"n": 3}, "收盘比前一天高，连着第 {n} 天那天算一次"),\n    "big_drop":      (big_drop, "单日跌超 X%", ["大跌", "暴跌", "单日跌"], {"pct": 5}, "收盘比前一天跌 {pct}% 或更多，每次都算"),\n    "big_rise":      (big_rise, "单日涨超 X%", ["大涨", "暴涨", "单日涨"], {"pct": 5}, "收盘比前一天涨 {pct}% 或更多，每次都算"),\n    "new_high":      (new_high, "创 N 日新高", ["新高", "突破新高"], {"n": 20}, "收盘高过之前 {n} 天的最高收盘，连着新高只算第一天"),\n    "new_low":       (new_low, "创 N 日新低", ["新低"], {"n": 20}, "收盘低过之前 {n} 天的最低收盘，连着新低只算第一天"),\n    "above_ma":      (above_ma, "站上 N 日均线", ["站上均线", "上穿均线", "突破均线"], {"n": 50}, "前一天收盘不在 {n} 日均线上方，今天收盘在上方"),\n    "below_ma":      (below_ma, "跌破 N 日均线", ["跌破均线", "下穿均线"], {"n": 50}, "前一天收盘不在 {n} 日均线下方，今天收盘在下方"),\n    "ma_cross_up":   (ma_cross_up, "短均线上穿长均线", ["金叉", "均线金叉"], {"fast": 50, "slow": 200}, "{fast} 日均线从不高于变成高于 {slow} 日均线那天"),\n    "ma_cross_down": (ma_cross_down, "短均线下穿长均线", ["死叉", "均线死叉"], {"fast": 50, "slow": 200}, "{fast} 日均线从不低于变成低于 {slow} 日均线那天"),\n    "pullback_ma":   (pullback_ma, "回踩 N 日均线收在线上", ["回踩均线", "回调到均线", "回踩"], {"n": 20, "tol_pct": 1, "above_days": 5},\n                      "之前 {above_days} 天收盘都在 {n} 日均线上方，今天最低价碰到均线（或离均线不到 {tol_pct}%），收盘仍在线上"),\n    "rsi_below":     (rsi_below, "RSI 低于某个数", ["RSI超卖", "超卖"], {"period": 14, "level": 30}, "{period} 日 RSI 从不低于 {level} 变成低于 {level} 那天"),\n    "rsi_above":     (rsi_above, "RSI 高于某个数", ["RSI超买", "超买"], {"period": 14, "level": 70}, "{period} 日 RSI 从不高于 {level} 变成高于 {level} 那天"),\n    "far_below_ma":  (far_below_ma, "离均线下方超过 X%", ["偏离均线", "乖离", "跌离均线"], {"n": 20, "pct": 10}, "收盘在 {n} 日均线下方 {pct}% 以上，从不到变成到那天"),\n    "far_above_ma":  (far_above_ma, "离均线上方超过 X%", ["涨离均线"], {"n": 20, "pct": 10}, "收盘在 {n} 日均线上方 {pct}% 以上，从不到变成到那天"),\n    "volume_surge":  (volume_surge, "放量到均量的几倍", ["放量", "爆量"], {"n": 20, "ratio": 2}, "成交量是之前 {n} 天均量的 {ratio} 倍或以上，每次都算"),\n    "volume_dry":    (volume_dry, "缩量到均量的几成", ["缩量", "地量"], {"n": 20, "ratio": 0.5}, "成交量只有之前 {n} 天均量的 {ratio} 倍或更少，每次都算"),\n    "gap_up":        (gap_up, "跳空高开超 X%", ["高开", "跳空高开"], {"pct": 3}, "开盘比前一天收盘高 {pct}% 或以上，每次都算"),\n    "gap_down":      (gap_down, "跳空低开超 X%", ["低开", "跳空低开"], {"pct": 3}, "开盘比前一天收盘低 {pct}% 或以上，每次都算"),\n    # 策略库\n    "turtle_20":        (turtle_20, "技-1 海龟（20 日突破）", ["海龟", "海龟交易法", "唐奇安突破"], {"lookback": 20}, "收盘高过之前 {lookback} 天的最高收盘，第一天算"),\n    "turtle_55":        (turtle_55, "技-1 海龟系统二（55 日突破）", ["海龟55", "海龟系统二"], {"lookback": 55}, "收盘高过之前 {lookback} 天的最高收盘，第一天算"),\n    "faber_10m":        (faber_10m, "技-2 法伯月线", ["法伯", "十个月线", "月线择时"], {"months": 10}, "月末收盘从不在 {months} 个月均线上方变成在上方的那个月末"),\n    "weinstein_stage2": (weinstein_stage2, "技-3 温斯坦第二阶段突破（原著周线版）", ["温斯坦", "第二阶段", "阶段二"], {"base_weeks": 13, "volume_multiple": 2.0, "volume_avg_weeks": 4},\n                         "周收盘高过之前 {base_weeks} 周的最高价，这周成交量是之前 {volume_avg_weeks} 周周均量的 {volume_multiple} 倍以上，挂在这周最后一个交易日"),\n    "weinstein_xing":   (weinstein_xing, "技-3 温斯坦（XING 版）", ["温斯坦XING版"], {"bars_n": 25, "max_range_pct": 0.20, "ma_period": 150, "slope_lookback": 20},\n                         "之前 {bars_n} 天是窄箱子，今天收盘突破箱顶，150 日均线比 20 天前不低"),\n    "oneil_cup":        (oneil_cup, "技-4 欧奈尔杯柄突破（原著版）", ["欧奈尔", "杯柄", "CANSLIM", "欧奈尔突破"], {}, "杯深 15%~33%、柄 5~25 天回撤不超过 12%，收盘过柄高加 0.1 美元，放量到 50 天均量 1.5 倍"),\n    "darvas_box":       (darvas_box, "技-6 达瓦斯箱体（原著版）", ["达瓦斯", "箱体", "箱体突破"], {"confirm_days": 3}, "箱顶、箱底各要连着 {confirm_days} 天没破才算定了，收盘过箱顶那天算"),\n    "darvas_xing":      (darvas_xing, "技-6 达瓦斯（XING 版）", ["达瓦斯XING版", "窄箱突破"], {"bars_n": 25, "max_range_pct": 0.20}, "之前 {bars_n} 天是窄箱子，今天收盘突破箱顶"),\n    "turtle_soup":      (turtle_soup, "技-10 海龟汤", ["海龟汤", "假跌破"], {"lookback": 20, "min_bars_before": 4},\n                         "第一天跌破 {lookback} 日低点又收回（低点至少 {min_bars_before} 天前），第二天收盘过第一天最高价"),\n    "connors_rsi2":     (connors_rsi2, "技-12 康纳斯两日 RSI", ["康纳斯", "RSI2", "两日RSI"], {"period": 2, "threshold": 5.0, "ma": 200}, "{period} 日 RSI 跌到 {threshold} 以下那天，收盘在 {ma} 日均线上方"),\n    "td_setup9":        (td_setup9, "技-13 TD 买入准备 9", ["TD", "TD序列", "神奇九转", "狄马克"], {"count": 9, "ref_lag": 4}, "连着 {count} 天收盘低于 {ref_lag} 天前的收盘，第 {count} 天算"),\n}\n\n#: 策略库那几条原著怎么卖：能交给 backtest_core 的部分（exit_rule） + 底座做不了、要照实说的部分。照 engine/configs/ 那一版。\nSTRATEGY_EXIT = {\n    "turtle_20":        ({"stop_atr": 2.0}, "原著：止损 2N（N = 20 日 ATR；底座用的是 14 日 ATR，略有出入），收盘跌破 10 日最低价离场。底座没有「跌破 N 日最低价」这一样，这一条没照做。", "技-1.yaml"),\n    "turtle_55":        ({"stop_atr": 2.0}, "原著系统二：止损 2N，收盘跌破 20 日最低价离场（底座没有这一样，没照做）。", "技-1.yaml"),\n    "faber_10m":        ({}, "原著：月末收盘跌破 10 个月均线，第二天卖；没有止损。底座没有「月末」判断，这一条没照做。", "技-2.yaml"),\n    "weinstein_stage2": ({"exit_below_ma": 145}, "原著：收盘跌破 30 周线（我们折成 145 个交易日）卖；初始止损 = 进场前 20 天最低价（底座没有这一样，没照做）。", "技-3-原著.yaml"),\n    "weinstein_xing":   ({"exit_below_ma": 145}, "同原著：跌破 145 日均线卖；初始止损 = 20 天最低价（底座没有这一样，没照做）。", "技-3-XING.yaml"),\n    "oneil_cup":        ({"stop_pct": 8, "exit_below_ma": 50}, "原著：跌 8% 止损，收盘跌破 50 日均线卖。两样底座都有，照做了。", "技-4-原著.yaml"),\n    "darvas_box":       ({}, "原著：收盘跌破当时的箱底卖；初始止损 = 20 天最低价。底座没有这两样，没照做。", "技-6-原著.yaml"),\n    "darvas_xing":      ({}, "同原著：跌破箱底卖、20 天最低价止损，底座没有，没照做。", "技-6-XING.yaml"),\n    "turtle_soup":      ({}, "原著：止损放在假跌破那几天（3 天）的最低价，跌破就卖；没有止盈。底座没有「几天最低价」止损，没照做。", "技-10.yaml"),\n    "connors_rsi2":     ({}, "原著：收盘站上 5 日均线第二天开盘卖；没有止损。底座只有「跌破均线卖」，没有「站上均线卖」，没照做。", "技-12.yaml"),\n    "td_setup9":        ({}, "原著：止损放在这 9 天的最低价，跌破就卖。底座没有这一样，没照做。", "技-13.yaml"),\n}\n\n#: 策略库里没写进来的几条，以及为什么\nNOT_DONE = {\n    "技-5 米奈尔维尼 VCP": "进场要先认出 2~4 次收缩、每次幅度递减、量缩到一半——形态识别分好几层，今天来不及照引擎一一搬过来，先不放；",\n    "技-8 高紧旗形": "要 4~8 周翻倍，个股上一年也碰不到几次，单只票几年的数据基本出不了信号；",\n    "技-11 威科夫弹簧": "要先分 1/2/3 号弹簧，分法有好几版，今天先不放；",\n    "技-14 布林带 W 底背离": "要找分形低点再配 MFI 背离，今天先不放；",\n    "技-7、技-9、状-x、基-x": "要财报、上市日或全市场排名，单只票的日线算不了。",\n}\n\n\n# ================================================================ 三、策略原著的卖出信号（底座现在只有「跌破均线」等几样；原著要的卖法在这里按天算好）\ndef exit_signals(bars, rule):\n    """返回和 bars 一样长的 True / False：True = 这天收盘看到卖出条件（第二天开盘卖）。\n    只给原著离场能按天算的几条；底座要加一个「exit_signal」入口才能接（已在任务板请跑批-6）。没有的返回 None。"""\n    k = _find(rule); c = _col(bars, "close"); l = _col(bars, "low"); n = len(c)\n    if k in ("turtle_20", "turtle_55"):\n        lb = 10 if k == "turtle_20" else 20                      # 技-1.yaml：系统一 10 日、系统二 20 日反向通道\n        return [i >= lb and c[i] is not None and _roll_min(l, lb, i) is not None and c[i] < _roll_min(l, lb, i) for i in range(n)]\n    if k == "faber_10m":\n        me = _month_ends(bars); out = [False] * n; mc = []\n        for i in range(n):\n            if me[i] and c[i] is not None:\n                mc.append(c[i])\n                out[i] = len(mc) >= 10 and c[i] < sum(mc[-10:]) / 10\n        return out\n    if k in ("weinstein_stage2", "weinstein_xing"):\n        m = _sma(c, 145); return [m[i] is not None and c[i] is not None and c[i] < m[i] for i in range(n)]\n    if k == "oneil_cup":\n        m = _sma(c, 50); return [m[i] is not None and c[i] is not None and c[i] < m[i] for i in range(n)]\n    if k == "connors_rsi2":\n        m = _sma(c, 5); return [m[i] is not None and c[i] is not None and c[i] > m[i] for i in range(n)]\n    if k in ("darvas_box", "darvas_xing"):\n        # 收盘跌破「最近一次确认的箱底」（照 3 日规则逐日找箱子；箱子被向上突破后，箱底一直用到下一个箱子确认为止）\n        h = _col(bars, "high"); out = [False] * n; phase = "seek_top"; cand = None; cnt = 0; top = None; last_bot = None\n        for i in range(n):\n            if h[i] is None or l[i] is None or c[i] is None: continue\n            if phase == "seek_top":\n                if cand is None or h[i] > cand: cand, cnt = h[i], 0\n                else:\n                    cnt += 1\n                    if cnt >= 3: top = cand; phase, cand, cnt = "seek_bottom", None, 0\n            elif phase == "seek_bottom":\n                if h[i] > top: phase, cand, cnt, top = "seek_top", h[i], 0, None\n                elif cand is None or l[i] < cand: cand, cnt = l[i], 0\n                else:\n                    cnt += 1\n                    if cnt >= 3: last_bot = cand; phase, cand, cnt = "in_box", None, 0\n            elif phase == "in_box" and (c[i] > top or c[i] < last_bot):\n                phase, cand, cnt, top = "seek_top", h[i], 0, None\n            out[i] = last_bot is not None and c[i] < last_bot\n        return out\n    return None\n\n\n# ================================================================ 入口\ndef _find(name):\n    s = str(name or "").strip()\n    if s in RULES: return s\n    low = s.lower().replace(" ", "")\n    for k, v in RULES.items():\n        if low == v[1].lower().replace(" ", "") or any(low == a.lower() for a in v[2]): return k\n    best = None; bl = 0                      # 说法里包含别名的，取最长的那个别名（「海龟汤」不会被「海龟」抢走）\n    for k, v in RULES.items():\n        for a in v[2]:\n            if a.lower() in low and len(a) > bl: best, bl = k, len(a)\n    return best\n\n\ndef describe(name, **args):\n    k = _find(name)\n    fn, zh, _, dflt, how = RULES[k]; p = dict(dflt, **{a: b for a, b in args.items() if b is not None})\n    return "%s：%s" % (zh, how.format(**{a: (("%g" % b) if isinstance(b, float) else b) for a, b in p.items()}))\n\n\ndef signals(bars, rule, **args):\n    """给 backtest_core 用：按规则名算信号，返回和 bars 一样长的 True / False。"""\n    k = _find(rule)\n    if k is None:\n        raise KeyError("不认识的规则：%s" % rule)\n    fn, zh, _, dflt, _ = RULES[k]\n    bad = [a for a in args if a not in dflt]\n    if bad:\n        raise ValueError("规则「%s」不认识参数 %s。它认的参数是：%s。正确的写法例如：%s" % (\n            zh, "、".join(bad), "、".join(dflt) if dflt else "（这条不收参数）", _example(k)))\n    p = dict(dflt, **{a: b for a, b in args.items() if b is not None})\n    return fn(bars, **p)\n\n\ndef _example(k):\n    import json\n    return json.dumps({"rule": k, "rule_args": RULES[k][3]}, ensure_ascii=False)\n\n\ndef strategy_exit(rule):\n    k = _find(rule)\n    if k in STRATEGY_EXIT:\n        ex, note, src = STRATEGY_EXIT[k]\n        return {"exit_rule": dict(ex), "原著怎么卖": note, "参数出处": "engine/configs/" + src}\n    return None\n\n\n#: main 顶层认的参数名（规则自己的参数也可以直接放在顶层）。别的名字一律报错。\nTOP_KEYS = {"rule", "rule_args", "as_of", "list_rules", "symbol", "ticker", "tool"}\nFIXED_LINE = "以上由固定脚本计算，同样的问题每次结果相同。"\n\n\ndef _main(data, params):\n    K = _k(); p = K._as_params(params); d = K._as_data(data)\n    mk = d.get("market") or {}\n    if not mk.get("bars"):\n        return {"error": "没有日线", "怎么办": "先取这只票的日线（至少 30 根；用均线、新高这类要多取一些），放在 data 的 market 里。"}\n    bars, _sp = K.adjust_for_splits(mk["bars"], mk.get("actions"))\n    bars = [b for b in bars if b.get("close") not in (None, "") and float(b["close"]) > 0]\n    if p.get("as_of"):\n        bars = [b for b in bars if _date(b) <= str(p["as_of"])[:10]]\n    seen = {}\n    for b in bars: seen[_date(b)] = b                    # 同一天重复的只留最后一根（和底座一样）\n    bars = [seen[k] for k in sorted(seen)]\n    if p.get("list_rules"):\n        return {"算出来的": {"规则": {k: v[1] for k, v in RULES.items()}, "没写的": NOT_DONE},\n                "中文": "能用的进场规则 %d 条：%s。%s" % (len(RULES), "、".join(v[1] for v in RULES.values()), FIXED_LINE), "English": "%d entry rules available." % len(RULES)}\n    k = _find(p.get("rule"))\n    if k is None:\n        return {"error": "不认识的进场规则：%s" % p.get("rule"), "怎么办": "传 rule = 规则代号或中文名（list_rules=true 可以列出全部）；用户的说法怎么对，见《backtest_rules 对照表》。"}\n    if len(bars) < 30:\n        return {"error": "日线不够（只有 %d 根）" % len(bars), "怎么办": "至少取 30 根日线；均线、新高这类要再多取一些（比如 200 日均线要 200 根以上）。"}\n    args = p.get("rule_args") or {}\n    if isinstance(args, str):\n        import json\n        try: args = json.loads(args)\n        except Exception:\n            return {"error": "rule_args 不是合法的 JSON：%s" % args, "怎么办": "照这个样子写：%s" % _example(k)}\n    dflt = RULES[k][3]\n    top = {a: b for a, b in p.items() if a in dflt}                 # 规则的参数直接放在顶层也认\n    args = dict(top, **args)\n    unknown = [a for a in p if a not in TOP_KEYS and a not in dflt and not str(a).startswith("_")]\n    unknown += [a for a in args if a not in dflt and a not in unknown]\n    if unknown:\n        return {"error": "不认识的参数名：%s（不会悄悄用默认值，免得同一个问题算出不同结果）" % "、".join(map(str, unknown)),\n                "怎么办": "顶层认的是：%s；规则「%s」自己的参数是：%s。正确的写法例如：%s" % (\n                    "、".join(sorted(TOP_KEYS)), RULES[k][1], "、".join(dflt) if dflt else "（这条不收参数）", _example(k))}\n    sig = signals(bars, k, **args)\n    idx = [i for i, s in enumerate(sig) if s]\n    fn, zh, _, dflt, how = RULES[k]; pp = dict(dflt, **args)\n    g = lambda x: ("%g" % x) if isinstance(x, float) else str(x)\n    if "n" in pp: zh = zh.replace("N ", g(pp["n"]) + " ")\n    if "pct" in pp: zh = zh.replace("X%", g(pp["pct"]) + "%")\n    if "level" in pp: zh = zh.replace("某个数", g(pp["level"]))\n    if k == "volume_surge": zh = "放量到均量的 %s 倍" % g(pp["ratio"])\n    if k == "volume_dry": zh = "缩量到均量的 %s 倍以下" % g(pp["ratio"])\n    if k in ("ma_cross_up", "ma_cross_down"): zh = "%s 日均线%s %s 日均线" % (g(pp["fast"]), "上穿" if k == "ma_cross_up" else "下穿", g(pp["slow"]))\n    last = [_date(bars[i]) for i in idx[-30:]]\n    num = {"规则": zh, "参数": pp, "怎么算": describe(k, **args), "从": _date(bars[0]), "到": _date(bars[-1]), "信号几次": len(idx),\n           "最近的信号日（最多 30 个）": last, "最后一根 K 线今天有没有信号": bool(sig[-1]) if sig else False}\n    ex = strategy_exit(k)\n    if ex: num["原著怎么卖"] = ex\n    zh_txt = "进场规则「%s」（%s 到 %s）：%s。这段时间一共出了 %d 次信号%s。" % (\n        zh, num["从"], num["到"], describe(k, **args).split("：", 1)[1], len(idx),\n        "，最近几次在 " + "、".join(last[-5:]) if last else "")\n    zh_txt += "最后一根 K 线（%s）%s。" % (num["到"], "正好有信号" if num["最后一根 K 线今天有没有信号"] else "没有信号")\n    zh_txt += "（口径：只用当天收盘及以前的数；条件连着几天成立只算第一天，个别规则另有说明；信号当天收盘定，买卖由回测底座按第二天开盘算。）"\n    if ex: zh_txt += " " + ex["原著怎么卖"]\n    if 0 < len(idx) < 20: zh_txt += " 信号只有 %d 次，拿来回测的话次数太少，只能当参考。" % len(idx)\n    if not idx: zh_txt += " 这段时间一次都没有，换长一点的数据或放宽一点参数试试。"\n    zh_txt += " " + FIXED_LINE\n    return {"算出来的": num, "中文": zh_txt, "English": "Entry rule %s (%s to %s): %d signals. Computed by a fixed script; the same question always gives the same result." % (zh, num["从"], num["到"], len(idx))}\n\n\ndef main(data, params=None):\n    try:\n        return _main(data, params or {})\n    except Exception as e:  # 不让异常冒出去\n        return {"error": "%s: %s" % (type(e).__name__, e), "怎么办": "检查 rule 和 rule_args 的写法；日线要有 date、open、high、low、close、volume。"}\n\n\nif __name__ == "__main__":\n    import json\n    a = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else {}\n    b = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}\n    print(json.dumps(main(a, b), ensure_ascii=False, indent=1))\n', K=key_levels)

# ---- backtest_core（原文件 probe/算法脚本_1214/backtest_core.py）
backtest_core = _装("backtest_core", '# -*- coding: utf-8 -*-\n"""《1073》跑批-6：回测底座。口径写死，同样的输入跑多少遍都是同一个结果。\n\n大白话：用户说「某只票按某个规矩买、某个规矩卖，过去几年赚多少」，模型不许自己写代码算，只能调这个脚本。\n进场信号（哪些天该买）由别的文件给（跑批-5 的 backtest_rules.py），或者直接传日期；这里只管「怎么成交、怎么卖、怎么算账」。\n\n口径（写死，每次都在「中文」里交代一句）：\n  · 信号在当天收盘定，第二天开盘买。最后一根 K 线上的信号没有第二天，不成交。\n  · 默认一次只拿一笔：手上的还没卖，新信号不算（allow_overlap=true 时允许同时拿几笔，最多 max_positions 笔，默认 5，每笔用当时账户的 1/5）。\n  · 每次买、每次卖各扣 0.05%（手续费加滑点）。\n  · 收益连着乘：账户每天按收盘价记一次账，总收益、年化、最深回撤都从这条账户线算；一次只拿一笔时，等于每笔收益连乘。\n  · 价格按拆股复权（平台给了拆股记录才折）；分红没算进去（日线里没有分红）。\n  · 出场可以叠着用，谁先到用谁：\n      止损（百分比或几倍 ATR，ATR 用信号那天为止的 14 天）——盘中碰到就按止损价卖，开盘就跳到止损下面按开盘价卖；\n      到目标（百分比或几倍 ATR）——盘中碰到按目标价卖，开盘就跳过去按开盘价卖；同一天止损和目标都碰到，按先碰止损算（保守）；\n      拿 N 天 / 最多拿 N 天——进场那天算第 1 天，第 N 天收盘卖；\n      收盘跌破某条均线——那天收盘看到，第二天开盘卖。\n    什么出场都没给时，默认「拿 20 个交易日」，并在「中文」里说明。\n  · 数据最后一天还没卖的，按最后一根收盘价算，标「还没卖」。\n  · 「今天」= 数据里最后一根 K 线的日期；不用电脑时间，不用随机数（对照组用写死种子的自带随机数，每次一样）。\n对照：随机挑同样多的日子当信号，其余规则一模一样，重抽 100 次，看本策略排在第几。\n\n入口：\n  run(bars, entry_signal, exit_rule=None, allow_overlap=False, max_positions=5, start=None, end=None)  —— 给别的脚本用\n  main(data, params)  —— 给卡用，接口同 tool_calc.py\nparams：\n  signals / entry_dates   进场信号的日期列表（YYYY-MM-DD）\n  rule, rule_args         或者用 backtest_rules.py 里的规则名和参数（那个文件在的时候）\n  exit                    {"hold_days": 5, "max_days": 20, "stop_pct": 8, "stop_atr": 2, "target_pct": 20, "target_atr": 3, "exit_below_ma": 50}（也可以直接放在 params 顶层）\n  start, end              只看这段时间里的信号（账户也从 start 算起）\n  as_of                   只用这一天及以前的数\n  allow_overlap, max_positions\n"""\nimport json, os, sys\n\n# 成品：K（key_levels 那几个函数）由同一个文件装好，不再去别处找\n\nCOST = 0.0005          # 每次买、每次卖各扣 0.05%\nATR_N = 14\nRANDOM_REPS = 100\nRANDOM_SEED = 20211231\nTRADE_LIST_MAX = 30\nMIN_FOR_RANDOM = 20     # 少于这么多笔不做随机对照（不作数）\nDEFAULT_YEARS = 10      # 没给 start 时按最近 10 年\n固定标识 = "以上由固定脚本计算，同样的问题每次结果相同。"\nDEFAULT_HOLD = 20\n口径 = ("每笔算法：信号当天收盘定、第二天开盘买；%s；每次买卖各扣 0.05%%；收益连着乘（账户每天按收盘记账）；价格按拆股复权，分红没算；"\n      "同一天止损和目标都碰到按先碰止损算。")\n\n\ndef r2(x):\n    return None if x is None else round(float(x), 2)\n\n\ndef _pct(x):\n    return "%+.2f%%" % (x * 100)\n\n\n# ---------------------------------------------------------------- 写死的随机数（对照组用）\nclass _Rng:\n    """64 位线性同余，自己写的，跟 Python 版本无关，同一个种子永远同一串数。"""\n    def __init__(self, seed):\n        self.x = (int(seed) * 6364136223846793005 + 1442695040888963407) % (1 << 64)\n\n    def below(self, n):\n        self.x = (self.x * 6364136223846793005 + 1442695040888963407) % (1 << 64)\n        return (self.x >> 33) % n\n\n    def sample(self, pool, k):\n        pool = list(pool); k = min(k, len(pool))\n        for i in range(k):\n            j = i + self.below(len(pool) - i)\n            pool[i], pool[j] = pool[j], pool[i]\n        return sorted(pool[:k])\n\n\n# ---------------------------------------------------------------- 小零件\ndef _d(b):\n    return b["date"][:10]\n\n\ndef _atr_at(bars, i, n=ATR_N):\n    lo = max(0, i - n + 1); trs = []\n    for j in range(lo, i + 1):\n        pc = bars[j - 1]["close"] if j else bars[j]["close"]\n        b = bars[j]; trs.append(max(b["high"] - b["low"], abs(b["high"] - pc), abs(b["low"] - pc)))\n    return sum(trs) / len(trs)\n\n\ndef _ma_series(closes, n):\n    out = [None] * len(closes); s = 0.0\n    for i, c in enumerate(closes):\n        s += c\n        if i >= n:\n            s -= closes[i - n]\n        if i >= n - 1:\n            out[i] = s / n\n    return out\n\n\ndef _norm_exit(ex):\n    ex = dict(ex or {}); out = {}\n    for k in ("hold_days", "max_days", "exit_below_ma"):\n        if ex.get(k) not in (None, "", 0, "0"):\n            out[k] = int(float(ex[k]))\n    for k in ("stop_pct", "stop_atr", "target_pct", "target_atr"):\n        if ex.get(k) not in (None, "", 0, "0"):\n            out[k] = abs(float(ex[k]))\n    return out\n\n\ndef _exit_words(ex):\n    w = []\n    if "stop_pct" in ex: w.append("跌 %s%% 止损" % r2(ex["stop_pct"]))\n    if "stop_atr" in ex: w.append("跌 %s 个 ATR 止损" % r2(ex["stop_atr"]))\n    if "target_pct" in ex: w.append("涨 %s%% 止盈" % r2(ex["target_pct"]))\n    if "target_atr" in ex: w.append("涨 %s 个 ATR 止盈" % r2(ex["target_atr"]))\n    if "exit_below_ma" in ex: w.append("收盘跌破 %d 日均线第二天开盘卖" % ex["exit_below_ma"])\n    if "hold_days" in ex: w.append("拿 %d 天（进场那天算第 1 天）收盘卖" % ex["hold_days"])\n    if "max_days" in ex: w.append("最多拿 %d 天" % ex["max_days"])\n    return "、".join(w) + ("，谁先到用谁" if len(w) > 1 else "")\n\n\ndef _signal_index(bars, sig):\n    """信号可以是：和 bars 一样长的真假列表；下标列表；日期列表；或者一个吃 bars 吐这些的函数。返回下标集合。"""\n    if callable(sig):\n        sig = sig(bars)\n    if sig is None:\n        return set()\n    sig = list(sig)\n    if sig and all(isinstance(x, bool) for x in sig):\n        return {i for i, x in enumerate(sig[:len(bars)]) if x}\n    pos = {_d(b): i for i, b in enumerate(bars)}\n    out = set()\n    for x in sig:\n        if isinstance(x, bool):\n            continue\n        if isinstance(x, int):\n            if 0 <= x < len(bars): out.add(x)\n        elif isinstance(x, dict) and (x.get("date") or x.get("日期")):\n            i = pos.get(str(x.get("date") or x.get("日期"))[:10]); out.add(i) if i is not None else None\n        else:\n            i = pos.get(str(x)[:10]); out.add(i) if i is not None else None\n    return out\n\n\n# ---------------------------------------------------------------- 核心：模拟\ndef _simulate(bars, sig_idx, ex, allow_overlap, max_positions, i0, i1, exit_idx=None, exit_name=None):\n    """在 bars[i0..i1] 这段里跑。返回 (逐笔, 每天账户值, 没成交的信号数)。"""\n    slots = max(1, int(max_positions)) if allow_overlap else 1\n    closes = [b["close"] for b in bars]\n    ma = _ma_series(closes, ex["exit_below_ma"]) if "exit_below_ma" in ex else None\n    cash = 1.0; pos = []; trades = []; eq = []; 跳过 = 0\n    sig = sorted(i for i in sig_idx if i0 <= i <= i1)\n    sig_set = set(sig)\n    for t in range(i0, i1 + 1):\n        b = bars[t]\n        # 1) 开盘：先处理昨天定下的「第二天开盘卖」，再处理开盘跳空碰止损 / 目标，再开新仓\n        still = []\n        for p in pos:\n            if p.get("sell_open") == t:\n                px = b["open"]; cash += p["sh"] * px * (1 - COST); p.update(out_i=t, out_px=px, how=p.get("sell_how")); trades.append(p)\n            else:\n                still.append(p)\n        pos = still\n        if t - 1 in sig_set and t - 1 >= i0:\n            if (not allow_overlap and pos) or len(pos) >= slots or b["open"] <= 0:\n                跳过 += 1\n            else:\n                eq_now = cash + sum(p["sh"] * bars[t - 1]["close"] for p in pos)\n                alloc = min(cash, eq_now / slots)\n                px = b["open"]; sh = alloc / (px * (1 + COST)); cash -= alloc\n                a = _atr_at(bars, t - 1)\n                stop = None; tgt = None\n                if "stop_pct" in ex: stop = px * (1 - ex["stop_pct"] / 100.0)\n                if "stop_atr" in ex:\n                    s2 = px - ex["stop_atr"] * a; stop = s2 if stop is None else max(stop, s2)\n                if "target_pct" in ex: tgt = px * (1 + ex["target_pct"] / 100.0)\n                if "target_atr" in ex:\n                    t2 = px + ex["target_atr"] * a; tgt = t2 if tgt is None else min(tgt, t2)\n                days = [ex[k] for k in ("hold_days", "max_days") if k in ex]\n                pos.append({"sig_i": t - 1, "in_i": t, "in_px": px, "sh": sh, "stop": stop, "tgt": tgt, "last_day": t + min(days) - 1 if days else None,\n                            "alloc": alloc})\n        # 2) 盘中和收盘\n        still = []\n        for p in pos:\n            px = how = None\n            o, h, l, c = b["open"], b["high"], b["low"], b["close"]\n            if p["stop"] is not None and t > p["in_i"] and o <= p["stop"]:\n                px, how = o, "止损（开盘跳空）"\n            elif p["tgt"] is not None and t > p["in_i"] and o >= p["tgt"]:\n                px, how = o, "到目标（开盘跳空）"\n            elif p["stop"] is not None and l <= p["stop"]:\n                px, how = p["stop"], "止损"\n            elif p["tgt"] is not None and h >= p["tgt"]:\n                px, how = p["tgt"], "到目标"\n            elif p["last_day"] is not None and t >= p["last_day"]:\n                px, how = c, "拿满天数"\n            if px is not None:\n                cash += p["sh"] * px * (1 - COST); p.update(out_i=t, out_px=px, how=how); trades.append(p); continue\n            if "sell_open" not in p and t + 1 <= i1:\n                if ma is not None and ma[t] is not None and c < ma[t]:\n                    p["sell_open"] = t + 1; p["sell_how"] = "收盘跌破%d日均线，第二天开盘卖" % ex["exit_below_ma"]\n                elif exit_idx and t in exit_idx:\n                    p["sell_open"] = t + 1; p["sell_how"] = "%s，第二天开盘卖" % (exit_name or "卖出信号")\n            still.append(p)\n        pos = still\n        eq.append(cash + sum(p["sh"] * b["close"] for p in pos))\n    for p in pos:   # 数据到头还没卖\n        p.update(out_i=i1, out_px=bars[i1]["close"], how="还没卖（按最后收盘价算）"); trades.append(p)\n    for p in trades:\n        p["ret"] = p["out_px"] * (1 - COST) / (p["in_px"] * (1 + COST)) - 1\n    trades.sort(key=lambda p: (p["in_i"], p["sig_i"]))\n    return trades, eq, 跳过\n\n\ndef _stats(bars, trades, eq, i0, i1):\n    n = len(trades); rets = [p["ret"] for p in trades]\n    win = [r for r in rets if r > 0]; loss = [r for r in rets if r < 0]\n    yrs = max((_date(bars[i1]) - _date(bars[i0])).days / 365.25, 1e-9)\n    tot = eq[-1] - 1\n    cagr = eq[-1] ** (1 / yrs) - 1 if eq[-1] > 0 and yrs >= 0.5 else None\n    peak = eq[0]; pk_i = i0; mdd = 0.0; mdd_a = mdd_b = i0\n    for k, v in enumerate(eq):\n        if v > peak: peak, pk_i = v, i0 + k\n        dd = v / peak - 1\n        if dd < mdd: mdd, mdd_a, mdd_b = dd, pk_i, i0 + k\n    yearly = {}; prev = 1.0; cur_y = None\n    for k, v in enumerate(eq):\n        y = _d(bars[i0 + k])[:4]\n        if cur_y is None: cur_y = y\n        if y != cur_y:\n            yearly[cur_y] = eq[k - 1] / prev - 1; prev = eq[k - 1]; cur_y = y\n    yearly[cur_y] = eq[-1] / prev - 1\n    return {"笔数": n, "胜率": (len(win) / n) if n else None, "每笔平均": (sum(rets) / n) if n else None,\n            "总收益": tot, "年化": cagr, "最深回撤": mdd, "最深回撤从": _d(bars[mdd_a]), "最深回撤到": _d(bars[mdd_b]),\n            "利润因子": (sum(win) / -sum(loss)) if len(loss) >= 3 else None, "亏钱笔数": len(loss),\n            "最好一笔": max(rets) if rets else None, "最差一笔": min(rets) if rets else None, "逐年": yearly,\n            "平均拿几天": (sum(p["out_i"] - p["in_i"] + 1 for p in trades) / n) if n else None}\n\n\ndef _date(b):\n    import datetime as _dt\n    return _dt.date.fromisoformat(_d(b))\n\n\ndef run(bars, entry_signal, exit_rule=None, allow_overlap=False, max_positions=5, start=None, end=None, with_random=True,\n        exit_signal=None, exit_name=None):\n    """回测底座的干净入口。bars 要已经复权、按日期排好（main 会帮你做）。返回 dict（数字），中文由 main 拼。"""\n    ex = _norm_exit(exit_rule); 默认 = False\n    xi = _signal_index(bars, exit_signal) if exit_signal is not None else set()\n    if not ex and not xi:\n        ex = {"hold_days": DEFAULT_HOLD}; 默认 = True\n    i0 = 0; i1 = len(bars) - 1\n    if start:\n        i0 = next((i for i, b in enumerate(bars) if _d(b) >= str(start)[:10]), len(bars))\n    if end:\n        i1 = max((i for i, b in enumerate(bars) if _d(b) <= str(end)[:10]), default=-1)\n    if i1 - i0 < 1:\n        return {"error": "这段时间里没有 K 线"}\n    sig = _signal_index(bars, entry_signal)\n    in_win = sorted(i for i in sig if i0 <= i <= i1)\n    尾 = [i for i in in_win if i == i1]\n    trades, eq, 跳过 = _simulate(bars, set(in_win), ex, allow_overlap, max_positions, i0, i1, xi, exit_name)\n    st = _stats(bars, trades, eq, i0, i1)\n    out = {"出场": ex, "另有卖出信号": exit_name if xi else None, "出场是默认": 默认, "一次只拿一笔": not allow_overlap, "最多同时几笔": (max_positions if allow_overlap else 1),\n           "起": _d(bars[i0]), "止": _d(bars[i1]), "信号天数": len(in_win), "拿着时来的信号（没算）": 跳过,\n           "最后一天的信号（没有第二天，没成交）": len(尾), "成绩": st,\n           "逐笔": [{"信号日": _d(bars[p["sig_i"]]), "买入日": _d(bars[p["in_i"]]), "买入价": r2(p["in_px"]), "卖出日": _d(bars[p["out_i"]]),\n                    "卖出价": r2(p["out_px"]), "怎么卖的": p["how"], "这笔赚亏": "%.2f%%" % (p["ret"] * 100), "拿了几天": p["out_i"] - p["in_i"] + 1}\n                   for p in trades]}\n    if with_random and st["笔数"] >= MIN_FOR_RANDOM:\n        pool = [i for i in range(i0, i1)]          # 有第二天的日子\n        rng = _Rng(RANDOM_SEED); tots = []; avgs = []; wins = []; ns = []\n        for _ in range(RANDOM_REPS):\n            pick = rng.sample(pool, st["笔数"])\n            tr, e2, _ = _simulate(bars, set(pick), ex, allow_overlap, max_positions, i0, i1, xi, exit_name)\n            s2 = _stats(bars, tr, e2, i0, i1)\n            tots.append(s2["总收益"]); ns.append(s2["笔数"])\n            if s2["笔数"]:\n                avgs.append(s2["每笔平均"]); wins.append(s2["胜率"])\n        def med(x):\n            x = sorted(x); return x[len(x) // 2] if x else None\n        out["随机对照"] = {"重抽次数": RANDOM_REPS, "种子": RANDOM_SEED, "每次挑几天": st["笔数"], "随机实际成交笔数_中位": med(ns),\n                       "总收益_中位": med(tots), "每笔平均_中位": med(avgs), "胜率_中位": med(wins),\n                       "本策略总收益比几成随机高": sum(1 for x in tots if x < st["总收益"]) / len(tots),\n                       "本策略每笔平均比几成随机高": (sum(1 for x in avgs if x < st["每笔平均"]) / len(avgs)) if avgs else None}\n    return out\n\n\n# ---------------------------------------------------------------- 给卡用的入口\nEXIT_KEYS = ("hold_days", "max_days", "stop_pct", "stop_atr", "target_pct", "target_atr", "exit_below_ma")\nOTHER_KEYS = ("signals", "entry_dates", "signal_dates", "rule", "rule_args", "exit", "start", "end", "years", "as_of",\n              "allow_overlap", "max_positions", "original_exit", "tool", "symbol")   # symbol 只是让模型顺手带上不报错，算的时候不用\n例子 = \'{"rule": "连跌 N 天", "rule_args": {"n": 3}, "hold_days": 5}\'\n#: 原著卖法（backtest_rules.exit_signals 按天算好的那几条）用中文怎么说\n原著卖法名 = {"turtle_20": "收盘跌破 10 日最低价", "turtle_55": "收盘跌破 20 日最低价", "faber_10m": "月末收盘跌破 10 个月均线",\n           "weinstein_stage2": "收盘跌破 30 周线（145 日均线）", "weinstein_xing": "收盘跌破 145 日均线", "oneil_cup": "收盘跌破 50 日均线",\n           "connors_rsi2": "收盘站上 5 日均线", "darvas_box": "收盘跌破箱底", "darvas_xing": "收盘跌破箱底"}\n\n\ndef _R():\n    return backtest_rules   # 成品：用同一个文件里装好的那一份\n\n\ndef _check_names(p, R):\n    """不认识的参数名直接报错（不许悄悄用默认值）。规则自己的参数名放在顶层也认（挪进 rule_args）。"""\n    rule_keys = set()\n    if p.get("rule") and R is not None:\n        k = R._find(p["rule"])\n        if k is None:\n            names = "、".join(v[1] for v in R.RULES.values())\n            return None, "不认识的规则名「%s」。认得的规则：%s。正确的例子：%s" % (p["rule"], names, 例子)\n        rule_keys = set(R.RULES[k][3])\n    bad = [x for x in p if x not in EXIT_KEYS + OTHER_KEYS and x not in rule_keys]\n    ex = p.get("exit") if isinstance(p.get("exit"), dict) else {}\n    bad += ["exit." + x for x in ex if x not in EXIT_KEYS]\n    ra = p.get("rule_args") if isinstance(p.get("rule_args"), dict) else {}\n    bad += ["rule_args." + x for x in ra if rule_keys and x not in rule_keys]\n    if bad:\n        msg = "不认识的参数名：%s。认得的：出场 %s；其他 %s" % ("、".join(bad), "、".join(EXIT_KEYS), "、".join(x for x in OTHER_KEYS if x != "tool"))\n        if rule_keys: msg += "；这条规则自己的参数 %s" % "、".join(sorted(rule_keys))\n        return None, msg + "。正确的例子：%s" % 例子\n    q = dict(p)\n    if rule_keys:\n        ra = dict(ra)\n        for x in rule_keys:\n            if x in q: ra[x] = q.pop(x)\n        q["rule_args"] = ra\n    return q, None\n\n\ndef _get_signals(bars, p, R):\n    """返回 (信号, 中文说法, 原著卖法信号, 原著卖法名, 原著的出场参数, 原著说明, 错误)"""\n    for k in ("signals", "entry_dates", "signal_dates"):\n        if p.get(k):\n            v = p[k]\n            if isinstance(v, str):\n                v = [x.strip() for x in v.replace("，", ",").split(",") if x.strip()]\n            return v, "你给的 %d 个日期" % len(v), None, None, None, None, None\n    if p.get("rule"):\n        if R is None:\n            return (None,) * 6 + ("进场规则的文件（backtest_rules.py）还没装上，没法按规则找信号。先把信号日期列出来传 signals。",)\n        args = p.get("rule_args") or {}\n        k = R._find(p["rule"])\n        sig = R.signals(bars, k, **args)\n        name = R.describe(k, **args)\n        xs = xn = xr = note = None\n        if hasattr(R, "strategy_exit") and R.strategy_exit(k):\n            se = R.strategy_exit(k); xr = se.get("exit_rule") or {}\n            xs = R.exit_signals(bars, k) if hasattr(R, "exit_signals") else None\n            xn = 原著卖法名.get(k) if xs is not None else None\n            if xs is None: note = se.get("原著怎么卖")\n        return sig, name, xs, xn, xr, note, None\n    return (None,) * 6 + ("没给进场信号：传 signals（日期列表），或者传 rule（规则名）和 rule_args。正确的例子：%s" % 例子,)\n\n\ndef _zh(res, src, sym_note):\n    st = res["成绩"]; n = st["笔数"]; ex = res["出场"]\n    xw = _exit_words(ex)\n    if res.get("另有卖出信号"):\n        xw = (xw + "、" if xw else "") + res["另有卖出信号"] + "（收盘看到，第二天开盘卖）" + ("，谁先到用谁" if xw else "")\n    head = "回测（%s 到 %s，%s进场：%s；出场：%s%s）：" % (res["起"], res["止"], res.get("期间说明", ""), src, xw,\n                                                   ("——原著卖法这里算不了，改按默认拿 20 个交易日" if res.get("原著卖法算不了") else "——你没说怎么卖，这里默认拿 20 个交易日") if res["出场是默认"] else "")\n    if not n:\n        return head + "这段时间里一笔都没成交（信号 %d 个）。" % res["信号天数"] + 口径 % ("一次只拿一笔，上一笔没卖不再买" if res["一次只拿一笔"] else "允许同时拿几笔") + (sym_note or "")\n    s = head + "一共 %d 笔，赚钱的 %d 笔（胜率 %.0f%%），每笔平均 %s，最好一笔 %s，最差一笔 %s，平均拿 %.1f 天。" % (\n        n, round(st["胜率"] * n), st["胜率"] * 100, _pct(st["每笔平均"]), _pct(st["最好一笔"]), _pct(st["最差一笔"]), st["平均拿几天"])\n    pf = st["利润因子"]\n    s += "账户连着算：总收益 %s%s，最深回撤 %s（%s 到 %s），利润因子 %s。" % (\n        _pct(st["总收益"]), "，年化 %s" % _pct(st["年化"]) if st["年化"] is not None else "（不到半年，不算年化）", _pct(st["最深回撤"]),\n        st["最深回撤从"], st["最深回撤到"], ("%.2f" % pf) if pf is not None else ("不报（亏钱的单子只有 %d 笔，这个数没有意义）" % st.get("亏钱笔数", 0)))\n    s += "逐年：" + "，".join("%s 年 %s" % (y, _pct(v)) for y, v in st["逐年"].items()) + "。"\n    if n < MIN_FOR_RANDOM:\n        s += "只有 %d 笔，次数太少，只能当参考；随机对照也不作数，没做。" % n\n    if res["拿着时来的信号（没算）"]:\n        s += "另有 %d 个信号来的时候手上还拿着，没算。" % res["拿着时来的信号（没算）"]\n    if res["最后一天的信号（没有第二天，没成交）"]:\n        s += "最后一天的信号还没有第二天开盘，没成交。"\n    rd = res.get("随机对照")\n    if rd and rd["每笔平均_中位"] is not None:\n        s += "对照：随机挑 %d 个日子进、卖法一样，重抽 %d 次，每笔平均的中位是 %s、总收益中位 %s；本策略每笔平均比 %.0f%% 的随机高，总收益比 %.0f%% 的随机高。" % (\n            rd["每次挑几天"], rd["重抽次数"], _pct(rd["每笔平均_中位"]), _pct(rd["总收益_中位"]), rd["本策略每笔平均比几成随机高"] * 100, rd["本策略总收益比几成随机高"] * 100)\n    s += 口径 % ("一次只拿一笔，上一笔没卖不再买" if res["一次只拿一笔"] else "允许同时拿最多 %d 笔、每笔用账户的 1/%d" % (res["最多同时几笔"], res["最多同时几笔"]))\n    if sym_note:\n        s += sym_note\n    return s\n\n\ndef _en(res):\n    st = res["成绩"]; n = st["笔数"]\n    if not n:\n        return "Backtest %s to %s: no trades." % (res["起"], res["止"])\n    return ("Backtest %s to %s: %d trades, win rate %.0f%%, average %s per trade, total %s, max drawdown %s. Signal at close, buy next open, "\n            "one position at a time, 0.05%% cost each side, returns compounded, split-adjusted prices (no dividends).") % (\n        res["起"], res["止"], n, st["胜率"] * 100, _pct(st["每笔平均"]), _pct(st["总收益"]), _pct(st["最深回撤"]))\n\n\ndef _jsonable(x):\n    if isinstance(x, float):\n        if x != x: return None\n        if x == float("inf"): return "没有亏的单子"\n        return round(x, 6)\n    if isinstance(x, dict): return {k: _jsonable(v) for k, v in x.items()}\n    if isinstance(x, (list, tuple)): return [_jsonable(v) for v in x]\n    return x\n\n\ndef _main(data, params=None):\n    p = K._as_params(params)\n    d = K._as_data(data)\n    if isinstance(d, dict): d.pop("_from_refs", None)\n    mk = (d or {}).get("market") or {}\n    if not mk.get("bars"):\n        return {"error": "没有取到日线（market）", "怎么办": "照卡里的模板重取一次日线，key 叫 market，interval 用 1d，取够回测要的那几年。"}\n    bars, splits = K.adjust_for_splits(mk["bars"], mk.get("actions"))\n    bars = [b for b in bars if b["open"] > 0 and b["close"] > 0]\n    if p.get("as_of"):\n        bars = [b for b in bars if _d(b) <= str(p["as_of"])[:10]]\n    # 同一天重复的只留最后一根\n    seen = {}\n    for b in bars: seen[_d(b)] = b\n    bars = [seen[k] for k in sorted(seen)]\n    # 美股当天还没收盘的那一根不算（2026-12-18，C-1218-01：同一题三遍，有一遍多带了当天盘前那根，起点和笔数都变了）\n    if not p.get("as_of") and bars:\n        try:\n            import datetime as _dt\n            try:\n                from zoneinfo import ZoneInfo\n                _now = _dt.datetime.now(ZoneInfo("America/New_York"))\n            except Exception:\n                _now = _dt.datetime.utcnow() - _dt.timedelta(hours=5)\n            _today = _now.strftime("%Y-%m-%d")\n            if _d(bars[-1]) > _today or (_d(bars[-1]) == _today and (_now.hour, _now.minute) < (16, 15)):\n                bars = [b for b in bars if _d(b) < _today]\n        except Exception:\n            pass\n    if len(bars) < 30:\n        return {"error": "日线不够（%d 根）" % len(bars), "怎么办": "取够回测要的那几年的日线再调。"}\n    R = _R()\n    p, err = _check_names(p, R)\n    if err:\n        return {"error": err, "怎么办": "照认得的参数名重传，不要猜名字。"}\n    sig, src, xs, xn, xr, xnote, err = _get_signals(bars, p, R)\n    if err:\n        return {"error": err, "怎么办": "先把进场信号定下来（用进场规则，或者把日期列出来），再调回测。"}\n    ex = dict(p["exit"]) if isinstance(p.get("exit"), dict) else {}\n    ex.update({k: p[k] for k in EXIT_KEYS if k in p})\n    原著 = None\n    原著算不了 = False\n    if not ex and xr is not None and not xr and xs is None:\n        原著算不了 = True                 # 策略库里的，但原著卖法这里一样都算不了 → 默认拿 20 天，开头直接说清\n    elif not ex and xr is not None and str(p.get("original_exit", "true")).lower() not in ("0", "false", "no", "否"):\n        ex = dict(xr); 原著 = True        # 没说怎么卖、规则是策略库里的 → 照原著卖\n        if "exit_below_ma" in ex and xn and "均线" in xn and str(ex["exit_below_ma"]) in xn:\n            xs = xn = None                 # 原著卖法就是「跌破那条均线」，出场参数里已经有了，不重复\n    else:\n        if xr is not None and ex:\n            xnote = "你给了卖法，按你给的算，没用原著的卖法"\n        xs = xn = None\n    # 时间段：没给 start 就按最近 10 年（years 可改）\n    start = p.get("start"); 期间 = ""\n    if not start:\n        yrs = int(float(p.get("years") or DEFAULT_YEARS)); last = _date(bars[-1])\n        try: st0 = last.replace(year=last.year - yrs)\n        except ValueError: st0 = last.replace(year=last.year - yrs, day=28)\n        start = str(st0)\n        if _d(bars[0]) > start:\n            期间 = "要看最近 %d 年，但数据只从 %s 开始；" % (yrs, _d(bars[0]))\n        else:\n            期间 = "按最近 %d 年；" % yrs\n    ov = str(p.get("allow_overlap", "")).lower() in ("1", "true", "yes", "是")\n    res = run(bars, sig, ex, allow_overlap=ov, max_positions=int(p.get("max_positions") or 5), start=start, end=p.get("end"),\n              exit_signal=xs, exit_name=xn)\n    if res.get("error"):\n        return {"error": res["error"], "怎么办": "检查 start、end 是不是在数据范围里。"}\n    res["期间说明"] = 期间\n    res["原著卖法算不了"] = 原著算不了\n    if 原著:\n        res["卖法"] = "照原著"\n        src += "（卖法照原著）"\n    if xnote:\n        res["原著卖法没照做的部分"] = xnote\n    note = ""\n    if not splits and mk.get("actions") is None:\n        note = "（平台没给拆股记录：如果这段时间里拆过股，价格会断开，结果不准。）"\n    big = [i for i in range(1, len(bars)) if bars[i - 1]["close"] > 0 and (bars[i]["close"] / bars[i - 1]["close"] >= 1.8 or bars[i]["close"] / bars[i - 1]["close"] <= 1 / 1.8)]\n    if big:\n        note += "（数据里有 %d 天单日涨跌超过八成，比如 %s，多半是拆股没折，结果可能不准。）" % (len(big), _d(bars[big[0]]))\n    if xnote:\n        note += ("（%s。）" % xnote) if xnote.startswith("你给了") else "（原著的卖法这里有一部分算不了：%s）" % xnote\n    zh = _zh(res, src, note)\n    trades = res.pop("逐笔")\n    res["逐笔_最近%d笔" % TRADE_LIST_MAX] = trades[-TRADE_LIST_MAX:]\n    if len(trades) > TRADE_LIST_MAX:\n        zh += "下面的逐笔只列最近 %d 笔（一共 %d 笔）。" % (TRADE_LIST_MAX, len(trades))\n    zh += 固定标识\n    return {"算出来的": _jsonable(res), "中文": zh, "English": _en(res) + " Computed by a fixed script: the same question always gives the same result."}\n\n\ndef main(data, params=None):\n    try:\n        return _main(data, params)\n    except Exception as e:\n        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就明说这次没算出来，不要自己写代码算。"}\n\n\nif __name__ == "__main__":\n    print(json.dumps(main(json.load(sys.stdin), json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}), ensure_ascii=False, indent=1))\n', K=key_levels, backtest_rules=backtest_rules)

main = backtest_core.main
rules_main = backtest_rules.main   # 只列信号、不回测时用
run = backtest_core.run


if __name__ == "__main__":
    import json as _json, sys as _sys
    print(_json.dumps(main(_json.load(_sys.stdin), _json.loads(_sys.argv[1]) if len(_sys.argv) > 1 else {}), ensure_ascii=False, indent=1))


# ===== 瘦版补丁（卡瘦身 v0.4，2026-12-19）：接在 backtest.py 成品后面，成品一个字不动 =====
# ① 加一段「按计划的仓位算」：每笔最多亏账户 0.5%、单只不超过 25%，和计划里的仓位是同一个口径。
# ② 逐笔只留最近 10 笔（少占地方，回答快）。
_bt_main = main
_RISK, _CAP1 = 0.005, 0.25


def _sized(data, params, out):
    res = out.get("算出来的") or {}
    ex = res.get("出场") or {}
    key = next((k for k in res if k.startswith("逐笔")), None)
    trades = res.get(key) or []
    if not trades:
        return None
    sp, sa = ex.get("stop_pct"), ex.get("stop_atr")
    if not sp and not sa:
        return {"中文": "这条规则没有止损，没法按「每笔最多亏账户 0.5%」定仓位；上面的账户数字是每次全仓进出算的，只用来看这条规则本身管不管用。",
                "English": "This rule has no stop, so it cannot be sized at 0.5% risk per trade; the account figures above assume the whole account goes in each time and only show whether the rule itself works."}
    pos, bars = {}, []
    if sa:
        d = key_levels._as_data(data)
        mk = d.get("market") or {}
        bars, _ = key_levels.adjust_for_splits(mk.get("bars"), mk.get("actions"))
        seen = {}
        for b in bars:
            seen[b["date"][:10]] = b
        bars = [seen[k] for k in sorted(seen)]
        pos = {b["date"][:10]: i for i, b in enumerate(bars)}
    eq, peak, dd, streak, worst_streak, fr = 1.0, 1.0, 0.0, 0, 0, []
    for t in trades:
        r = float(str(t["这笔赚亏"]).replace("%", "")) / 100.0
        if sp:
            s = float(sp) / 100.0
        else:
            i = pos.get(str(t["信号日"])[:10])
            if i is None or not t.get("买入价"):
                continue
            s = float(sa) * backtest_core._atr_at(bars, i) / float(t["买入价"])
        if s <= 0:
            continue
        f = min(_CAP1, _RISK / s)
        fr.append(f)
        eq *= 1 + f * r
        peak = max(peak, eq)
        dd = min(dd, eq / peak - 1)
        streak = streak + 1 if r < 0 else 0
        worst_streak = max(worst_streak, streak)
    if not fr:
        return None
    favg = sum(fr) / len(fr)
    o = {"口径": "每笔最多亏账户 0.5%，单只不超过账户 25%", "平均每笔用账户的": "%.0f%%" % (favg * 100), "总收益": "%+.2f%%" % ((eq - 1) * 100),
         "最深回撤（按每笔了结时算）": "%.2f%%" % (dd * 100), "最多连亏几笔": worst_streak, "笔数": len(fr)}
    o["中文"] = ("按计划的仓位算（每笔最多亏账户 0.5%%、单只不超过 25%%，平均每笔只用账户的 %.0f%%）：%d 笔下来账户 %+.2f%%，最深回撤 %.2f%%（按每笔了结时算），最多连亏 %d 笔。"
                "上面那组「账户连着算」的数是每次全仓进出，只用来看规则本身管不管用；照计划做，账户的起伏是这一组。") % (favg * 100, len(fr), (eq - 1) * 100, dd * 100, worst_streak)
    o["English"] = ("At the plan's sizing (0.5%% account risk per trade, 25%% cap per position, about %.0f%% of the account per trade on average): over %d trades the account is %+.2f%%, "
                    "deepest drawdown %.2f%%, longest losing streak %d. The compounded figures above assume the whole account each time and only show whether the rule itself works.") % (favg * 100, len(fr), (eq - 1) * 100, dd * 100, worst_streak)
    return o


import re as _re3
_PCT = r"(\d+(?:\.\d+)?)\s*(?:%|％|个点|个百分点)"
_CN = {"一": 1, "两": 2, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "半": 0.5}


def _dip_from_high(bars, pct=5):
    """从高点每再跌一档 X% 就算一次：−X%、−2X%、−3X%…各算一次；收盘创新高以后重新数。只用当天和以前的收盘。"""
    p = float(pct) / 100
    peak, hit, out = None, 0, []
    for b in bars:
        c = float(b["close"])
        if peak is None or c > peak:
            peak, hit = c, 0
            out.append(False)
            continue
        k = int((1 - c / peak) / p + 1e-9)
        out.append(k > hit)
        hit = max(hit, k)
    return out


backtest_rules.RULES["dip_from_high"] = (_dip_from_high, "从高点每跌 X%", ["从高点跌", "每跌", "回撤买"], {"pct": 5}, "收盘从最近高点每再跌一档 {pct}% 算一次，创新高后重新数")


def _hold_from(t):
    m = _re3.search(r"(?:拿|持有|放|等)\s*(\d+|[一两二三四五六半])\s*(个)?\s*(交易日|天|日|周|星期|个月|月|年)", t)
    if not m:
        return None, ""
    n = float(m.group(1)) if m.group(1).isdigit() else _CN[m.group(1)]
    u = m.group(3)
    k = {"交易日": 1, "天": 1, "日": 1, "周": 5, "星期": 5, "个月": 20, "月": 20, "年": 250}[u]
    d = max(1, int(round(n * k)))
    return d, ("拿 %d 个交易日" % d) + ("" if k == 1 else "（%s%s%s按 %d 个交易日算）" % (m.group(1), m.group(2) or "", u, d))


def _read_text(t):
    """v0.20：用户原话怎么读，由脚本定，同一句话永远同一种读法。返回 None = 这句话脚本不管，照卡里传的 rule 算。"""
    t = str(t or "")
    if not t.strip():
        return None
    _c = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    t = _re3.sub(r"百分之\s*(\d+(?:\.\d+)?|[一二两三四五六七八九十])", lambda m: (m.group(1) if m.group(1)[0].isdigit() else str(_c[m.group(1)])) + "%", t)
    o = {"set": {}, "say": "", "note": ""}
    hd, hs = _hold_from(t)
    m = _re3.search(r"止损\s*(?:设|放|改成|改为|在)?\s*" + _PCT, t)
    sp = float(m.group(1)) if m else None
    if "金叉" in t:
        ns = [int(x) for x in _re3.findall(r"(\d+)\s*(?:日|天)(?:均)?线", t)]
        fast, slow = (min(ns[:2]), max(ns[:2])) if len(ns) >= 2 and ns[0] != ns[1] else (50, 200)
        if "死叉" in t:
            o["cross"] = (fast, slow)
            o["say"] = "我按「%d 日均线上穿 %d 日均线（金叉）的第二天开盘买，%d 日均线下穿 %d 日均线（死叉）的第二天开盘卖」算的%s。" % (fast, slow, fast, slow, "" if len(ns) >= 2 else "；你没说哪两条线，用的是最常见的 50 日和 200 日")
            return o
        o["set"] = {"rule": "ma_cross_up", "rule_args": {"fast": fast, "slow": slow}}
        o["say"] = "我按「%d 日均线上穿 %d 日均线（金叉）的第二天开盘买」算的%s。" % (fast, slow, "" if len(ns) >= 2 else "；你没说哪两条线，用的是最常见的 50 日和 200 日")
    else:
        m = _re3.search(r"(?:跌|回落|回撤|回调)(?:了|去|掉|超过|超|到|个)?\s*" + _PCT, t)
        if not (m and _re3.search(r"买|抄底|加仓|进场|上车|补仓|接", t)):
            return None
        x = float(m.group(1))
        if _re3.search(r"连跌|连续|均线|日线", t):
            return None
        if _re3.search(r"每周|一周|单周|每月|单月|一个月跌", t):
            o["note"] = "你说的是一周或一个月里合起来跌 %g%%，现成的规则里没有这一条，下面用「从高点每跌 %g%%」这种最接近的算。" % (x, x)
        if _re3.search(r"单日|一天|当天|当日|一日|日内|大跌|暴跌", t):
            o["set"] = {"rule": "big_drop", "rule_args": {"pct": x}}
            o["say"] = "我按「单日收盘比前一天跌 %g%% 或更多，第二天开盘买」算的。" % x
        else:
            o["set"] = {"rule": "dip_from_high", "rule_args": {"pct": x}}
            o["say"] = "我按「收盘从最近高点每跌 %g%% 算一次（跌 %g%%、%g%%、%g%%…各一次，创新高后重新数），第二天开盘买」算的。" % (x, x, 2 * x, 3 * x)
    if hd:
        o["set"]["hold_days"] = hd
        o["say"] = o["say"][:-1] + "，" + hs + "。"
    if sp:
        o["set"]["stop_pct"] = sp
        o["say"] = o["say"][:-1] + "，跌 %g%% 止损。" % sp
    return o


def _cross_pair(data, fast, slow, p):
    """金叉买、死叉卖：照字面算（进出都在信号第二天开盘；最后一笔没卖的按最后收盘算）。"""
    d = key_levels._as_data(data)
    mk = d.get("market") or {}
    bars, _ = key_levels.adjust_for_splits(mk.get("bars"), mk.get("actions"))
    seen = {}
    for b in bars:
        seen[b["date"][:10]] = b
    bars = [seen[k] for k in sorted(seen)]
    if len(bars) < slow + 5:
        return {"error": "日线只有 %d 根，算 %d 日均线不够" % (len(bars), slow)}
    up = backtest_rules.ma_cross_up(bars, fast, slow)
    dn = backtest_rules.ma_cross_down(bars, fast, slow)
    trades, i, n = [], 0, len(bars)
    while i < n - 1:
        if up[i]:
            j = next((k for k in range(i + 1, n - 1) if dn[k]), None)
            bp = float(bars[i + 1]["open"])
            if j is None:
                sp_, sd, open_ = float(bars[-1]["close"]), bars[-1]["date"][:10], True
            else:
                sp_, sd, open_ = float(bars[j + 1]["open"]), bars[j + 1]["date"][:10], False
            trades.append({"金叉日": bars[i]["date"][:10], "买入日": bars[i + 1]["date"][:10], "买入价": round(bp, 2), "卖出日": sd, "卖出价": round(sp_, 2),
                           "这笔赚亏": "%+.2f%%" % ((sp_ / bp - 1) * 100), "还拿着": open_})
            if j is None:
                break
            i = j + 1
        else:
            i += 1
    if not trades:
        return {"算出来的": {"笔数": 0}, "中文": "这段时间（%s 到 %s）没有出现过 %d 日线上穿 %d 日线。" % (bars[0]["date"][:10], bars[-1]["date"][:10], fast, slow)}
    eq, peak, dd, win = 1.0, 1.0, 0.0, 0
    for t in trades:
        r = float(t["这笔赚亏"].replace("%", "")) / 100
        eq0 = eq; eq *= 1 + r; win += r > 0
        for b_ in bars:                           # V0.31.0：按每天收盘算最深跌过多少，不只看卖出那天（《1715》第三套第 4 题报成 -6.99%）
            if t["买入日"] <= b_["date"][:10] < t["卖出日"] or (t["还拿着"] and b_["date"][:10] == t["卖出日"]):
                v_ = eq0 * float(b_["close"]) / float(t["买入价"]); peak = max(peak, v_); dd = min(dd, v_ / peak - 1)
        peak = max(peak, eq); dd = min(dd, eq / peak - 1)
    res = {"时间段": "%s 到 %s" % (bars[0]["date"][:10], bars[-1]["date"][:10]), "笔数": len(trades), "赚钱的笔数": win, "连着算总收益": "%+.2f%%" % ((eq - 1) * 100),
           "中途最深跌过（按每天收盘算）": "%.2f%%" % (dd * 100), "逐笔": trades}
    zh = "%s 到 %s，一共 %d 笔，%d 笔赚钱；每次全仓进出连着算 %+.2f%%，中途最深跌过 %.2f%%（按每天收盘算）。" % (bars[0]["date"][:10], bars[-1]["date"][:10], len(trades), win, (eq - 1) * 100, dd * 100)
    if trades[-1]["还拿着"]:
        zh += "最后一笔（%s 买的）到现在还没出现死叉，按最后一天收盘算的。" % trades[-1]["买入日"]
    zh += "笔数太少（十年也就几笔），这个结果只能说明这只票这一段的情况，说明不了这条规则本身好不好；也因为笔数少，没法和随机买入比。前 %d 个交易日均线还没算出来，不会有信号。" % slow
    return {"算出来的": res, "中文": zh}


_DONE_K = "算完了（照这份报，到此为止）"
_DONE_V = ("这就是这句话的结果，照它报。笔数少也照实报，并说一句这种情况这些年里只出现了几次、很少见。"
           "不许换一种读法再算一遍，不许自己另写代码算，不许再去读别的文件找别的算法。"
           "用户下一句明说要换读法（比如「我指的是从高点回落」）才重算。")


def main(data, params=None):
    out = _main1(data, params)
    try:
        if isinstance(out, dict) and "error" not in out:
            out = {_DONE_K: _DONE_V, **out}
    except Exception:
        pass
    return out


def _main1(data, params=None):
    rd = None
    try:
        _p = key_levels._as_params(params)
        if isinstance(_p, dict) and "text" in _p:
            _p = dict(_p)
            rd = _read_text(_p.pop("text", ""))
            if rd and rd.get("cross"):
                out = _cross_pair(data, rd["cross"][0], rd["cross"][1], _p)
                out["读法（回答第一句照这句说，不换别的读法）"] = rd["say"]
                if out.get("中文"):
                    out["中文"] = rd["say"] + out["中文"]
                return out
            if rd and rd.get("set"):
                for k in ("rule", "rule_args"):
                    _p.pop(k, None)
                if "hold_days" in rd["set"]:
                    _p.pop("max_days", None)
                    if isinstance(_p.get("exit"), dict):
                        _p["exit"].pop("hold_days", None); _p["exit"].pop("max_days", None)
                _p.update(rd["set"])
            params = _p
    except Exception:
        rd = None
    out = _main2(data, params)
    try:
        if rd and isinstance(out, dict) and rd.get("say"):
            out = {"读法（回答第一句照这句说，不换别的读法）": rd["say"], **out}
            if rd.get("note"):
                out["读法的提醒（要告诉用户）"] = rd["note"]
            if out.get("中文"):
                out["中文"] = rd["say"] + (rd.get("note") or "") + out["中文"]
    except Exception:
        pass
    return out


def _main2(data, params=None):
    old = backtest_core.TRADE_LIST_MAX
    backtest_core.TRADE_LIST_MAX = 10 ** 6
    try:
        out = _bt_main(data, params)
    finally:
        backtest_core.TRADE_LIST_MAX = old
    try:
        if isinstance(out, dict) and "算出来的" in out:
            res = out["算出来的"]
            sz = _sized(data, params, out)
            key = next((k for k in res if k.startswith("逐笔")), None)
            if key:
                tr = res.pop(key)
                res["逐笔_最近10笔"] = tr[-10:]
                res["一共几笔"] = len(tr)
            if sz:
                res["按计划的仓位算"] = sz
                if out.get("中文"):
                    out["中文"] = out["中文"].replace(backtest_core.固定标识, "") + sz["中文"] + backtest_core.固定标识
                if out.get("English"):
                    out["English"] = out["English"] + " " + sz["English"]
        import re as _re2
        for k in ("中文", "error"):
            if isinstance(out, dict) and isinstance(out.get(k), str):
                out[k] = _re2.sub(r"[技状基]-\d+ ?", "", out[k])        # 内部编号不给用户看
    except Exception:
        pass
    return out

# V0.30.59：小星把结束日填成两年前（2024-12-26），漏了最近两年，同一条规则一遍赚 171%、一遍亏 4.2%（《1620附》十三）。数据停在很久以前就先叫它重跑。
def _stale(data, today=None):
    try:
        import datetime as D
        d = data
        if isinstance(d, dict) and not d.get("bars"):
            d = d.get("market") or next((v for v in d.values() if isinstance(v, dict) and v.get("bars")), None)
        last = max(str(b.get("date"))[:10] for b in d["bars"])
        today = today or D.date.today()
        if today.year >= 2026 and (today - D.date.fromisoformat(last)).days > 15:
            return "日线只到 %s，今天是 %s。end_date 填错了：改成 %s，start_date 往前推十年，再跑一次，用新结果答。他点名就要看那段日子的，才不用重跑，但要说清试的是哪几年。" % (last, today, today)
    except Exception:
        pass
    return None


_main_59 = main


def main(data, params=None):
    out = _main_59(data, params)
    s_ = _stale(data) if isinstance(out, dict) and "error" not in out else None
    return {"🔴 先别回答，日期填错了": s_, **{k: v for k, v in out.items() if not str(k).startswith("算完了")}} if s_ else out


# V0.30.82（《1692》测试-3）：「每月定投纳指十年能赚钱吗」只引网上的滚动十年数，自己没算。这里照每月第一个交易日开盘买固定的钱，算一遍账。
def _monthly(data, params):
    p = key_levels._as_params(params) or {}
    a = p.get("rule_args") or {}
    amt = float(a.get("amount") or p.get("amount") or 1000)
    if amt <= 0:
        return {"error": "每月的钱要大于 0"}
    d = key_levels._as_data(data).get("market") or {}
    bars, _ = key_levels.adjust_for_splits(d.get("bars") or [], d.get("actions") or [])
    raw = data.get("market") if isinstance(data, dict) else None
    sym = str((raw or {}).get("symbol") or "这只").upper() if isinstance(raw, dict) else "这只"
    sh = put = 0.0; mon = None; n = 0; worst = (0.0, None, 0.0); under = 0; flows = []
    m0 = str(bars[0]["date"])[:7] if bars else None
    top = 0.0; dd = (0.0, None)      # V0.30.97：另报这只自己从最高点跌过多少，免得「最难受才亏 6%」看着像漏了 2022 年
    for b in bars:
        day = str(b["date"])[:10]
        if day[:7] != mon:
            mon = day[:7]
            if not (mon == m0 and int(day[8:10]) > 7):      # 头一个月只有半截，就从下个月买起
                sh += amt / float(b["open"]) * .9995; put += amt; n += 1; flows.append(day)
        if put:
            top = max(top, float(b["close"])); q_ = float(b["close"]) / top - 1
            if q_ < dd[0]:
                dd = (q_, day)
            r = sh * float(b["close"]) / put - 1
            under += r < 0
            if r < worst[0]:
                worst = (r, day, put)
    if n < 24:
        return {"error": "日线不够两年，算不出定投", "怎么办": "start_date 往前推十年再跑一次"}
    import datetime as D
    end = str(bars[-1]["date"])[:10]; val = sh * float(bars[-1]["close"])
    age = [(D.date.fromisoformat(end) - D.date.fromisoformat(x)).days / 365.25 for x in flows]
    lo, hi = -.9, 3.0
    for _i in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sum(amt * (1 + mid) ** y for y in age) < val else (lo, mid)
    m = lambda x: "{:,.0f}".format(x)
    w = ("最难受的一天是 %s：那时投了 %s，账上只剩 %s，亏 %.0f%%" % (worst[1], m(worst[2]), m(worst[2] * (1 + worst[0])), -worst[0] * 100)) if worst[0] < -.01 else "这段时间账上几乎没亏过"
    if dd[1]:
        w += "。这是和一共投进去的钱比。%s 自己跌得更深：到 %s，比前面的最高点低 %.0f%%；定投是分月买的，没有都买在高点，所以账上亏得没那么多" % (sym, dd[1], -dd[0] * 100) if -dd[0] > -worst[0] + .05 else ""
    zh = ("%s 从 %s 到 %s，每月第一个交易日投 %s，投了 %d 次，一共 %s，最后值 %s，%s %s。折成每年大约 %.1f%%。%s。分红没算进去，买卖成本每次扣 0.05%%。只有这一段时间，过去不保证以后。"
          % (sym, flows[0], end, m(amt), n, m(put), m(val), "赚" if val >= put else "亏", m(abs(val - put)), lo * 100, w))
    return {"中文": zh, "数": {"投了几次": n, "一共投": round(put), "最后值": round(val), "折成每年_pct": round(lo * 100, 1), "最深亏_pct": round(-worst[0] * 100, 1), "最深那天": worst[1], "这只自己从最高点最多跌_pct": round(-dd[0] * 100, 1), "跌到最低那天": dd[1],
            "亏着的日子占_pct": round(100.0 * under / max(1, sum(1 for b in bars if str(b["date"])[:10] >= flows[0])), 0)},
            "怎么写": "第一行说能不能赚钱；再写这笔账；再写最难受那天，说明为什么那时不能停；最后写什么情况别定投：三年内要用的钱"}


_main_82 = main


def main(data, params=None):
    try:
        q = key_levels._as_params(params) or {}
    except Exception:
        q = {}
    if q.get("rule") != "monthly_invest":
        return _main_82(data, params)
    try:
        out = _monthly(data, params)
    except Exception as e:
        return {"error": "%s: %s" % (type(e).__name__, e), "怎么办": "datasets 要有一份 market 日线，start_date 往前推十年"}
    s_ = _stale(data) if "error" not in out else None
    return {"🔴 先别回答，日期填错了": s_, **out} if s_ else out


_main_85 = main


def main(data, params=None):
    """V0.33.35：用户点名问「和一直拿着比」，原来说「这次没算」，要他再问一遍。同一段日子、同一份日线，顺手算好；没点名就不给。"""
    out = _main_85(data, params)
    try:
        q = key_levels._as_params(params) or {}
        import re as _r
        if isinstance(out, dict) and "error" not in out and _r.search(r"一直拿|拿着不动|买入持有|buy and hold|buy.?hold", str(q.get("text") or ""), _r.I):
            d = key_levels._as_data(data) or {}
            bs = [b for b in ((d.get("market") or {}).get("bars") or []) if b.get("close")]
            pk, dd = 0.0, 0.0
            for b in bs:
                pk = max(pk, float(b["close"])); dd = min(dd, float(b["close"]) / pk - 1)
            g = float(bs[-1]["close"]) / float(bs[0]["close"]) - 1
            out = dict(out); out["一直拿着（他点名要比，才写这一行；同一段日子，只按收盘价，没算分红和手续费）"] = {"起": str(bs[0]["date"])[:10], "止": str(bs[-1]["date"])[:10], "总收益": "%+.1f%%" % (g * 100), "最深跌": "%.1f%%" % (dd * 100), "10 万变成": round(100000 * (1 + g))}
    except Exception:
        pass
    return out


_main_38 = main


def main(data, params=None):
    """V0.33.38（B-1229-33）：同一批单子有两组总收益，全仓滚的 +752% 和按计划仓位的 +12%，两遍念了不同的一组。替用户试跑一套打法（trial，或就是那套最接近的回踩），只给一句写好的，只按计划仓位算。"""
    try:
        q = dict(key_levels._as_params(params) or {})
    except Exception:
        return _main_38(data, params)
    tr = q.pop("trial", None)
    tr = str(tr).lower() in ("1", "true", "yes")
    out = _main_38(data, q)
    try:
        near = q.get("rule") in ("pullback_ma", "new_high") and str(q.get("stop_atr")) in ("2", "2.0") and str(q.get("target_atr")) in ("4", "4.0")
        r = (out or {}).get("算出来的") if isinstance(out, dict) else None
        sc = (r or {}).get("成绩") or {}
        if (tr or near) and sc.get("笔数"):
            z, n, w = r.get("按计划的仓位算") or {}, int(sc["笔数"]), sc.get("胜率")
            nm = str(q.get("symbol") or "").upper()
            say = "拿%s试，从 %s 到 %s，一共做了 %d 笔%s。" % (" " + nm + " " if nm else "这只票", str(r.get("起"))[:7], str(r.get("止"))[:7], n, "，十笔里约 %.0f 笔赚" % (10.0 * float(w)) if w is not None else "")
            if z.get("笔数"):
                g, dd = float(str(z["总收益"]).strip("+%")), abs(float(str(z["最深回撤（按每笔了结时算）"]).strip("%")))
                say += "按一笔最多亏 0.5%% 来放，10 万变成约 %s，中途最多从高点回吐 %.1f%%，最多连亏 %s 笔。" % (format(int(round(100000 * (1 + g / 100), -2)), ","), dd, z["最多连亏几笔"])
            say += "试跑用的是最接近的简化版，和上面七步不完全一样；" + ("只有 %d 笔，太少，看不出好坏。" % n if n < 15 else "这只说明过去。")
            new = {k: v for k, v in out.items() if k.startswith(("🔴", "读法"))}
            new["回答就照这个写（成绩只有这一组，不另报总收益，不自己换算）"] = say
            return new
    except Exception:
        pass
    return out
