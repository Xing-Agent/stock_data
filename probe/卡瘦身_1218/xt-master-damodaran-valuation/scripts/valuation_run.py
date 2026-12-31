# -*- coding: utf-8 -*-
"""估值一次跑完（打包版，2026-12-22）。源文件在 probe/卡瘦身_1218/共用脚本_1222/，别直接改这个。"""
import sys as _sys, types as _types

def _装(名字, 代码):
    m = _types.ModuleType(名字); m.__file__ = 名字 + ".py"; _sys.modules[名字] = m
    exec(compile(代码, 名字 + ".py", "exec"), m.__dict__); return m

calc_valuation = _装('calc_valuation', '# -*- coding: utf-8 -*-\n"""估值算术成品 = calc_valuation（跑批-1）+ key_levels 取数小函数。\n\n⚠ 这是打包脚本 probe/算法脚本_1214/打成单文件.py 生成的成品，不要手改；要改就改原文件，再重跑打包脚本。\n自己一个文件就能跑：不用 key_levels.py，也不用别的文件。入口：main(data, params)，和原文件一样。\n里面装了：key_levels 子集（_BTC_SYMS、_as_data、_as_params、_as_set、_clean、_from_tool_result、_rows、adjust_for_splits）、calc_valuation\n原文件指纹（sha256 前 12 位）：skills_v2/xt-ta-master/scripts/key_levels.py e7597223b6e3；probe/算法脚本_1214/calc_valuation.py 027d5d47b93a\n"""\nimport types as _types\n\n\ndef _装(名字, 代码, **注入):\n    m = _types.ModuleType(名字)\n    m.__dict__.update(注入)\n    m.__file__ = __file__\n    exec(compile(代码, "成品/" + 名字, "exec"), m.__dict__)\n    return m\n\n\n# ---- key_levels 子集：_BTC_SYMS、_as_data、_as_params、_as_set、_clean、_from_tool_result、_rows、adjust_for_splits\nkey_levels = _装("key_levels", \'"""从 skills_v2/xt-ta-master/scripts/key_levels.py 原样抄出来的几个取数小函数（打包脚本自动抄，不改写）。"""\\nimport hashlib\\nimport json\\n\\n\\ndef _clean(bars):\\n    """平台给的每根 K 线字段名可能不一样（date / datetime / timestamp / time / t），统一成 date；缺价格的丢掉。"""\\n    out = []\\n    for b in bars or []:\\n        if not isinstance(b, dict):\\n            continue\\n        d = b.get("date") or b.get("datetime") or b.get("timestamp") or b.get("time") or b.get("t")\\n        try:\\n            row = {"date": str(d), "open": float(b["open"]), "high": float(b["high"]), "low": float(b["low"]), "close": float(b["close"]), "volume": float(b.get("volume") or 0)}\\n        except (KeyError, TypeError, ValueError):\\n            continue\\n        if d is not None:\\n            out.append(row)\\n    return out\\n\\n\\ndef adjust_for_splits(bars, actions):\\n    bars = sorted(_clean(bars), key=lambda b: b["date"])\\n    splits = sorted(((str(e.get("effective_date")), float(e["split_coefficient"])) for e in (actions or [])\\n                     if isinstance(e, dict) and e.get("action_type") == "split" and e.get("split_coefficient") and e.get("effective_date")), key=lambda x: x[0])\\n    for day, ratio in splits:\\n        if not ratio or ratio == 1:\\n            continue\\n        for b in bars:\\n            if b["date"][:10] < day[:10]:\\n                for k in ("open", "high", "low", "close"):\\n                    b[k] = float(b[k]) / ratio\\n                if b.get("volume") is not None:\\n                    b["volume"] = float(b["volume"]) * ratio\\n    for b in bars:\\n        for k in ("open", "high", "low", "close"):\\n            b[k] = float(b[k])\\n        b["volume"] = float(b.get("volume") or 0)\\n    return bars, [{"date": d, "ratio": r} for d, r in splits]\\n\\n\\ndef _as_params(params):\\n    """params 可能是 dict、JSON 字符串、或者一串小 dict：都收成一个 dict。"""\\n    if isinstance(params, str):\\n        try:\\n            params = json.loads(params)\\n        except Exception:\\n            return {}\\n    if isinstance(params, (list, tuple)):\\n        out = {}\\n        for x in params:\\n            if isinstance(x, dict):\\n                out.update(x)\\n        return out\\n    return params if isinstance(params, dict) else {}\\n\\n\\ndef _as_set(x):\\n    """一份数据集可能是 {"bars": [...]}，也可能直接是一串 K 线，或者换了名字的键：都收成 {"bars": [...], "actions": [...]}。"""\\n    if isinstance(x, (list, tuple)):\\n        return {"bars": list(x)}\\n    if isinstance(x, dict):\\n        if x.get("bars"):\\n            return x\\n        for k in ("data", "rows", "candles", "items", "prices", "results"):\\n            if isinstance(x.get(k), (list, tuple)) and x.get(k):\\n                y = dict(x); y["bars"] = list(x[k]); return y\\n        return x\\n    return {}\\n\\n\\n_BTC_SYMS = {"IBIT", "BTC", "BTCUSD", "BTCUSDT", "BTC-USD"}\\n\\n\\ndef _rows(x):\\n    """{"data": [...]} 或直接一串 K 线 → 一串 K 线。"""\\n    if isinstance(x, dict):\\n        for k in ("data", "bars", "rows", "items"):\\n            if isinstance(x.get(k), (list, tuple)):\\n                return list(x[k])\\n        return []\\n    return list(x) if isinstance(x, (list, tuple)) else []\\n\\n\\ndef _from_tool_result(v):\\n    """平台「引用前面查好的行情」（tool_result_refs）给的形状：\\n    {"status": ..., "results": [{"request_id": ..., "symbol": ..., "daily_bars": {"data": [...]}},\\n                                {"request_id": ..., "intraday_bars": {"data": [...]}}], "summary": {...}}\\n    挑出日线和盘中线；找不到就返回 None。"""\\n    if not isinstance(v, dict):\\n        return None\\n    items = v.get("results") if isinstance(v.get("results"), (list, tuple)) else [v]\\n    daily, intra, actions, btc = [], [], [], []\\n    syms = {str(it.get("symbol") or "").upper() for it in items if isinstance(it, dict) and _rows(it.get("daily_bars"))}\\n    split_btc = len(syms) > 1 and bool(syms & _BTC_SYMS)   # 同一份里既有别的票又有比特币：比特币只当参考\\n    for it in items:\\n        if not isinstance(it, dict):\\n            continue\\n        d, i = _rows(it.get("daily_bars")), _rows(it.get("intraday_bars"))\\n        if split_btc and str(it.get("symbol") or "").upper() in _BTC_SYMS:\\n            if d and len(d) > len(btc):\\n                btc = d\\n            continue\\n        if d and len(d) > len(daily):\\n            daily = d\\n        if i and len(i) > len(intra):\\n            intra = i\\n        if isinstance(it.get("actions"), (list, tuple)):\\n            actions = list(it["actions"])\\n    if not daily and not intra:\\n        return None\\n    main_syms = [str(it.get("symbol") or "").upper() for it in items if isinstance(it, dict) and _rows(it.get("daily_bars"))\\n                 and not (split_btc and str(it.get("symbol") or "").upper() in _BTC_SYMS)]\\n    return {"market": {"bars": daily, "actions": actions, "symbol": main_syms[0] if main_syms else ""}, "intraday": {"bars": intra}, "btc": {"bars": btc}}\\n\\n\\ndef _as_data(data):\\n    """data 可能是 {"market": ...}，也可能是 [{"key": "market", ...}, ...]，或者直接是一串日线。"""\\n    if isinstance(data, str):\\n        try:\\n            data = json.loads(data)\\n        except Exception:\\n            return {}\\n    if isinstance(data, (list, tuple)):\\n        if data and all(isinstance(x, dict) and ("key" in x or "name" in x) for x in data):\\n            return {str(x.get("key") or x.get("name")): _as_set(x) for x in data}\\n        return {"market": _as_set(data)}\\n    if isinstance(data, dict):\\n        if "market" not in data and data.get("bars"):\\n            return {"market": _as_set(data)}\\n        out = {}\\n        for k, v in data.items():\\n            tr = _from_tool_result(v)\\n            if tr:   # 引用前面查好的行情：一份结果里可能同时带日线和盘中线\\n                out["_from_refs"] = True\\n                if tr["market"]["bars"] and not (out.get("market") or {}).get("bars"):\\n                    out["market"] = tr["market"]\\n                if tr["intraday"]["bars"] and not (out.get("intraday") or {}).get("bars"):\\n                    out["intraday"] = tr["intraday"]\\n                if tr["btc"]["bars"] and not (out.get("btc") or {}).get("bars"):\\n                    out["btc"] = tr["btc"]\\n            else:\\n                st = _as_set(v)\\n                if st.get("bars") or k not in out:\\n                    out[k] = st\\n        return out\\n    return {}\\n\')\nK = key_levels\n\n# ---- calc_valuation（原文件 probe/算法脚本_1214/calc_valuation.py）\ncalc_valuation = _装("calc_valuation", \'# -*- coding: utf-8 -*-\\n"""《1073》估值的算术（跑批-1 · 2026-12-14）。写死的计算器：模型只传参数，不自己现写代码算。\\n\\n为什么有这个文件：Honeywell 分拆那道题连着几轮估值区间给不稳——模型每次自己现算，假设和算法每次不一样。\\n同样的输入，跑多少遍都是同一个结果：不用随机数，不用当前时间；「今天」取数据里最后一根 K 线的日期（没给 K 线就用 as_of，都没有就不写日期）。\\n\\n用法：main(data, params)\\n  data：可以不给。给了日线（{"market": {"bars": [...]}}，或引用前面查好的行情）就用最后一根收盘价当现价。\\n  params：\\n    tool        必填，四样之一（中文名也行）：\\n                  ratios     估值指标：市盈率、市销率、市净率、企业价值倍数、PEG、自由现金流收益率、股息率——由价格和财务数算出来\\n                  multiples  倍数法：某个财务数 × 同行倍数的低、中、高三档 → 每股值多少\\n                  sotp       分拆 / 分部估值：每一块各自按倍数算，再加总，减掉债务 → 每股值多少\\n                  dcf        简化的现金流折现：三档增长率 × 三档折现率的表，给基准值和区间，再反算「现价押了多少增长」\\n    —— 财务数全部由调用方传进来，脚本不取数。缺哪个照实说缺、用什么代替。\\n    price       现价（每股，美元）。不传就用日线最后一根收盘价。\\n    shares      总股数（用摊薄后的）。shares_unit：股（默认）/ 千股 / 百万股 / 亿股。\\n    unit        下面金额的单位：美元（默认）/ 千美元 / 百万美元 / 亿美元。每股的数（eps、dps）永远是美元。\\n    revenue、net_income、ebitda、ebit、book_value（股东权益）、fcf（自由现金流 = 经营现金流 − 资本开支）、\\n    operating_cf、capex、debt（有息负债合计）、cash（现金和短期投资）、net_debt（直接给净债务也行）、eps、dps（每股股息）\\n    growth_pct  增长率，单位是 %（10 = 10%）。PEG 用它；现金流折现用它当前 5 年的增长。\\n    as_of       只用这一天及以前的日线。\\n\\n  倍数法（multiples）另外要：\\n    metric      用哪个数：revenue / net_income / eps / ebitda / ebit / fcf / book_value\\n    low、mid、high  同行倍数三档；或者 peers = [数, 数, ...] 或 [{"name": "XX", "multiple": 数}, ...]\\n                → 同行 ≥ 4 家：低 = 第 25 百分位、中 = 中位数、高 = 第 75 百分位；不到 4 家：低 = 最小、中 = 中位数、高 = 最大。\\n  分拆（sotp）另外要：\\n    segments = [{"name": "航空", "metric": "ebitda", "value": 数, "low": 倍, "mid": 倍, "high": 倍（或 peers）, "net_debt": 这一块带走的净债务（可不给）}, ...]\\n    corporate_cost（总部每年的成本，可不给）、corporate_multiple（总部成本按几倍扣，默认用各块中档倍数的平均）\\n    parent_net_debt（留在总部、没分到各块的净债务；不给就用 net_debt 或 debt − cash，减去各块已经带走的）\\n  现金流折现（dcf）另外可传：\\n    fcf 或者 revenue + fcf_margin_pct；fcf_type：FCFF（默认，企业自由现金流，要减净债务）/ FCFE（股东自由现金流，不减）\\n    growth_pct（前 5 年）；不传就看 revenue_hist / fcf_hist（从早到晚的年度数），用最近 3 年的年均增长，并夹在 0%~15% 之间；再没有就用 5%（写明）\\n    discount_pct（默认 9：美股大公司常用 8%~10%，没按这家公司单独算资本成本）、terminal_pct（永续增长，默认 2.5）\\n\\n口径（写死，每次输出里交代）：\\n  · 倍数法：EV 类倍数（营收、EBITDA、EBIT 这几样）算出来的是企业价值，要减净债务才是股东的；市盈率、市净率、市现率类算出来的直接是股东的。\\n  · 现金流折现：10 年两段——前 5 年按增长率涨，第 6~10 年每年线性降到永续增长率，第 10 年以后按永续增长算终值；年末折现。\\n    区间的两头各只挪一档：偏保守 = 增长率 −2 个点、折现率 +1 个点；偏乐观 = 增长率 +2 个点、折现率 −1 个点；永续增长率不动。\\n    高的一头超过低的一头两倍，就收窄成增长率 ±1、折现率 ±0.5 再报，并写明。\\n  · 每股 = 股东价值 ÷ 总股数。不编数，不补零。\\n"""\\nimport json, os, sys\\n\\n# 成品：K（key_levels 那几个函数）由同一个文件装好，不再去别处找\\n\\nUNITS = {"美元": 1.0, "usd": 1.0, "千美元": 1e3, "百万美元": 1e6, "million": 1e6, "m": 1e6, "亿美元": 1e8, "十亿美元": 1e9, "billion": 1e9, "b": 1e9}\\nSH_UNITS = {"股": 1.0, "千股": 1e3, "百万股": 1e6, "million": 1e6, "m": 1e6, "亿股": 1e8, "十亿股": 1e9, "billion": 1e9, "b": 1e9}\\nEV_METRICS = {"revenue", "ebitda", "ebit"}\\nNAMES = {"revenue": "营收", "net_income": "净利润", "eps": "每股收益", "ebitda": "EBITDA（还没扣利息、税和折旧时赚的钱）", "ebit": "EBIT（息税前利润）",\\n         "fcf": "自由现金流", "book_value": "股东权益（账面净资产）"}\\nSHORT = {"revenue": "营收", "net_income": "净利润", "eps": "每股收益", "ebitda": "EBITDA", "ebit": "EBIT", "fcf": "自由现金流", "book_value": "账面净资产"}\\nMULT_NAME = {"revenue": "企业价值 ÷ 营收", "ebitda": "企业价值 ÷ EBITDA", "ebit": "企业价值 ÷ EBIT", "net_income": "市盈率", "eps": "市盈率", "fcf": "市值 ÷ 自由现金流", "book_value": "市净率"}\\nTOOLS = {"ratios": ["估值指标", "指标", "市盈率", "pe", "ps", "peg", "ratio"], "multiples": ["倍数法", "倍数", "同行倍数", "可比公司", "multiple", "comps"],\\n         "sotp": ["分拆", "分部", "分部估值", "分拆估值", "sum of the parts", "sum-of-the-parts"], "dcf": ["现金流折现", "折现", "内在价值", "dcf"]}\\n\\n\\n# ---------------------------------------------------------------- 小工具\\ndef r2(x):\\n    return None if x is None else round(float(x), 2)\\n\\n\\ndef _num(p, k):\\n    v = p.get(k)\\n    if v is None or v == "":\\n        return None\\n    try:\\n        v = float(v)\\n    except (TypeError, ValueError):\\n        return None\\n    return v if v == v else None\\n\\n\\ndef _money(x):\\n    """金额（美元）→ 大白话：亿美元 / 万美元 / 美元。"""\\n    if x is None:\\n        return "—"\\n    s = "-" if x < 0 else ""; a = abs(x)\\n    if a >= 1e8:\\n        return "%s%s 亿美元" % (s, "{:,.1f}".format(a / 1e8))\\n    if a >= 1e4:\\n        return "%s%s 万美元" % (s, "{:,.1f}".format(a / 1e4))\\n    return "%s%s 美元" % (s, "{:,.2f}".format(a))\\n\\n\\ndef _ps(x):\\n    return "—" if x is None else ("-$%s" % "{:,.2f}".format(-x) if x < 0 else "${:,.2f}".format(x))\\n\\n\\ndef _pct(x):\\n    return "—" if x is None else "%s%%" % r2(x)\\n\\n\\ndef _med(v):\\n    v = sorted(v); n = len(v)\\n    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2.0\\n\\n\\ndef _q(v, q):\\n    """线性插值分位数（固定算法，和 numpy 默认一样）。"""\\n    v = sorted(v); pos = (len(v) - 1) * q; lo = int(pos); hi = min(lo + 1, len(v) - 1)\\n    return v[lo] + (v[hi] - v[lo]) * (pos - lo)\\n\\n\\ndef _three(d):\\n    """从 low/mid/high 或 peers 取三档倍数。返回 (低, 中, 高, 说明) 或 (None, None, None, 缺什么)。"""\\n    if d.get("peers"):\\n        vals = []; names = []\\n        for x in d["peers"]:\\n            if isinstance(x, dict):\\n                m = _num(x, "multiple")\\n                if m is not None and m > 0:\\n                    vals.append(m); names.append("%s %s 倍" % (x.get("name", "?"), r2(m)))\\n            else:\\n                try:\\n                    m = float(x)\\n                    if m > 0:\\n                        vals.append(m); names.append("%s 倍" % r2(m))\\n                except (TypeError, ValueError):\\n                    pass\\n        if not vals:\\n            return None, None, None, "同行倍数（peers）里没有能用的正数"\\n        if len(vals) >= 4:\\n            return _q(vals, 0.25), _med(vals), _q(vals, 0.75), "同行 %d 家（%s），低 = 第 25 百分位、中 = 中位数、高 = 第 75 百分位" % (len(vals), "、".join(names))\\n        return min(vals), _med(vals), max(vals), "同行 %d 家（%s），低 = 最小、中 = 中位数、高 = 最大（不到 4 家，只能这样取）" % (len(vals), "、".join(names))\\n    lo, mi, hi = _num(d, "low"), _num(d, "mid"), _num(d, "high")\\n    if lo is None and mi is None and hi is None:\\n        return None, None, None, "同行倍数（low / mid / high 或 peers）"\\n    have = [x for x in (lo, mi, hi) if x is not None]\\n    if mi is None:\\n        mi = _med(have)\\n    lo = lo if lo is not None else min(have); hi = hi if hi is not None else max(have)\\n    lo, mi, hi = sorted([lo, mi, hi])\\n    return lo, mi, hi, "你给的三档倍数"\\n\\n\\nclass Fin:\\n    """把传进来的财务数统一成美元、股。"""\\n    def __init__(self, p, price, date):\\n        u = str(p.get("unit") or "美元").strip().lower(); su = str(p.get("shares_unit") or "股").strip().lower()\\n        self.mul = UNITS.get(u) or UNITS.get(str(p.get("unit") or "美元").strip()); self.smul = SH_UNITS.get(su) or SH_UNITS.get(str(p.get("shares_unit") or "股").strip())\\n        self.bad_unit = []\\n        if self.mul is None:\\n            self.bad_unit.append("unit「%s」认不出（只认 美元 / 千美元 / 百万美元 / 亿美元）" % p.get("unit")); self.mul = 1.0\\n        if self.smul is None:\\n            self.bad_unit.append("shares_unit「%s」认不出（只认 股 / 千股 / 百万股 / 亿股）" % p.get("shares_unit")); self.smul = 1.0\\n        self.p = p; self.price = price; self.date = date\\n        g = lambda k: (_num(p, k) * self.mul) if _num(p, k) is not None else None\\n        self.revenue, self.net_income, self.ebitda, self.ebit, self.book, self.fcf = g("revenue"), g("net_income"), g("ebitda"), g("ebit"), g("book_value"), g("fcf")\\n        self.ocf, self.capex, self.debt, self.cash, self.net_debt_in = g("operating_cf"), g("capex"), g("debt"), g("cash"), g("net_debt")\\n        self.shares = _num(p, "shares") * self.smul if _num(p, "shares") is not None else None\\n        self.eps, self.dps, self.growth = _num(p, "eps"), _num(p, "dps"), _num(p, "growth_pct")\\n        self.notes = {}; self.fcf_src = "你给的自由现金流"\\n        if self.fcf is None and self.ocf is not None and self.capex is not None:\\n            self.fcf = self.ocf - abs(self.capex); self.fcf_src = "经营现金流 %s − 资本开支 %s" % (_money(self.ocf), _money(abs(self.capex))); self.notes["fcf"] = "自由现金流用「经营现金流 − 资本开支」算的"\\n        if self.eps is None and self.net_income is not None and self.shares:\\n            self.eps = self.net_income / self.shares; self.notes["eps"] = "每股收益用「净利润 ÷ 总股数」算的"\\n        if self.net_income is None and self.eps is not None and self.shares:\\n            self.net_income = self.eps * self.shares; self.notes["net_income"] = "净利润用「每股收益 × 总股数」算的"\\n\\n    def net_debt(self):\\n        if self.net_debt_in is not None:\\n            return self.net_debt_in, "你给的净债务"\\n        if self.debt is not None and self.cash is not None:\\n            return self.debt - self.cash, "有息负债 − 现金"\\n        if self.debt is not None:\\n            return self.debt, "只给了负债、没给现金，按现金为 0 算（偏保守）"\\n        if self.cash is not None:\\n            return -self.cash, "只给了现金、没给负债，按负债为 0 算（偏乐观）"\\n        return None, None\\n\\n    def mcap(self):\\n        return self.price * self.shares if (self.price and self.shares) else None\\n\\n    def metric(self, m):\\n        return {"revenue": self.revenue, "net_income": self.net_income, "eps": self.eps, "ebitda": self.ebitda, "ebit": self.ebit, "fcf": self.fcf, "book_value": self.book}.get(m)\\n\\n\\ndef _nd_say(nd, how=None):\\n    """净债务的大白话：正的说「减净债务」，负的说「公司有净现金，加回来」。"""\\n    if nd is None:\\n        return ""\\n    if nd < 0:\\n        return "公司有净现金 %s，加回来%s" % (_money(-nd), "（%s）" % how if how else "")\\n    if nd == 0:\\n        return "净债务按 0 算%s" % ("（%s）" % how if how else "")\\n    return "再减净债务 %s%s" % (_money(nd), "（%s）" % how if how else "")\\n\\n\\ndef _too_far(price, mid):\\n    """现价离中档超过 3 倍（高或低）：这个数用来乘倍数不合适。"""\\n    if not price or not mid or mid <= 0:\\n        return ""\\n    if price / mid > 3 or mid / price > 3:\\n        return "现价和这个中档差了 %s 倍，说明用的这个数对这家公司太%s，拿它乘同行倍数不适合，换营收（市销率）试试。" % (r2(max(price / mid, mid / price)), "小" if price > mid else "大")\\n    return ""\\n\\n\\ndef _intro(f):\\n    s = ""\\n    if f.date:\\n        s += "（按 %s 的数）" % f.date\\n    return s\\n\\n\\n# ---------------------------------------------------------------- 1. 估值指标\\ndef v_ratios(f):\\n    mc = f.mcap(); nd, ndw = f.net_debt(); ev = mc + nd if (mc is not None and nd is not None) else None\\n    out = {}; zh = []; miss = []\\n    def put(k, v, z):\\n        if v is not None:\\n            out[k] = r2(v); zh.append(z)\\n    if f.price is None:\\n        miss.append("现价（price，或者给日线）")\\n    if f.shares is None:\\n        miss.append("总股数（shares）")\\n    pe = f.price / f.eps if (f.price and f.eps and f.eps > 0) else None\\n    if f.price and f.eps is not None and f.eps <= 0:\\n        zh.append("每股收益是 %s，亏损时市盈率没有意义，不算" % _ps(f.eps))\\n    put("市盈率", pe, "市盈率 %s 倍（现价 %s ÷ 每股收益 %s）" % (r2(pe), _ps(f.price), _ps(f.eps)) if pe else "")\\n    ps = mc / f.revenue if (mc and f.revenue and f.revenue > 0) else None\\n    put("市销率", ps, "市销率 %s 倍（市值 %s ÷ 营收 %s）" % (r2(ps), _money(mc), _money(f.revenue)) if ps else "")\\n    pb = mc / f.book if (mc and f.book and f.book > 0) else None\\n    if mc and f.book is not None and f.book <= 0:\\n        zh.append("股东权益是负的（%s），市净率没有意义，不算" % _money(f.book))\\n    put("市净率", pb, "市净率 %s 倍（市值 ÷ 股东权益 %s）" % (r2(pb), _money(f.book)) if pb else "")\\n    eve = ev / f.ebitda if (ev and f.ebitda and f.ebitda > 0) else None\\n    put("企业价值倍数（企业价值 ÷ EBITDA）", eve, "企业价值 ÷ EBITDA %s 倍（企业价值 %s = 市值%s）" % (r2(eve), _money(ev), (" + 净债务 %s" % _money(nd)) if nd >= 0 else (" − 净现金 %s" % _money(-nd))) if eve else "")\\n    evs = ev / f.revenue if (ev and f.revenue and f.revenue > 0) else None\\n    put("企业价值 ÷ 营收", evs, "企业价值 ÷ 营收 %s 倍" % r2(evs) if evs else "")\\n    fy = f.fcf / mc * 100 if (mc and f.fcf is not None) else None\\n    put("自由现金流收益率（%）", fy, "自由现金流收益率 %s%%（自由现金流 %s ÷ 市值）" % (r2(fy), _money(f.fcf)) if fy is not None else "")\\n    dy = f.dps / f.price * 100 if (f.price and f.dps is not None) else None\\n    put("股息率（%）", dy, "股息率 %s%%" % r2(dy) if dy is not None else "")\\n    peg = pe / f.growth if (pe and f.growth and f.growth > 0) else None\\n    if pe and (f.growth is None):\\n        miss.append("增长率（growth_pct，算 PEG 用）")\\n    elif pe and f.growth is not None and f.growth <= 0:\\n        zh.append("增长率是 %s%%，不增长时 PEG 没有意义，不算" % r2(f.growth))\\n    put("PEG", peg, "PEG %s（市盈率 ÷ 增长率 %s%%，越低越便宜；基本面卡的 GARP 打法要 0.5~1.5）" % (r2(peg), r2(f.growth)) if peg else "")\\n    if mc:\\n        out["市值"] = r2(mc)\\n    if ev:\\n        out["企业价值"] = r2(ev); out["净债务怎么算的"] = ndw\\n    for k, nm in (("eps", "每股收益或净利润"), ("revenue", "营收"), ("book_value", "股东权益"), ("ebitda", "EBITDA"), ("fcf", "自由现金流")):\\n        if f.metric(k) is None and nm not in miss:\\n            miss.append(nm)\\n    if nd is None and f.ebitda is not None:\\n        miss.append("负债和现金（debt、cash，或 net_debt），算企业价值用")\\n    zh = [z for z in zh if z]\\n    if not zh:\\n        return None, "估值指标一样都算不出来：缺 %s。" % "、".join(miss), miss\\n    text = "估值指标%s：%s。" % (_intro(f), "；".join(zh))\\n    if miss:\\n        text += "没算的：缺 %s。" % "、".join(dict.fromkeys(miss))\\n    out["缺的数"] = list(dict.fromkeys(miss))\\n    return out, text, miss\\n\\n\\n# ---------------------------------------------------------------- 2. 倍数法\\ndef _from_multiple(f, metric, val, lo, mi, hi, nd):\\n    """返回三档的（股东价值, 每股）以及是不是 EV 类。"""\\n    ev_kind = metric in EV_METRICS\\n    if metric == "eps":\\n        vals = [val * m for m in (lo, mi, hi)]\\n        return [(v * f.shares if f.shares else None, v) for v in vals], False\\n    eq = []\\n    for m in (lo, mi, hi):\\n        v = val * m\\n        if ev_kind:\\n            v = v - nd\\n        eq.append((v, v / f.shares if f.shares else None))\\n    return eq, ev_kind\\n\\n\\ndef v_multiples(f):\\n    p = f.p; metric = str(p.get("metric") or "").strip().lower()\\n    alias = {"营收": "revenue", "收入": "revenue", "sales": "revenue", "净利润": "net_income", "利润": "net_income", "每股收益": "eps", "ebitda": "ebitda", "ebit": "ebit",\\n             "自由现金流": "fcf", "净资产": "book_value", "股东权益": "book_value", "pe": "net_income", "市盈率": "net_income", "ps": "revenue", "市销率": "revenue", "pb": "book_value", "市净率": "book_value"}\\n    metric = alias.get(metric, metric)\\n    if metric not in NAMES:\\n        return None, "倍数法要说清用哪个数乘倍数（metric）：营收、净利润、每股收益、EBITDA、EBIT、自由现金流、股东权益 选一个。", ["metric"]\\n    val = _num(p, "metric_value")\\n    val = val * (1 if metric == "eps" else f.mul) if val is not None else f.metric(metric)\\n    if val is None:\\n        return None, "倍数法要用%s，但没传这个数（%s）。" % (NAMES[metric], metric), [metric]\\n    if val <= 0:\\n        return None, "%s是 %s，不是正数，乘倍数没有意义。换一个数（比如亏损的公司用营收 × 市销率）。" % (SHORT[metric], _money(val) if metric != "eps" else _ps(val)), [metric]\\n    lo, mi, hi, how = _three(p)\\n    if lo is None:\\n        return None, "倍数法缺%s。" % how, ["low/mid/high 或 peers"]\\n    nd, ndw = f.net_debt(); miss = []\\n    if metric in EV_METRICS and nd is None:\\n        nd = 0.0; ndw = "没给负债和现金，按净债务为 0 算（写明：这样算出来的是企业价值，不完全是股东的）"; miss.append("负债和现金")\\n    if not f.shares and metric != "eps":\\n        miss.append("总股数（算每股用）")\\n    eq, ev_kind = _from_multiple(f, metric, val, lo, mi, hi, nd or 0.0)\\n    rows = [{"档": t, "倍数": r2(m), "股东价值": r2(e), "每股": r2(s)} for t, m, (e, s) in zip(("低", "中", "高"), (lo, mi, hi), eq)]\\n    out = {"用的数": SHORT[metric], "这个数是": r2(val), "倍数是": MULT_NAME[metric], "倍数怎么取的": how, "三档": rows}\\n    if ev_kind:\\n        out["净债务"] = r2(nd); out["净债务怎么算的"] = ndw\\n    per = [s for _, s in eq]\\n    text = "倍数法%s：%s %s × %s（%s）三档 %s / %s / %s 倍" % (_intro(f), SHORT[metric], _money(val) if metric != "eps" else _ps(val), MULT_NAME[metric], how, r2(lo), r2(mi), r2(hi))\\n    if ev_kind:\\n        text += "，算出来是企业价值，%s，才是股东的" % _nd_say(nd, ndw)\\n    if per[1] is not None:\\n        text += "。每股大约 %s（中档），区间 %s 到 %s" % (_ps(per[1]), _ps(per[0]), _ps(per[2]))\\n        if f.price:\\n            d = (f.price / per[1] - 1) * 100; out["现价比中档"] = "%s%%" % r2(d)\\n            text += "；现价 %s，比中档%s %s%%。%s" % (_ps(f.price), "高" if d > 0 else "低", r2(abs(d)), _too_far(f.price, per[1]))\\n    else:\\n        text += "。股东价值大约 %s（中档），区间 %s 到 %s" % (_money(eq[1][0]), _money(eq[0][0]), _money(eq[2][0]))\\n    text = text.rstrip("。") + "。这是「按这组同行倍数」算出来的区间，倍数换了区间就跟着变，不是目标价。"\\n    if miss:\\n        text += "缺 %s。" % "、".join(miss)\\n    out["缺的数"] = miss\\n    return out, text, miss\\n\\n\\n# ---------------------------------------------------------------- 3. 分拆 / 分部\\ndef v_sotp(f):\\n    p = f.p; segs = p.get("segments") or []\\n    if not isinstance(segs, list) or not segs:\\n        return None, "分拆估值要传 segments：每一块的名字、用哪个数（营收 / EBITDA / 净利润……）、这个数是多少、同行倍数三档。", ["segments"]\\n    rows = []; tot = [0.0, 0.0, 0.0]; miss = []; seg_nd = 0.0; texts = []; mids = []\\n    for s in segs:\\n        nm = str(s.get("name") or "第 %d 块" % (len(rows) + 1)); m = str(s.get("metric") or "").strip().lower()\\n        m = {"营收": "revenue", "收入": "revenue", "净利润": "net_income", "利润": "net_income", "自由现金流": "fcf"}.get(m, m)\\n        val = _num(s, "value")\\n        if m not in NAMES or m == "eps" or val is None:\\n            miss.append("「%s」的 metric 或 value" % nm); continue\\n        val *= f.mul; lo, mi, hi, how = _three(s)\\n        if lo is None:\\n            miss.append("「%s」的同行倍数" % nm); continue\\n        if val <= 0:\\n            miss.append("「%s」的%s是负的，不能乘倍数（换营收试）" % (nm, SHORT[m])); continue\\n        ev_kind = m in EV_METRICS; snd = _num(s, "net_debt")\\n        snd = snd * f.mul if snd is not None else 0.0; seg_nd += snd\\n        vals = [val * x - (snd if ev_kind else 0.0) for x in (lo, mi, hi)]\\n        for k in range(3):\\n            tot[k] += vals[k]\\n        mids.append(mi)\\n        rows.append({"哪一块": nm, "用的数": SHORT[m], "这个数是": r2(val), "倍数": "%s / %s / %s（%s）" % (r2(lo), r2(mi), r2(hi), MULT_NAME[m]), "倍数怎么取的": how,\\n                     "这一块带走的净债务": r2(snd) if snd else 0, "值（低 / 中 / 高）": [r2(v) for v in vals], "算的是": "企业价值减掉自己带走的债" if ev_kind else "股东价值"})\\n        texts.append("%s：%s %s × %s~%s 倍 = %s 到 %s（中档 %s）" % (nm, SHORT[m], _money(val), r2(lo), r2(hi), _money(vals[0]), _money(vals[2]), _money(vals[1])))\\n    if not rows:\\n        return None, "分拆估值一块都算不了：缺 %s。" % "、".join(miss), miss\\n    # 总部成本\\n    cc = _num(p, "corporate_cost"); cm = _num(p, "corporate_multiple")\\n    if cc is not None:\\n        cc *= f.mul; cm = cm if cm is not None else sum(mids) / len(mids); ded = abs(cc) * cm\\n        tot = [t - ded for t in tot]; cc_txt = "总部每年成本 %s × %s 倍 = 扣 %s" % (_money(abs(cc)), r2(cm), _money(ded))\\n    else:\\n        cc_txt = "没给总部成本，没扣（真分拆以后各家要自己养总部，这一块会让价值偏高一点）"\\n    # 总部留下的净债务\\n    pnd = _num(p, "parent_net_debt")\\n    if pnd is not None:\\n        pnd *= f.mul; pnd_w = "你给的留在总部的净债务"\\n    else:\\n        nd, ndw = f.net_debt()\\n        if nd is None:\\n            pnd = 0.0; pnd_w = "没给负债和现金，按 0 算（写明：结果偏高）"; miss.append("负债和现金（或 parent_net_debt）")\\n        else:\\n            pnd = nd - seg_nd; pnd_w = ("公司净债务（%s）减掉各块已经带走的 %s" % (ndw, _money(seg_nd))) if seg_nd else "各块没单独带走债务，公司净债务（%s）全算在总部" % ndw\\n    disc = _num(p, "holding_discount_pct") or 0.0\\n    eq = [(t - pnd) * (1 - disc / 100.0) for t in tot]\\n    per = [e / f.shares if f.shares else None for e in eq]\\n    out = {"每一块": rows, "总部成本": cc_txt, "留在总部的净债务": r2(pnd), "净债务怎么算的": pnd_w, "打的折扣": "%s%%" % r2(disc),\\n           "加总后的股东价值（低 / 中 / 高）": [r2(e) for e in eq], "每股（低 / 中 / 高）": [r2(x) for x in per]}\\n    text = "分拆估值%s：每一块各自按同行倍数算再加总。%s。%s；留在总部的那部分：%s%s。合起来股东价值 %s（中档），区间 %s 到 %s" % (\\n        _intro(f), "；".join(texts), cc_txt, _nd_say(pnd, pnd_w), "，再打 %s%% 的折扣" % r2(disc) if disc else "", _money(eq[1]), _money(eq[0]), _money(eq[2]))\\n    if per[1] is not None:\\n        text += "，每股 %s（%s 到 %s）" % (_ps(per[1]), _ps(per[0]), _ps(per[2]))\\n        if f.price:\\n            d = (f.price / per[1] - 1) * 100; out["现价比中档"] = "%s%%" % r2(d)\\n            text += "；现价 %s，比中档%s %s%%。%s" % (_ps(f.price), "高" if d > 0 else "低", r2(abs(d)), _too_far(f.price, per[1]))\\n    else:\\n        miss.append("总股数（算每股用）")\\n    text = text.rstrip("。") + "。每一块的倍数换了，区间就跟着变；这是「按这组同行倍数」算出来的，不是目标价。"\\n    if miss:\\n        text += "缺 %s。" % "、".join(dict.fromkeys(miss))\\n    out["缺的数"] = list(dict.fromkeys(miss))\\n    return out, text, miss\\n\\n\\n# ---------------------------------------------------------------- 4. 简化现金流折现\\ndef _dcf_value(fcf0, g, r, gt, years=10, hi_years=5):\\n    """10 年两段：前 hi_years 年按 g，之后线性降到 gt；年末折现；第 10 年后按 gt 算终值。g、r、gt 都是小数。"""\\n    pv = 0.0; cf = fcf0\\n    for t in range(1, years + 1):\\n        gr = g if t <= hi_years else g + (gt - g) * (t - hi_years) / float(years - hi_years)\\n        cf = cf * (1 + gr); pv += cf / (1 + r) ** t\\n    tv = cf * (1 + gt) / (r - gt)\\n    return pv + tv / (1 + r) ** years, tv / (1 + r) ** years\\n\\n\\ndef v_dcf(f):\\n    p = f.p; miss = []; notes = []\\n    fcf = f.fcf; src = f.fcf_src\\n    if fcf is None and f.revenue is not None and _num(p, "fcf_margin_pct") is not None:\\n        fcf = f.revenue * _num(p, "fcf_margin_pct") / 100.0; src = "营收 %s × 自由现金流率 %s%%" % (_money(f.revenue), r2(_num(p, "fcf_margin_pct")))\\n    if fcf is None:\\n        return None, "现金流折现缺起点：要传最近一年的自由现金流（fcf，或者经营现金流 operating_cf 和资本开支 capex），或者营收加自由现金流率（fcf_margin_pct）。", ["fcf"]\\n    if fcf <= 0:\\n        return None, "最近一年自由现金流是 %s，不是正的，拿它往后滚没有意义。这种公司改用倍数法（比如营收 × 同行市销率），或者先估几年后正常的现金流再折现。" % _money(fcf), ["正的自由现金流"]\\n    # 增长率\\n    g = f.growth; gsrc = "你给的"\\n    if g is None:\\n        hist = p.get("revenue_hist") or p.get("fcf_hist"); hname = "营收" if p.get("revenue_hist") else "自由现金流"\\n        try:\\n            hist = [float(x) for x in (hist or [])]\\n        except (TypeError, ValueError):\\n            hist = []\\n        if len(hist) >= 2 and hist[-1] > 0 and hist[max(0, len(hist) - 4)] > 0:\\n            a = hist[max(0, len(hist) - 4)]; n = len(hist) - 1 - max(0, len(hist) - 4); raw = ((hist[-1] / a) ** (1.0 / n) - 1) * 100\\n            g = min(15.0, max(0.0, raw)); gsrc = "过去 %d 年%s每年平均%s %s%%%s" % (n, hname, "涨" if raw >= 0 else "跌", r2(abs(raw)), "，按规矩夹到 0%%~15%% 之间，取 %s%%" % r2(g) if g != raw else "，直接用")\\n        else:\\n            g = 5.0; gsrc = "没给增长率，也没给过去几年的数，先按 5% 算（这是占位，不是这家公司的数，你有自己的判断就传 growth_pct）"; miss.append("增长率（growth_pct）")\\n    r = _num(p, "discount_pct"); rsrc = "你给的"\\n    if r is None:\\n        r = 9.0; rsrc = "默认值：美股大公司常用 8%~10%，取中间；没按这家公司单独算资本成本，你有自己的数可以换"\\n    gt = _num(p, "terminal_pct"); gtsrc = "你给的"\\n    if gt is None:\\n        gt = 2.5; gtsrc = "默认值，大致是长期经济增速"\\n    if r - 1 <= gt + 0.5:\\n        return None, "折现率 %s%% 太接近永续增长率 %s%%（要至少高出 1.5 个点），终值会算爆。把折现率调高或永续增长率调低再算。" % (r2(r), r2(gt)), ["discount_pct / terminal_pct"]\\n    ftype = str(p.get("fcf_type") or "FCFF").upper()\\n    nd, ndw = f.net_debt()\\n    if ftype == "FCFF":\\n        if nd is None:\\n            nd = 0.0; ndw = "没给负债和现金，按 0 算（写明：算出来的是企业价值，不完全是股东的）"; miss.append("负债和现金")\\n    else:\\n        nd = 0.0; ndw = "用的是股东自由现金流，不用再减债"\\n    if not f.shares:\\n        miss.append("总股数（算每股用）")\\n\\n    def per(gg, rr):\\n        v, tvpv = _dcf_value(fcf, gg / 100.0, rr / 100.0, gt / 100.0); eq = v - nd\\n        return eq, (eq / f.shares if f.shares else None), tvpv / v if v else None\\n    gs = [g - 2, g, g + 2]; rs = [r + 1, r, r - 1]\\n    table = []\\n    for gg in gs:\\n        row = {"前 5 年增长": "%s%%" % r2(gg)}\\n        for rr in rs:\\n            eq, ps_, _ = per(gg, rr); row["折现率 %s%%" % r2(rr)] = r2(ps_) if ps_ is not None else r2(eq)\\n        table.append(row)\\n    base_eq, base_ps, tvshare = per(g, r)\\n    lo_eq, lo_ps, _ = per(g - 2, r + 1); hi_eq, hi_ps, _ = per(g + 2, r - 1); narrowed = False\\n    if lo_eq > 0 and hi_eq > 2 * lo_eq:\\n        lo_eq, lo_ps, _ = per(g - 1, r + 0.5); hi_eq, hi_ps, _ = per(g + 1, r - 0.5); narrowed = True\\n    unit = "每股" if f.shares else "股东价值"\\n    show = (lambda x: _ps(x)) if f.shares else (lambda x: _money(x))\\n    b, lo_, hi_ = (base_ps, lo_ps, hi_ps) if f.shares else (base_eq, lo_eq, hi_eq)\\n    out = {"起点自由现金流": r2(fcf), "起点怎么来的": src, "前 5 年增长率（%）": r2(g), "增长率怎么取的": gsrc, "折现率（%）": r2(r), "折现率怎么取的": rsrc,\\n           "永续增长率（%）": r2(gt), "永续增长率怎么取的": gtsrc, "自由现金流口径": ftype, "净债务": r2(nd), "净债务怎么算的": ndw,\\n           "基准值（%s）" % unit: r2(b), "区间（%s）" % unit: [r2(lo_), r2(hi_)], "区间收窄过": narrowed, "终值占基准的比例（%）": r2(tvshare * 100) if tvshare else None,\\n           "三档增长 × 三档折现（%s）" % unit: table}\\n    text = "现金流折现%s：基准值%s %s（前 5 年每年增长 %s%%、折现率 %s%%、永续增长 %s%%）。" % (_intro(f), unit, show(b), r2(g), r2(r), r2(gt))\\n    if narrowed:\\n        text += "区间 %s 到 %s（两头原本按增长 ±2 个点、折现率 ±1 个点算，高的一头超过低的两倍，收窄成增长 ±1、折现率 ±0.5：偏保守 = 增长 %s%%、折现 %s%%；偏乐观 = 增长 %s%%、折现 %s%%）。" % (\\n            show(lo_), show(hi_), r2(g - 1), r2(r + 0.5), r2(g + 1), r2(r - 0.5))\\n    else:\\n        text += "区间 %s 到 %s（偏保守 = 增长 %s%%、折现 %s%%；偏乐观 = 增长 %s%%、折现 %s%%；永续增长不动）。" % (show(lo_), show(hi_), r2(g - 2), r2(r + 1), r2(g + 2), r2(r - 1))\\n    text += "最要紧的三个假设：① 起点自由现金流 %s（%s）；② 前 5 年增长 %s%%（%s）；③ 折现率 %s%%（%s）。" % (_money(fcf), src, r2(g), gsrc, r2(r), rsrc)\\n    if ftype == "FCFF" and nd:\\n        text += "折出来的是企业价值，%s，才是股东的。" % _nd_say(nd)\\n    if tvshare:\\n        text += "终值占了基准值的 %s%%，所以永续那一段的假设很要紧。" % r2(tvshare * 100)\\n    # 反算现价押了多少增长\\n    if f.price and f.shares:\\n        target = f.price * f.shares + nd\\n        lo_g, hi_g = -20.0, 60.0\\n        if _dcf_value(fcf, lo_g / 100, r / 100, gt / 100)[0] <= target <= _dcf_value(fcf, hi_g / 100, r / 100, gt / 100)[0]:\\n            for _ in range(60):\\n                mid = (lo_g + hi_g) / 2.0\\n                if _dcf_value(fcf, mid / 100, r / 100, gt / 100)[0] < target:\\n                    lo_g = mid\\n                else:\\n                    hi_g = mid\\n            ig = (lo_g + hi_g) / 2.0; out["现价隐含的前 5 年增长（%）"] = r2(ig)\\n        else:\\n            ig = None\\n        d = (f.price / base_ps - 1) * 100; out["现价比基准"] = "%s%%" % r2(d)\\n        text += "现价 %s，比这个基准%s %s%%。" % (_ps(f.price), "高" if d > 0 else "低", r2(abs(d)))\\n        if abs(d) > 30:\\n            text += "这不等于它%s：说明市场押的增长比我这组假设%s，" % ("贵了" if d > 0 else "便宜了", "高" if d > 0 else "低")\\n            text += ("在同样的折现率下，大约要前 5 年每年增长 %s%% 才撑得住现价。" % r2(ig)) if ig is not None else "差得太远，前 5 年增长在 −20%~60% 之间都撑不住现价。"\\n        elif ig is not None:\\n            text += "同样的折现率下，现价大约对应前 5 年每年增长 %s%%。" % r2(ig)\\n    text += "这是「按这三个假设算出来的区间」，不是目标价。"\\n    if miss:\\n        text += "缺 %s。" % "、".join(miss)\\n    out["缺的数"] = miss\\n    return out, text, miss\\n\\n\\n# ---------------------------------------------------------------- 入口\\nKOUJING = {\\n    "ratios": "口径：市值 = 现价 × 总股数；企业价值 = 市值 + 净债务（有息负债 − 现金）；亏损、净资产为负、不增长时对应的倍数不算。",\\n    "multiples": "口径：营收、EBITDA、EBIT 乘出来的是企业价值，要减净债务才是股东的；净利润、每股收益、自由现金流、净资产乘出来的直接是股东的；同行 ≥ 4 家取第 25 百分位 / 中位数 / 第 75 百分位。",\\n    "sotp": "口径：每一块按自己的数 × 同行倍数算；EV 类倍数要减掉这一块带走的债；加总后扣总部成本、减留在总部的净债务，再除以总股数。",\\n    "dcf": "口径：10 年两段（前 5 年按增长率，第 6~10 年线性降到永续增长率），年末折现，第 10 年后按永续增长算终值；企业自由现金流要减净债务；区间两头各只挪一档。",\\n}\\nFN = {"ratios": v_ratios, "multiples": v_multiples, "sotp": v_sotp, "dcf": v_dcf}\\nZH = {"ratios": "估值指标", "multiples": "倍数法", "sotp": "分拆 / 分部估值", "dcf": "现金流折现"}\\n\\n\\ndef _find(t):\\n    t = str(t or "").strip().lower()\\n    if t in FN:\\n        return t\\n    for k, al in TOOLS.items():\\n        if t in [a.lower() for a in al]:\\n            return k\\n    for k, al in TOOLS.items():\\n        if any(a.lower() in t or (t and t in a.lower()) for a in al):\\n            return k\\n    return None\\n\\n\\nKNOWN = {"tool", "method", "price", "shares", "shares_unit", "unit", "revenue", "net_income", "ebitda", "ebit", "book_value", "fcf", "operating_cf", "capex", "debt", "cash",\\n         "net_debt", "eps", "dps", "growth_pct", "as_of", "metric", "metric_value", "low", "mid", "high", "peers", "segments", "corporate_cost", "corporate_multiple",\\n         "parent_net_debt", "holding_discount_pct", "fcf_margin_pct", "fcf_type", "revenue_hist", "fcf_hist", "discount_pct", "terminal_pct"}\\nSEG_KNOWN = {"name", "metric", "value", "low", "mid", "high", "peers", "net_debt"}\\nEXAMPLE = {"tool": "multiples", "metric": "net_income", "net_income": 7.7, "unit": "十亿美元", "shares": 4.32, "shares_unit": "十亿股", "peers": [22, 24, 26, 28], "debt": 42.8, "cash": 8.1}\\nTAG = "以上由固定脚本计算，同样的问题每次结果相同。"\\nTAG_EN = "Calculated by a fixed script; the same question always gives the same result."\\n\\n\\ndef _check_names(p):\\n    bad = sorted(k for k in p if k not in KNOWN)\\n    for s in p.get("segments") or []:\\n        if isinstance(s, dict):\\n            bad += ["segments 里的 %s" % k for k in sorted(s) if k not in SEG_KNOWN]\\n    for x in p.get("peers") or []:\\n        if isinstance(x, dict):\\n            bad += ["peers 里的 %s" % k for k in sorted(x) if k not in ("name", "multiple")]\\n    return bad\\n\\n\\ndef _main(data, params=None):\\n    p = K._as_params(params)\\n    bad = _check_names(p)\\n    if bad:\\n        return {"error": "有认不出的参数名：%s" % "、".join(bad), "认得的参数名": sorted(KNOWN), "segments 每一块认得的": sorted(SEG_KNOWN),\\n                "一个正确的例子": EXAMPLE, "怎么办": "把参数名改对重调（比如增长率是 growth_pct，单位是 %；折现率是 discount_pct）。不要换个名字猜，也不要自己现算。"}\\n    key = _find(p.get("tool") or p.get("method"))\\n    if not key:\\n        return {"error": "估值脚本里没有「%s」" % (p.get("tool") or ""), "能算的": [{"代号": k, "名字": ZH[k]} for k in FN],\\n                "怎么办": "tool 传 ratios（估值指标）、multiples（倍数法）、sotp（分拆 / 分部）、dcf（现金流折现）之一重调。"}\\n    price = _num(p, "price"); date = None; psrc = None\\n    if data:\\n        try:\\n            d = K._as_data(data)\\n            mk = (d or {}).get("market") or {}\\n            if mk.get("bars"):\\n                daily, _ = K.adjust_for_splits(mk["bars"], mk.get("actions"))\\n                if p.get("as_of"):\\n                    daily = [b for b in daily if b["date"][:10] <= str(p["as_of"])[:10]]\\n                if daily:\\n                    date = daily[-1]["date"][:10]\\n                    if price is None:\\n                        price = daily[-1]["close"]; psrc = "日线最后一根（%s）的收盘价" % date\\n        except Exception:\\n            pass\\n    if date is None and p.get("as_of"):\\n        date = str(p["as_of"])[:10]\\n    if price is not None and psrc is None:\\n        psrc = "你给的现价"\\n    f = Fin(p, price, date)\\n    out, text, miss = FN[key](f)\\n    if f.bad_unit:\\n        text += "注意：" + "；".join(f.bad_unit) + "，这里按美元、股算的，单位不对的话结果差几个数量级。"\\n    use = {"ratios": ("fcf", "eps", "net_income"), "dcf": (), "multiples": (str(p.get("metric") or "").lower(),), "sotp": ()}[key]\\n    nts = [v for k, v in f.notes.items() if k in use]\\n    if nts:\\n        text += "（" + "；".join(nts) + "。）"\\n    if out is None:\\n        return {"error": "%s算不了" % ZH[key], "工具": ZH[key], "原因": text, "缺的数": miss, "怎么办": "把缺的数补上重调；拿不到就照实告诉用户缺什么，不要自己编一个数。"}\\n    if price is not None:\\n        out["现价"] = r2(price); out["现价从哪来"] = psrc\\n    if date:\\n        out["日期"] = date\\n    text += KOUJING[key] + TAG\\n    en = _english(key, out, f) + " " + TAG_EN\\n    return {"工具": ZH[key], "算出来的": out, "中文": text, "English": en}\\n\\n\\ndef _english(key, out, f):\\n    if key == "ratios":\\n        parts = ["%s %s" % (k, v) for k, v in out.items() if k in ("市盈率", "市销率", "市净率", "PEG")]\\n        m = {"市盈率": "P/E", "市销率": "P/S", "市净率": "P/B", "PEG": "PEG"}\\n        return "Valuation ratios: " + ", ".join("%s %s" % (m[k], out[k]) for k in ("市盈率", "市销率", "市净率", "PEG") if k in out) + "."\\n    if key == "multiples":\\n        rows = out["三档"]\\n        return "Multiples: %s x %s / %s / %s gives %s per share (low / mid / high: %s / %s / %s)." % (out["用的数"], rows[0]["倍数"], rows[1]["倍数"], rows[2]["倍数"], rows[1]["每股"], rows[0]["每股"], rows[1]["每股"], rows[2]["每股"])\\n    if key == "sotp":\\n        return "Sum of the parts: equity value %s (low %s, high %s); per share %s." % tuple([out["加总后的股东价值（低 / 中 / 高）"][1], out["加总后的股东价值（低 / 中 / 高）"][0], out["加总后的股东价值（低 / 中 / 高）"][2], out["每股（低 / 中 / 高）"][1]])\\n    k = [x for x in out if x.startswith("基准值")][0]; k2 = [x for x in out if x.startswith("区间（")][0]\\n    return "DCF: base value %s (range %s to %s) at %s%% growth for 5 years, %s%% discount rate, %s%% terminal growth. A range from these assumptions, not a price target." % (\\n        out[k], out[k2][0], out[k2][1], out["前 5 年增长率（%）"], out["折现率（%）"], out["永续增长率（%）"])\\n\\n\\ndef main(data=None, params=None):\\n    try:\\n        return _main(data, params)\\n    except Exception as e:\\n        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就照实告诉用户这次没算出来，不要自己现算。"}\\n\\n\\nif __name__ == "__main__":\\n    print(json.dumps(main(json.load(sys.stdin) if not sys.stdin.isatty() else None, json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}), ensure_ascii=False, indent=1))\\n\', K=key_levels)\n\nmain = calc_valuation.main\n\n\nif __name__ == "__main__":\n    import json as _json, sys as _sys\n    print(_json.dumps(main(_json.load(_sys.stdin), _json.loads(_sys.argv[1]) if len(_sys.argv) > 1 else {}), ensure_ascii=False, indent=1))\n')
data_check = _装('data_check', '# -*- coding: utf-8 -*-\n"""数据体检（2026-12-22）：财务数进计算之前先过一遍。只查、只换算，不取数、不编数。\n\n大白话：模型从平台取来的财务数，常见四种毛病——太旧、量级离谱、拆股没对齐、季度数当全年用。\n算估值、写研报之前先把数交给这里，它把能用的数统一成「百万美元 / 百万股」，有毛病的照实标出来，\n并按固定规矩处理（借款、现金太旧按 0；拆股没对齐按拆股比例换算），处理过的每一条都写在「问题」里，回答里要照说。\n\n用法：main(data, params)\n  params:\n    as_of      今天（美东），YYYY-MM-DD。不给就用日线最后一根的日期。\n    items      [{"name":"operating_cf","value":64089,"unit":"百万美元","period_end":"2026-10-26","period":"ttm","source":"平台财报"}, ...]\n               name 认得：revenue net_income operating_cf capex debt cash shares sbc lease ebit interest tax_rate\n               period：ttm（最近四季合计）/ fy（财年）/ q（单季）/ point（时点数：debt cash shares lease）\n               同一个 name 给两条（不同来源）会做比对。\n    eps_hist   [{"year":2022,"eps":3.85,"year_end":"2023-01-29"}, ...]  每年的稀释每股收益，照财报原值（可不给）\n    splits     [{"date":"2024-06-10","ratio":10}]  拆股（可不给；给了才换算早年的每股收益）\n    revenue_hist  [数, 数, 数, 数]  近 4 个财年营收（从早到晚，单位同 revenue_unit，默认百万美元）（可不给）\n    revenue_hist_unit\n  data: {"market": 日线}（拿年末价对拆股、拿最后日期当 as_of）\n"""\nimport datetime as _dt\nimport statistics as _st\n\nUNIT = {"美元": 1e-6, "usd": 1e-6, "千美元": 1e-3, "thousand": 1e-3, "百万美元": 1.0, "million": 1.0, "m": 1.0,\n        "亿美元": 100.0, "十亿美元": 1000.0, "billion": 1000.0, "b": 1000.0,\n        "股": 1e-6, "千股": 1e-3, "百万股": 1.0, "亿股": 100.0, "十亿股": 1000.0,\n        "shares": 1e-6, "share": 1e-6, "thousand shares": 1e-3, "million shares": 1.0, "millions": 1.0, "billion shares": 1000.0,\n        "usd millions": 1.0, "million usd": 1.0, "usd million": 1.0, "usd thousands": 1e-3, "usd billions": 1000.0, "百万": 1.0, "亿": 100.0, "千": 1e-3}\n# 模型常写的别名（《1475》附一：debt_current / debt_long 被当成不认识，股数没算成）。同一目标几个分项的，换成同一单位后相加\nALIAS = {"debt_current": "debt", "debt_long": "debt", "short_term_debt": "debt", "long_term_debt": "debt", "current_debt": "debt",\n         "total_debt": "debt", "borrowings": "debt", "cash_and_equivalents": "cash", "short_term_investments": "cash",\n         "cash_and_short_term_investments": "cash", "diluted_shares": "shares", "shares_diluted": "shares", "shares_outstanding": "shares",\n         "stock_based_compensation": "sbc", "share_based_compensation": "sbc", "interest_expense": "interest",\n         "lease_liabilities": "lease", "operating_lease": "lease", "capital_expenditures": "capex", "operating_cash_flow": "operating_cf",\n         "ocf": "operating_cf", "net_income_ttm": "net_income"}\nFLOW = {"revenue", "net_income", "operating_cf", "capex", "sbc", "ebit", "interest"}\nPOINT = {"debt", "cash", "shares", "lease", "minority_interest", "preferred", "restricted_cash"}\nKNOWN = FLOW | POINT | {"tax_rate"}\nPRIORITY = ["公司披露", "sec", "10-q", "10-k", "平台财报", "平台", "其他"]\nALLOWED = {"as_of", "items", "eps_hist", "splits", "revenue_hist", "revenue_hist_unit", "lang"}\n\n\ndef _d(s):\n    try:\n        return _dt.date.fromisoformat(str(s)[:10])\n    except Exception:\n        return None\n\n\ndef _bars(data):\n    m = (data or {}).get("market") if isinstance(data, dict) else None\n    if isinstance(m, dict):\n        for k in ("bars", "data", "rows", "candles", "items", "prices", "results"):\n            if isinstance(m.get(k), list):\n                return m[k]\n    return m if isinstance(m, list) else []\n\n\ndef _close_on(bars, day):\n    best = None\n    for b in bars:\n        bd = _d(b.get("date") or b.get("t") or b.get("timestamp"))\n        if bd and bd <= day:\n            best = b\n    return float(best["close"]) if best and best.get("close") is not None else None\n\n\ndef _rank(src):\n    s = str(src or "").lower()\n    for i, k in enumerate(PRIORITY):\n        if k.lower() in s:\n            return i\n    return len(PRIORITY)\n\n\ndef main(data=None, params=None):\n    try:\n        p = dict(params or {})\n        bad = [k for k in p if k not in ALLOWED]\n        if bad:\n            return {"error": "不认识的参数：" + "、".join(bad), "能用的": sorted(ALLOWED)}\n        bars = _bars(data)\n        as_of = _d(p.get("as_of")) or (_d(bars[-1].get("date")) if bars else None) or _dt.date.today()\n        probs, clean, used = [], {}, {}\n        groups = {}\n        raw = [dict(x) for x in (p.get("items") or []) if isinstance(x, dict)]\n        parts = {}\n        for it in raw:\n            a = str(it.get("name", "")).strip().lower()\n            if a in ALIAS:\n                parts.setdefault(ALIAS[a], []).append(it)\n        items2 = [it for it in raw if str(it.get("name", "")).strip().lower() not in ALIAS]\n        for tgt, its in parts.items():\n            if any(str(x.get("name")) == tgt for x in items2):\n                continue      # 已经直接给了合计，分项不再加\n            tot, ok = 0.0, True\n            for x in its:\n                f = UNIT.get(str(x.get("unit") or "百万美元").strip().lower())\n                try:\n                    tot += float(x.get("value")) * f\n                except Exception:\n                    ok = False\n            if ok:\n                m = dict(its[0]); m.update({"name": tgt, "value": tot, "unit": "百万股" if tgt == "shares" else "百万美元",\n                                            "source": "%s（由 %s 相加）" % (its[0].get("source", ""), "、".join(str(x.get("name")) for x in its))})\n                items2.append(m)\n        for it in items2:\n            n = str(it.get("name", "")).strip()\n            if n not in KNOWN:\n                probs.append({"项": n, "问题": "不认识的名字，没用", "怎么处理": "照这几个名字重给：" + "、".join(sorted(KNOWN))})\n                continue\n            groups.setdefault(n, []).append(it)\n        for n, its in groups.items():\n            rows = []\n            for it in its:\n                v = it.get("value")\n                if v is None or v == "":\n                    continue\n                v = float(v)\n                if n == "tax_rate":\n                    rows.append((it, v))\n                    continue\n                u = str(it.get("unit") or "百万美元").strip().lower()\n                f = UNIT.get(u, UNIT.get(str(it.get("unit") or "").strip()))\n                if f is None:\n                    probs.append({"项": n, "问题": "单位「%s」认不得" % it.get("unit"), "怎么处理": "没用这一条，请写成 美元/千美元/百万美元/亿美元/十亿美元（股数同理）"})\n                    continue\n                rows.append((it, v * f))\n            if not rows:\n                continue\n            # 多来源比对：差 2% 以上并排写，按来源优先级取\n            rows.sort(key=lambda r: (_rank(r[0].get("source")), -(_d(r[0].get("period_end")) or _dt.date.min).toordinal()))\n            it, v = rows[0]\n            if len(rows) > 1:\n                vs = [r[1] for r in rows]\n                if max(vs) and (max(vs) - min(vs)) / max(abs(x) for x in vs) > 0.01:\n                    probs.append({"项": n, "问题": "几个来源对不上：" + "；".join("%s %s" % (r[0].get("source", "?"), round(r[1], 2)) for r in rows),\n                                  "怎么处理": "用「%s」那个（%s），两个都写出来" % (it.get("source", "?"), round(v, 2))})\n            per = str(it.get("period") or ("point" if n in POINT else "")).lower()\n            pe = _d(it.get("period_end"))\n            if n in FLOW and per in ("q", "quarter", "季度"):\n                probs.append({"项": n, "问题": "给的是单季数，不能当一年用", "怎么处理": "没用；请取最近四个季度合计（ttm）重给"})\n                continue\n            if pe:\n                age = (as_of - pe).days\n                limit = 135 if (n in POINT or per == "ttm") else 425      # 美股季报季末后 40 天、年报 60 天交，加缓冲（Gemini《1464》）\n                if age > limit:\n                    if n in POINT and age > 400:\n                        probs.append({"项": n, "问题": "最新只取到 %s（%d 天前），太旧，已经过了好几份季报" % (pe, age),\n                                      "怎么处理": "不出现金流折现的价值，改用倍数法给区间；回答顶部写明这一项没取到新数", "严重": "不出估值"})\n                    else:\n                        probs.append({"项": n, "问题": "最新只取到 %s（%d 天前），比该有的旧" % (pe, age),\n                                      "怎么处理": "照用（不按 0 算），回答顶部写明这一项截到哪天"})\n            clean[n] = round(v, 4)\n            used[n] = {"截到": str(pe) if pe else "没写", "来源": it.get("source", "没写"), "口径": per or "没写"}\n        # 量级检查\n        rv, ni = clean.get("revenue"), clean.get("net_income")\n        if rv and ni and abs(ni) > abs(rv):\n            probs.append({"项": "net_income", "问题": "净利润 %s 比营收 %s 还大" % (round(ni), round(rv)), "怎么处理": "照用但要复核：可能是单位取错，也可能是大额投资收益或一次性收益（控股、投资类公司常见）"})\n        ocf, cx = clean.get("operating_cf"), clean.get("capex")\n        if cx is not None and cx < 0:\n            clean["capex"] = -cx\n        if rv and ocf and abs(ocf) > abs(rv):\n            probs.append({"项": "operating_cf", "问题": "经营现金流比营收还大", "怎么处理": "照用但要复核单位和口径"})\n        rh = p.get("revenue_hist") or []\n        if rh:\n            f = UNIT.get(str(p.get("revenue_hist_unit") or "百万美元").strip().lower(), 1.0)\n            def _rv(x):\n                if isinstance(x, dict):\n                    for k in ("value", "revenue", "营收", "v"):\n                        if x.get(k) not in (None, ""):\n                            return float(x[k])\n                    raise ValueError("revenue_hist 里这一项没有数：%s" % x)\n                return float(x)\n            if rh and isinstance(rh[0], dict):\n                rh = sorted(rh, key=lambda x: str(x.get("year") or x.get("fiscal_year") or x.get("period_end") or ""))\n            rh = [_rv(x) * f for x in rh]\n            for a, b in zip(rh, rh[1:]):\n                if a > 0 and (b / a > 4 or b / a < 0.25):\n                    probs.append({"项": "revenue_hist", "问题": "营收一年里从 %s 变成 %s，跳得太大" % (round(a), round(b)), "怎么处理": "先核对是不是单位或口径（季度/全年）混了；照用但回答里点一句"})\n            clean["revenue_hist"] = [round(x, 4) for x in rh]\n        # 拆股对齐：日线是拆股后（复权）的价，财报里早年的每股收益常是拆股前的。\n        # 给了 splits（[{"date":"2024-06-10","ratio":10}]）就按它换算——这是唯一会改数的情况；\n        # 没给 splits、某年和中位数差 3 倍以上：只标出来、不改数（高市盈率也可能是真的，比如那年利润塌了）。\n        eh = p.get("eps_hist") or []\n        sp = [(_d(x.get("date")), float(x.get("ratio") or 0)) for x in (p.get("splits") or []) if _d(x.get("date")) and float(x.get("ratio") or 0) > 1]\n        pes = []\n        for e in eh:\n            day = _d(e.get("year_end"))\n            px = _close_on(bars, day) if (day and bars) else e.get("price")\n            eps = e.get("eps")\n            if eps is None:\n                continue\n            eps = float(eps)\n            note = None\n            if day and sp:\n                k = 1.0\n                for sd, rt in sp:\n                    if day < sd:\n                        k *= rt\n                if k > 1:\n                    eps = eps / k\n                    note = "按拆股（之后共 1 拆 %g）换算成拆股后口径" % k\n            row = {"年": e.get("year"), "每股收益": round(eps, 4), "年末价": round(float(px), 2) if px else None}\n            if px and eps > 0:\n                row["市盈率"] = round(float(px) / eps, 1)\n            else:\n                row["市盈率"] = None\n                row["说明"] = "亏损，跳过" if eps <= 0 else "没取到年末价"\n            if note:\n                row["说明"] = note\n            pes.append(row)\n        good = [x["市盈率"] for x in pes if x.get("市盈率")]\n        if len(good) >= 3:\n            med = _st.median(good)\n            for x in pes:\n                q = x.get("市盈率")\n                if q and (q / med > 3 or q / med < 1 / 3.0):\n                    probs.append({"项": "eps_hist %s" % x["年"], "问题": "那年年末市盈率 %.0f 倍，和其他年份（中位数 %.0f 倍）差 3 倍以上" % (q, med),\n                                  "怎么处理": ("照算；可能是那年利润很低，回答里点一句" if sp else\n                                            "先查这只有没有拆过股：有的话把拆股日期和比例作为 splits 传进来重算；确认没拆过股就照算，回答里点一句那年利润很低")})\n        good = sorted(x["市盈率"] for x in pes if x.get("市盈率"))\n        out = {"能用的数（百万美元 / 百万股）": clean, "每项截到哪、从哪来": used, "问题": probs or "没有", "截至": str(as_of)}\n        if pes:\n            out["历史市盈率（每年年末）"] = pes\n            if good and good[-1] <= 100:      # V0.30.34：利润刚起步那几年能算出两三百倍，和估值三档放一起读者会懵，不报\n                out["历史市盈率区间"] = [good[0], good[-1]]\n        zh = "数据体检（截至 %s）：" % as_of\n        zh += ("没查出问题。" if not probs else "查出 %d 处：" % len(probs) + "；".join("%s——%s，%s" % (x["项"], x["问题"], x["怎么处理"]) for x in probs) + "。")\n        if good and good[-1] <= 100:\n            zh += "近几年年末市盈率大约在 %.1f~%.1f 倍。" % (good[0], good[-1])\n        out["中文"] = zh\n        return out\n    except Exception as e:\n        return {"error": "没查成", "原因": type(e).__name__ + ": " + str(e)[:200]}\n')
fin_run = _装("fin_run", '# -*- coding: utf-8 -*-\n"""财报速读 / 几家公司并排比 —— 一次 execute_python 算完（2026-12-22）。模型不自己挑数、不自己算同比。\n\n为什么有这个文件：财报解读一题要调 11~14 次工具（营收、净利、现金流一样一样取，再一个个算同比），\n两家对比 7~8 次，70~120 秒。这里一次把平台财务数据集读完，同比、环比、利润率、超没超预期、股价反应全算好。\n\n用法：main(data, params)\n  data（平台数据集，key 照写，<代码> 换成大写代码）：\n    fin_<代码>   type=financial：Revenue annual×4、NetIncome ttm、OperatingCashFlow ttm、CapitalExpenditures ttm\n    finq_<代码>  type=financial：Revenue、NetIncome、GrossProfit 都 quarterly×6（平台一次最多 6 期），ShareBasedCompensation quarterly×5（按季的必须单放一份，和上面放一起平台会整单退）\n    market_<代码> 日线（最近半年，不带 include_quote），用来拿现价和财报后股价反应\n  params：\n    mode          "earnings"（一家的最新一季）或 "compare"（两家以上并排），默认按给了几家自动定\n    symbols       ["NVDA","AMD"]，不给就从 data 的 key 里认\n    consensus     财报速读用：{"NVDA":{"revenue":57000,"eps":1.25,"source":"…","date":"…"}}（营收单位百万美元；发布前的一致预期）\n    actual_eps    可不给：数据集里有稀释每股收益就用数据集的\n    guidance      财报速读用：{"NVDA":{"next_q_revenue":[63700,66300],"consensus_next_q_revenue":62000,"source":"…"}}（百万美元）\n    release       财报速读用：{"NVDA":{"date":"2026-11-19","timing":"盘后"}}  盘后 → 看下一个交易日，盘前/盘中 → 看当天\n    mode "quick"  「值多少钱」快答：要 finq_<代码>（NetIncome、Revenue 都 quarterly×6）、\n                  fin_<代码>（NetIncome、Revenue、DilutedEPS 都 annual×4；每股收益平台只按年给）和 market_<代码>（三年日线）\n    mode "company" 「这家公司怎么样」：quick 那几份数据，加 GrossProfit、OperatingIncomeLoss quarterly×5、OperatingCashFlow / CapitalExpenditures ttm、\n                  intraday_<代码>（5 分钟线，三个月）；source_skill_files 里同时带 key_levels.py，走势和支撑压力一起给\n    target        快答用：{"TSLA":{"avg":407,"forward_pe":180,"source":"…","date":"…"}}（检索到的分析师平均目标价、预期市盈率）\n    market_cap    对比用（可不给）：{"NVDA":4500000}（百万美元），给了才算市盈率、市现率\n    lang          "zh" / "en"\n"""\n\nimport datetime as _dt\n\nALIAS = {"EarningsPerShareDiluted": ("DilutedEPS", "EarningsPerShareDiluted"), "OperatingIncomeLoss": ("OperatingIncomeLoss", "OperatingIncome", "EBIT"),\n         "ShareBasedCompensation": ("ShareBasedCompensation", "StockBasedCompensation")}\n\nALLOWED = {"searched", "target", "mode", "symbols", "consensus", "actual_eps", "guidance", "release", "market_cap", "lang"}\n\n\nimport re as _re9\n\n\ndef _pct_words(q):\n    """指引常写成「增长 8% 到 11%」，那种区间是算出来的，原文里没有现成的钱数。"""\n    return bool(_re9.search(r"%|percent|％", q))\n\n\ndef _f(x):\n    try:\n        return float(x)\n    except Exception:\n        return None\n\n\ndef _splits(mk):\n    """这份日线里有几次拆股：平台给了 actions 就用它；没给，就认「一夜之间掉成整数分之一」。返回 [(日期, 比例)]。"""\n    if not isinstance(mk, dict):\n        return []\n    if mk.get("actions") is not None:\n        return sorted((str(e.get("effective_date"))[:10], _f(e.get("split_coefficient"))) for e in mk["actions"]\n                      if isinstance(e, dict) and e.get("action_type") == "split" and e.get("effective_date") and _f(e.get("split_coefficient")) and _f(e["split_coefficient"]) != 1)\n    out, bs = [], sorted((b for b in _bars(mk) if isinstance(b, dict) and _f(b.get("close"))), key=lambda b: str(b.get("date")))\n    for a, b in zip(bs, bs[1:]):\n        r = _f(a["close"]) / (_f(b.get("open")) or _f(b["close"]))\n        if r >= 2.8 and abs(r - round(r)) / r < 0.05:      # 2 拆 1 和真的腰斩分不清，不猜\n            out.append((str(b.get("date"))[:10], float(round(r))))\n    return out\n\n\ndef normalize(data):\n    """拆股对齐（V0.30.37，工单 C-1225-05：闪迪 1 拆 8 以后，股价换了、每股收益没换，市盈率算成 0.7 倍）。\n    日线：拆股前的价换成现在的口径。财报：拆股前交的，每股收益 ÷ 比例、股数 × 比例。返回新的一份，原来那份不动。"""\n    if not isinstance(data, dict) or data.get("_拆股对齐过"):\n        return data\n    out = dict(data)\n    out["_拆股对齐过"] = True\n    for k in list(data):\n        if k != "market" and not k.startswith("market_"):\n            continue\n        mk, sp = data[k], _splits(data[k])\n        if not sp:\n            continue\n        bars = []\n        for b in _bars(mk):\n            r = 1.0\n            for d, x in sp:\n                if str(b.get("date"))[:10] < d:\n                    r *= x\n            nb = dict(b)\n            for c in ("open", "high", "low", "close"):\n                if r != 1 and _f(nb.get(c)) is not None:\n                    nb[c] = _f(nb[c]) / r\n            if r != 1 and _f(nb.get("volume")) is not None:\n                nb["volume"] = _f(nb["volume"]) * r\n            bars.append(nb)\n        out[k] = dict(mk, bars=bars, actions=[])\n        sfx = k[len("market"):]\n        for fk in (["fin" + sfx, "finq" + sfx] if sfx else ["financials", "fin_q", "balance", "fin", "finq"]):\n            f = data.get(fk)\n            if not isinstance(f, dict) or not isinstance(f.get("fields"), dict):\n                continue\n            fd = {}\n            for m, rows in f["fields"].items():\n                per, cnt = m in ("DilutedEPS", "EarningsPerShareDiluted", "BasicEPS"), "Shares" in m\n                if not (per or cnt) or not isinstance(rows, list):\n                    fd[m] = rows\n                    continue\n                nr = []\n                for x in rows:\n                    v, r = _f(x.get("value")) if isinstance(x, dict) else None, 1.0\n                    if v is None:\n                        nr.append(x)\n                        continue\n                    known = str(x.get("filed_at") or "")[:10]\n                    if not known:                       # 没写哪天交的：季末以后 45 天当交表日\n                        try:\n                            known = (_dt.date.fromisoformat(str(x.get("period_end"))[:10]) + _dt.timedelta(days=45)).isoformat()\n                        except Exception:\n                            known = "9999"\n                    for d, s in sp:\n                        if known < d:\n                            r *= s\n                    nr.append(dict(x, value=v / r if per else v * r))\n                fd[m] = nr\n            out[fk] = dict(f, fields=fd)\n    return out\n\n\ndef _bars(x):\n    if isinstance(x, dict):\n        for k in ("bars", "data", "rows", "candles", "items", "prices", "results"):\n            if isinstance(x.get(k), list):\n                return x[k]\n    return x if isinstance(x, list) else []\n\n\ndef _rows(fin, metric, basis):\n    if not isinstance(fin, dict):\n        return []\n    fd = fin.get("fields") or {}\n    rows = []\n    for m in ALIAS.get(metric, (metric,)):      # 平台认的名字是 DilutedEPS（《1487》），别的写法也收\n        rows = rows + (fd.get(m) or [])\n    rows = [r for r in rows if str(r.get("basis")) == basis and _f(r.get("value")) is not None]\n    return sorted(rows, key=lambda r: str(r.get("period_end")))\n\n\ndef _days(a, b):\n    """b 比 a 晚几天；日期读不出来给 None。"""\n    try:\n        return (_dt.date.fromisoformat(str(b)[:10]) - _dt.date.fromisoformat(str(a)[:10])).days\n    except Exception:\n        return None\n\n\ndef _quarters(fq, fin, metric):\n    """按季的行，去重、按日期排好；公司不单独报第四季时，用全年减前三季补上（补的那行带 _derived）。"""\n    seen = {}\n    for r in _rows(fq, metric, "quarterly"):\n        ps, pe = r.get("period_start"), str(r.get("period_end"))[:10]\n        d = _days(ps, pe) if ps else None\n        if d is not None and not (75 <= d <= 105):     # 半年、九个月的累计数混进来就丢掉\n            continue\n        seen[pe] = r\n    for a in _rows(fin, metric, "annual") + _rows(fq, metric, "annual"):\n        end = str(a.get("period_end"))[:10]\n        if any(abs(_days(e, end) or 0) <= 10 for e in seen if _days(e, end) is not None):\n            continue\n        part = [r for e, r in seen.items() if 60 <= (_days(e, end) or 0) <= 290]\n        if len(part) == 3:\n            seen[end] = {"value": _f(a["value"]) - sum(_f(r["value"]) for r in part), "period_end": end, "basis": "quarterly",\n                         "fiscal_year": a.get("fiscal_year"), "fiscal_period": "Q4", "filed_at": a.get("filed_at"), "_derived": True}\n    return [seen[k] for k in sorted(seen)]\n\n\ndef _back(rows, lo, hi, i=-1):\n    """从第 i 行往前找相隔 lo~hi 天的那一行（去年同季、上一季都按日期认，不按「往前数几行」认）。"""\n    if not rows:\n        return None\n    end = rows[i].get("period_end")\n    for r in rows:\n        d = _days(r.get("period_end"), end)\n        if d is not None and lo <= d <= hi:\n            return r\n    return None\n\n\ndef _year_ago(rows):\n    return _back(rows, 350, 380)\n\n\ndef _windows(rows):\n    """每一组连着的四个季度（中间缺一季就不算）。返回 [(截至日, 四季合计), …]。"""\n    out = []\n    for j in range(4, len(rows) + 1):\n        w = rows[j - 4:j]\n        gaps = [_days(w[k].get("period_end"), w[k + 1].get("period_end")) for k in range(3)]\n        if all(g is not None and 75 <= g <= 105 for g in gaps):\n            out.append((str(w[-1].get("period_end"))[:10], sum(_f(x["value"]) for x in w)))\n    return out\n\n\ndef _last4(rows):\n    """最近四季合计；最新一季不在那四季里（中间缺一季）就给 None。"""\n    w = _windows(rows)\n    return w[-1][1] if w and rows and w[-1][0] == str(rows[-1].get("period_end"))[:10] else None\n\n\ndef _pct(a, b):\n    if a is None or b is None or b <= 0:\n        return None\n    return round((a / b - 1) * 100, 1)\n\n\ndef _s(p):\n    return "—" if p is None else ("%+.1f%%" % p)\n\n\ndef _m(v):   # 美元 → 百万美元，一位小数\n    return None if v is None else round(v / 1e6, 1)\n\n\ndef _one(sym, data):\n    fin, fq = data.get("fin_" + sym) or data.get("financials"), data.get("finq_" + sym) or data.get("fin_q")\n    out = {"代码": sym, "缺": []}\n    rq, nq = _quarters(fq, fin, "Revenue"), _quarters(fq, fin, "NetIncome")\n    if rq:\n        last = rq[-1]\n        fd = str(last.get("filed_at") or "")[:10]\n        out["最新一季"] = "%s %s（截至 %s%s）" % (last.get("fiscal_year", ""), last.get("fiscal_period", ""), str(last.get("period_end"))[:10], ("，%s 申报" % fd) if fd else "")\n        a = _f(last["value"])\n        out["营收（百万美元）"] = _m(a)\n        ya, pv = _year_ago(rq), _back(rq, 75, 105)\n        out["营收同比"] = _pct(a, _f(ya["value"])) if ya else None\n        out["营收环比"] = _pct(a, _f(pv["value"])) if pv else None\n        if not ya:\n            out["缺"].append("去年同季营收")\n    else:\n        out["缺"].append("按季营收")\n    if nq:\n        n = _f(nq[-1]["value"])\n        out["净利润（百万美元）"] = _m(n)\n        out["净利润同比"] = _pct(n, _f(_year_ago(nq)["value"])) if _year_ago(nq) else None\n        if rq and str(nq[-1].get("period_end"))[:10] == str(rq[-1].get("period_end"))[:10]:\n            out["净利率"] = round(n / _f(rq[-1]["value"]) * 100, 1)\n            ny, ry = _year_ago(nq), _year_ago(rq)\n            if ny and ry and _f(ry["value"]):\n                out["净利率去年同季"] = round(_f(ny["value"]) / _f(ry["value"]) * 100, 1)\n    else:\n        out["缺"].append("按季净利润")\n    for m, k in (("GrossProfit", "毛利率"), ("OperatingIncomeLoss", "营业利润率")):\n        g = _quarters(fq, fin, m)\n        if g and rq and str(g[-1].get("period_end"))[:10] == str(rq[-1].get("period_end"))[:10] and _f(rq[-1]["value"]):\n            out[k] = round(_f(g[-1]["value"]) / _f(rq[-1]["value"]) * 100, 1)\n            gy, ry = _year_ago(g), _year_ago(rq)\n            if gy and ry and _f(ry["value"]):\n                out[k + "去年同季"] = round(_f(gy["value"]) / _f(ry["value"]) * 100, 1)\n    e = _quarters(fq, fin, "EarningsPerShareDiluted")\n    if not e and nq:                              # 《1550》苹果 0/3：平台按季不给每股收益，用当季净利润 ÷ 当季稀释股数\n        sh = {str(r.get("period_end"))[:10]: _f(r["value"]) for r in (_rows(data.get("shares_" + sym) or {}, "WeightedAverageDilutedShares", "quarterly") + _rows(fq, "WeightedAverageDilutedShares", "quarterly"))}\n        def _sh(d):                               # 财年最后一季常没有单独的股数：用前一季的（差不到 1%）\n            c_ = [k for k in sh if sh[k] and _days(k, d) is not None and 0 <= _days(k, d) <= 100]\n            return sh[max(c_)] if c_ else None\n        e = [dict(r, value=_f(r["value"]) / _sh(str(r.get("period_end"))[:10])) for r in nq if _sh(str(r.get("period_end"))[:10])]\n        if e and str(e[-1].get("period_end"))[:10] == str(nq[-1].get("period_end"))[:10]:\n            out["每股收益怎么来的"] = "当季净利润 ÷ 当季稀释股数；和公司公告可能差一两分钱，公司另报「调整后」的以公告为准"\n        else:\n            e = []\n    if e:\n        out["稀释每股收益"] = round(_f(e[-1]["value"]), 2)\n        if _year_ago(e):\n            out["稀释每股收益去年同季"] = round(_f(_year_ago(e)["value"]), 2)\n    ra = _rows(fin, "Revenue", "annual")\n    if len(ra) >= 2:\n        out["近几个财年营收（百万美元）"] = {str(r.get("fiscal_year") or str(r.get("period_end"))[:4]): _m(_f(r["value"])) for r in ra}\n        out["最近财年营收同比"] = _pct(_f(ra[-1]["value"]), _f(ra[-2]["value"]))\n        if len(ra) >= 4:\n            out["三年营收年均增速"] = round(((_f(ra[-1]["value"]) / _f(ra[-4]["value"])) ** (1 / 3) - 1) * 100, 1) if _f(ra[-4]["value"]) > 0 else None\n    ttm = {}\n    for m, k in (("NetIncome", "净利润"), ("OperatingCashFlow", "经营现金流"), ("CapitalExpenditures", "资本开支"), ("ShareBasedCompensation", "股权激励")):\n        r = _rows(fin, m, "ttm")\n        if r:\n            ttm[k] = _m(_f(r[-1]["value"]))\n            ttm["截至"] = str(r[-1].get("period_end"))[:10]\n        else:\n            v4 = _last4(_quarters(fq, fin, m))     # 连着四季才加（股权激励按 ttm 有的公司会被平台退）\n            an = _rows(fin, m, "annual") + _rows(fq, m, "annual")\n            if v4 is not None:\n                ttm[k] = _m(v4)\n            elif an:\n                ttm[k] = _m(_f(an[-1]["value"]))\n                ttm[k + "口径"] = "最近一个财年（四季凑不齐）"\n    if ttm:\n        if "经营现金流" in ttm and "资本开支" in ttm:\n            ttm["自由现金流（扣股权激励）"] = round(ttm["经营现金流"] - abs(ttm["资本开支"]) - (ttm.get("股权激励") or 0), 1)\n        # 最近四季营收：连着四季才加\n        if _last4(rq):\n            rev4 = _last4(rq) / 1e6\n            ttm["营收"] = round(rev4, 1)\n            if "净利润" in ttm:\n                ttm["净利率"] = round(ttm["净利润"] / rev4 * 100, 1)\n            if "自由现金流（扣股权激励）" in ttm:\n                ttm["自由现金流率"] = round(ttm["自由现金流（扣股权激励）"] / rev4 * 100, 1)\n        out["最近四季合计（百万美元）"] = ttm\n    else:\n        out["缺"].append("最近四季现金流")\n    bars = _bars(data.get("market_" + sym) or data.get("market"))\n    if bars:\n        out["现价"] = _f(bars[-1].get("close"))\n        out["现价日期"] = str(bars[-1].get("date"))[:10]\n    out["_bars"] = bars\n    return out\n\n\ndef _reaction(bars, rel):\n    if not bars or not isinstance(rel, dict) or not rel.get("date"):\n        return None\n    d = str(rel["date"])[:10]\n    after = "后" in str(rel.get("timing", "")) or "after" in str(rel.get("timing", "")).lower()\n    idx = None\n    for i, b in enumerate(bars):\n        bd = str(b.get("date"))[:10]\n        if (bd > d) if after else (bd >= d):\n            idx = i\n            break\n    if idx is None or idx == 0:\n        return {"说明": "行情里还没有财报后的那个交易日"}\n    c0, c1 = _f(bars[idx - 1].get("close")), _f(bars[idx].get("close"))\n    return {"看的交易日": str(bars[idx].get("date"))[:10], "前一日收盘": c0, "当日收盘": c1, "涨跌": _s(_pct(c1, c0))}\n\n\ndef _close_on(bars, d):\n    """那一天（休市就往前找最近一个交易日，最多 10 天）的收盘价。"""\n    hit = None\n    for b in bars:\n        bd = str(b.get("date"))[:10]\n        if bd > d:\n            break\n        hit = b\n    if hit is None or (_days(hit.get("date"), d) or 0) > 10:\n        return None\n    return _f(hit.get("close"))\n\n\ndef _split_fix(e, n):\n    """拆股前申报的每股收益换成现在的股数口径：净利润 ÷ 每股收益 = 股数，股数一下翻 1.8 倍以上就是拆股。"""\n    ni = {str(r.get("period_end"))[:10]: _f(r["value"]) for r in n}\n    out, k, prev = [], 1.0, None\n    for r in reversed(e):\n        d, v = str(r.get("period_end"))[:10], _f(r["value"])\n        sh = ni[d] / v if d in ni and abs(v) >= 0.05 else None      # 每股收益只有几分钱时，四舍五入会让股数差很多，不拿它认拆股\n        if sh and sh > 0 and prev:\n            q = prev / sh\n            if q >= 1.8:\n                k *= round(q) if abs(q - round(q)) / q < 0.12 else q\n            elif q <= 0.55:\n                k /= round(1 / q) if abs(1 / q - round(1 / q)) * q < 0.12 else 1 / q\n        if sh and sh > 0:\n            prev = sh\n        out.append(dict(r, value=v / k))\n    return out[::-1]\n\n\ndef _eps_series(fq, fin, bars):\n    """返回（现在的每股收益, 截至, 过去各时点市盈率, 口径）。先用连着四季的合计；凑不齐就用净利润除以股数；再不行用财年。"""\n    rowsq = {"fields": {m: [r for f in (fq, fin) if isinstance(f, dict) for b in ("quarterly", "annual") for r in _rows(f, m, b)] for m in ("NetIncome", "EarningsPerShareDiluted")}}\n    nq, eq_ = _rows(rowsq, "NetIncome", "quarterly"), _rows(rowsq, "EarningsPerShareDiluted", "quarterly")\n    na, ea = _rows(rowsq, "NetIncome", "annual"), _rows(rowsq, "EarningsPerShareDiluted", "annual")\n    both = sorted([dict(r, _b="q") for r in eq_] + [dict(r, _b="a") for r in ea], key=lambda r: str(r.get("period_end")))\n    nall = nq + na\n    if nall and both:\n        # 按季、按年各自配自己的净利润认拆股，再合到一起\n        nk = {("q", str(r.get("period_end"))[:10]): r for r in nq}\n        nk.update({("a", str(r.get("period_end"))[:10]): r for r in na})\n        e2, n2 = [], []\n        for i, r in enumerate(both):\n            d = "%04d" % i\n            x = nk.get((r["_b"], str(r.get("period_end"))[:10]))\n            e2.append(dict(r, _real=r.get("period_end"), period_end=d))\n            if x:\n                n2.append({"period_end": d, "value": x["value"]})\n        both = [dict(r, period_end=r["_real"]) for r in _split_fix(e2, n2)]\n    fx = {"fields": {"EarningsPerShareDiluted": both, "NetIncome": nall}}\n    eq2 = _quarters(fx, None, "EarningsPerShareDiluted")\n    ea2 = [r for r in both if r["_b"] == "a"]\n    w = _windows(eq2)\n    newest = str(eq2[-1].get("period_end"))[:10] if eq2 else ""\n    nqs = _quarters(fx, None, "NetIncome")\n    nw = _windows(nqs)\n    if nw and not (w and w[-1][0] >= nw[-1][0]):     # 平台按季不给每股收益：最近四季净利润 ÷ 股数（股数 = 最近一期净利润 ÷ 每股收益）\n        nd = {(b_, str(r.get("period_end"))[:10]): _f(r["value"]) for b_, rs in (("q", nq), ("a", na)) for r in rs}\n        for r in sorted(both, key=lambda r: (abs(_f(r["value"])) >= 0.3, str(r.get("period_end"))), reverse=True):   # 最近一期、且每股收益不太小的（英特尔 2025 年 −0.06，拿它除股数会偏）\n            v, n_ = _f(r["value"]), nd.get((r["_b"], str(r.get("period_end"))[:10]))\n            if v and n_ and n_ / v > 0:\n                w = [(d, x / (n_ / v)) for d, x in nw]\n                break\n    kind = "最近四季合计"\n    if not w and ea2:\n        w = [(str(r.get("period_end"))[:10], _f(r["value"])) for r in ea2]\n        kind = "最近一个财年"\n    if not w:\n        return None, None, [], None\n    hs = dict((str(r.get("period_end"))[:10], _f(r["value"])) for r in ea2)     # 每个财年一个点，再加最近几个季末\n    hs.update(dict(w))\n    hs = sorted(hs.items())\n    pes = [_close_on(bars, d) / v for d, v in hs if v > 0 and _close_on(bars, d)]\n    return w[-1][1], w[-1][0], pes, kind\n\n\ndef _band(now, hist, name):\n    h = sorted(hist)\n    n = len(h)\n    def at(f):          # 点数少，两个点之间按比例取，不然中间值会贴着上沿（《1492》特斯拉 355 对 357）\n        x = f * (n - 1)\n        i = int(x)\n        return h[i] + (h[min(i + 1, n - 1)] - h[i]) * (x - i)\n    lo, mid, hi = at(.25), at(.5), at(.75)\n    b = {"偏低": round(now * lo, 2), "中间": round(now * mid, 2), "偏高": round(now * hi, 2), "用了几个时点": n, "尺子": "它自己过去的" + name}\n    if name == "市盈率":\n        b["倍数"] = "%.0f~%.0f 倍（中间 %.0f 倍）" % (lo, hi, mid)\n    b["说法"] = "这是按「它自己过去 %d 个财报时点的%s」给的区间，不是现金流折现；业绩变了区间就要变" % (n, name)\n    return b\n\n\ndef _shares(fin, fq):\n    """稀释股数：最近一期、每股收益不太小的那一期，净利润 ÷ 每股收益。"""\n    for b in ("annual", "quarterly"):\n        ni = {str(r.get("period_end"))[:10]: _f(r["value"]) for f in (fin, fq) for r in _rows(f, "NetIncome", b)}\n        for r in sorted(_rows(fin, "EarningsPerShareDiluted", b) + _rows(fq, "EarningsPerShareDiluted", b), key=lambda r: str(r.get("period_end")), reverse=True):\n            d, v = str(r.get("period_end"))[:10], _f(r["value"])\n            if d in ni and abs(v) >= 0.3 and ni[d] / v > 0:\n                return ni[d] / v, d\n    return None, None\n\n\n# V0.33.71（技术 12-30 对照时查到）：ASML 按欧元报账、TSM 按新台币报账还带 ADR 换算，拿美元股价直接去除，市盈率是错的。没有汇率和换股比例，就不报。\n_FX = {"EUR": ("欧元", "ASML SAP STLA RACE SPOT SNY ING SAN BBVA PHG NOK ARGX BNTX E UL STM QGEN CNH BUD AEG ABVX CRTO DB"), "TWD": ("新台币", "TSM UMC ASX CHT HIMX"),\n       "CNY": ("人民币", "BABA PDD JD BIDU NTES TCOM BILI NIO LI XPEV TME BEKE ZTO VIPS YUMC HTHT EDU TAL IQ KC WB QFIN FUTU LU MNSO GDS ATAT HSAI"), "JPY": ("日元", "TM HMC SONY MUFG SMFG MFG NMR TAK ORIX IX"),\n       "KRW": ("韩元", "KB SHG WF PKX SKM KEP LPL KT CPNG_"), "INR": ("印度卢比", "HDB IBN WIT RDY MMYT_"), "DKK": ("丹麦克朗", "NVO"), "SEK": ("瑞典克朗", "ERIC"), "NOK": ("挪威克朗", ""),\n       "GBP": ("英镑", "GSK BCS LYG NWG RELX PSO WPP NGG BTI VOD_"), "BRL": ("巴西雷亚尔", "ITUB BBD ABEV BSBR SBS GGB SUZ ELP CIG"), "MXN": ("墨西哥比索", "AMX FMX KOF CX_ TV PAC ASR OMAB"),\n       "CAD": ("加元", "RY TD BMO BNS CM ENB SU CNQ TRP CP CNI MFC SLF BCE TU GIB IMO_ CVE FTS QSR_"), "CHF": ("瑞士法郎", "UBS_ ONON"), "ZAR": ("南非兰特", ""), "ILS": ("以色列新谢克尔", ""), "HKD": ("港元", ""), "AUD": ("澳元", "")}\n_FX_ZH = {k: v[0] for k, v in _FX.items()}\n_FX_OF = {t: k for k, v in _FX.items() for t in v[1].split() if not t.endswith("_")}\n\n\ndef foreign(sym, *fins):\n    """这家公司按哪种钱报账。平台的财务数据里写了币种就以它为准；没写，才看上面那张名单。美元返回空。"""\n    seen = set()\n    for f in fins:\n        if not isinstance(f, dict):\n            continue\n        rows = [f] + [r for v in (f.get("fields") or {}).values() if isinstance(v, list) for r in v if isinstance(r, dict)]\n        for r in rows:\n            for k in ("currency", "currency_code", "reporting_currency", "reported_currency", "unit"):\n                u = str(r.get(k) or "").upper().split("/")[0].strip()\n                if u == "USD" or u in _FX:\n                    seen.add(u)\n    if seen:\n        return next((_FX_ZH[u] for u in sorted(seen) if u != "USD"), "")\n    return _FX_ZH.get(_FX_OF.get(str(sym or "").upper(), ""), "")\n\n\ndef _quick(sym, data, p):\n    """「值多少钱」快答：现价、最近四季每股收益和市盈率、一年高低点、营收增速，加上检索到的分析师平均目标价。"""\n    data = normalize(data)\n    o = _one(sym, data)\n    bars = o.pop("_bars")\n    fq = data.get("finq_" + sym) or data.get("fin_q")\n    fin = data.get("fin_" + sym) or data.get("financials")\n    res = {"代码": sym}\n    px = o.get("现价")\n    if px:\n        res["现价"] = px\n        res["现价日期"] = o.get("现价日期")\n        yr = [b for b in bars if str(b.get("date"))[:10] >= str(_shift_year(o.get("现价日期")))]\n        closes = [_f(b.get("close")) for b in yr if _f(b.get("close"))]\n        if closes:\n            hi, lo = max(closes), min(closes)\n            res["一年最高收盘"], res["一年最低收盘"] = hi, lo\n            res["离一年高点"] = _s(_pct(px, hi))\n    eps4, end4, hist, base = _eps_series(fq, fin, bars)\n    fc_ = foreign(sym, fq, fin)\n    if fc_:                                       # 股价是美元、每股收益不是：不除\n        res["市盈率没报"] = "%s 的财报按%s算，股价是美元，直接除是错的；美股的一份还可能不等于一股。要市盈率，用联网查到的（写来源、日期），不自己除" % (sym, fc_)\n        eps4, hist, p = None, [], dict(p, _no_band=True)\n    if eps4 is not None:\n        res["每股收益"], res["每股收益口径"], res["截至"] = round(eps4, 2), base, end4\n        if eps4 <= 0:\n            res["市盈率"] = "亏损，没有市盈率"\n        elif px:\n            res["市盈率"] = round(px / eps4, 1)\n            if px / eps4 < 2:                     # 不到 2 倍，多半是口径没对上，宁可不报\n                res["市盈率"] = None\n                res["市盈率没报"] = "算出来不到 2 倍，多半是拆股或口径没对上，先不报；不自己另算一个"\n        if res.get("市盈率"):\n            res["市盈率只认这一个"] = "已经核过拆股和口径；不自己另算，不写第二个倍数，也不写「对不上」「另一计算结果」"\n    band = None\n    if p.get("_no_band"):\n        hist = []\n    if eps4 and eps4 > 0 and len(hist) >= 3:\n        band = _band(eps4, hist, "市盈率")\n    if band is None and not p.get("_no_band"):      # 平台没给每股收益：净利润也能当同一把尺子（股价 ÷ 净利润，默认股数没大变）\n        nw = _windows(_quarters(fq, fin, "NetIncome"))\n        na = [(str(r.get("period_end"))[:10], _f(r["value"])) for r in _rows(fin, "NetIncome", "annual")]\n        now = nw[-1] if nw else (na[-1] if na else None)\n        nh = [_close_on(bars, d) / v for d, v in (nw if len(nw) >= 3 else na) if v > 0 and _close_on(bars, d)]\n        if now and now[1] > 0 and len(nh) >= 3 and eps4 is None:\n            band = _band(now[1], nh, "市盈率")\n            band.pop("倍数", None)\n            band["提醒"] = "平台没给每股收益，按净利润算的，默认股数没大变；这几年增发、回购或拆股多的公司会有偏差"\n    if band is None and not p.get("_no_band"):      # 亏损、或每股收益凑不齐：换成「市值是营收的几倍」这把尺子\n        rv = _windows(_quarters(fq, fin, "Revenue")) or [(str(r.get("period_end"))[:10], _f(r["value"])) for r in _rows(fin, "Revenue", "annual")]\n        rh = [(_close_on(bars, d) / v) for d, v in rv if v > 0 and _close_on(bars, d)]\n        if len(rh) >= 3 and rv[-1][1] > 0:\n            band = _band(rv[-1][1], rh, "市销率")\n            band["提醒"] = "按股数没大变算的；这几年增发或回购多的公司会有偏差"\n    if band:\n        res["按它自己过去的估值算的合理价"] = band\n        if px:\n            res["现价落在哪"] = "比它自己过去贵" if px > band["偏高"] else ("比它自己过去便宜" if px < band["偏低"] else "在它自己过去的区间里")\n            res["现价比中间价"] = _s(_pct(px, band["中间"]))\n            if px < band["中间"] * 0.67:\n                band["必须跟着说"] = "过去给的倍数高，是因为那几年增长快；增长慢下来倍数会降，所以这个价的前提是增长还能像过去那样"\n            elif px > band["中间"] * 1.5:\n                band["必须跟着说"] = "现价押的是以后赚得比现在多很多；赚不到，价格会往这个区间靠"\n    elif not p.get("_no_band"):\n        res["缺"] = "历史每股收益和营收都凑不满 3 个时点，给不了合理价区间；改用分析师平均目标价说，并照实说明"\n    for k in ("营收同比", "净利润同比", "毛利率", "最近财年营收同比", "三年营收年均增速"):\n        if o.get(k) is not None:\n            res[k] = o[k]\n    t = (p.get("target") or {}).get(sym) if isinstance(p.get("target"), dict) else None\n    if isinstance(t, dict) and _f(t.get("avg")) and px:\n        res["分析师平均目标价"] = _f(t["avg"])\n        res["目标价比现价"] = _s(_pct(_f(t["avg"]), px))\n        res["目标价来源"] = "%s（%s）" % (t.get("source", "没写"), t.get("date", "没写日期"))\n        if _f(t.get("forward_pe")):\n            res["预期市盈率"] = _f(t["forward_pe"])\n    zh = "%s 现价 %s（%s）" % (sym, res.get("现价", "—"), res.get("现价日期", ""))\n    if isinstance(res.get("市盈率"), str):\n        zh += "，最近四季亏损（每股 %s），市盈率没有意义%s" % (res["每股收益"], "" if res.get("预期市盈率") else "；预期市盈率（查到就写数、来源、日期，没查到就写「没查到」）")\n    if isinstance(res.get("市盈率"), float):\n        zh += "，%s每股收益 %s，市盈率 %s 倍" % ("最近四季" if res["每股收益口径"] == "最近四季合计" else "最近一个财年", res["每股收益"], res["市盈率"])\n    if res.get("预期市盈率"):\n        zh += "，预期市盈率 %s 倍" % res["预期市盈率"]\n    if res.get("营收同比") is not None:\n        zh += "；最近一季营收同比 %s" % _s(res["营收同比"])\n    if res.get("离一年高点"):\n        zh += "；离一年高点 %s" % res["离一年高点"]\n    if band:\n        zh += "；按%s%s，合理价大约 %s~%s，现价%s" % (band["尺子"], ("（%s）" % band["倍数"]) if band.get("倍数") else "", band["偏低"], band["偏高"], res.get("现价落在哪", ""))\n        if band.get("必须跟着说"):\n            zh += "（" + band["必须跟着说"] + "）"\n    if res.get("分析师平均目标价"):\n        zh += "；分析师平均目标价 %s，比现价 %s（%s）" % (res["分析师平均目标价"], res["目标价比现价"], res["目标价来源"])\n    res["中文"] = zh + "。"\n    return res\n\n\ndef _levels(sym, data, bars, p):\n    """走势和支撑压力：直接用技术面那支程序，和用户单问「能不能买」时是同一套价位。"""\n    try:\n        import key_levels\n    except Exception:\n        return None\n    mk = data.get("market_" + sym) or data.get("market")\n    if not bars or not isinstance(mk, dict):\n        return None\n    cut = str(_shift_year(str(bars[-1].get("date"))[:10]))\n    one = dict(mk)\n    for k in ("bars", "data", "rows", "candles", "items", "prices", "results"):\n        if isinstance(one.get(k), list):\n            one[k] = [b for b in one[k] if str(b.get("date"))[:10] >= cut]\n            break\n    d = {"market": one}\n    intra = data.get("intraday_" + sym) or data.get("intraday")\n    if intra:\n        d["intraday"] = intra\n    try:\n        r = key_levels.main(d, {"symbol": sym, "need": "levels", "lang": str(p.get("lang") or "zh"), "_raw": 1})\n    except Exception:\n        return None\n    if not isinstance(r, dict) or r.get("error"):\n        return None\n    for k, v in r.items():\n        if k.startswith("位置一行"):\n            return v\n    return None\n\n\ndef _company(sym, data, p):\n    """「这家公司怎么样」：生意、贵不贵、走势和支撑压力，一次给全。"""\n    raw, data = data, normalize(data)\n    q = _quick(sym, data, dict(p, _no_band=True))      # 只报市盈率，不报合理价：合理价只由估值那张给，免得两处不一样\n    o = _one(sym, data)\n    bars = o.pop("_bars")\n    res = {"代码": sym, "贵不贵": q, "生意": o}\n    zh = q.get("中文", "")\n    t = o.get("最近四季合计（百万美元）") or {}\n    more = [("毛利率", o.get("毛利率")), ("营业利润率", o.get("营业利润率")), ("最近四季净利率", t.get("净利率")), ("最近四季自由现金流率（扣股权激励）", t.get("自由现金流率"))]\n    if o.get("毛利率") is None:\n        res["毛利率"] = "这家公司没单列毛利，改看营业利润率"\n    more = ["%s %s%%" % kv for kv in more if kv[1] is not None]\n    if more:\n        zh += "生意：" + "，".join(more) + "。"\n    lv = _levels(sym, raw, _bars(raw.get("market_" + sym) or raw.get("market")), p)      # 它自己会换拆股，给原始的\n    if lv:\n        res["走势和支撑压力"] = lv\n        zh += "走势：" + str(lv.get("中文", ""))\n    else:\n        res["缺走势"] = "走势和支撑压力没算出来（缺行情或缺 key_levels.py）；照实说没取到，不要编价位"\n    res["中文"] = zh\n    try:                                              # V0.30.8：分块写好，生意、风险两块留给回答时填\n        pe = "亏损，没有市盈率；预期市盈率（查到写数和来源，没查到就写没查到）" if isinstance(q.get("市盈率"), str) else ("%s 倍" % q["市盈率"] if q.get("市盈率") else "没取到")\n        rev = "营收同比 %s" % _s(q["营收同比"]) if q.get("营收同比") is not None else ""\n        np_ = "净利润同比 %s" % _s(q["净利润同比"]) if q.get("净利润同比") is not None else ""\n        L = ["**（一句话判断：这家公司现在好不好、股价贵不贵）**", "", "- **靠什么赚钱：** （一句话）", "- **最近一季：** %s" % ("，".join(x for x in (rev, np_) if x) or "没取到"), "- **市盈率：** " + pe]\n        if lv:\n            L.append("- **走势：** %s，现价 %s，比一年内最高低 %s" % ({"上涨": "在涨", "下跌": "在跌", "震荡": "上上下下，没方向"}.get(lv.get("日线"), lv.get("日线")), lv.get("现价"), str(lv.get("离一年内最高")).lstrip("-")))\n            L.append("- **上面的压力：** %s" % (lv.get("上方最近阻力") or "一年内没有"))\n            L.append("- **下面的支撑：** " + ("收盘低于 %s，走势就坏了" % lv["下方保护线"] if lv.get("下方保护线") else "一直在跌，还没跌出站得住的位置"))\n        L += ["", "**最大的风险：** （一句话）"]\n        if lv:                  # V0.30.74：英特尔那题只下判断、没说现在做什么（《1661》第 3 题）\n            L += ["", "**现在怎么做**", "- **还没买的：** %s想动手，就问我「现在能买吗」，我给你算买价、股数和止损。" % ("它还没走强，先不急。" if lv.get("日线") != "上涨" else "别当天追。"), "- **已经拿着的：** " + ("收盘低于 %s 就卖。没破就先拿着。" % lv["下方保护线"] if lv.get("下方保护线") else "告诉我买价和股数，我给你算卖在哪。")]\n        L += ["", "**接下来盯什么：** （一件事，写清什么时候）"]\n        res["回答就照这个写（分段、分行照抄；括号里的你来填，数字一个不改）"] = "\\n".join(L)\n    except Exception:\n        pass\n    return res\n\n\ndef _shift_year(d):\n    try:\n        y, m, dd = str(d)[:10].split("-")\n        return "%04d-%s-%s" % (int(y) - 1, m, dd)\n    except Exception:\n        return "0000-00-00"\n\n\ndef main(data=None, params=None):\n    try:\n        p = dict(params or {})\n        bad = [k for k in p if k not in ALLOWED]\n        if bad:\n            return {"error": "不认识的参数：" + "、".join(bad), "能用的": sorted(ALLOWED)}\n        data = data or {}\n        syms = [str(s).upper() for s in (p.get("symbols") or [])]\n        if not syms:\n            syms = sorted({k.split("_", 1)[1].upper() for k in data if "_" in k and k.split("_", 1)[0] in ("fin", "finq", "market", "intraday") and k != "fin_q"})\n        if not syms:\n            return {"error": "没认出是哪几家", "怎么办": "数据集 key 写成 fin_NVDA / finq_NVDA / market_NVDA，或传 symbols"}\n        mode = p.get("mode") or ("compare" if len(syms) > 1 else "earnings")\n        if mode == "quick":\n            return _quick(syms[0], data, p)\n        if mode == "company":\n            each = [_company(x, data, p) for x in syms[:3]]\n            return each[0] if len(each) == 1 else {"每家": each, "中文": "\\n".join(x["中文"] for x in each)}\n        en = str(p.get("lang") or "").lower() == "en"\n        res = {"模式": "财报速读" if mode == "earnings" else "并排比", "每家": []}\n        zh = []\n        raw, data = data, normalize(data)\n        for s in syms:\n            o = _one(s, raw if mode == "earnings" else data)      # 财报那天报的每股收益要和当时的预期比，用当时的口径\n            o.pop("_bars")\n            bars = _bars(data.get("market_" + s) or data.get("market"))\n            if mode == "earnings":\n                c = (p.get("consensus") or {}).get(s) or {}\n                g_ = (p.get("guidance") or {}).get(s) or {}\n                def _web(x, *keys):               # V0.30.45：B-1225-23，没检索也写出了预期，4 遍数还不一样；光看有没有链接拦不住，要交网页原文，原文里得真有这个数\n                    q_ = str(x.get("quote") or "")\n                    if not str(x.get("url") or "").startswith("http") or 0 < len(q_) < 12:\n                        return False\n                    if not q_:                    # V0.30.48：只有链接也收（测试-3 核过，数是对的，是模型自带搜索查到的），链接跟在数后面，用户点得开就能核\n                        return True\n                    ns = [float(v.replace(",", "")) for v in _re9.findall(r"\\d[\\d,]*\\.?\\d*", q_) if v.replace(",", "").replace(".", "")]\n                    for k_ in keys:\n                        v_ = x.get(k_)\n                        for w_ in (v_ if isinstance(v_, (list, tuple)) else [v_]):\n                            w_ = _f(w_)\n                            if w_ is None or k_ == "next_q_revenue" and _pct_words(q_):\n                                continue\n                            if not any(abs(n_ * m_ - w_) <= abs(w_) * .006 for n_ in ns for m_ in (1, 100, 1000, .001, 1e-6)):\n                                return False\n                    return True\n                nosrc = [n_ for n_, x_ in (("市场预期", c), ("下季指引", g_)) if x_ and not _web(x_, *(("revenue", "eps") if x_ is c else ("next_q_revenue",)))]   # V0.30.25：小星没检索就自己填了预期（《1580》）；没有网页链接的一律不收\n                if not _web(c, "revenue", "eps"):\n                    c = {}\n                if not c and str(p.get("searched")).lower() not in ("true", "1", "2") and not en and len(syms) == 1:   # V0.30.25：先出整份，它就不去检索了（V0.30.19～24 财报题次次没有预期）\n                    return {"还差一步，先别回答": "超没超预期、下季指引，只能靠公开检索，程序里没有。现在调两次 平台的联网检索（类型 news），这一步只检索、不跑程序：①「%s latest quarter earnings beat estimates EPS revenue consensus」②「%s earnings guidance next quarter revenue gross margin」。" % (s, s),\n                            "检索完再调一次这个程序": "同样的 datasets；params_json 里把查到的填进 actual_eps（这季实际每股收益）、consensus 和 guidance，每个都带网页链接 url 和网页里写这个数的那句原文 quote（原文里没有这个数，程序不收），再加 \\"searched\\":true。真的一样都没搜到，就只加 \\"searched\\":true，程序给整份",\n                            "已经取到": "营收 %s 百万美元、每股收益 %s（数是好的，整份等下一次调用给）" % (o.get("营收（百万美元）"), o.get("稀释每股收益"))}\n                if not c and str(p.get("searched")) != "2" and not en and len(syms) == 1:   # V0.30.74：苹果 3 遍里 2 遍只写「没有可核实的来源」，第 3 遍却查得到（《1663》第七节）；没查到的，换个问法再查一次\n                    return {"还差一步，先别回答": ("你填的市场预期没收：网页原文（quote）里要有这个数，还要有网页链接。" if nosrc else "") + "市场预期和下季指引多半查得到，换个问法再查一次（平台的联网检索，两句一起发）：①「%s quarterly results revenue EPS topped analysts estimates LSEG FactSet」②「%s CFO guidance next quarter revenue growth outlook」。" % (s, s),\n                            "检索完再调一次这个程序": "同样的 datasets；查到的填进 consensus 和 guidance（带 url 和 quote），\\"searched\\" 填 2。这回真没查到，也填 \\"searched\\":2，程序给整份；那时才许写「这次没查到市场预期」"}\n                ae = _f((p.get("actual_eps") or {}).get(s))\n                if ae is None:\n                    ae = o.get("稀释每股收益")\n                vs = {}\n                if _f(c.get("revenue")) and o.get("营收（百万美元）"):\n                    vs["营收比预期"] = _s(_pct(o["营收（百万美元）"], _f(c["revenue"])))\n                if _f(c.get("eps")) and ae is not None:\n                    vs["每股收益比预期"] = _s(_pct(ae, _f(c["eps"]))) if _f(c["eps"]) > 0 else "预期为负，看差额：%+.2f" % (ae - _f(c["eps"]))\n                if c:\n                    vs["预期来源"] = "%s（%s）" % (c.get("source", "没写"), c.get("date", "没写日期"))\n                else:\n                    o["缺"].append("市场预期（没传 consensus）")\n                    # V0.30.3：苹果那题两版都答「没核实到预期，不能判断超没超」（《1518》《1540》第 11 题）\n                    res["写之前先补一次（只补这一次）"] = "公开检索「%s 最近这季 earnings beat estimates EPS revenue consensus」，发布当天的新闻里就有实际和预期；拿到后带上链接和原文（quote）再调一次程序，由程序算超了多少；没查到就照实写没查到，不许自己写一个数" % s\n                if ae is not None:\n                    o["稀释每股收益"] = ae\n                o["和预期比"] = vs or "没传预期，不能说超没超预期"\n                g = dict(g_) if _web(g_, "next_q_revenue") else {}\n                if g and not _web(g, "consensus_next_q_revenue"):   # 指引和预期常在两篇里：预期对不上原文，只去掉「比预期」那一截\n                    g.pop("consensus_next_q_revenue", None)\n                if nosrc:\n                    res["这几样没采用"] = "、".join(nosrc) + "：没给网页链接，或者给的原文（quote）里没有这个数。先公开检索再填；搜不到就写没查到，不许凭印象写"\n                rng = g.get("next_q_revenue")\n                if isinstance(rng, (list, tuple)) and rng:\n                    mid = sum(_f(x) for x in rng) / len(rng)\n                    gi = {"下季营收指引（百万美元）": rng, "中值": round(mid, 1)}\n                    if _f(g.get("consensus_next_q_revenue")):\n                        gi["中值比市场预期"] = _s(_pct(mid, _f(g["consensus_next_q_revenue"])))\n                    if g.get("source"):\n                        gi["来源"] = g["source"]\n                    o["指引"] = gi\n                rr = _reaction(bars, (p.get("release") or {}).get(s))\n                if rr:\n                    o["财报后股价"] = rr\n                t = "%s %s：营收 %s 百万美元，同比 %s、环比 %s" % (s, o.get("最新一季", "最新一季"), o.get("营收（百万美元）", "—"), _s(o.get("营收同比")), _s(o.get("营收环比")))\n                if o.get("净利润（百万美元）") is not None:\n                    t += "；净利润 %s 百万美元，同比 %s" % (o["净利润（百万美元）"], _s(o.get("净利润同比")))\n                if o.get("毛利率") is not None:\n                    t += "；毛利率 %s%%%s" % (o["毛利率"], ("（去年同季 %s%%）" % o["毛利率去年同季"]) if o.get("毛利率去年同季") is not None else "")\n                if o.get("稀释每股收益") is not None:\n                    t += "；稀释每股收益 %s%s" % (o["稀释每股收益"], ("（去年同季 %s）" % o["稀释每股收益去年同季"]) if o.get("稀释每股收益去年同季") is not None else "")\n                if o.get("净利率") is not None:\n                    t += "；净利率 %s%%%s" % (o["净利率"], ("（去年同季 %s%%）" % o["净利率去年同季"]) if o.get("净利率去年同季") is not None else "")\n                if isinstance(vs, dict) and vs.get("营收比预期"):\n                    t += "；营收比预期 %s" % vs["营收比预期"]\n                if isinstance(vs, dict) and vs.get("每股收益比预期"):\n                    t += "，每股收益比预期 %s" % vs["每股收益比预期"]\n                if o.get("指引", {}).get("中值比市场预期"):\n                    t += "；下季营收指引中值比预期 %s" % o["指引"]["中值比市场预期"]\n                if rr and rr.get("涨跌"):\n                    t += "；财报后 %s 收盘 %s" % (rr["看的交易日"], rr["涨跌"])\n                try:\n                    has = isinstance(vs, dict) and (vs.get("营收比预期") or vs.get("每股收益比预期"))\n                    yi = lambda x: "%.1f 亿美元" % (float(x) / 100.0) if x is not None else "—"\n                    hd_ = "**（一句话下结论：这季好不好。没查到预期，就按同比和下季指引下结论，不写「无法判断」）**"\n                    if has:                       # V0.30.75：预期明明查到了，小星 3 遍都扔掉、改说「没有可靠核实」（12-27 新测试-1）；第一句由程序写死\n                        a_, b_ = str(vs.get("营收比预期") or ""), str(vs.get("每股收益比预期") or "")\n                        lo_ = [x for x in (a_, b_) if x.startswith("-") or x.startswith("预期为负")]\n                        hd_ = "**这季%s：%s。**（后面接一句：这季好不好、为什么）" % ("超过市场预期" if not lo_ else "没到市场预期" if len(lo_) == len([x for x in (a_, b_) if x]) else "一半超、一半没到市场预期", "，".join(x for x in ("营收比预期 " + a_ if a_ else "", "每股收益比预期 " + b_ if b_ else "") if x))\n                    L = [hd_, "", "- **营收：** %s，同比 %s%s" % (yi(o.get("营收（百万美元）")), _s(o.get("营收同比")), "，比预期 %s（[%s](%s)）" % (vs["营收比预期"], vs["预期来源"], c.get("url")) if has and vs.get("营收比预期") else "，市场预期没查到"),\n                         "- **每股收益：** %s%s%s" % (o.get("稀释每股收益", "（补查后写）"), "，去年同季 %s" % o["稀释每股收益去年同季"] if o.get("稀释每股收益去年同季") is not None else "", "，比预期 %s" % vs["每股收益比预期"] if has and vs.get("每股收益比预期") else "，市场预期没查到"),\n                         "- **毛利率：** %s" % ("%s%%%s" % (o["毛利率"], "，去年同季 %s%%" % o["毛利率去年同季"] if o.get("毛利率去年同季") is not None else "") if o.get("毛利率") is not None else "没取到（补查后写；公司不单列就说不单列）"),\n                         "- **下一季怎么说：** " + ("公司给的营收指引是 %s，中间值 %s（[%s](%s)）。" % ("～".join(yi(x) for x in rng), ("比市场预期 " + o["指引"]["中值比市场预期"]) if o["指引"].get("中值比市场预期") else "和市场预期比没查到", g.get("source", "来源"), g.get("url")) if o.get("指引") else "这次没查到公司的指引。"),\n                         "- **股价反应：** %s" % ("财报后 %s 收盘 %s" % (rr["看的交易日"], rr["涨跌"]) if rr and rr.get("涨跌") else "（没取到就写没取到）"),\n                         ] + (["- **数从哪来：** 营收和利润来自公司财报；市场预期来自 [%s](%s)%s。%s" % (vs["预期来源"], c.get("url"), ("；下季指引来自 [%s](%s)" % (g["source"], g.get("url"))) if g.get("source") else "", "" if c.get("quote") and (g.get("quote") or not g.get("source")) else "预期和指引来自网页，要紧的请点开链接看一眼。")] if isinstance(vs, dict) and vs.get("预期来源") else ["- **数从哪来：** 营收和利润来自公司财报。市场预期这次没查到，所以不说超没超预期。"]) + [\n                         "", "**拉动的是：** （哪块业务，一句话）", "**要小心的是：** （最大的疑点：下季毛利率往下、哪块业务放慢、利润里有没有一次性的钱，一句话）"]\n                    o["回答就照这个写（分段、分行照抄；括号里的你来填，数字一个不改）"] = "\\n".join(L)\n                    if has or o.get("指引"):\n                        o["这几个数已经查到了"] = "带网页链接的市场预期、下季指引就是查到的，照写、带上链接；不许再说「没核实」「没有可靠来源」"\n                except Exception:\n                    pass\n                zh.append(t + "。")\n            else:\n                mc = _f((p.get("market_cap") or {}).get(s))\n                tt = o.get("最近四季合计（百万美元）") or {}\n                if mc:\n                    if tt.get("净利润") and tt["净利润"] > 0:\n                        o["市盈率（最近四季）"] = round(mc / tt["净利润"], 1)\n                    if tt.get("自由现金流（扣股权激励）") and tt["自由现金流（扣股权激励）"] > 0:\n                        o["市现率（自由现金流）"] = round(mc / tt["自由现金流（扣股权激励）"], 1)\n                zh.append("%s：最近一季营收同比 %s；最近四季净利率 %s、自由现金流率 %s%s" % (\n                    s, _s(o.get("营收同比")), ("%s%%" % tt["净利率"]) if tt.get("净利率") is not None else "—",\n                    ("%s%%" % tt["自由现金流率"]) if tt.get("自由现金流率") is not None else "—",\n                    ("；市盈率 %s" % o["市盈率（最近四季）"]) if o.get("市盈率（最近四季）") else "") + "。")\n            if not o["缺"]:\n                o.pop("缺")\n            res["每家"].append(o)\n        if mode == "earnings" and len(res["每家"]) == 1:      # 整份挪到最前面\n            k_ = next((x for x in res["每家"][0] if x.startswith("回答就照这个写")), None)\n            if k_ and not en:\n                res = {k_: res["每家"][0].pop(k_), **res}\n        if mode == "compare":\n            keys = [("最近一季营收同比", lambda o: o.get("营收同比")), ("三年营收年均增速", lambda o: o.get("三年营收年均增速")),\n                    ("最近四季净利率", lambda o: (o.get("最近四季合计（百万美元）") or {}).get("净利率")),\n                    ("最近四季自由现金流率", lambda o: (o.get("最近四季合计（百万美元）") or {}).get("自由现金流率"))]\n            win = {}\n            for name, fn in keys:\n                vals = [(fn(o), o["代码"]) for o in res["每家"] if fn(o) is not None]\n                if len(vals) >= 2:\n                    win[name] = max(vals)[1]\n            res["各项谁高"] = win\n            ends = {o["代码"]: (o.get("最近四季合计（百万美元）") or {}).get("截至") for o in res["每家"]}\n            if len(set(v for v in ends.values() if v)) > 1:\n                res["口径提醒"] = "几家财季截止日不同：%s，比的是各自最近四季" % "、".join("%s %s" % kv for kv in ends.items())\n        if any(x.startswith("回答就照这个写") for x in res):\n            zh = []\n            res["单位"] = "百万美元；实际数来自公司向 SEC 的申报，经平台财务数据集"\n        else:\n            res["中文"] = "".join(zh) + "（单位百万美元；实际数来自公司向 SEC 的申报，经平台财务数据集）"\n        if en:\n            res.pop("中文", None)\n            res["English"] = "Figures computed above (USD millions, from SEC filings via the platform dataset); write the answer in English from them."\n        return res\n    except Exception as e:\n        return {"error": "没算成", "原因": type(e).__name__ + ": " + str(e)[:200]}\n')
# -*- coding: utf-8 -*-
"""估值一次跑完（2026-12-22）：数据体检 → 折现率按这家公司算 → 现金流折现。一次 execute_python 调完，模型不自己算。

为什么有这个文件：估值、研报原来要模型自己把取来的数挑出来、换单位、再传给计算器，常出三种错
（借款太旧、单位错、拆股没对齐），而且折现率所有公司都用 9%。这里把三步串起来，口径写死。

用法：main(data, params)
  data:   {"market": 这只票的日线（最近 2 年，用来拿现价和算 beta）, "bench": SPY 日线（同一段，可不给）,
           "financials": 平台财务数据集（type=financial；有就优先用，Revenue annual×4、OperatingCashFlow ttm、CapitalExpenditures ttm、ShareBasedCompensation ttm）
           "fin_q": 同上另一份，只放按季的（Revenue quarterly×5、NetIncome quarterly×5、ShareBasedCompensation quarterly×4），算最新一季同比环比；股权激励按季 4 期由程序加成最近四季}
  params:
    items         同 data_check（经营现金流 operating_cf、资本开支 capex、股权激励 sbc、借款 debt、租赁负债 lease、
                  现金 cash、稀释股数 shares，各带 unit / period_end / period / source）
    revenue_hist  近 4 个财年营收（从早到晚）；revenue_hist_unit
    eps_hist、splits   给了就顺手算历史市盈率区间（同 data_check）
    as_of         今天（美东）
    deduct_sbc    股权激励当成本扣掉（默认 true）
    rf_pct        无风险利率，默认 4.25（十年期美债大约水平，写明是默认）
    erp_pct       股票风险溢价，默认 4.5（达摩达兰每年初公布的美股隐含风险溢价大致在 4%~5%）
    growth_pct / terminal_pct   用户自己给了假设才传
"""
import math

import re

ALLOWED = {"lang", "report", "tries", "news", "name_en", "with_plan", "detail", "items", "revenue_hist", "revenue_hist_unit", "eps_hist", "splits", "as_of", "deduct_sbc", "rf_pct", "erp_pct", "eps_next", "eps_next_note", "pe_exit",
           "growth_pct", "terminal_pct", "discount_pct", "lang"}


def _bars(x):
    if isinstance(x, dict):
        for k in ("bars", "data", "rows", "candles", "items", "prices", "results"):
            if isinstance(x.get(k), list):
                return x[k]
    return x if isinstance(x, list) else []


def _weekly(bars):
    out, last = {}, None
    for b in bars:
        d = str(b.get("date") or "")[:10]
        if not d or b.get("close") is None:
            continue
        import datetime as dt
        y, w, _ = dt.date.fromisoformat(d).isocalendar()
        out[(y, w)] = float(b["close"])
    ks = sorted(out)
    return {k: out[k] for k in ks}


def _beta(stock, bench):
    a, b = _weekly(stock), _weekly(bench)
    ks = [k for k in a if k in b]
    if len(ks) < 52:
        return None
    ra = [a[ks[i]] / a[ks[i - 1]] - 1 for i in range(1, len(ks))]
    rb = [b[ks[i]] / b[ks[i - 1]] - 1 for i in range(1, len(ks))]
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    var = sum((y - mb) ** 2 for y in rb)
    return cov / var if var else None


FIN_MAP = {"InterestExpense": "interest", "OperatingCashFlow": "operating_cf", "CapitalExpenditures": "capex", "NetIncome": "net_income", "Revenue": "revenue",
           "StockBasedCompensation": "sbc", "ShareBasedCompensation": "sbc"}


def _from_financials(fin):
    """把平台财务数据集（{"fields": {"Revenue": [...], ...}}）换成体检认得的 items。value 是字符串、最新一期在最前。"""
    out = {"items": [], "revenue_hist": [], "quarter": {}}
    if not isinstance(fin, dict):
        return out
    fields = fin.get("fields") or {}
    for metric, rows in fields.items():
        if not isinstance(rows, list) or not rows:
            continue
        name = FIN_MAP.get(metric)
        if metric.startswith("EarningsPerShare") or metric == "DilutedEPS":
            continue                     # 每股收益只给「自己过去的市盈率」那把尺子用，不进百万美元的表
        if metric == "Revenue":
            ann = [r for r in rows if str(r.get("basis")) == "annual"]
            if len(ann) >= 2:
                ann.sort(key=lambda r: str(r.get("period_end")))
                out["revenue_hist"] = [float(r["value"]) for r in ann[-4:]]
        q = fin_run._quarters({"fields": {metric: rows}}, None, metric)     # 缺第四季就用全年减前三季补上
        ya, pv = fin_run._year_ago(q), fin_run._back(q, 75, 105)
        if q and ya:
            try:
                a, b = float(q[-1]["value"]), float(ya["value"])
                out["quarter"][metric] = {"最新一季": "%s %s（截至 %s）" % (q[-1].get("fiscal_year", ""), q[-1].get("fiscal_period", ""), str(q[-1].get("period_end"))[:10]),
                                          "值（百万美元）": round(a / 1e6, 1), "去年同季（百万美元）": round(b / 1e6, 1),
                                          "同比": ("%+.1f%%" % ((a / b - 1) * 100)) if b > 0 else "去年同季为负，不算同比"}
                if pv and float(pv["value"]) > 0:
                    out["quarter"][metric]["环比"] = "%+.1f%%" % ((a / float(pv["value"]) - 1) * 100)
            except Exception:
                pass
        if not name:
            continue
        v4 = fin_run._last4(q)
        cand = [x for x in rows if str(x.get("basis")) == "ttm"]
        if not cand and not (name in ("sbc", "operating_cf", "capex", "interest") and v4 is not None):
            cand = sorted([x for x in rows if str(x.get("basis")) == "annual"], key=lambda x: str(x.get("period_end")), reverse=True)
        if not cand:      # 只有按季的（fin_q 那份）：流量项有 4 季就加成最近四季合计，其余只拿来算同比环比
            if name in ("sbc", "operating_cf", "capex", "interest") and v4 is not None:
                out["items"].append({"name": name, "value": v4, "unit": "美元", "period": "ttm",
                                     "period_end": str(q[-1].get("period_end") or "")[:10], "source": "公司披露（平台财务数据集，最近四季相加）"})
            continue
        r = cand[0]
        try:
            v = float(r.get("value"))
        except Exception:
            continue
        b = str(r.get("basis") or "")
        out["items"].append({"name": name, "value": v, "unit": "美元", "period": "ttm" if b == "ttm" else ("fy" if b == "annual" else b),
                             "period_end": str(r.get("period_end") or "")[:10], "source": "公司披露（平台财务数据集 %s）" % (r.get("source_form") or "")})
    return out


BAL = {"CashAndCashEquivalentsAtCarryingValue": ("cash_and_equivalents", "美元"), "OperatingLeaseLiability": ("lease", "美元"), "WeightedAverageDilutedShares": ("shares", "股")}


def _latest(fd, metric):
    rows = [r for r in (fd.get(metric) or []) if str(r.get("basis")) in ("quarterly", "annual") and r.get("value") not in (None, "")]
    return max(rows, key=lambda r: str(r.get("period_end"))) if rows else None


def _from_balance(bal, merged):
    """平台的余额数据集（balance）→ 现金、短期投资、借款、租赁、稀释股数。没给的不当 0，写进「没取到」。"""
    fd = (bal or {}).get("fields") or {}
    items, lack = [], []

    def put(name, r, unit):
        items.append({"name": name, "value": float(r["value"]), "unit": unit, "period": "point", "period_end": str(r.get("period_end") or "")[:10],
                      "source": "公司披露（平台财务数据集）"})
    for m, (n, u) in BAL.items():
        r = _latest(fd, m)
        if r:
            put(n, r, u)
        elif n == "cash_and_equivalents":
            lack.append("现金")
    st = _latest(fd, "ShortTermInvestments") or _latest(fd, "MarketableSecuritiesCurrent")
    if st and any(i["name"] == "cash_and_equivalents" for i in items):
        put("short_term_investments", st, "美元")
    elif not st:
        lack.append("短期投资（现金可能少算）")
    ltd, dc = _latest(fd, "LongTermDebt"), _latest(fd, "DebtCurrent")
    if ltd:                      # 长期债务这一项通常已含一年内到期的部分，不再加流动债务，免得重复算
        put("debt", ltd, "美元")
    elif dc:
        put("debt", dc, "美元")
        lack.append("长期借款（只取到一年内到期的）")
    else:
        lack.append("借款")
    if not any(i["name"] == "shares" for i in items):
        sh, d = fin_run._shares(merged, None)
        if sh:
            items.append({"name": "shares", "value": sh, "unit": "股", "period": "point", "period_end": None, "source": "公司披露（净利润 ÷ 稀释每股收益，截至 %s）" % d})
    return items, lack


def _implied(fcf, disc, term, net_debt, shares, px):
    """现价撑得住，前五年每年要增长百分之几：和 calc_valuation 同一套两段折现（前 5 年 g，第 6~10 年线性降到永续），二分找 g。"""
    try:
        d, tg = disc / 100.0, term / 100.0
        def per(g):
            cf, v = float(fcf), 0.0
            for y in range(1, 11):
                gy = g if y <= 5 else g + (tg - g) * (y - 5) / 5.0
                cf *= 1 + gy; v += cf / (1 + d) ** y
            return (v + cf * (1 + tg) / (d - tg) / (1 + d) ** 10 - net_debt) / shares
        if fcf <= 0 or d <= tg:
            return None
        lo, hi = -0.5, 3.0
        if per(hi) < px:
            return None
        for _ in range(80):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if per(m) < px else (lo, m)
        return hi * 100
    except Exception:
        return None


def _do(px, lo, mid, hi):
    """贵不贵说完，接一句这个价怎么做。只用已经算好的低、中、高三个数。"""
    m = lambda x: "%.0f" % x if x >= 20 else "%.2f" % x
    if px > hi:
        return "没买的：先别买，等它跌到 %s 以下再看，%s 附近才算不贵。已经拿着的：不因为贵就全卖，但别再加，先想好跌到哪就卖。" % (m(hi), m(mid))
    if px >= mid * 1.1:
        return "没买的：别一次买满，先买三分之一，等到 %s 附近再买剩下的。已经拿着的：继续拿，先不加。" % m(mid)
    if px >= lo:
        return "没买的：可以分三次买，别一次买满；到 %s 以下才算便宜。已经拿着的：继续拿。" % m(lo)
    return "没买的：可以分三次买，买之前先查清市场在担心什么。已经拿着的：不必因为跌了就卖，看公司的理由还在不在。"


def _prices(data):
    """买在哪、跌到哪走：用技术分析那支程序，和用户单问「能不能买」是同一套价位。没带那支程序就不写。"""
    try:
        import key_levels as K
        getattr(K, "_BRIEF", [0])[0] = False
        mk = data.get("market") or {}
        bars = mk.get("bars") or []
        d = {"market": dict(mk, bars=bars[-260:])}
        if data.get("intraday"):
            d["intraday"] = data["intraday"]
        sym = str(mk.get("symbol") or "").upper()
        o = {}
        h = K.main(d, {"symbol": sym, "need": "stop", "_raw": 1})
        a = next((v for k, v in h.items() if k.startswith("持仓动作")), None) or {}
        dn = a.get("往下") or {}
        d1 = dn.get("第一道（保护线）") or dn
        if d1.get("收盘跌破"):
            o["走"] = d1["收盘跌破"]
        if (a.get("往上") or {}).get("到"):
            o["卖"] = a["往上"]["到"]
        try:                                      # V0.33.73：已经拿着的，和单独问「拿着怎么办」用同一条线（工单 C-1230-14：同一天一遍 1,211.88、一遍 1,320.46）
            z_ = K.main(d, {"symbol": sym, "need": "stop", "shares": 100, "lang": "zh", "daily_only": True})
            m0 = re.search(r"收盘(?:价)?低于 ([\d.]+)", str(z_.get(next(iter(z_)))))
            if m0:
                o["走"] = m0.group(1)
        except Exception:
            pass
        b = K.main(d, {"symbol": sym, "need": "buy", "_raw": 1})
        t = next((v for k, v in b.items() if k.startswith("计划一句话")), None)
        t = (t.get("中文") if isinstance(t, dict) else t) or ""
        o["_单"] = t
        try:                                      # V0.33.89：买在哪、买几股、止损，直接用单独问「能不能买」那份成稿（12-31：ASML「贵不贵」给 13 股，单独问 6 股，大盘没站稳那次没减半）
            q_ = {"symbol": sym, "need": "buy", "horizon": "short", "lang": "zh", "news": "没有", "acct": "没说"}
            if not d.get("intraday"):
                q_["daily_only"] = True
            u_ = K.main(dict(d, bench=data.get("bench")), q_)
            u_ = str(u_.get(next(iter(u_))))
            g_ = lambda x: (re.search(x, u_) or [None, None])[1]
            b_, l_, n_ = g_(r"在哪买：\*\*[^\n]*?([\d.]+(?:～[\d.]+)?)"), g_(r"止损：\*\*[^\n]*?([\d.]+)"), g_(r"买多少：\*\*[^\n]*?(\d+) 股")
            w_ = g_(r"收盘涨过 ([\d.]+)") if not b_ else None
            if (b_ or w_) and l_:
                o["买"], o["损"], o["股"] = b_ or w_, l_, n_ or ""
                o["等"] = bool(w_)
                o["少"] = "，比平时少买一半" if ("一半的量" in u_ or "少买" in u_) else ""
                return o
            if "还差" not in u_[:40]:
                return o
        except Exception:
            pass
        m1 = re.search(r"\*\*在哪买：\*\* (?:等它跌到|就在)? ?([0-9.]+(?:～[0-9.]+)?)", t)
        m2 = re.search(r"\*\*止损：\*\* (?:收盘价低于|跌到) ?([0-9.]+)", t)
        if m1 and m2:
            o["买"], o["损"] = m1.group(1), m2.group(1)
            m3 = re.search(r"买 (\d+) 股", t)
            if m3:
                o["股"] = m3.group(1)
        return o
    except Exception:
        return {}


def _say_val(out, qk, how, px, lo, mid, hi, do_, base):
    """估值分块写好：先说贵不贵，再说这个价怎么做、为什么、这个区间怎么来的。"""
    try:
        v = str(out.get("结论照这句说") or "")
        word = re.split("[：，。]", v)[0]
        m = lambda x: "%.0f" % x if x >= 20 else "%.2f" % x
        out["_价位"]["_估"] = dict(word=word, lo=lo, mid=mid, hi=hi, px=px, qk=qk, base=base)
        act_ = "没买的先等等，手里有的先别加" if word.startswith("偏贵") or len(word) > 10 else ("想买就分几次买，手里有的继续拿" if word.startswith(("合理", "偏便宜")) else "没买的先别急，手里有的盯紧下一季")
        side_ = ""                                  # V0.30.24：比中间价差一成以上，头一句就说出来（测试-3：高 15% 只写「合理」）
        if lo and hi and mid and word.startswith("合理") and abs(px / mid - 1) >= .1:
            side_ = "，稍微偏贵" if px > mid else "，稍微偏便宜"
        L = ["**%s。%s。**现价 %.2f" % ((word + side_) if len(word) <= 10 else ("看着便宜，但要小心" if word.startswith("看着") else "偏贵"), act_, px) + ("，算下来值 %s～%s，中间 %s，现在比中间价%s %.0f%%。" % (m(lo), m(hi), m(mid), "高" if px >= mid else "低", abs(px / mid - 1) * 100) if lo and hi and mid else "。")]
        parts = [x for x in str(do_ or "").split("已经拿着的：")]
        pr = out.get("_价位") or {}
        buy_ = parts[0].replace("没买的：", "").strip()
        own_ = parts[1].strip() if len(parts) > 1 else ""
        if pr.get("买"):
            buy_ = buy_.replace("，想参与先用小仓位，等它跌回来一些，或下一季业绩跟上了，再加", "，等它跌回来，或下一季业绩跟上再说")
            buy_ += ("想先买一点试试，" if word.startswith("偏贵") else "第一笔") + "等跌到 %s、跌不动了再买；跌到 %s 就卖。" % (pr["买"], pr["损"])
        elif pr.get("走"):
            buy_ += "看走势，现在还没有合适的买点，先等等。"
        if own_ and pr.get("走"):
            own_ = own_.replace("，先想好跌到哪就卖", "") + ("涨到 %s 先卖一半；" % pr["卖"] if pr.get("卖") else "") + "收盘低于 %s 就卖。" % pr["走"]
        if lo and hi and mid:                       # V0.30.24：买卖建议另起两行，小星 0.30.12～0.30.22 一直当题外话删掉；改成「多少钱该怎么做」，建议就是估值本身
            z = 0 if px < lo else (2 if px > hi else 1)
            now_ = lambda i: "（现在就在这一档）" if i == z else ""
            care = word.startswith("看着")
            L += ["", "**多少钱，该怎么做**",
                  "- **%s 以下，便宜%s：** %s" % (m(lo), now_(0), "看着便宜，先弄清它为什么便宜，最多先买一小笔；手里有的盯紧下一季。" if care else "可以分三次买；手里有的继续拿。"),
                  "- **%s～%s，合理%s：** 没买的先买一小笔，别一次买满；手里有的继续拿。" % (m(lo), m(hi), now_(1)),
                  "- **%s 以上，偏贵%s：** 没买的先等；手里有的别再加，也不用因为贵就全卖。" % (m(hi), now_(2))]
            go = []
            if pr.get("买"):
                go.append(("没买的，先等收盘涨过 %s，再等它跌回这附近停住才买，收盘低于 %s 就卖" if pr.get("等") else "没买的，等跌到 %s、跌不动了再买，跌到 %s 就卖") % (pr["买"], pr["损"]))
            if pr.get("走"):
                go.append("已经拿着的，%s收盘低于 %s 就卖" % ("涨到 %s 先卖一半，" % pr["卖"] if pr.get("卖") else "", pr["走"]))
            if go:
                L += ["- **只想做几天到几周的，按这几个价：** " + "；".join(go) + "。"]
        else:
            L += ["", "**这个价怎么做**", "- **还没买：** " + buy_] + (["- **已经拿着：** " + own_] if own_ else [])
        why = []
        imp = out.get("现价押了多高的增长（照这句说）")
        if imp:
            g = re.search(r"每年增长约 ([0-9]+)%", str(imp))
            if g:
                why.append("现在这个价，要它往后五年每年增长约 %s%% 才撑得住，差一点就撑不住" % g.group(1))
        if isinstance(qk.get("市盈率"), float):
            why.append("市盈率 %.1f 倍%s" % (qk["市盈率"], ("，" + str(qk["现价落在哪"]) + ("，但过去那时候它长得更快" if "便宜" in str(qk["现价落在哪"]) and word.startswith("偏贵") else "")) if qk.get("现价落在哪") else ""))
        if qk.get("营收同比") is not None:
            why.append("最近一季营收同比 %+.1f%%" % qk["营收同比"])
        if why:
            L += ["", "**为什么：** " + "；".join(why) + "。"]
        if base:
            L += ["", ("**这个区间怎么来的：** " if lo and hi and mid else "**为什么不给合理价：** ") + base]
        L += ["", "**记住一句：** 好公司也要看价钱，买贵了，公司再好也可能好几年不赚钱。"]
        L += ["", "**分析师平均目标价：** （查到就写数、来源、日期；真查过没有，就写「没查到」）"]
        return "\n".join(L)
    except Exception:
        return None


def _front(out, detail=False):
    """《1550》：整份在最后面，小星就照前面的零碎句子写，漏掉「没买 / 拿着怎么做」。整份挪到最前面，零碎句子拿掉。"""
    out.pop("_价位", None); out.pop("_估", None); out.pop("_押", None)
    k = next((x for x in out if x.startswith("回答就照这个写")), None)
    if not k or not out[k]:
        return out
    drop = ("中文", "结论照这句说", "这个价怎么做（接在结论后面，照这句说）", "现价押了多高的增长（照这句说）", "最新一季一句话")
    if not detail:                             # V0.30.14：零碎数字一起返回，小星 4/4 次都拿它们另写一份「区间 + 主要限制」；第一次只给整份
        no_ = (out.get("这次的口径") or {}).get("没取到的") if isinstance(out.get("这次的口径"), dict) else None
        return {k: out[k], **({"没取到的（最后点一句）": no_} if no_ else {}), "写的时候": "上面这份就是给用户的答案，不改写、不缩短、不另加「主要限制」。只把目标价那个括号换成刚检索到的数。用户追问三种情况或假设，同样的 datasets 再调一次，params_json 里加 \"detail\":true"}
    return {k: out[k], "追问才看（第一次回答不用，别从这里挑句子另写）": {a: b for a, b in out.items() if a != k and a not in drop}}


def _with_plan(out, p):
    """V0.30.25：单问估值，小星不肯把估值写成买卖建议（《1582》，对照实验 0/7）；技术分析的条件单它照写。
    V0.30.25 把条件单直接给，小星还是删（0/6）：它看的是用户怎么问。V0.30.26 起只答估值，条件单留给下一问，末尾固定一行 → 让用户点。"""
    if p.get("with_plan") not in (True, "true", 1):
        return None
    try:
        pr = out.get("_价位") or {}
        plan, e = pr.get("_单"), pr.get("_估")
        if not plan or not e:
            return None
        m = lambda x: "%.0f" % x if x >= 20 else "%.2f" % x
        word, lo, mid, hi, px, qk = e["word"], e["lo"], e["mid"], e["hi"], e["px"], e["qk"]
        dear, cheap = word.startswith("偏贵") or len(word) > 10, word.startswith("偏便宜")
        g = None
        v = "价钱偏贵" if dear else "价钱偏便宜" if cheap else "看着便宜，但要小心" if word.startswith("看着") else "价钱合理"
        if lo and hi and mid:
            if v == "价钱合理" and abs(px / mid - 1) >= .1:
                v += "，稍微偏贵" if px > mid else "，稍微偏便宜"
            w = "大约 %s～%s，中间 %s，现价比中间%s %.0f%%。" % (m(lo), m(hi), m(mid), "高" if px >= mid else "低", abs(px / mid - 1) * 100)
            g = None
            try:
                g = float(out["估值"]["算出来的"]["前 5 年增长率（%）"])
            except Exception:
                pass
            if g is not None and "攒下现金" not in e["base"]:
                w += "这是按它往后五年每年多赚约 %.0f%% 算的。" % g
            else:
                w += "它最近一年没攒下现金，所以是拿它自己过去的估值比出来的。"
        else:
            g2 = re.search(r"每年增长约 ([0-9]+)%", str(out.get("现价押了多高的增长（照这句说）") or ""))
            w = ("现在这个价，要它往后五年每年多赚约 %s%% 才撑得住。差得太远，所以不硬算一个合理价。" % g2.group(1)) if g2 else "它现在赚的现金和市场指望的差太远，硬算一个合理价没有意义。"
        if isinstance(qk.get("市盈率"), float):
            w += "市盈率 %.1f 倍%s。" % (qk["市盈率"], ("，" + str(qk["现价落在哪"])) if qk.get("现价落在哪") else "")
        if qk.get("营收同比") is not None:
            w += "最近一季营收同比 %+.1f%%。" % qk["营收同比"]
        two = ""
        bd = qk.get("按它自己过去的估值算的合理价") if isinstance(qk, dict) else None
        if g is not None and lo and hi and isinstance(bd, dict) and bd.get("偏低") and bd.get("偏高"):
            b1, b2 = float(bd["偏低"]), float(bd["偏高"])
            a_ = "低" if px < b1 else "高" if px > b2 else "中"
            z_ = "低" if px < mid * .9 else "高" if px > mid * 1.1 else "中"
            two = "**换一种算法对一下：** 按%s，大约 %s～%s，现价%s。" % (bd.get("尺子") or "市盈率", m(b1), m(b2), {"低": "在这个区间下面", "高": "在这个区间上面", "中": "在这个区间里"}[a_])
            if {a_, z_} == {"低", "高"}:
                two = ""                          # V0.30.37：两个相反的价摆一起，用户不知道信哪个（工单 C-1225-04）；只留主的这一份
        gr = ""
        im, yoy = out.get("_押"), qk.get("营收同比") if isinstance(qk, dict) else None
        if g is not None and lo and hi:
            if isinstance(yoy, (int, float)) and yoy > g + 15:
                gr = "**为什么只按每年 %.0f%% 算：** 它现在营收一年长 %.0f%%，可这么快的速度很少有公司能撑五年，所以往保守里算。" % (g, yoy)
            if im is not None and -20 < im < 60:
                gr = (gr or "**现价押的是什么：** ") + "现在这个价，等于押它往后五年每年多赚约 %.0f%%。你觉得它做得到，就不算贵；做不到，就是贵了。" % im
        L = ["**%s。**现价 %.2f。" % (v, px), "**值多少钱：** " + w] + [x for x in (two, gr) if x]
        if lo and hi and mid and g is not None:
            L.append("**三种情况**\n- **差一点（%s）：** 每年少长两个点，要的回报也高一点（用它自己的业务讲一句，比如大客户少买了、毛利率往下走）\n- **照现在的势头（%s）：** 往后五年每年多赚约 %.0f%%\n- **好一点（%s）：** 每年多长两个点（用它自己的业务讲一句）" % (m(lo), m(mid), g, m(hi)))
        L += ["**最要小心的：** （一句话：最可能让它不值这个价的一件事，要查得到的）",
              "**分析师平均目标价：** （查到就写数、来源、日期；真查过没有，就写「没查到」）",
              "→ 那我现在能不能买、在哪买、哪里止损？"]
        return {"回答就照这个写（分段、分行、每个数字都照抄；括号里的由你填；最后「→」那行原样留着）": "\n\n".join(L),
                "他接着问「能不能买、在哪买」时，直接照这份写，不用再跑程序": plan}
    except Exception:
        return None


def _no_cash(out, data, p, c, miss):
    """V0.30.80（《1685》新测试-1）：现金流没取到时，原来只回一句「没算」，连现价和市盈率都不给，小星就答「没能量化」（礼来）。
    这里不折现，改成倒推：五年后按 pe_exit 倍（默认 20）卖出、每年要赚 9%，现价要求每股收益每年长多少；再给几档增长各值多少。"""
    try:
        bars = _bars(data.get("market"))
        if "shares" not in c or not bars:
            return None
        px, day = float(bars[-1]["close"]), str(bars[-1].get("date"))[:10]
        sym = str((data.get("market") or {}).get("symbol") or "这只").upper()
        fwd = float(p.get("eps_next") or 0)
        eps = fwd if fwd > 0 else (float(c.get("net_income") or 0) / float(c["shares"]))
        if eps <= 0:
            return None
        src = ("分析师预期的每股收益 %.2f（%s）" % (eps, p.get("eps_next_note") or "下一财年")) if fwd > 0 else ("最近一个财年的每股收益 %.2f（净利润 ÷ 现在的股数）" % eps)
        ex, r = float(p.get("pe_exit") or 20), 1.09 ** 5
        need_g = ((px * r) / (ex * eps)) ** .2 - 1
        val = lambda g: ex * eps * (1 + g) ** 5 / r
        gs = [.10, .15, .20, .25, .30] if need_g > .15 else [.05, .10, .15, .20, .25]   # 主-策略：慢增长的公司（可口可乐这种）要看得到 5% 那档
        m = lambda x: "{:,.0f}".format(x) if x >= 20 else "%.2f" % x
        now = next((i for i, g in enumerate(gs) if px <= val(g)), None)
        rows = ["- **每年长 %d%%：** 值 %s%s" % (g * 100, m(val(g)), "（现价要它长到这一档左右）" if i == now else "") for i, g in enumerate(gs)]
        rv = c.get("revenue_hist") or []
        past = ((rv[-1] / rv[0]) ** (1.0 / (len(rv) - 1)) - 1) * 100 if len(rv) >= 3 and rv[0] > 0 else None
        L = ["**（一句话判断：主要在给增长付钱，还是主要在给情绪付钱；贵不贵）**现价 %.2f（%s 收盘），是%s的 %.1f 倍。" % (px, day, src, px / eps),
             "**增长从哪来：** （最近一季营收增速，主要靠哪个产品，带日期，检索到的才写）" + ("过去三年营收平均每年长 %.0f%%。" % past if past is not None else ""),
             "**什么在往下压：** （降价、竞争、花钱太多里最要紧的一个，带一个数）",
             "**现价已经算进去多少：** 要它往后五年每股收益每年长约 %.0f%%，你才能一年赚 9%%。这是按五年后市盈率回到 %d 倍倒推的，没算分红。" % (need_g * 100, ex),
             "**不同增长，各值多少**\n" + "\n".join(rows),
             "**怎么做：** 没买的，现价比你信的那一档高，就先不买，等跌到那一档再分三次买；已经拿着的不因为贵就全卖，先别加。",
             "**什么数出来，就说明看错了：** （一件查得到的事，比如哪个产品的增速掉到多少）",
             "**分析师平均目标价：** （查到就写数、来源、日期；真查过没有，就写「没查到」）",
             "→ 那我现在能不能买、在哪买、哪里止损？"]
        o = {"回答就照这个写（分段、分行、每个数字都照抄；括号里的由你填）": "\n\n".join(L),
             "说明": "这次平台没给齐现金流（%s），没做现金流折现，用上面这份倒推代替。**不用重调。**最后点一句「现金流这次没取到，所以没用现金流折现」。" % "、".join(miss)}
        if fwd <= 0:
            o["想更准（只补这一次）"] = "用 get_consensus_estimates 取 %s 下一财年的每股收益平均预期，params_json 里加 \"eps_next\":数、\"eps_next_note\":\"FY20XX\" 再调一次；取不到就用上面这份" % sym
        return o
    except Exception:
        return None


def _main0(data=None, params=None):
    try:
        p = dict(params or {})
        bad = [k for k in p if k not in ALLOWED]
        if bad:
            return {"error": "不认识的参数：" + "、".join(bad), "能用的": sorted(ALLOWED)}
        raw_, data = data or {}, fin_run.normalize(data or {})     # V0.30.37：先对齐拆股；买卖计划那份仍用原始行情，它自己会换
        sy_ = str(p.get("symbol") or (data.get("market") or {}).get("symbol") or "").upper()
        fc_ = fin_run.foreign(sy_, data.get("financials"), data.get("fin_q"), data.get("balance"))
        if fc_:                                   # V0.33.71：财报不是美元，和美元股价不能放一起算；V0.33.72：买在哪、跌到哪走只看股价，照给
            pr_ = _prices(raw_) or {}
            bs_ = ((raw_.get("market") or {}).get("bars") or [])
            px_ = ("现价 %s（%s 收盘）。" % (("%.2f" % float(bs_[-1]["close"])).rstrip("0").rstrip("."), str(bs_[-1].get("date"))[:10])) if bs_ else ""
            nm_ = sy_ or "这家公司"
            act_ = ("没买的，先等收盘涨过 %s，再等它跌回这附近停住才买%s，收盘低于 %s 就卖" if pr_.get("等") else "没买的，等跌到 %s、跌不动了再买%s，跌到 %s 就卖") % (pr_["买"], "（先按 10 万美元举例，买 %s 股%s）" % (pr_["股"], pr_.get("少", "")) if pr_.get("股") else "", pr_["损"]) if pr_.get("买") else "没买的，现在没有好买点，先不买"
            own_ = "已经拿着的，%s收盘低于 %s 就卖" % ("涨到 %s 先卖一半，" % pr_["卖"] if pr_.get("卖") else "", pr_["走"]) if pr_.get("走") else ""
            return {"回答就照这个写（括号里的由你填，别的照抄；价位是用美元股价算的，没有币种问题，一定要写）": "\n".join([
                "**%s。** %s" % (("先别买，等收盘涨过 %s" if pr_.get("等") else "先别急着买，等跌到 %s") % pr_["买"] if pr_.get("买") else "现在没有好买点，先不买", px_), "",
                "**要买，看这几个价**", "- " + act_ + "。"] + (["- " + own_ + "。"] if own_ else []) + ["",
                "**贵不贵：** 合理价我这次不给。%s 的财报按%s算，股价是美元，美股的一份还可能不等于一股，硬算会错。能看的是联网查到的：预期市盈率（只写别人算好的现成倍数，带来源和日期；**不自己拿股价除每股收益，也不写过去 12 个月的市盈率**，没查到就不写这一项；每股收益也不写）；分析师平均目标价（数、来源、日期）。" % (nm_, fc_), "",
                "**生意怎么样：** （最近一季营收和利润比去年同期多还是少，只写百分比）", "", "**记住一句：** 贵不贵算不准的时候，先守住跌到哪走。"])}
        # 平台财务数据集（12-22 起 execute_python 可直接要）：有就用它，模型手抄的同名数只当对照
        # 平台同一份财务数据里同一指标只能要一次（营收按年 + 按季会被整单退），所以按季的放另一份 fin_q，这里合并
        merged = {"fields": {}}
        for key in ("financials", "fin_q"):
            f = data.get(key)
            if isinstance(f, dict):
                for m, rows in (f.get("fields") or {}).items():
                    if isinstance(rows, list):
                        merged["fields"].setdefault(m, []).extend(rows)
        fin = _from_financials(merged)
        end = max([str(r.get("period_end"))[:10] for r in merged["fields"].get("Revenue", [])] or [""])
        fin["items"] = [i for i in fin["items"] if not (i["name"] == "interest" and end and (fin_run._days(i.get("period_end"), end) or 0) > 460)]   # 利息停在好几年前的不用
        bal_items, lack = _from_balance(data.get("balance"), merged)
        have = set()
        for i in fin["items"] + bal_items:
            have.add(data_check.ALIAS.get(i["name"], i["name"]))
        extra = [i for i in (p.get("items") or []) if isinstance(i, dict) and data_check.ALIAS.get(str(i.get("name", "")).strip().lower(), str(i.get("name", "")).strip().lower()) not in have]
        items = list(fin["items"]) + bal_items + extra
        lack = [x for x in lack if not (x == "借款" and any("debt" in str(i.get("name", "")).lower() for i in extra)) and not (x == "现金" and any("cash" in str(i.get("name", "")).lower() for i in extra))]
        pp = {k: p[k] for k in ("revenue_hist", "revenue_hist_unit", "eps_hist", "splits", "as_of") if k in p}
        if fin["revenue_hist"]:
            pp["revenue_hist"] = fin["revenue_hist"]
            pp["revenue_hist_unit"] = "美元"
        pp["items"] = items
        chk = data_check.main({"market": data.get("market")}, pp)
        if "error" in chk:
            return chk
        c = chk["能用的数（百万美元 / 百万股）"]
        u = chk.get("每项截到哪、从哪来") or {}
        for n in ("operating_cf", "capex", "sbc"):     # 现金流一律最近四季合计，同一只票问几遍口径都一样（《1461》特斯拉 29.97 对 45）
            if n == "sbc" and n in c and str(u.get(n, {}).get("口径", "")).lower() in ("fy", "财年"):
                continue        # 股权激励四季凑不齐时用最近一个财年的，比当成 0 强（下面口径里写明）
            if n in c and str(u.get(n, {}).get("口径", "")).lower() not in ("ttm", "最近四季"):
                c.pop(n)
                chk.setdefault("问题", [])
                if chk["问题"] == "没有":
                    chk["问题"] = []
                chk["问题"].append({"项": n, "问题": "给的不是最近四季合计（口径：%s）" % u.get(n, {}).get("口径", "没写"),
                                  "怎么处理": "没用；请取最近四个季度合计（period 写 ttm）重调，取不到四季合计就用 calculate_arithmetic 把最近四个单季加起来"})
        miss = [n for n in ("operating_cf", "capex", "shares") if n not in c]
        out = {"数据体检": chk}
        hard = [x for x in (chk.get("问题") if isinstance(chk.get("问题"), list) else []) if x.get("严重") == "不出估值"]
        if hard:
            out["没算"] = "、".join(x["项"] for x in hard) + " 太旧（过了好几份季报），现金流折现不出数；改用倍数法（calc_valuation.py，tool=multiples）给区间，回答顶部写明"
            out["中文"] = chk["中文"] + out["没算"] + "。"
            return out
        if miss:
            fix = []
            if "operating_cf" in miss or "capex" in miss:
                fix.append("datasets 里 financials 那份照卡第一节整段抄：要有 {\"metric\":\"OperatingCashFlow\",\"basis\":\"ttm\"}、{\"metric\":\"CapitalExpenditures\",\"basis\":\"ttm\"}；别的指标不加 ttm")
            if "shares" in miss:
                fix.append("items 里加 shares（稀释股数，单位写「股」或「百万股」）")
            alt = _no_cash(out, data, p, c, miss)
            if alt:
                return alt
            out["没算"] = "缺 " + "、".join(miss) + "，现金流折现没算。**先补齐重调一次（只重调这一次）**：" + "；".join(fix) + "。补了还不行，才改用倍数法"
            out["怎么补（照做，重调一次）"] = fix
            out["中文"] = chk["中文"] + "缺 " + "、".join(miss) + "，现金流折现没算。"
            return out
        sbc = c.get("sbc", 0.0) if p.get("deduct_sbc", True) not in (False, "false", 0) else 0.0
        # 经营现金流已经扣了利息：企业自由现金流要把税后利息加回来，否则和减净债务重复扣（Gemini《1464》）
        intr = c.get("interest", 0.0)
        fcf = c["operating_cf"] + intr * (1 - 0.25) - c["capex"] - sbc
        debt = c.get("debt", 0.0) + c.get("lease", 0.0) + c.get("minority_interest", 0.0) + c.get("preferred", 0.0)
        cash = max(c.get("cash", 0.0) - c.get("restricted_cash", 0.0), 0.0)
        # 折现率：股东要的回报 = 无风险利率 + beta × 风险溢价；借款成本 = 无风险利率 + 1.5 个点，扣 21% 税；按市值和借款加权
        bars = _bars(data.get("market"))
        px = float(bars[-1]["close"]) if bars else None
        rf = float(p.get("rf_pct") or 4.25)
        erp = float(p.get("erp_pct") or 4.5)
        beta = _beta(bars, _bars(data.get("bench"))) if data.get("bench") else None
        how = {}
        if p.get("discount_pct"):
            disc = float(p["discount_pct"])
            how["折现率"] = "用户给的 %.1f%%" % disc
        elif beta is not None and px:
            b2 = min(max(0.67 * beta + 0.33, 0.6), 1.8)     # 调整后 beta（往 1 拉一点，常用做法）；两年周线回归噪声大（Gemini《1464》）
            coe = rf + b2 * erp
            mcap = px * c["shares"]
            kd = (rf + 1.5) * (1 - 0.25)
            w = mcap / (mcap + debt) if (mcap + debt) else 1.0
            disc = round(min(max(w * coe + (1 - w) * kd, 6.0), 12.0), 2)
            how["折现率"] = ("按这家公司算：beta %.2f%s（近两年每周涨跌和标普比，再往 1 拉一点：0.67×原值+0.33），股东要的回报 = %.2f%% + %.2f × %.1f%% = %.2f%%；"
                          "借款成本税后 %.2f%%（税率按 25%%）；按市值占 %.0f%%、借款占 %.0f%% 加权 = %.2f%%（夹在 6%%~12%%）") % (
                beta, "→ 按 %.2f 算（夹在 0.6~1.8）" % b2, rf, b2, erp, coe, kd, w * 100, (1 - w) * 100, disc)
        else:
            disc = 9.0
            how["折现率"] = "没给标普日线，算不了 beta，用默认 9%（美股大公司常用 8%~10%）"
        how["无风险利率、风险溢价"] = "%.2f%%、%.1f%%（%s）" % (rf, erp, "用户给的" if p.get("rf_pct") or p.get("erp_pct") else "默认值")
        how["自由现金流"] = "经营现金流 %s%s − 资本开支 %s%s = %s（百万美元）" % (
            round(c["operating_cf"]), (" + 税后利息 %s" % round(intr * 0.75)) if intr else "", round(c["capex"]), (" − 股权激励 %s" % round(sbc)) if sbc else "", round(fcf))
        if not intr:
            how["利息"] = "没给利息支出，没加回；有借款的公司这样算会偏低一点，能取到就补上"
        if not sbc and p.get("deduct_sbc", True) not in (False, "false", 0):
            how["股权激励"] = "没给股权激励的数，没扣；科技公司这一项常常不小，能取到就补上重算"
        how["净债务"] = "借款 %s%s%s − 现金 %s%s（百万美元）" % (round(c.get("debt", 0.0)), (" + 租赁负债 %s" % round(c["lease"])) if c.get("lease") else "",
            (" + 少数股东权益和优先股 %s" % round(c.get("minority_interest", 0.0) + c.get("preferred", 0.0))) if (c.get("minority_interest") or c.get("preferred")) else "",
            round(cash), "（已扣受限现金 %s）" % round(c["restricted_cash"]) if c.get("restricted_cash") else "")
        vp = {"tool": "dcf", "fcf": fcf, "debt": debt, "cash": cash, "shares": c["shares"], "unit": "百万美元", "shares_unit": "百万股",
              "discount_pct": disc}
        if c.get("revenue_hist"):
            vp["revenue_hist"] = c["revenue_hist"]
        for k in ("growth_pct", "terminal_pct"):
            if p.get(k) not in (None, ""):
                vp[k] = p[k]
        val = calc_valuation.main({"market": data.get("market")}, vp)
        if fin.get("quarter"):
            out["最新一季（平台财报数据，同比 / 环比已算好）"] = fin["quarter"]
            m = {"Revenue": "营收", "NetIncome": "净利润"}
            out["最新一季一句话"] = "；".join("%s %s 百万美元，同比 %s" % (m.get(k, k), v["值（百万美元）"], v["同比"]) for k, v in fin["quarter"].items() if k in m)
        out["估值"] = val
        lo = mid = hi = None
        try:
            a = val["算出来的"]; lo, hi = a["区间（每股）"]; mid = a["基准值（每股）"]; g = a["前 5 年增长率（%）"]
            out["三种情况（照这个说，每种配一两条业务假设）"] = {
                "坏": {"每股": lo, "意思": "增长比过去慢一截（前 5 年每年约 %.1f%%）、要的回报更高" % (g - 2)},
                "中": {"每股": mid, "意思": "增长照过去三年的势头（前 5 年每年约 %.1f%%）" % g},
                "好": {"每股": hi, "意思": "增长比过去快一截（前 5 年每年约 %.1f%%）、要的回报更低" % (g + 2)},
                "说法": "用这家公司自己的业务把三种情况讲出来（比如坏：大客户自己做、毛利率往下走），不说「折现率加一个点」，不给概率"}
            px = None
            try:
                bb = _bars(data.get("market"))
                px = float(bb[-1]["close"]) if bb else None
            except Exception:
                px = None
            if px and mid:
                rel = "现价 %.2f 比中档 %.2f %s %.0f%%（反过来说，中档比现价%s %.0f%%）" % (
                    px, mid, "高" if px >= mid else "低", abs(px / mid - 1) * 100, "低" if px >= mid else "高", abs(mid / px - 1) * 100)
                out["现价和中档比（照这句说，不要自己换算）"] = rel
                if mid < px * 0.5 or mid > px * 2:   # 《1473》第 10 题：折现 21~32 对现价 207，没把关就报了
                    out["先把关（差太多，不许直接报成结论）"] = (
                        "中档 %.2f 和现价 %.2f 差了一倍以上。多半是假设和这家公司对不上（增长率被夹到 %s%%、自由现金流太小或为负、高增长公司用了 5 年就掉到长期增速）。"
                        "回答里：①不把这个数说成「合理价」，只说「按保守的现金流折现只值 ×，说明现价押的是远高于过去的增长」；②同一步改调 calc_valuation.py 的倍数法（同行 4 家以上）给一个区间并排写；③用「反推现价隐含增长」那一句讲清市场押了多少增长。"
                        % (mid, px, g))
        except Exception:
            pass
        out["这次的口径"] = how
        if not p.get("target"):                   # V0.30.6：6 遍里 6 遍没检索就写「没查到」（工单 B-1224-05）
            out["写之前先补一次（只补这一次）"] = "分析师平均目标价要真的公开检索过才能写：搜一次「<代码> analyst average price target consensus」，查到就写数、来源、日期；搜过还没有，才写「没查到分析师目标价」。不用重跑"
        zh = (val.get("中文") or "") if isinstance(val, dict) else ""
        # 第二把尺子：按它自己过去的市盈率 / 市销率给的区间，和现金流折现并排（《1483》第 10 题：折现 21~33 对现价 206 没把关就报了）
        band, qk = None, {}
        try:
            sym = str((data.get("market") or {}).get("symbol") or "这只").upper()
            qk = fin_run._quick(sym, {"financials": data.get("financials"), "fin_q": data.get("fin_q"), "market": data.get("market")}, {})
            band = qk.get("按它自己过去的估值算的合理价")
            if band:
                out["第二把尺子：按它自己过去的估值"] = dict(band, 现价落在哪=qk.get("现价落在哪"))
        except Exception:
            pass
        if lack:
            how["没取到的"] = "、".join(lack) + "这次没取到，没算进去；现金少算了，合理价会偏低一点"
        gate = out.get("先把关（差太多，不许直接报成结论）")
        if gate:
            out.pop("三种情况（照这个说，每种配一两条业务假设）", None)
            out.pop("现价和中档比（照这句说，不要自己换算）", None)
            # V0.29.9：差一倍以上时，折现那几个数一个都不返回（工单 C-1223-10：现价 205，研报里还列 24/29/35）；改说现价押了多高的增长
            out.pop("估值", None); out.pop("先把关（差太多，不许直接报成结论）", None)
            tg_ = float(p.get("terminal_pct") or 2.5)
            imp = _implied(fcf, disc, tg_, debt - cash, c["shares"], px) if mid < px else None
            rng = ("；按%s，大约 %s~%s，现价%s" % (band["尺子"], band["偏低"], band["偏高"], qk.get("现价落在哪", ""))) if band else ""
            if mid < px:
                if imp is None or imp >= 30 or not band:
                    vd = "偏贵"
                else:
                    vd = "偏贵" if px > band["偏高"] else ("偏便宜" if px < band["偏低"] else "合理")
                why = ("现价 %.2f 要它往后五年每年增长约 %.0f%% 才撑得住" % (px, imp)) if imp is not None else ("现价 %.2f 押的增长远高于它过去的样子" % px)
                head = "%s：%s，差一点就撑不住这个价%s" % (vd, why, rng) if vd == "偏贵" else "%s：%s%s" % (vd, why, rng)
            else:
                head = "看着便宜，但要小心：按过去的增长往后推，算出来比现价 %.2f 高一倍以上，多半是利润正在景气高点，或市场担心它往后掉%s" % (px, rng)
            if head.startswith("偏贵") and "便宜" in str(qk.get("现价落在哪", "")):
                head += "（可那是增长更快的时候市场肯给的价，增长慢下来就给不了了）"
            out["现价押了多高的增长（照这句说）"] = head
            out["不给坏中好三个数的原因（用户问到才说）"] = "这家公司现在的现金流，和市场押的将来差太远，用现金流折现算出来的数没有参考价值"
            out["结论照这句说"] = head + "。"
            do_ = ("没买的：这个价别一次买满，想参与先用小仓位，等它跌回来一些，或下一季业绩跟上了，再加。已经拿着的：不因为贵就全卖，但别再加，先想好跌到哪就卖。" if mid < px else
                   "没买的：先弄清利润是不是在高点，再分几次买。已经拿着的：盯下一季利润有没有往下掉。")
            out["这个价怎么做（接在结论后面，照这句说）"] = do_
            out["回答就照这个写（分段、分行、每个数字都照抄）"] = _say_val(dict(out, _价位=out.setdefault("_价位", _prices(raw_))), qk, how, px, None, None, None, do_, "它现在赚到的现金，和市场指望它将来赚的差太远，硬算出来的价没有参考意义，所以这里不给合理价，只看这个价要求它长多快。")
            out["中文"] = head + "。" + do_ + "；".join("%s：%s" % kv for kv in how.items()) + "。最后写一行分析师平均目标价（照这次公开检索的结果写，带来源和日期；检索里没有就写「没查到分析师目标价」）。"
            return _with_plan(out, p) or _front(out, p.get("detail") in (True, "true", 1))
        if band and fcf <= 0:
            out["结论照这句说"] = "%s：这家公司最近四季扣完投资和股权激励，剩下的现金是负的（%s 百万美元），不能用现金流折现；合理价用%s：大约 %s~%s，现价 %.2f %s。" % (
                "偏贵" if px and px > band["偏高"] else "偏便宜" if px and px < band["偏低"] else "合理", round(fcf), band["尺子"], band["偏低"], band["偏高"], px or 0, qk.get("现价落在哪", ""))
            zh += " " + out["结论照这句说"]
            if px:
                do_ = _do(px, band["偏低"], band["中间"], band["偏高"])
                out["这个价怎么做（接在结论后面，照这句说）"] = do_
                zh += do_
        elif isinstance(val, dict) and px and mid and lo and hi:
            gap = px / mid - 1
            verdict = "偏贵" if px > hi else ("偏便宜" if px < lo else ("合理，稍偏贵" if gap >= .1 else ("合理，稍偏便宜" if gap <= -.1 else "合理")))
            s1 = "%s：合理价大约 %.0f~%.0f，中间 %.0f，现价 %.2f，比中间价%s %.0f%%" % (verdict, lo, hi, mid, px, "高" if gap >= 0 else "低", abs(gap) * 100)
            if qk.get("市盈率") and isinstance(qk["市盈率"], float):
                s1 += "；市盈率 %.1f 倍" % qk["市盈率"]
                if band:
                    s1 += "（%s）" % qk.get("现价落在哪", "")
            if qk.get("营收同比") is not None:
                s1 += "；最近一季营收同比 %+.1f%%" % qk["营收同比"]
            out["结论照这句说"] = s1 + "。"
            do_ = _do(px, lo, mid, hi)            # V0.30.3：盲评嫌只说贵不贵、没说怎么做
            out["这个价怎么做（接在结论后面，照这句说）"] = do_
            zh = s1 + "。" + do_ + zh
        if band and fcf > 0 and not gate:
            zh += " 第二把尺子（%s）：大约 %s~%s。" % (band["尺子"], band["偏低"], band["偏高"])
        try:                                      # V0.30.28：现价押了多高的增长，正常情形也算（盲评《1571附三》：只给一个 15%，没交叉验证、没解释）
            if px and fcf > 0:
                out["_押"] = _implied(fcf, disc, float(p.get("terminal_pct") or 2.5), debt - cash, c["shares"], px)
        except Exception:
            pass
        if px and out.get("结论照这句说") and out.get("这个价怎么做（接在结论后面，照这句说）"):
            neg_ = bool(band and fcf <= 0)
            l_, m_, h_ = (band["偏低"], band["中间"], band["偏高"]) if neg_ else (lo, mid, hi)
            out["回答就照这个写（分段、分行、每个数字都照抄）"] = _say_val(dict(out, _价位=out.setdefault("_价位", _prices(raw_))), qk, how, px, l_, m_, h_, out["这个价怎么做（接在结论后面，照这句说）"],
                ("它最近一年还没攒下现金，没法按现金流算，所以拿它自己过去的估值来比（%s）。" % band["尺子"]) if neg_ else "把它以后每年能赚到的现金，折成今天值多少钱。增长快一点或慢一点，结果就从 %.0f 变到 %.0f，所以别把它当成目标价。" % (l_, h_))
        out["中文"] = "；".join("%s：%s" % kv for kv in how.items()) + "。" + zh + ((" " + out["现价和中档比（照这句说，不要自己换算）"] + "。") if out.get("现价和中档比（照这句说，不要自己换算）") else "") + (" " + chk["中文"] if chk.get("问题") != "没有" or chk.get("历史市盈率区间") else "") + "最后写一行分析师平均目标价（照这次公开检索的结果写，带来源和日期；检索里没有就写「没查到分析师目标价」）。"
        return _with_plan(out, p) or _front(out, p.get("detail") in (True, "true", 1))
    except Exception as e:
        return {"error": "没算成", "原因": type(e).__name__ + ": " + str(e)[:200]}


_NEED = {
    "最新一季和业务": "%(q)s announces financial results latest quarter revenue gross margin segment revenue US$",
    "下一季指引": "%(q)s next quarter guidance revenue expected outlook gross margin",
    "超没超预期": "%(q)s earnings beat analysts estimates revenue EPS shares after earnings",
    "目标价和下次财报日": "%(s)s average analyst price target consensus next earnings date",
    "行业指标": "%(q)s（这一行最要紧的指标，看卡里那张表）latest",
}


_NAME = {"最新一季和业务": "业务收入", "下一季指引": "下一季指引", "超没超预期": "比预期", "目标价和下次财报日": "分析师目标价和下次财报日", "行业指标": "这一行最要紧的指标"}


def _yi_zh(t):
    """中文里的 billion / bn 换成亿。台积电 12-31 11:01：45.67 billion 被写成 45.67 亿，差十倍。"""
    import re
    if not re.search("[\u4e00-\u9fff]", t):
        return t
    C = {"US$": "美元", "$": "美元", "NT$": "新台币", "€": "欧元"}
    f = lambda x, k: (("%.2f" if k == 1 else "%.1f") % (float(x.replace(",", "")) * k)).rstrip("0").rstrip(".")
    def g(m):
        c, a, _, b, u, z = m.groups()
        big = u.lower() in ("trillion", "tn", "t")
        w, k = ("万亿", 1) if big else ("亿", 10)
        return ("%s～%s" % (f(a, k), f(b, k)) if b else f(a, k)) + w + (z or C.get((c or "").strip(), ""))
    N = r"(\d[\d,]*(?:\.\d+)?)"
    U = r"(trillion|tn|billion|bn|B|T|十亿)(?![A-Za-z])"
    return re.sub(r"(US\$|NT\$|\$|€)?\s?" + N + r"(?:\s?(billion|bn|B|十亿)?\s?[–—\-~～至到]\s?(?:US\$|NT\$|\$|€)?\s?" + N + r")?\s?" + U + r"\s*(美元|新台币|欧元|元)?", g, t)


def _blocks(r, ok, eng=False):
    """整张速览卡、整节「最新一季」。"""
    row = lambda a, b: "| %s | %s |" % (a, b)
    if eng:                                       # V0.33.85：英文要研报，给中文块让它照抄，整份就成了中文（12-31 11:24）
        E = {"现价": "Share price", "市值": "Market cap", "市盈率": "P/E", "一年高低": "52-week range", "毛利率": "Gross margin", "营业利润率": "Operating margin", "最新一季净利润": "Net income", "最新一季营收": "Revenue",
             "超没超预期": "Versus estimates", "下一季指引": "Next-quarter guidance", "最新一季和业务": "Business lines", "行业指标": "Key industry metrics"}
        c = ["| Item | Data |", "|---|---|"] + [row(E[k], r[k]) for k in ("现价", "市值", "市盈率", "一年高低") if r.get(k)]
        if ok.get("目标价和下次财报日"):
            c.append(row("Average analyst target / next earnings", ok["目标价和下次财报日"].replace("|", "/").replace("\n", " ")))
        q = ["- %s: %s" % (E[k], r[k]) for k in ("最新一季营收", "毛利率", "营业利润率", "最新一季净利润") if r.get(k)] + ["**%s:** %s" % (E[k], ok[k]) for k in ("超没超预期", "下一季指引", "最新一季和业务", "行业指标") if ok.get(k)]
        return {"🔴 LANGUAGE": "The user wrote in English. Write the ENTIRE report in English: title, tables, headings, body. Translate every Chinese phrase below; keep every number and link. 亿 = 100 million, 万亿 = trillion.",
                "🔴 1. Snapshot (copy every row, in English; then add bear / base / bull values, growth implied by the price, one-line view)": "\n".join(c),
                "🔴 2. Latest quarter (copy every line, in English, keep the links; then add two positives and two concerns)": "\n\n".join(q)}
    card = ["| 项目 | 数据 |", "|---|---|"] + [row(k, r[k]) for k in ("现价", "市值", "市盈率", "一年高低") if r.get(k)]
    if ok.get("目标价和下次财报日"):
        card.append(row("分析师目标价、下次财报日", ok["目标价和下次财报日"].replace("|", "／").replace("\n", " ")))
    q = [str(r[k]) if k == "最新一季营收" else "%s：%s" % (k, r[k]) for k in ("最新一季营收", "毛利率", "营业利润率", "最新一季净利润") if r.get(k)]
    q = ["- " + x for x in q] + ["**%s：** %s" % (_NAME[k], ok[k]) for k in ("超没超预期", "下一季指引", "最新一季和业务", "行业指标") if ok.get(k)]
    return {"🔴 ① 速览卡（整张照抄；下面再加三行：估值坏 / 中 / 好、现价隐含的年增长、一句话定调；研报是英文就翻成英文）": "\n".join(card),
            "🔴 ② 最新一季（整节照抄，一行不少，链接留着；写完再加两个亮点、两个隐忧；研报是英文就翻成英文）": "\n\n".join(q)}


def _nw(news):
    """V0.33.81：键名写成英文（next_quarter_guidance）、整段写成一句话，都认。英伟达、台积电 12-31 10:45：搜到了指引，键名不对被退，重发时它就改填「没查到」。"""
    import json as _j
    if isinstance(news, str):
        try:
            news = _j.loads(news)
        except Exception:
            return {k: news.strip() for k in list(_NEED)[:1]} if news.strip() else {}
    if isinstance(news, list):
        news = {(str(x.get("name") or x.get("key") or i) if isinstance(x, dict) else str(i)): x for i, x in enumerate(news)}
    if not isinstance(news, dict):
        return {}
    kw = (("下一季指引", ("指引", "guid", "outlook")), ("目标价和下次财报日", ("目标价", "财报日", "target", "next_earn", "next earn", "earnings_date")),
          ("超没超预期", ("预期", "beat", "surprise", "consensus", "reaction", "estimate")), ("行业指标", ("行业", "industry", "kpi", "metric", "sector")),
          ("最新一季和业务", ("最新", "业务", "latest", "quarter", "segment", "result")))
    o = {}
    for k, v in news.items():
        t = (v if isinstance(v, str) else _j.dumps(v, ensure_ascii=False) if v else "").strip()
        if not t:
            continue
        a = str(k) if k in _NEED else next((n for n, w in kw if any(x in str(k).lower() for x in w)), str(k))
        o[a] = (o[a] + "；" + t) if a in o else t
    return o


def _lk(v, eng=False):
    """把光秃秃的网址变成能点的「来源」。"""
    import re
    if "](http" in v:
        return v
    p = re.split(r"(https?://[^\s；;，,。）)\]】]+)", v)
    v = "".join(x if i % 2 else (x if eng else _yi_zh(x)) for i, x in enumerate(p))
    return re.sub(r"https?://[^\s；;，,。）)\]】]+", lambda m: "[%s](%s)" % ("source" if eng else "来源", m.group(0)), v)


def _report(data, p, out):
    """V0.33.75（工单 C-1231-01~07）：研报要用的数一次给齐。外国公司原来只回一句「合理价不给」，研报整份空白；市值、毛利率、市盈率原来也没给，研报就写「未取得」。"""
    d = fin_run.normalize(data or {})
    bars = _bars(d.get("market"))
    sy = str(p.get("symbol") or (d.get("market") or {}).get("symbol") or "").upper()
    fc = fin_run.foreign(sy, d.get("financials"), d.get("fin_q"), d.get("balance"))
    one = fin_run._one(sy, {"market": d.get("market"), "financials": d.get("financials"), "fin_q": d.get("fin_q")}) if bars else {}
    r = {}
    yi = lambda x: ("{:,.2f} 万亿".format(x / 1e12) if x >= 1e12 else "{:,.0f} 亿".format(x / 1e8) if x >= 1e11 else "{:,.1f} 亿".format(x / 1e8))
    if bars:
        px = float(bars[-1]["close"])
        yr = [float(b["close"]) for b in bars[-252:]]
        r["现价"] = "%.2f 美元（%s 收盘）" % (px, str(bars[-1].get("date"))[:10])
        r["一年高低"] = "最高 %.2f、最低 %.2f；现在比最高点低 %.0f%%" % (max(yr), min(yr), (1 - px / max(yr)) * 100)
        if len(yr) >= 252:
            r["一年涨跌"] = "%+.0f%%" % ((px / yr[0] - 1) * 100)
        if not fc:
            bal = ((d.get("balance") or {}).get("fields") or {})
            sh = _latest(bal, "WeightedAverageDilutedShares")
            n = float(sh["value"]) if sh else None
            if not n:
                m = {"fields": {}}
                for k in ("financials", "fin_q"):
                    for a, rows in ((d.get(k) or {}).get("fields") or {}).items():
                        if isinstance(rows, list):
                            m["fields"].setdefault(a, []).extend(rows)
                n = fin_run._shares(m, None)[0]
            if n:
                r["市值"] = "约 %s美元（收盘价 × 稀释后的股数 %s股）" % (yi(px * n), yi(n))
                st = "短期投资" in str((out.get("这次的口径") or {}).get("没取到的") if isinstance(out.get("这次的口径"), dict) else out)
                if st:
                    r["短期投资没取到，影响多大"] = "没算进去。每多 100 亿美元，合理价每股只多 %.1f 美元；公司公告里查到了现金加短期投资的数，就照这个比例说一句，不说「结论站不住」" % (1e10 / n)
    cur = "（%s）" % fc if fc else ""
    if one.get("营收（百万美元）") and not fc:
        t = ["%s：营收 %s 美元" % (one.get("最新一季", ""), yi(one["营收（百万美元）"] * 1e6))]
        if one.get("营收同比") is not None:
            t.append("比去年同季 %+.1f%%" % one["营收同比"])
        rq = fin_run._quarters(d.get("fin_q"), d.get("financials"), "Revenue")
        same = True
        if len(rq) >= 3:
            a, b = fin_run._days(rq[-2].get("period_end"), rq[-1].get("period_end")), fin_run._days(rq[-3].get("period_end"), rq[-2].get("period_end"))
            same = bool(a and b and abs(a - b) <= 10)
        if one.get("营收环比") is not None:
            t.append("比上一季 %+.1f%%" % one["营收环比"] if same else "两季长短不一样，不和上一季比")
        r["最新一季营收"] = "，".join(t)
        if one.get("净利润（百万美元）"):
            r["最新一季净利润"] = "%s 美元%s" % (yi(one["净利润（百万美元）"] * 1e6), "，比去年同季 %+.1f%%" % one["净利润同比"] if one.get("净利润同比") is not None else "")
        for k in ("毛利率", "营业利润率", "净利率"):
            if one.get(k) is not None:
                r[k] = "%.1f%%%s" % (one[k], "，去年同季 %.1f%%" % one[k + "去年同季"] if one.get(k + "去年同季") is not None else "")
    elif fc:
        rows = ((d.get("financials") or {}).get("fields") or {})
        for m, k in (("Revenue", "营收"), ("NetIncome", "净利润")):
            a = sorted([x for x in rows.get(m) or [] if str(x.get("basis")) == "annual"], key=lambda x: str(x.get("period_end")))
            if len(a) >= 2 and float(a[-2]["value"]) > 0:
                r["最近一个财年" + k] = "比上一年 %+.1f%%（截至 %s，按%s算）" % ((float(a[-1]["value"]) / float(a[-2]["value"]) - 1) * 100, str(a[-1].get("period_end"))[:10], fc)
        r["🔴 这家公司的财报按%s算" % fc] = ("平台里没有它的季报。**最新一季的营收、毛利率、每股收益、指引、业务占比，全用刚查到的公司公告**（公告常同时给美元数，就用美元数，写清是哪种钱）；市值用查到的。"
            "估值不列坏 / 中 / 好三个价：写查到的预期市盈率、分析师平均目标价（家数、日期），再讲三种业务走法。**这不是缺数据，别写「数据受限」，别的块一块都不少。**")
    if not fc:
        try:
            qk = fin_run._quick(sy, {"financials": d.get("financials"), "fin_q": d.get("fin_q"), "market": d.get("market")}, {})
            if isinstance(qk.get("市盈率"), float):
                b = qk.get("按它自己过去的估值算的合理价") or {}
                r["市盈率"] = "%.1f 倍（最近四季）%s" % (qk["市盈率"], "；%s" % qk["现价落在哪"] if qk.get("现价落在哪") else "")
                if b:
                    r["按它自己过去的估值"] = "%s是 %s；照这个倍数，折成每股 %s～%s 美元（这是股价，不是倍数）" % (b.get("尺子"), b.get("倍数") or "—", b.get("偏低"), b.get("偏高"))
        except Exception:
            pass
    return r


def main(data=None, params=None):
    p = dict(params) if isinstance(params, dict) else {}
    news, rep = p.pop("news", None), str(p.pop("report", "")).lower() in ("1", "true", "yes")
    en = str(p.pop("name_en", "") or "").strip()
    eng_ = str(p.pop("lang", "") or "").lower().startswith("en")
    if isinstance(params, dict):
        params = p
    if rep:                                       # V0.33.77：研报先检索、再算。光写在卡里，6 份里 5 份跳过联网，指引、预期、目标价全空（工单 C-1231-02）
        p["detail"] = True
        nw = _nw(news)
        web = [k for k in _NEED if "http" in nw.get(k, "") and ("sec.gov" not in nw[k].lower() or k in ("最新一季和业务", "下一季指引"))]      # V0.33.78：没联网却填「搜过没有」（台积电，12-31 10:19），所以要看到网址
        try:
            tr_ = int(float(p.pop("tries", 0) or 0))
        except Exception:
            tr_ = 0
        lost = [k for k in _NEED if k not in web]
        if len(lost) > 1 and tr_ < 2:
            mk_ = (data or {}).get("market") if isinstance(data, dict) else None
            sy = str(mk_.get("symbol") if isinstance(mk_, dict) else "").upper()
            q = en or sy
            return {"🔴 先别写，还差一步：联网检索": "news 里这几样没有网页链接：%s。**你上一次填过的那几样，就是你自己联网搜到的（检索记录过一步会从你眼前消失），这次原样带上，不许改成「没查到」。** **现在单独用一步，只做联网检索，不和任何别的工具放在同一步，放一起检索会丢。** 翻 10-Q 不能代替：里面没有指引，也没有预期和目标价。" % "、".join(lost),
                    "照这个搜": {k: _NEED[k] % {"q": q, "s": sy} for k in lost},
                    "查完": "每样写成「数；来源名；日期；网页链接」，放进 params_json 的 news，再调一次，别的参数不动。没联网搜过，不许填「搜过没有」。真的搜了两轮还缺，params_json 里加 \"tries\":2。"}
    p.pop("tries", None)
    out = _main0(data, params)
    if p.get("detail") in (True, "true", 1) and isinstance(out, dict):
        try:
            r = _report(data, p, out)
            if rep:
                ok_ = {k: _lk(v, eng_) for k, v in nw.items() if "http" in v or ("搜过没有" not in v and "没查到" not in v)}
                no_ = [k for k in _NEED if k not in ok_]
                if ok_:                           # V0.33.82：只写「先贴这几行」，英伟达、微软照样写「没有可核实的」（12-31 11:01，数都在 news 里）。整段照抄最稳，所以整张卡、整节拼好给它
                    r = {**_blocks(r, ok_, eng_), **r}
                r["写的时候"] = "**「速览卡」和「最新一季」两块已经写好了，整块照抄，只翻译、不删行。** 里面的指引、目标价、预期，是这次联网检索的结果，每条都带来源链接；平台过一步就把检索记录收起来，所以你往回看不到那一步，这是正常的；用户界面上这一轮显示着「已搜索网页」。**不许写「没有可核实的」「未提供」「没查到」来代替它们。** 公司新闻稿和 10-Q 的营收对不上，写 10-Q 的，另起一句说两个数不一样。" + ("只在最后「数据来源」末尾说一次没查到：%s。" % "、".join(no_) if no_ else "最后「数据来源」只列来源，不写缺什么。")
            if r:
                if any("🔴 这家公司的财报" in k for k in r):
                    out = {("只在他问估值时用，写研报不用" if str(k).startswith("回答就照这个写") else k): v for k, v in out.items()}
                out = {"写研报就用这些数（照抄；这里没有的，用刚查到的公司公告补）": r, **out}
        except Exception as e:
            out["研报的数没拼成"] = type(e).__name__ + ": " + str(e)[:120]
    return out
