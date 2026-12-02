"""均线策略回测（平台 execute_python 用）。数据由平台按 datasets 注入：data["market"]["bars"]（原始日线，没复权）和 data["market"]["actions"]（拆股、分红）。

规则：快线上穿慢线，第二天开盘买；快线下穿慢线，第二天开盘卖；另有止损：从买入价跌 stop_pct 就卖（当天最低价碰到就算，按止损价成交，跳空低开按开盘价）。
只做多，每次全仓进、全仓出。价格先按拆股复权再算（分红不调价，单独记）。手续费 fee_pct、滑点 slip_pct 都是单边。
params 可以给：fast（默认 20）、slow（默认 60）、stop_pct（默认 8，填 0 表示不设止损）、cash（默认 100000）、fee_pct（默认 0）、slip_pct（默认 0.05）。
"""


def adjust_for_splits(bars, actions):
    """把拆股、并股之前的价格调到和最新的股数一个口径。返回新的 bars（按日期排好）和这段时间里的拆股列表。别的策略脚本也用这个函数。"""
    bars = sorted(({**b} for b in bars), key=lambda b: b["date"])
    splits = sorted(((e["effective_date"], float(e["split_coefficient"])) for e in actions
                     if e.get("action_type") == "split" and e.get("split_coefficient")), key=lambda x: x[0])
    for day, ratio in splits:
        if not ratio or ratio == 1:
            continue
        for b in bars:
            if b["date"] < day:
                for k in ("open", "high", "low", "close"):
                    b[k] = float(b[k]) / ratio
                if b.get("volume") is not None:
                    b["volume"] = float(b["volume"]) * ratio
    for b in bars:
        for k in ("open", "high", "low", "close"):
            b[k] = float(b[k])
    return bars, [{"date": d, "ratio": r} for d, r in splits]


def check_jumps(bars):
    """复权以后还有没有离谱的单日涨跌（收盘比前一天跌四成以上或涨一倍以上）。有就说明可能没调好，要在回答里告诉用户。"""
    odd = []
    for a, b in zip(bars, bars[1:]):
        if a["close"] > 0:
            chg = b["close"] / a["close"] - 1
            if chg <= -0.4 or chg >= 1.0:
                odd.append({"date": b["date"], "change_pct": round(chg * 100, 1)})
    return odd


def max_drawdown_pct(values):
    peak, worst = values[0], 0.0
    for v in values:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    return round(worst * 100, 2)


def main(data, params=None):
    p = params or {}
    fast, slow = int(p.get("fast", 20)), int(p.get("slow", 60))
    stop = float(p.get("stop_pct", 8)) / 100
    cash0 = cash = float(p.get("cash", 100000))
    fee, slip = float(p.get("fee_pct", 0)) / 100, float(p.get("slip_pct", 0.05)) / 100
    market = data["market"]
    bars, splits = adjust_for_splits(market["bars"], market.get("actions") or [])
    if len(bars) < slow + 2:
        return {"error": "日线不够", "bars": len(bars), "need": slow + 2}
    closes = [b["close"] for b in bars]
    sma = lambda n, i: sum(closes[i - n + 1:i + 1]) / n
    shares, entry, trades, equity = 0.0, 0.0, [], []
    for i, b in enumerate(bars):
        if i > slow:                                              # 只用昨天及更早的收盘出信号，今天开盘成交
            f1, s1, f0, s0 = sma(fast, i - 1), sma(slow, i - 1), sma(fast, i - 2), sma(slow, i - 2)
            if not shares and f0 <= s0 and f1 > s1 and i < len(bars) - 1:
                px = b["open"] * (1 + slip); shares = cash * (1 - fee) / px; entry = px; cash = 0.0
                trades.append({"buy_date": b["date"], "buy_price": round(px, 4)})
            elif shares and f0 >= s0 and f1 < s1:
                px = b["open"] * (1 - slip); cash = shares * px * (1 - fee); shares = 0.0
                trades[-1].update(sell_date=b["date"], sell_price=round(px, 4), reason="均线下穿", pnl_pct=round((px / entry - 1) * 100, 2))
        if shares and stop and b["low"] <= entry * (1 - stop) and b["date"] != trades[-1]["buy_date"]:
            px = min(b["open"], entry * (1 - stop)) * (1 - slip); cash = shares * px * (1 - fee); shares = 0.0
            trades[-1].update(sell_date=b["date"], sell_price=round(px, 4), reason="止损", pnl_pct=round((px / entry - 1) * 100, 2))
        equity.append(cash + shares * b["close"])
    if shares:
        px = bars[-1]["close"]; cash = shares * px; shares = 0.0
        trades[-1].update(sell_date=bars[-1]["date"], sell_price=round(px, 4), reason="期末按收盘价算", pnl_pct=round((px / entry - 1) * 100, 2))
    done = [t for t in trades if "pnl_pct" in t]
    wins = [t["pnl_pct"] for t in done if t["pnl_pct"] > 0]; losses = [-t["pnl_pct"] for t in done if t["pnl_pct"] <= 0]
    hold = [cash0 * c / bars[0]["close"] for c in closes]
    return {
        "symbol": market.get("symbol"), "rule": f"{fast} 日线上穿 {slow} 日线买、下穿卖，止损 {round(stop * 100, 2)}%",
        "period": [bars[0]["date"], bars[-1]["date"]], "bars": len(bars), "splits_adjusted": splits, "odd_jumps_after_adjust": check_jumps(bars),
        "trades": len(done), "win_rate_pct": round(len(wins) / len(done) * 100, 1) if done else None,
        "profit_factor": round(sum(wins) / sum(losses), 2) if losses and sum(losses) > 0 else None,
        "strategy_return_pct": round((equity[-1] / cash0 - 1) * 100, 2), "strategy_max_drawdown_pct": max_drawdown_pct(equity),
        "buy_and_hold_return_pct": round((hold[-1] / cash0 - 1) * 100, 2), "buy_and_hold_max_drawdown_pct": max_drawdown_pct(hold),
        "too_few_trades": len(done) < 10, "trade_list": done,
    }
