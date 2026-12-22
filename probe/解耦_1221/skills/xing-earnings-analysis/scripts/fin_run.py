# -*- coding: utf-8 -*-
"""财报速读 / 几家公司并排比 —— 一次 execute_python 算完（2026-12-22）。模型不自己挑数、不自己算同比。

为什么有这个文件：财报解读一题要调 11~14 次工具（营收、净利、现金流一样一样取，再一个个算同比），
两家对比 7~8 次，70~120 秒。这里一次把平台财务数据集读完，同比、环比、利润率、超没超预期、股价反应全算好。

用法：main(data, params)
  data（平台数据集，key 照写，<代码> 换成大写代码）：
    fin_<代码>   type=financial：Revenue annual×4、NetIncome ttm、OperatingCashFlow ttm、CapitalExpenditures ttm
    finq_<代码>  type=financial：Revenue、NetIncome、GrossProfit、OperatingIncomeLoss、EarningsPerShareDiluted 都 quarterly×5，ShareBasedCompensation quarterly×4（按季的必须单放一份，和上面放一起平台会整单退）
    market_<代码> 日线（最近半年，不带 include_quote），用来拿现价和财报后股价反应
  params：
    mode          "earnings"（一家的最新一季）或 "compare"（两家以上并排），默认按给了几家自动定
    symbols       ["NVDA","AMD"]，不给就从 data 的 key 里认
    consensus     财报速读用：{"NVDA":{"revenue":57000,"eps":1.25,"source":"…","date":"…"}}（营收单位百万美元；发布前的一致预期）
    actual_eps    可不给：数据集里有稀释每股收益就用数据集的
    guidance      财报速读用：{"NVDA":{"next_q_revenue":[63700,66300],"consensus_next_q_revenue":62000,"source":"…"}}（百万美元）
    release       财报速读用：{"NVDA":{"date":"2026-11-19","timing":"盘后"}}  盘后 → 看下一个交易日，盘前/盘中 → 看当天
    mode "quick"  「值多少钱」快答：要 finq_<代码>（含 EarningsPerShareDiluted quarterly×12、Revenue quarterly×5）和 market_<代码>（三年日线）
    target        快答用：{"TSLA":{"avg":407,"forward_pe":180,"source":"…","date":"…"}}（检索到的分析师平均目标价、预期市盈率）
    market_cap    对比用（可不给）：{"NVDA":4500000}（百万美元），给了才算市盈率、市现率
    lang          "zh" / "en"
"""

ALLOWED = {"target", "mode", "symbols", "consensus", "actual_eps", "guidance", "release", "market_cap", "lang"}


def _f(x):
    try:
        return float(x)
    except Exception:
        return None


def _bars(x):
    if isinstance(x, dict):
        for k in ("bars", "data", "rows", "candles", "items", "prices", "results"):
            if isinstance(x.get(k), list):
                return x[k]
    return x if isinstance(x, list) else []


def _rows(fin, metric, basis):
    if not isinstance(fin, dict):
        return []
    rows = (fin.get("fields") or {}).get(metric) or []
    rows = [r for r in rows if str(r.get("basis")) == basis and _f(r.get("value")) is not None]
    return sorted(rows, key=lambda r: str(r.get("period_end")))


def _pct(a, b):
    if a is None or b is None or b <= 0:
        return None
    return round((a / b - 1) * 100, 1)


def _s(p):
    return "—" if p is None else ("%+.1f%%" % p)


def _m(v):   # 美元 → 百万美元，一位小数
    return None if v is None else round(v / 1e6, 1)


def _one(sym, data):
    fin, fq = data.get("fin_" + sym) or data.get("financials"), data.get("finq_" + sym) or data.get("fin_q")
    out = {"代码": sym, "缺": []}
    rq, nq = _rows(fq, "Revenue", "quarterly"), _rows(fq, "NetIncome", "quarterly")
    if len(rq) >= 2:
        last = rq[-1]
        fd = str(last.get("filed_at") or "")[:10]
        out["最新一季"] = "%s %s（截至 %s%s）" % (last.get("fiscal_year", ""), last.get("fiscal_period", ""), str(last.get("period_end"))[:10], ("，%s 申报" % fd) if fd else "")
        a = _f(last["value"])
        out["营收（百万美元）"] = _m(a)
        out["营收同比"] = _pct(a, _f(rq[-5]["value"])) if len(rq) >= 5 else None
        out["营收环比"] = _pct(a, _f(rq[-2]["value"]))
        if len(rq) < 5:
            out["缺"].append("去年同季营收（按季少于 5 期）")
    else:
        out["缺"].append("按季营收")
    if nq:
        n = _f(nq[-1]["value"])
        out["净利润（百万美元）"] = _m(n)
        out["净利润同比"] = _pct(n, _f(nq[-5]["value"])) if len(nq) >= 5 else None
        if rq and str(nq[-1].get("period_end"))[:10] == str(rq[-1].get("period_end"))[:10]:
            out["净利率"] = round(n / _f(rq[-1]["value"]) * 100, 1)
            if len(nq) >= 5 and len(rq) >= 5 and _f(rq[-5]["value"]):
                out["净利率去年同季"] = round(_f(nq[-5]["value"]) / _f(rq[-5]["value"]) * 100, 1)
    else:
        out["缺"].append("按季净利润")
    for m, k in (("GrossProfit", "毛利率"), ("OperatingIncomeLoss", "营业利润率")):
        g = _rows(fq, m, "quarterly")
        if g and rq and str(g[-1].get("period_end"))[:10] == str(rq[-1].get("period_end"))[:10] and _f(rq[-1]["value"]):
            out[k] = round(_f(g[-1]["value"]) / _f(rq[-1]["value"]) * 100, 1)
            if len(g) >= 5 and len(rq) >= 5 and _f(rq[-5]["value"]):
                out[k + "去年同季"] = round(_f(g[-5]["value"]) / _f(rq[-5]["value"]) * 100, 1)
    e = _rows(fq, "EarningsPerShareDiluted", "quarterly")
    if e:
        out["稀释每股收益"] = round(_f(e[-1]["value"]), 2)
        if len(e) >= 5:
            out["稀释每股收益去年同季"] = round(_f(e[-5]["value"]), 2)
    ra = _rows(fin, "Revenue", "annual")
    if len(ra) >= 2:
        out["近几个财年营收（百万美元）"] = {str(r.get("fiscal_year") or str(r.get("period_end"))[:4]): _m(_f(r["value"])) for r in ra}
        out["最近财年营收同比"] = _pct(_f(ra[-1]["value"]), _f(ra[-2]["value"]))
        if len(ra) >= 4:
            out["三年营收年均增速"] = round(((_f(ra[-1]["value"]) / _f(ra[-4]["value"])) ** (1 / 3) - 1) * 100, 1) if _f(ra[-4]["value"]) > 0 else None
    ttm = {}
    for m, k in (("NetIncome", "净利润"), ("OperatingCashFlow", "经营现金流"), ("CapitalExpenditures", "资本开支"), ("ShareBasedCompensation", "股权激励")):
        r = _rows(fin, m, "ttm")
        if r:
            ttm[k] = _m(_f(r[-1]["value"]))
            ttm["截至"] = str(r[-1].get("period_end"))[:10]
        else:
            rq4 = _rows(fq, m, "quarterly")
            if len(rq4) >= 4:      # 按季 4 期加成最近四季（股权激励按 ttm 有的公司会被平台退）
                ttm[k] = _m(sum(_f(x["value"]) for x in rq4[-4:]))
    if ttm:
        if "经营现金流" in ttm and "资本开支" in ttm:
            ttm["自由现金流（扣股权激励）"] = round(ttm["经营现金流"] - abs(ttm["资本开支"]) - (ttm.get("股权激励") or 0), 1)
        # 最近四季营收：按季加总（有 4 期才算）
        if len(rq) >= 4:
            rev4 = sum(_f(r["value"]) for r in rq[-4:]) / 1e6
            ttm["营收"] = round(rev4, 1)
            if "净利润" in ttm:
                ttm["净利率"] = round(ttm["净利润"] / rev4 * 100, 1)
            if "自由现金流（扣股权激励）" in ttm:
                ttm["自由现金流率"] = round(ttm["自由现金流（扣股权激励）"] / rev4 * 100, 1)
        out["最近四季合计（百万美元）"] = ttm
    else:
        out["缺"].append("最近四季现金流")
    bars = _bars(data.get("market_" + sym) or data.get("market"))
    if bars:
        out["现价"] = _f(bars[-1].get("close"))
        out["现价日期"] = str(bars[-1].get("date"))[:10]
    out["_bars"] = bars
    return out


def _reaction(bars, rel):
    if not bars or not isinstance(rel, dict) or not rel.get("date"):
        return None
    d = str(rel["date"])[:10]
    after = "后" in str(rel.get("timing", "")) or "after" in str(rel.get("timing", "")).lower()
    idx = None
    for i, b in enumerate(bars):
        bd = str(b.get("date"))[:10]
        if (bd > d) if after else (bd >= d):
            idx = i
            break
    if idx is None or idx == 0:
        return {"说明": "行情里还没有财报后的那个交易日"}
    c0, c1 = _f(bars[idx - 1].get("close")), _f(bars[idx].get("close"))
    return {"看的交易日": str(bars[idx].get("date"))[:10], "前一日收盘": c0, "当日收盘": c1, "涨跌": _s(_pct(c1, c0))}


def _quick(sym, data, p):
    """「值多少钱」快答：现价、最近四季每股收益和市盈率、一年高低点、营收增速，加上检索到的分析师平均目标价。"""
    o = _one(sym, data)
    bars = o.pop("_bars")
    fq = data.get("finq_" + sym) or data.get("fin_q")
    e = _rows(fq, "EarningsPerShareDiluted", "quarterly")
    res = {"代码": sym}
    px = o.get("现价")
    if px:
        res["现价"] = px
        res["现价日期"] = o.get("现价日期")
        yr = [b for b in bars if str(b.get("date"))[:10] >= str(_shift_year(o.get("现价日期")))]
        closes = [_f(b.get("close")) for b in yr if _f(b.get("close"))]
        if closes:
            hi, lo = max(closes), min(closes)
            res["一年最高收盘"], res["一年最低收盘"] = hi, lo
            res["离一年高点"] = _s(_pct(px, hi))
    if len(e) >= 4:
        eps4 = round(sum(_f(x["value"]) for x in e[-4:]), 2)
        res["最近四季每股收益"] = eps4
        res["截至"] = str(e[-1].get("period_end"))[:10]
        if px and eps4 > 0:
            res["市盈率（最近四季）"] = round(px / eps4, 1)
        elif eps4 <= 0:
            res["市盈率（最近四季）"] = "最近四季亏损，没有市盈率"
        if len(e) >= 8 or len(e) >= 5:
            pass
        # 自己过去的市盈率区间 × 现在的每股收益 = 快答的合理价区间（《1473》：问值多少钱要给一个价）
        try:
            pes = []
            for j in range(4, len(e) + 1):
                win = e[j - 4:j]
                eps_t = sum(_f(x["value"]) for x in win)
                end = str(win[-1].get("period_end"))[:10]
                pb = [b for b in bars if str(b.get("date"))[:10] <= end]
                if eps_t > 0 and pb:
                    pes.append(_f(pb[-1].get("close")) / eps_t)
            if len(pes) >= 3 and eps4 > 0:
                pes.sort()
                lo_, mid_, hi_ = pes[len(pes) // 4], pes[len(pes) // 2], pes[(len(pes) * 3) // 4]
                res["按它自己过去的市盈率算的合理价"] = {"偏低": round(eps4 * lo_, 2), "中间": round(eps4 * mid_, 2), "偏高": round(eps4 * hi_, 2),
                                                "用了几个季末": len(pes), "市盈率区间": "%.0f~%.0f 倍（中间 %.0f 倍）" % (lo_, hi_, mid_),
                                                "说法": "这是「按它自己过去 %d 个季末的市盈率」给的区间，不是现金流折现；业绩变了这个区间就要变" % len(pes)}
                if px:
                    res["现价落在哪"] = "偏贵" if px > eps4 * hi_ else ("偏便宜" if px < eps4 * lo_ else "区间里面")
        except Exception:
            pass
    else:
        res["缺"] = "按季每股收益不到 4 期，算不了市盈率"
    for k in ("营收同比", "净利润同比", "毛利率", "最近财年营收同比", "三年营收年均增速"):
        if o.get(k) is not None:
            res[k] = o[k]
    t = (p.get("target") or {}).get(sym) if isinstance(p.get("target"), dict) else None
    if isinstance(t, dict) and _f(t.get("avg")) and px:
        res["分析师平均目标价"] = _f(t["avg"])
        res["目标价比现价"] = _s(_pct(_f(t["avg"]), px))
        res["目标价来源"] = "%s（%s）" % (t.get("source", "没写"), t.get("date", "没写日期"))
        if _f(t.get("forward_pe")):
            res["预期市盈率"] = _f(t["forward_pe"])
    zh = "%s 现价 %s（%s）" % (sym, res.get("现价", "—"), res.get("现价日期", ""))
    if isinstance(res.get("市盈率（最近四季）"), float):
        zh += "，最近四季每股收益 %s，市盈率 %s 倍" % (res["最近四季每股收益"], res["市盈率（最近四季）"])
    if res.get("预期市盈率"):
        zh += "，预期市盈率 %s 倍" % res["预期市盈率"]
    if res.get("营收同比") is not None:
        zh += "；最近一季营收同比 %s" % _s(res["营收同比"])
    if res.get("离一年高点"):
        zh += "；离一年高点 %s" % res["离一年高点"]
    fv = res.get("按它自己过去的市盈率算的合理价")
    if fv:
        zh += "；按它自己过去 %d 个季末的市盈率（%s），合理价大约 %s~%s（中间 %s），现价%s" % (fv["用了几个季末"], fv["市盈率区间"], fv["偏低"], fv["偏高"], fv["中间"], res.get("现价落在哪", ""))
    if res.get("分析师平均目标价"):
        zh += "；分析师平均目标价 %s，比现价 %s（%s）" % (res["分析师平均目标价"], res["目标价比现价"], res["目标价来源"])
    res["中文"] = zh + "。"
    return res


def _shift_year(d):
    try:
        y, m, dd = str(d)[:10].split("-")
        return "%04d-%s-%s" % (int(y) - 1, m, dd)
    except Exception:
        return "0000-00-00"


def main(data=None, params=None):
    try:
        p = dict(params or {})
        bad = [k for k in p if k not in ALLOWED]
        if bad:
            return {"error": "不认识的参数：" + "、".join(bad), "能用的": sorted(ALLOWED)}
        data = data or {}
        syms = [str(s).upper() for s in (p.get("symbols") or [])]
        if not syms:
            syms = sorted({k.split("_", 1)[1].upper() for k in data if "_" in k and k.split("_", 1)[0] in ("fin", "finq", "market") and k != "fin_q"})
        if not syms:
            return {"error": "没认出是哪几家", "怎么办": "数据集 key 写成 fin_NVDA / finq_NVDA / market_NVDA，或传 symbols"}
        mode = p.get("mode") or ("compare" if len(syms) > 1 else "earnings")
        if mode == "quick":
            return _quick(syms[0], data, p)
        en = str(p.get("lang") or "").lower() == "en"
        res = {"模式": "财报速读" if mode == "earnings" else "并排比", "每家": []}
        zh = []
        for s in syms:
            o = _one(s, data)
            bars = o.pop("_bars")
            if mode == "earnings":
                c = (p.get("consensus") or {}).get(s) or {}
                ae = _f((p.get("actual_eps") or {}).get(s))
                if ae is None:
                    ae = o.get("稀释每股收益")
                vs = {}
                if _f(c.get("revenue")) and o.get("营收（百万美元）"):
                    vs["营收比预期"] = _s(_pct(o["营收（百万美元）"], _f(c["revenue"])))
                if _f(c.get("eps")) and ae is not None:
                    vs["每股收益比预期"] = _s(_pct(ae, _f(c["eps"]))) if _f(c["eps"]) > 0 else "预期为负，看差额：%+.2f" % (ae - _f(c["eps"]))
                if c:
                    vs["预期来源"] = "%s（%s）" % (c.get("source", "没写"), c.get("date", "没写日期"))
                else:
                    o["缺"].append("市场预期（没传 consensus）")
                if ae is not None:
                    o["稀释每股收益"] = ae
                o["和预期比"] = vs or "没传预期，不能说超没超预期"
                g = (p.get("guidance") or {}).get(s) or {}
                rng = g.get("next_q_revenue")
                if isinstance(rng, (list, tuple)) and rng:
                    mid = sum(_f(x) for x in rng) / len(rng)
                    gi = {"下季营收指引（百万美元）": rng, "中值": round(mid, 1)}
                    if _f(g.get("consensus_next_q_revenue")):
                        gi["中值比市场预期"] = _s(_pct(mid, _f(g["consensus_next_q_revenue"])))
                    if g.get("source"):
                        gi["来源"] = g["source"]
                    o["指引"] = gi
                rr = _reaction(bars, (p.get("release") or {}).get(s))
                if rr:
                    o["财报后股价"] = rr
                t = "%s %s：营收 %s 百万美元，同比 %s、环比 %s" % (s, o.get("最新一季", "最新一季"), o.get("营收（百万美元）", "—"), _s(o.get("营收同比")), _s(o.get("营收环比")))
                if o.get("净利润（百万美元）") is not None:
                    t += "；净利润 %s 百万美元，同比 %s" % (o["净利润（百万美元）"], _s(o.get("净利润同比")))
                if o.get("毛利率") is not None:
                    t += "；毛利率 %s%%%s" % (o["毛利率"], ("（去年同季 %s%%）" % o["毛利率去年同季"]) if o.get("毛利率去年同季") is not None else "")
                if o.get("稀释每股收益") is not None:
                    t += "；稀释每股收益 %s%s" % (o["稀释每股收益"], ("（去年同季 %s）" % o["稀释每股收益去年同季"]) if o.get("稀释每股收益去年同季") is not None else "")
                if o.get("净利率") is not None:
                    t += "；净利率 %s%%%s" % (o["净利率"], ("（去年同季 %s%%）" % o["净利率去年同季"]) if o.get("净利率去年同季") is not None else "")
                if isinstance(vs, dict) and vs.get("营收比预期"):
                    t += "；营收比预期 %s" % vs["营收比预期"]
                if isinstance(vs, dict) and vs.get("每股收益比预期"):
                    t += "，每股收益比预期 %s" % vs["每股收益比预期"]
                if o.get("指引", {}).get("中值比市场预期"):
                    t += "；下季营收指引中值比预期 %s" % o["指引"]["中值比市场预期"]
                if rr and rr.get("涨跌"):
                    t += "；财报后 %s 收盘 %s" % (rr["看的交易日"], rr["涨跌"])
                zh.append(t + "。")
            else:
                mc = _f((p.get("market_cap") or {}).get(s))
                tt = o.get("最近四季合计（百万美元）") or {}
                if mc:
                    if tt.get("净利润") and tt["净利润"] > 0:
                        o["市盈率（最近四季）"] = round(mc / tt["净利润"], 1)
                    if tt.get("自由现金流（扣股权激励）") and tt["自由现金流（扣股权激励）"] > 0:
                        o["市现率（自由现金流）"] = round(mc / tt["自由现金流（扣股权激励）"], 1)
                zh.append("%s：最近一季营收同比 %s；最近四季净利率 %s、自由现金流率 %s%s" % (
                    s, _s(o.get("营收同比")), ("%s%%" % tt["净利率"]) if tt.get("净利率") is not None else "—",
                    ("%s%%" % tt["自由现金流率"]) if tt.get("自由现金流率") is not None else "—",
                    ("；市盈率 %s" % o["市盈率（最近四季）"]) if o.get("市盈率（最近四季）") else "") + "。")
            if not o["缺"]:
                o.pop("缺")
            res["每家"].append(o)
        if mode == "compare":
            keys = [("最近一季营收同比", lambda o: o.get("营收同比")), ("三年营收年均增速", lambda o: o.get("三年营收年均增速")),
                    ("最近四季净利率", lambda o: (o.get("最近四季合计（百万美元）") or {}).get("净利率")),
                    ("最近四季自由现金流率", lambda o: (o.get("最近四季合计（百万美元）") or {}).get("自由现金流率"))]
            win = {}
            for name, fn in keys:
                vals = [(fn(o), o["代码"]) for o in res["每家"] if fn(o) is not None]
                if len(vals) >= 2:
                    win[name] = max(vals)[1]
            res["各项谁高"] = win
            ends = {o["代码"]: (o.get("最近四季合计（百万美元）") or {}).get("截至") for o in res["每家"]}
            if len(set(v for v in ends.values() if v)) > 1:
                res["口径提醒"] = "几家财季截止日不同：%s，比的是各自最近四季" % "、".join("%s %s" % kv for kv in ends.items())
        res["中文"] = "".join(zh) + "（单位百万美元；实际数来自公司向 SEC 的申报，经平台财务数据集）"
        if en:
            res.pop("中文")
            res["English"] = "Figures computed above (USD millions, from SEC filings via the platform dataset); write the answer in English from them."
        return res
    except Exception as e:
        return {"error": "没算成", "原因": type(e).__name__ + ": " + str(e)[:200]}
