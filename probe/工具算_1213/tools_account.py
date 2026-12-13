# -*- coding: utf-8 -*-
"""工具箱「按工具算」·要看整个账户的仓位工具（预备-组合 · 《1064》· 2026-12-13）

tool_calc.py 会自动把这里的 TOOLS_EXT 并进去。每样工具要用户的持仓，从 p["positions"] 取：
  positions：一串 {symbol, shares, entry, stop, sector, side, kind, price}
    symbol  代码（必填）        shares  股数 / 个数（必填）        entry  成本价（必填）
    stop    现在的止损（没给就没法算这一笔的风险，会请用户补；这只票自己没给止损时，按「现价 − 2 倍 14 天 ATR」估，同《1128》）
    sector  板块（同板块上限要用）    side  long / short（默认 long）
    kind    个股 / ETF / 杠杆ETF / 币（不给就按代码猜：常见的 2 倍、3 倍 ETF 算杠杆ETF；BTC、ETH 这类算币；其余算个股）
    price   现价（不给就用成本价；只用来算现在的市值）
其他参数：capital 本金；risk_pct 新这一笔亏几成（默认 0.5）；symbol / sector / kind 是「这一笔新单」的；
  grade 好 / 一般 / 差（按机会大小分档用）；recent_results 最近平掉的几笔赚亏（按时间先后，正数赚、负数亏，金额或 R 都行）；
  equity_peak 账户历史最高净值（连亏就减仓用，不给就只看连亏笔数）。
下单那一刻知道什么：只用用户现在告诉我们的持仓，和这只票最后一根已经走完的日线。
"""

LEV = {"TQQQ", "SQQQ", "QLD", "QID", "SOXL", "SOXS", "UPRO", "SPXU", "SPXL", "SPXS", "SSO", "SDS", "TNA", "TZA", "UWM", "TWM", "LABU", "LABD",
       "FAS", "FAZ", "TECL", "TECS", "FNGU", "FNGD", "NUGT", "DUST", "JNUG", "JDST", "UDOW", "SDOW", "DDM", "DXD", "UVXY", "SVXY", "UCO", "SCO",
       "BOIL", "KOLD", "YINN", "YANG", "TMF", "TMV", "NVDL", "TSLL", "CONL", "MSTU", "MSTX", "BITX", "ETHU", "USD", "ROM", "CURE", "DPST", "WEBL"}
COIN = {"BTC", "ETH", "BTCUSD", "ETHUSD", "BTCUSDT", "ETHUSDT", "BTC-USD", "ETH-USD", "SOL", "SOLUSD", "SOLUSDT", "SOL-USD", "XRP", "DOGE"}


def _r2(x):
    return None if x is None else round(float(x), 2)


def _usd(x):
    return "${:,.2f}".format(x)


def _kind(sym, given=None):
    if given:
        g = str(given)
        if "币" in g or g.lower() in ("crypto", "coin"):
            return "币"
        if "杠杆" in g or g.lower() in ("leveraged", "leveraged etf"):
            return "杠杆ETF"
        if g.upper() == "ETF":
            return "ETF"
        return "个股"
    s = str(sym or "").upper().replace(" ", "")
    if s in COIN or s.endswith("USDT") or s.startswith("BTC") or s.startswith("ETH"):
        return "币"
    if s in LEV:
        return "杠杆ETF"
    return "个股"


def _slots(kind):
    return 2 if kind in ("杠杆ETF", "币") else 1


def _持仓(ctx):
    """把 p["positions"] 理成干净的一串；返回 (持仓, 缺了什么的提醒)。"""
    raw = ctx["p"].get("positions")
    if raw is None:
        return None, []
    if isinstance(raw, str):
        import json
        try:
            raw = json.loads(raw)
        except Exception:
            return None, ["持仓的格式我读不懂"]
    out, miss = [], []
    me = str(ctx["p"].get("symbol") or "").upper()
    for x in raw or []:
        try:
            sym = str(x.get("symbol") or x.get("代码") or "").upper()
            sh = float(x.get("shares") or x.get("股数") or 0)
            en = float(x.get("entry") or x.get("成本") or 0)
        except Exception:
            miss.append("有一笔的格式读不懂"); continue
        if not sym or sh <= 0 or en <= 0:
            miss.append("%s 缺股数或成本价" % (sym or "有一笔")); continue
        side = str(x.get("side") or "long").lower(); side = "short" if side in ("short", "空", "做空") else "long"
        st = x.get("stop", x.get("止损"))
        st = float(st) if st not in (None, "", "None") else None
        估 = False
        if st is None and sym == me:                      # 就是现在看的这只：按现价 − 2 倍 ATR 估
            st = ctx["last"] - 2 * ctx["atr"] if side == "long" else ctx["last"] + 2 * ctx["atr"]; 估 = True
        if st is None:
            miss.append("%s 没给止损" % sym)
        pr = x.get("price") or x.get("现价")
        pr = float(pr) if pr not in (None, "") else (ctx["last"] if sym == me else en)
        k = _kind(sym, x.get("kind"))
        if side == "long":
            risk = None if st is None else max(0.0, sh * (en - st))
            保本 = st is not None and st >= en
        else:
            risk = None if st is None else max(0.0, sh * (st - en))
            保本 = st is not None and st <= en
        out.append(dict(symbol=sym, shares=sh, entry=en, stop=st, 止损是估的=估, side=side, kind=k, 名额=_slots(k), risk=risk, 已推保本=保本,
                        sector=str(x.get("sector") or x.get("板块") or "").strip() or None, 市值=sh * pr))
    return out, miss


def _要持仓(name):
    zh = ("%s：要看你手上已经拿着的单子才算得了。请把持仓告诉我，每一笔要：代码、股数、成本价、现在的止损"
          "（算板块上限还要板块）。比如：AAPL 100 股、成本 150、止损 140、科技。没有持仓就说「空仓」。" % name)
    return {"算出来的": {"缺": "持仓"}, "中文": zh,
            "English": "%s needs your current holdings: symbol, shares, cost and current stop for each (plus sector for the sector cap)." % name}


def _新单(ctx):
    """这一笔新单：按默认规矩算的风险金额（本金没给就只能给百分比）。"""
    cap, rp, e, st = ctx["capital"], ctx["risk_pct"], ctx["entry"], ctx["stop"]
    d = abs(e - st)
    if not cap:
        return dict(风险=None, 股数=None, 每股风险=d)
    n = int(cap * rp / 100.0 / d) if d > 0 else 0
    n = min(n, int(cap // e)) if e > 0 else n
    return dict(风险=n * d, 股数=n, 每股风险=d)


# ---------------------------------------------------------------- 同时最多 6 笔（《1128》，我们的规矩）
def acct_slots(ctx):
    pos, miss = _持仓(ctx)
    if pos is None:
        return _要持仓("同时最多几笔")
    side = ctx["side"]; me = str(ctx["p"].get("symbol") or "").upper()
    k_new = _kind(me, ctx["p"].get("kind")); need = _slots(k_new)
    same = [x for x in pos if x["side"] == side]
    used = sum(x["名额"] for x in same); left = 6 - used
    已有 = [x for x in same if x["symbol"] == me]
    lines = ["%s %s（占 %d 个%s）" % (x["symbol"], x["kind"], x["名额"], "，已推保本也照算" if x["已推保本"] else "") for x in same]
    num = {"同方向已用名额": used, "上限": 6, "还剩": max(left, 0), "这一笔要占": need, "这一笔的品种": k_new,
           "放得下": left >= need, "逐笔": [{"代码": x["symbol"], "品种": x["kind"], "占几个": x["名额"], "已推保本": x["已推保本"]} for x in same]}
    方向 = "多单" if side == "long" else "空单"
    if 已有:
        head = "你手上已经拿着 %s 了，这一笔是在原来那笔上加，不另占名额（加仓要不要做，看加仓那几样工具）。" % me
        ok = True
    elif left >= need:
        head = "放得下：同方向（%s）已经用了 %d 个名额（上限 6），还剩 %d 个；这一笔是%s，要占 %d 个。" % (方向, used, left, k_new, need)
        ok = True
    else:
        head = ("满了：同方向（%s）已经用了 %d 个名额（上限 6），只剩 %d 个；这一笔是%s，要占 %d 个，放不下。"
                "方向、等待区、扳机、止损、目标位照常看，但先别下单：要做这一笔，先平掉手上一笔，或者等一笔走完。"
                "超了以后一次大跌可能一起亏，亏的会比单笔 0.5%% 多得多。挑哪一笔平，你自己定。" % (方向, used, max(left, 0), k_new, need))
        ok = False
    zh = head + ("现在手上：" + "；".join(lines) + "。" if lines else "现在同方向没有持仓。") + \
        "规矩：多单、空单分开数；个股和普通 ETF 一笔占 1 个，杠杆 ETF 和币一笔占 2 个（这一条是经验，没拿历史试过）；推了保本的照样占名额，直到全部平掉。"
    if miss:
        zh += "另外：" + "；".join(miss) + "（不影响数名额）。"
    return {"算出来的": num, "中文": zh,
            "English": "Position slots: %d of 6 used on the %s side; this %s needs %d. %s" % (used, side, k_new, need, "Fits." if ok else "Full: close one first or wait.")}


# ---------------------------------------------------------------- 总风险上限（埃尔德 6%）
def acct_total_risk(ctx):
    pos, miss = _持仓(ctx)
    if pos is None:
        return _要持仓("总风险上限")
    cap = ctx["capital"]; lim = float(ctx["p"].get("total_risk_limit", 6)); lim = int(lim) if lim == int(lim) else lim
    known = [x for x in pos if x["risk"] is not None]; unk = [x["symbol"] for x in pos if x["risk"] is None]
    now = sum(x["risk"] for x in known); new = _新单(ctx)
    num = {"手上全部打到止损会亏": _r2(now), "这一笔按默认规矩会再亏": _r2(new["风险"]), "上限（占本金）": "%s%%" % lim,
           "没给止损、没算进去的": unk, "逐笔": [{"代码": x["symbol"], "打到止损会亏": _r2(x["risk"]), "止损是估的": x["止损是估的"]} for x in pos]}
    if not cap:
        zh = ("总风险上限（埃尔德的 6%% 规则）：手上全部打到止损，一共会亏 %s。把本金告诉我，我就能算出这占本金几成、离 %s%% 的线还差多少、这一笔还能不能下。" % (_usd(now), lim))
        if unk: zh += "这几笔没给止损，没算进去：%s。" % "、".join(unk)
        return {"算出来的": num, "中文": zh + "我们试的：十只票左右的账户里几乎碰不到这条线，加不加一个样。",
                "English": "Total open risk if every stop is hit: %s. Give me your account size to compare with the %s%% cap." % (_usd(now), lim)}
    pct_now = now / cap * 100; pct_new = (now + (new["风险"] or 0)) / cap * 100; room = cap * lim / 100 - now
    num.update({"现在占本金": "%s%%" % _r2(pct_now), "加上这一笔占本金": "%s%%" % _r2(pct_new), "离上限还能亏": _r2(max(room, 0))})
    if pct_new <= lim:
        verdict = "加上这一笔是 %s%%，没到 %s%% 的线，可以下。" % (_r2(pct_new), lim)
    elif pct_now < lim:
        sh = int(room / new["每股风险"]) if new["每股风险"] > 0 else 0
        verdict = "加上这一笔是 %s%%，超了 %s%% 的线；要守这条线，这一笔最多买 %d 股（能亏 %s）。" % (_r2(pct_new), lim, sh, _usd(room)); num["守线最多买"] = sh
    else:
        verdict = "现在已经 %s%%，到线了，这一笔先别下。" % _r2(pct_now)
    zh = ("总风险上限（埃尔德的 6%% 规则）：手上全部打到止损一共会亏 %s，占本金（%s）的 %s%%。%s推了保本的（止损在成本或以上）算 0。" % (_usd(now), _usd(cap), _r2(pct_now), verdict))
    if unk: zh += "这几笔没给止损，没算进去，实际只会更多：%s。" % "、".join(unk)
    if any(x["止损是估的"] for x in pos): zh += "这只票你没给止损，按现价减 2 倍日均波动估的。"
    zh += "提醒：我们现在的规矩用的是「同时最多 6 笔」，不是这条；我们试的：十只票左右的账户里几乎碰不到这条线，加不加一个样。"
    return {"算出来的": num, "中文": zh, "English": "Total open risk %s (%s%% of %s); with this trade %s%% vs a %s%% cap." % (_usd(now), _r2(pct_now), _usd(cap), _r2(pct_new), lim)}


# ---------------------------------------------------------------- 按机会大小分档
def acct_grade(ctx):
    g = str(ctx["p"].get("grade") or "").strip(); cap = ctx["capital"]; e, st = ctx["entry"], ctx["stop"]; d = abs(e - st)
    档 = {"好": 1.5, "一般": 1.0, "差": 0.5}
    if g not in 档:
        return {"算出来的": {"分档": "好 1.5% / 一般 1% / 差 0.5%"},
                "中文": "按机会大小分档：好机会一笔亏 1.5%%，一般的 1%%，差的 0.5%%。你觉得这一笔算好、一般还是差？告诉我，再加上本金，我按止损 %s 算股数。"
                        "提醒：我们拿历史试过，按进场前的几样特征（大周期共振、区间长短、强弱、前一段、量、碰顶次数）事先挑，两段时间都挑不准；多下的那部分主要是下得多，不是挑得准。" % _usd(st),
                "English": "Opportunity grading: good 1.5%, normal 1%, weak 0.5% risk. Tell me which this is."}
    rp = 档[g]
    if not cap:
        return {"算出来的": {"这一档亏几成": "%s%%" % rp}, "中文": "按机会大小分档：你定的是「%s」，一笔最多亏本金的 %s%%。把本金告诉我，我按止损 %s 算股数。" % (g, rp, _usd(st)),
                "English": "Grade %s: risk %s%% per trade. Tell me your account size." % (g, rp)}
    n = min(int(cap * rp / 100 / d), int(cap // e)) if d > 0 else 0; n0 = min(int(cap * 0.5 / 100 / d), int(cap // e)) if d > 0 else 0
    zh = ("按机会大小分档：你定的是「%s」，一笔最多亏 %s%%（%s）。进场 %s、止损 %s，每股风险 %s，买 %d 股，约占本金 %s%%。"
          "按我们默认的 0.5%% 是 %d 股。提醒：这只票要是打到止损，会亏 %s；连着亏几笔时，好档那几笔亏得是平常的三倍。"
          "我们试的：按进场前的特征事先分好坏，两段时间都分不准。这一档是你自己定的，判断的依据（比如你对这家公司的了解）只有你知道。" % (
              g, rp, _usd(cap * rp / 100), _usd(e), _usd(st), _usd(d), n, _r2(n * e / cap * 100), n0, _usd(n * d)))
    return {"算出来的": {"这一档亏几成": "%s%%" % rp, "股数": n, "按默认 0.5% 的股数": n0, "打到止损会亏": _r2(n * d), "占本金": "%s%%" % _r2(n * e / cap * 100)},
            "中文": zh, "English": "Grade %s: %s%% risk, %d shares (default 0.5%% would be %d)." % (g, rp, n, n0)}


# ---------------------------------------------------------------- 连亏就减仓
def acct_losing_streak(ctx):
    p = ctx["p"]; res = p.get("recent_results"); cap = ctx["capital"]; peak = p.get("equity_peak")
    if res is None and peak is None:
        return {"算出来的": {"缺": "最近几笔的赚亏、账户最高净值"},
                "中文": "连亏就减仓：连亏 4 笔，或者账户从最高点回撤 8%，每笔的风险减半，赚回来再恢复。请告诉我最近平掉的几笔各是赚是亏（按时间先后），"
                        "以及账户最高的时候有多少钱，我算现在该不该减。",
                "English": "Losing-streak cut: tell me your last closed trades (win/loss in order) and your peak equity."}
    if isinstance(res, str):
        res = [x for x in res.replace("，", ",").split(",") if x.strip()]
    vals = []
    for x in res or []:
        try: vals.append(float(x))
        except Exception:
            s = str(x)
            vals.append(-1.0 if ("亏" in s or "损" in s) else (1.0 if "赚" in s else 0.0))
    streak = 0
    for v in reversed(vals):
        if v < 0: streak += 1
        else: break
    dd = None
    if peak and cap:
        dd = max(0.0, (float(peak) - cap) / float(peak) * 100)
    cut = streak >= 4 or (dd is not None and dd >= 8)
    rp = ctx["risk_pct"] / 2 if cut else ctx["risk_pct"]
    why = []
    if streak >= 4: why.append("已经连亏 %d 笔" % streak)
    if dd is not None and dd >= 8: why.append("账户从最高点回撤了 %s%%" % _r2(dd))
    e, st = ctx["entry"], ctx["stop"]; d = abs(e - st)
    n = min(int(cap * rp / 100 / d), int(cap // e)) if (cap and d > 0) else None
    zh = "连亏就减仓：最近连着亏了 %d 笔%s。" % (streak, "，账户离最高点回撤 %s%%" % _r2(dd) if dd is not None else "（账户最高净值没给，只看连亏笔数）")
    if cut:
        zh += "%s，到线了：这一笔的风险减半，从 %s%% 降到 %s%%。" % ("、".join(why), ctx["risk_pct"], rp)
        zh += ("按止损 %s 算，买 %d 股。" % (_usd(st), n)) if n is not None else "把本金告诉我，我算减半以后买几股。"
        zh += "赚回来（账户回到最高点附近）再恢复。"
    else:
        zh += "还没到线（连亏 4 笔或回撤 8%%），照常按 %s%% 下。" % ctx["risk_pct"]
        if n is not None: zh += "按止损 %s 算，买 %d 股。" % (_usd(st), n)
    zh += "我们试的：放在它适用的情况里，两段时间也没看出稳定的好处；我们这套做法正常就会回撤一两成，回撤线定得太近会一直在减仓。"
    return {"算出来的": {"连亏几笔": streak, "从最高点回撤": None if dd is None else "%s%%" % _r2(dd), "要不要减": cut, "这一笔亏几成": "%s%%" % rp, "股数": n},
            "中文": zh, "English": "Losing streak %d%s: %s; risk %s%% this trade." % (streak, "" if dd is None else ", drawdown %s%%" % _r2(dd), "cut in half" if cut else "no cut", rp)}


# ---------------------------------------------------------------- 同板块上限
def acct_sector_cap(ctx):
    pos, miss = _持仓(ctx)
    if pos is None:
        return _要持仓("同板块上限")
    sec = str(ctx["p"].get("sector") or "").strip()
    if not sec:
        secs = sorted({x["sector"] for x in pos if x["sector"]})
        return {"算出来的": {"缺": "这一笔的板块"}, "中文": "同板块上限：同一个板块最多 3 笔，而且这几笔加起来最多亏账户的 3%%。这一笔是哪个板块？告诉我%s。" % (
                    "（你手上已有：" + "、".join(secs) + "）" if secs else ""), "English": "Sector cap: tell me this trade's sector."}
    cap = ctx["capital"]; side = ctx["side"]; maxn = int(ctx["p"].get("sector_max_trades", 3)); maxr = float(ctx["p"].get("sector_max_risk", 3)); maxr = int(maxr) if maxr == int(maxr) else maxr
    same = [x for x in pos if x["sector"] == sec and x["side"] == side]
    nos = [x["symbol"] for x in pos if not x["sector"]]
    r_now = sum(x["risk"] for x in same if x["risk"] is not None); unk = [x["symbol"] for x in same if x["risk"] is None]
    new = _新单(ctx)
    num = {"板块": sec, "同板块已有几笔": len(same), "笔数上限": maxn, "同板块打到止损会亏": _r2(r_now), "风险上限（占本金）": "%s%%" % maxr,
           "同板块的": [x["symbol"] for x in same]}
    parts = ["同板块上限：「%s」这个板块你手上已经有 %d 笔%s，上限 %d 笔。" % (sec, len(same), "（" + "、".join(num["同板块的"]) + "）" if same else "", maxn)]
    ok = len(same) < maxn
    if not ok:
        parts.append("笔数已经满了，这一笔先别下。")
    if cap:
        pct_now = r_now / cap * 100; pct_new = (r_now + (new["风险"] or 0)) / cap * 100
        num.update({"现在占本金": "%s%%" % _r2(pct_now), "加上这一笔占本金": "%s%%" % _r2(pct_new)})
        parts.append("这几笔全部打到止损会亏 %s，占本金 %s%%；加上这一笔是 %s%%（上限 %s%%）。" % (_usd(r_now), _r2(pct_now), _r2(pct_new), maxr))
        if ok and pct_new > maxr:
            room = cap * maxr / 100 - r_now
            if room <= 0: parts.append("风险已经到线，这一笔先别下。"); ok = False
            else:
                sh = int(room / new["每股风险"]) if new["每股风险"] > 0 else 0; num["守线最多买"] = sh
                parts.append("要守这条线，这一笔最多买 %d 股。" % sh)
        elif ok:
            parts.append("两条线都没到，可以下。")
    else:
        parts.append("这几笔全部打到止损会亏 %s。把本金告诉我，我算这占本金几成、还能不能下。" % _usd(r_now))
    if unk: parts.append("这几笔没给止损，风险没算进去：%s。" % "、".join(unk))
    if nos: parts.append("这几笔没写板块，没算进来：%s。" % "、".join(nos))
    parts.append("我们试的：放在它适用的情况里，两段时间也没看出稳定的好处。")
    num["能下"] = ok
    return {"算出来的": num, "中文": "".join(parts), "English": "Sector cap for %s: %d of %d trades; %s." % (sec, len(same), maxn, "ok" if ok else "full")}


# 代号: (函数, 中文名, 其他叫法, 哪一类, 我们试的结果——和 toolbox.md 保持一致)
TOOLS_EXT = {
    "acct_slots":         (acct_slots, "同时最多 6 笔", ["同时最多几笔", "6笔", "名额", "持仓笔数上限", "最多拿几只"], "仓位",
                           "我们的规矩：同时最多 6 笔两段时间都站得住；杠杆 ETF 和币一笔算两笔是经验，没拿历史试过"),
    "acct_total_risk":    (acct_total_risk, "总风险上限", ["总风险", "6%规则", "埃尔德6%", "组合风险上限"], "仓位",
                           "试过：十只票左右的账户里几乎碰不到这条线，加不加一个样"),
    "acct_grade":         (acct_grade, "按机会大小分档", ["分档", "好机会多下", "ABC档", "A档B档"], "仓位", "试过·没试出"),
    "acct_losing_streak": (acct_losing_streak, "连亏就减仓", ["连亏减仓", "回撤减仓", "手风不顺减仓"], "仓位",
                           "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
    "acct_sector_cap":    (acct_sector_cap, "同板块上限", ["板块上限", "同一板块最多几笔", "行业上限"], "仓位",
                           "试过·没试出（放在它适用的情况里，两段时间也没看出稳定的好处）"),
}
