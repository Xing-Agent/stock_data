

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
        if _re3.search(r"从高点|高点回|高位回|回撤|回落|回调|累计|每周|一周|每月|一个月跌|单周|单月", t):
            o["note"] = "你说的是一段时间里合起来跌 %g%%（从高点回落，或者一周、一个月里跌），现成的规则里没有这一条。下面是按最接近的一种算的：单日收盘比前一天跌 %g%% 或更多。两者不是一回事，照实告诉用户这是近似。" % (x, x)
        o["set"] = {"rule": "big_drop", "rule_args": {"pct": x}}
        o["say"] = "我按「单日收盘比前一天跌 %g%% 或更多，第二天开盘买」算的。" % x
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
        eq *= 1 + r; peak = max(peak, eq); dd = min(dd, eq / peak - 1); win += r > 0
    res = {"时间段": "%s 到 %s" % (bars[0]["date"][:10], bars[-1]["date"][:10]), "笔数": len(trades), "赚钱的笔数": win, "连着算总收益": "%+.2f%%" % ((eq - 1) * 100),
           "最深回撤（按每笔了结时算）": "%.2f%%" % (dd * 100), "逐笔": trades}
    zh = "%s 到 %s，一共 %d 笔，%d 笔赚钱；每次全仓进出连着算 %+.2f%%，最深回撤 %.2f%%（按每笔了结时算）。" % (bars[0]["date"][:10], bars[-1]["date"][:10], len(trades), win, (eq - 1) * 100, dd * 100)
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
