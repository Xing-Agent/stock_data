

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


def main(data, params=None):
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
