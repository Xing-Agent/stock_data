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
import calc_valuation
import data_check
import fin_run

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
