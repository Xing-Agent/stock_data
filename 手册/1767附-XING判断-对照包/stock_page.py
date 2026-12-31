# -*- coding: utf-8 -*-
"""个股页专用：跑一次，「一分钟看懂」和「XING 判断」要的字全给（2026-12-29，Lin 12-18 同意的《770》《1567》）。
不经过模型，每天收盘后每只票跑一次，存起来，页面直接读。要和 key_levels.py、fin_run.py 放在同一个目录（用当天上线的那个技能包里的）。

data：
  market    日线，最近一年，include_actions（和小星一样）
  intraday  5 分钟线，最近三个月；取不到就不放
  bench     SPY 日线，最近一年
  hist_<代码>        日线，最近十年（至少三年），include_actions
  hist_bench         SPY 日线，和上面同一段
  fin_<代码> finq_<代码>  财务，和 xing-technical-analysis 卡里写的一样；ETF 不放
params：{"symbol":"AAPL"}；要带历史成绩那几句，加 "with_history":true（默认不带）
返回：见文件最后的 main。每一段都是可以直接显示的 Markdown；没有的那一段给空字符串，页面就不显示那一块。"""
import copy, json, re
import key_levels as K


def _bars(d, sym):
    b = K.adjust_for_splits([dict(x) for x in (d or {}).get("bars") or [] if x.get("close")], (d or {}).get("actions"))[0] if (d or {}).get("bars") else []
    return sorted(b, key=lambda x: str(x["date"]))


def _months(a, b):
    import datetime as D
    p = lambda s: D.date(*map(int, str(s)[:10].split("-")))
    return (p(b) - p(a)).days / 30.4


def temper(bars, bench):
    """性格：从高点跌两成以上有几次、一般跌多深、多久涨回来、比大盘晃几倍。只数已经走完的；现在还没走完的单说。"""
    if len(bars) < 700:
        return ""
    yrs = _months(bars[0]["date"], bars[-1]["date"]) / 12
    pk, lo, done, cur = bars[0], bars[0], [], None
    for b in bars[1:]:
        if b["close"] >= pk["close"]:
            dd = 1 - lo["close"] / pk["close"]
            if dd >= .2:
                done.append((dd, _months(pk["date"], b["date"])))
            pk = lo = b
        elif b["close"] < lo["close"]:
            lo = b
    if 1 - lo["close"] / pk["close"] >= .2:
        cur = (pk, lo)
    med = lambda v: sorted(v)[len(v) // 2] if len(v) % 2 else sum(sorted(v)[len(v) // 2 - 1:len(v) // 2 + 1]) / 2
    o = []
    if done:
        o.append("过去 %.0f 年，从高点跌两成以上、又涨回来的有 %d 次，一般跌 %.0f%%，%s涨回原来的高点。" % (yrs, len(done), med([x[0] for x in done]) * 100, "大约 %.0f 个月" % max(1, med([x[1] for x in done]))))
    elif not cur:
        o.append("过去 %.0f 年，没有从高点跌过两成。" % yrs)
    if cur:
        o.append("现在这一次，从 %s的高点最多跌了 %.0f%%，还没涨回去。" % ("%s 年 %d 月" % (str(cur[0]["date"])[:4], int(str(cur[0]["date"])[5:7])), (1 - cur[1]["close"] / cur[0]["close"]) * 100))
    try:
        sd = lambda B: (lambda r: (sum((x - sum(r) / len(r)) ** 2 for x in r) / len(r)) ** .5)([b["close"] / a["close"] - 1 for a, b in zip(B[-252:], B[-251:])])
        k = sd(bars) / sd(bench)
        o.append("平常比大盘晃得厉害，约 %.1f 倍。" % k if k >= 1.15 else "平常比大盘还稳一点。" if k < .9 else "平常晃得和大盘差不多。")
    except Exception:
        pass
    return "".join(o)


def _no_hist(x):
    out = []
    for ln in x.split("\n"):
        if re.search(r"试过|十笔里|两段都|回测|历史上", ln):
            head = re.match(r"(?:- |\d+\. )?\*\*[^*]+\*\*", ln)
            body = ln[head.end():] if head else ln
            keep = "".join(z for z in re.findall(r"[^。；]+[。；]?", body) if not re.search(r"试过|十笔里|两段都|回测|历史上", z))
            if head and re.search(r"试过|回测|历史", head[0]) or not keep.strip():
                continue
            ln = (head[0] if head else "") + keep
        out.append(ln)
    t = "\n".join(out).strip()
    return "" if re.fullmatch(r"\*\*[^*]+\*\*", t) else t


def _run(data, p):
    p0 = dict(p); p = {k: v for k, v in p.items() if k != "with_history"}
    if not (data.get("intraday") or {}).get("bars"):
        p = dict(p, daily_only=True)
    o = K.main(copy.deepcopy(data), json.dumps(dict({"lang": "zh", "checked": True, "acct": "没说"}, **p)))
    k = next(iter(o))
    v = o[k]
    t = v if isinstance(v, str) else (v or {}).get("中文") if isinstance(v, dict) else ""
    if not (str(k).startswith("回答就照这个写") or str(k).startswith("计划一句话")) or not isinstance(t, str):
        return "", o
    drop = ("**先知道一件事：** 它最近一个月有没有出事", "**告诉我三样", "**补上这几样", "**告诉我")
    ps = [x for x in t.split("\n\n") if not x.startswith(drop) and "由你填" not in x]
    if not p0.get("with_history"):                # 第一版页面不放历史成绩：含「试过」「十笔里」的句子去掉，整段只剩标题的也去掉（V0.33.71，技术 12-30 第 5 条）
        ps = [x for x in (_no_hist(x) for x in ps) if x]
    return "\n\n".join(ps).replace("这是照现在的数先算的，到时候再问我一遍，按新的走势重算。", "这是照昨天收盘算的，到时候会变。").replace("告诉我账户一共多少钱，我直接算出先卖几股。", "想算准，点下面「我有持仓，帮我算」。"), o


def main(data, params=None):
    p = json.loads(params) if isinstance(params, str) else dict(params or {})
    s = str(p.get("symbol") or "").upper()
    d = {k: v for k, v in dict(data).items() if k != "hist_bench"}
    buy, ob = _run(d, {"symbol": s, "need": "buy", "with_history": p.get("with_history")})
    hold, oh = _run(d, {"symbol": s, "need": "stop", "with_history": p.get("with_history")})
    one = {"它是谁": "", "性格": "", "技术面": "", "基本面": ""}
    try:
        one["性格"] = temper(_bars(data.get("hist_" + s), s), _bars(data.get("hist_bench"), "SPY"))
    except Exception:
        pass
    m = re.search(r"\*\*大方向：\*\* ([^\n]*)", buy)
    head = re.sub(r"[*]", "", buy.split("\n")[0]) if buy else ""
    trend = (m.group(1) if m else head.split("（", 1)[-1].split("。", 1)[-1])
    # 技术 12-31：分两档卖的（MSFT、AVGO），原来只写第一档，像是一次全卖。改成把「已经拿着」那份第一句整句放上来
    h1 = next((re.findall(r"\*\*([^*]+)\*\*", x)[0] for x in hold.split("\n") if re.match(r"\*\*[^*]*(?:卖|走|拿着)", x)), "") if hold else ""
    h1 = re.sub(r"(先|再)?卖 \d+ 股", lambda z: (z.group(1) or "") + "卖一部分", h1).rstrip("。")
    if not re.search(r"涨|跌|弱|强|方向|震荡|上下", trend.split("。")[0] if trend else ""):
        trend = ""                                # 没有大方向那一段时，别把小标题当成一句话
    one["技术面"] = (trend.split("。")[0] + "。" if trend else "") + ("已经拿着的：%s。" % h1 if h1 else "")
    f = re.search(r"\*\*(?:公司|贵不贵)：\*\* ([^\n]*)", buy)
    one["基本面"] = re.sub(r"[*]", "", f.group(1)) if f else ""
    if not one["基本面"]:                         # 技术 12-31：20 只全空。买卖正文里没写到公司的，直接从财务数据算这一句
        try:
            bs = _bars(data.get("market"), s) or []
            one["基本面"] = re.sub(r"[*]", "", K._firm_line(data, s, float(bs[-1]["close"])) or "") if bs else ""
        except Exception:
            pass
    if not (data.get("intraday") or {}).get("bars"):      # 只有日线的（FRHC），不叫人去看 1 小时图
        fix = lambda x: re.sub(r"到了(?:也)?先看 1 小时图，跌不动了、开始往上走，再买", "到了先等一天，收盘收在当天高处、第二天又往上走，再买", x).replace("1 小时图", "日线图").replace("4 小时图", "日线图")
        buy, hold = fix(buy), fix(hold)
    last = str((_bars(data.get("market"), s) or [{}])[-1].get("date"))[:10]
    return {"代码": s, "按哪天收盘算": last, "一分钟看懂": one, "XING判断": {"还没买": buy, "已经拿着": hold}, "chart_plan": ob.get("chart_plan") or {}, "chart_plan_已经拿着": oh.get("chart_plan") or {}}
