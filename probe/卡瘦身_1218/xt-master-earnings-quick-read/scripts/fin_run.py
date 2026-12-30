# -*- coding: utf-8 -*-
"""财报速读 / 几家公司并排比 —— 一次 execute_python 算完（2026-12-22）。模型不自己挑数、不自己算同比。

为什么有这个文件：财报解读一题要调 11~14 次工具（营收、净利、现金流一样一样取，再一个个算同比），
两家对比 7~8 次，70~120 秒。这里一次把平台财务数据集读完，同比、环比、利润率、超没超预期、股价反应全算好。

用法：main(data, params)
  data（平台数据集，key 照写，<代码> 换成大写代码）：
    fin_<代码>   type=financial：Revenue annual×4、NetIncome ttm、OperatingCashFlow ttm、CapitalExpenditures ttm
    finq_<代码>  type=financial：Revenue、NetIncome、GrossProfit 都 quarterly×6（平台一次最多 6 期），ShareBasedCompensation quarterly×5（按季的必须单放一份，和上面放一起平台会整单退）
    market_<代码> 日线（最近半年，不带 include_quote），用来拿现价和财报后股价反应
  params：
    mode          "earnings"（一家的最新一季）或 "compare"（两家以上并排），默认按给了几家自动定
    symbols       ["NVDA","AMD"]，不给就从 data 的 key 里认
    consensus     财报速读用：{"NVDA":{"revenue":57000,"eps":1.25,"source":"…","date":"…"}}（营收单位百万美元；发布前的一致预期）
    actual_eps    可不给：数据集里有稀释每股收益就用数据集的
    guidance      财报速读用：{"NVDA":{"next_q_revenue":[63700,66300],"consensus_next_q_revenue":62000,"source":"…"}}（百万美元）
    release       财报速读用：{"NVDA":{"date":"2026-11-19","timing":"盘后"}}  盘后 → 看下一个交易日，盘前/盘中 → 看当天
    mode "quick"  「值多少钱」快答：要 finq_<代码>（NetIncome、Revenue 都 quarterly×6）、
                  fin_<代码>（NetIncome、Revenue、DilutedEPS 都 annual×4；每股收益平台只按年给）和 market_<代码>（三年日线）
    mode "company" 「这家公司怎么样」：quick 那几份数据，加 GrossProfit、OperatingIncomeLoss quarterly×5、OperatingCashFlow / CapitalExpenditures ttm、
                  intraday_<代码>（5 分钟线，三个月）；source_skill_files 里同时带 key_levels.py，走势和支撑压力一起给
    target        快答用：{"TSLA":{"avg":407,"forward_pe":180,"source":"…","date":"…"}}（检索到的分析师平均目标价、预期市盈率）
    market_cap    对比用（可不给）：{"NVDA":4500000}（百万美元），给了才算市盈率、市现率
    lang          "zh" / "en"
"""

import datetime as _dt

ALIAS = {"EarningsPerShareDiluted": ("DilutedEPS", "EarningsPerShareDiluted"), "OperatingIncomeLoss": ("OperatingIncomeLoss", "OperatingIncome", "EBIT"),
         "ShareBasedCompensation": ("ShareBasedCompensation", "StockBasedCompensation")}

ALLOWED = {"searched", "target", "mode", "symbols", "consensus", "actual_eps", "guidance", "release", "market_cap", "lang"}


import re as _re9


def _pct_words(q):
    """指引常写成「增长 8% 到 11%」，那种区间是算出来的，原文里没有现成的钱数。"""
    return bool(_re9.search(r"%|percent|％", q))


def _f(x):
    try:
        return float(x)
    except Exception:
        return None


def _splits(mk):
    """这份日线里有几次拆股：平台给了 actions 就用它；没给，就认「一夜之间掉成整数分之一」。返回 [(日期, 比例)]。"""
    if not isinstance(mk, dict):
        return []
    if mk.get("actions") is not None:
        return sorted((str(e.get("effective_date"))[:10], _f(e.get("split_coefficient"))) for e in mk["actions"]
                      if isinstance(e, dict) and e.get("action_type") == "split" and e.get("effective_date") and _f(e.get("split_coefficient")) and _f(e["split_coefficient"]) != 1)
    out, bs = [], sorted((b for b in _bars(mk) if isinstance(b, dict) and _f(b.get("close"))), key=lambda b: str(b.get("date")))
    for a, b in zip(bs, bs[1:]):
        r = _f(a["close"]) / (_f(b.get("open")) or _f(b["close"]))
        if r >= 2.8 and abs(r - round(r)) / r < 0.05:      # 2 拆 1 和真的腰斩分不清，不猜
            out.append((str(b.get("date"))[:10], float(round(r))))
    return out


def normalize(data):
    """拆股对齐（V0.30.37，工单 C-1225-05：闪迪 1 拆 8 以后，股价换了、每股收益没换，市盈率算成 0.7 倍）。
    日线：拆股前的价换成现在的口径。财报：拆股前交的，每股收益 ÷ 比例、股数 × 比例。返回新的一份，原来那份不动。"""
    if not isinstance(data, dict) or data.get("_拆股对齐过"):
        return data
    out = dict(data)
    out["_拆股对齐过"] = True
    for k in list(data):
        if k != "market" and not k.startswith("market_"):
            continue
        mk, sp = data[k], _splits(data[k])
        if not sp:
            continue
        bars = []
        for b in _bars(mk):
            r = 1.0
            for d, x in sp:
                if str(b.get("date"))[:10] < d:
                    r *= x
            nb = dict(b)
            for c in ("open", "high", "low", "close"):
                if r != 1 and _f(nb.get(c)) is not None:
                    nb[c] = _f(nb[c]) / r
            if r != 1 and _f(nb.get("volume")) is not None:
                nb["volume"] = _f(nb["volume"]) * r
            bars.append(nb)
        out[k] = dict(mk, bars=bars, actions=[])
        sfx = k[len("market"):]
        for fk in (["fin" + sfx, "finq" + sfx] if sfx else ["financials", "fin_q", "balance", "fin", "finq"]):
            f = data.get(fk)
            if not isinstance(f, dict) or not isinstance(f.get("fields"), dict):
                continue
            fd = {}
            for m, rows in f["fields"].items():
                per, cnt = m in ("DilutedEPS", "EarningsPerShareDiluted", "BasicEPS"), "Shares" in m
                if not (per or cnt) or not isinstance(rows, list):
                    fd[m] = rows
                    continue
                nr = []
                for x in rows:
                    v, r = _f(x.get("value")) if isinstance(x, dict) else None, 1.0
                    if v is None:
                        nr.append(x)
                        continue
                    known = str(x.get("filed_at") or "")[:10]
                    if not known:                       # 没写哪天交的：季末以后 45 天当交表日
                        try:
                            known = (_dt.date.fromisoformat(str(x.get("period_end"))[:10]) + _dt.timedelta(days=45)).isoformat()
                        except Exception:
                            known = "9999"
                    for d, s in sp:
                        if known < d:
                            r *= s
                    nr.append(dict(x, value=v / r if per else v * r))
                fd[m] = nr
            out[fk] = dict(f, fields=fd)
    return out


def _bars(x):
    if isinstance(x, dict):
        for k in ("bars", "data", "rows", "candles", "items", "prices", "results"):
            if isinstance(x.get(k), list):
                return x[k]
    return x if isinstance(x, list) else []


def _rows(fin, metric, basis):
    if not isinstance(fin, dict):
        return []
    fd = fin.get("fields") or {}
    rows = []
    for m in ALIAS.get(metric, (metric,)):      # 平台认的名字是 DilutedEPS（《1487》），别的写法也收
        rows = rows + (fd.get(m) or [])
    rows = [r for r in rows if str(r.get("basis")) == basis and _f(r.get("value")) is not None]
    return sorted(rows, key=lambda r: str(r.get("period_end")))


def _days(a, b):
    """b 比 a 晚几天；日期读不出来给 None。"""
    try:
        return (_dt.date.fromisoformat(str(b)[:10]) - _dt.date.fromisoformat(str(a)[:10])).days
    except Exception:
        return None


def _quarters(fq, fin, metric):
    """按季的行，去重、按日期排好；公司不单独报第四季时，用全年减前三季补上（补的那行带 _derived）。"""
    seen = {}
    for r in _rows(fq, metric, "quarterly"):
        ps, pe = r.get("period_start"), str(r.get("period_end"))[:10]
        d = _days(ps, pe) if ps else None
        if d is not None and not (75 <= d <= 105):     # 半年、九个月的累计数混进来就丢掉
            continue
        seen[pe] = r
    for a in _rows(fin, metric, "annual") + _rows(fq, metric, "annual"):
        end = str(a.get("period_end"))[:10]
        if any(abs(_days(e, end) or 0) <= 10 for e in seen if _days(e, end) is not None):
            continue
        part = [r for e, r in seen.items() if 60 <= (_days(e, end) or 0) <= 290]
        if len(part) == 3:
            seen[end] = {"value": _f(a["value"]) - sum(_f(r["value"]) for r in part), "period_end": end, "basis": "quarterly",
                         "fiscal_year": a.get("fiscal_year"), "fiscal_period": "Q4", "filed_at": a.get("filed_at"), "_derived": True}
    return [seen[k] for k in sorted(seen)]


def _back(rows, lo, hi, i=-1):
    """从第 i 行往前找相隔 lo~hi 天的那一行（去年同季、上一季都按日期认，不按「往前数几行」认）。"""
    if not rows:
        return None
    end = rows[i].get("period_end")
    for r in rows:
        d = _days(r.get("period_end"), end)
        if d is not None and lo <= d <= hi:
            return r
    return None


def _year_ago(rows):
    return _back(rows, 350, 380)


def _windows(rows):
    """每一组连着的四个季度（中间缺一季就不算）。返回 [(截至日, 四季合计), …]。"""
    out = []
    for j in range(4, len(rows) + 1):
        w = rows[j - 4:j]
        gaps = [_days(w[k].get("period_end"), w[k + 1].get("period_end")) for k in range(3)]
        if all(g is not None and 75 <= g <= 105 for g in gaps):
            out.append((str(w[-1].get("period_end"))[:10], sum(_f(x["value"]) for x in w)))
    return out


def _last4(rows):
    """最近四季合计；最新一季不在那四季里（中间缺一季）就给 None。"""
    w = _windows(rows)
    return w[-1][1] if w and rows and w[-1][0] == str(rows[-1].get("period_end"))[:10] else None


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
    rq, nq = _quarters(fq, fin, "Revenue"), _quarters(fq, fin, "NetIncome")
    if rq:
        last = rq[-1]
        fd = str(last.get("filed_at") or "")[:10]
        out["最新一季"] = "%s %s（截至 %s%s）" % (last.get("fiscal_year", ""), last.get("fiscal_period", ""), str(last.get("period_end"))[:10], ("，%s 申报" % fd) if fd else "")
        a = _f(last["value"])
        out["营收（百万美元）"] = _m(a)
        ya, pv = _year_ago(rq), _back(rq, 75, 105)
        out["营收同比"] = _pct(a, _f(ya["value"])) if ya else None
        out["营收环比"] = _pct(a, _f(pv["value"])) if pv else None
        if not ya:
            out["缺"].append("去年同季营收")
    else:
        out["缺"].append("按季营收")
    if nq:
        n = _f(nq[-1]["value"])
        out["净利润（百万美元）"] = _m(n)
        out["净利润同比"] = _pct(n, _f(_year_ago(nq)["value"])) if _year_ago(nq) else None
        if rq and str(nq[-1].get("period_end"))[:10] == str(rq[-1].get("period_end"))[:10]:
            out["净利率"] = round(n / _f(rq[-1]["value"]) * 100, 1)
            ny, ry = _year_ago(nq), _year_ago(rq)
            if ny and ry and _f(ry["value"]):
                out["净利率去年同季"] = round(_f(ny["value"]) / _f(ry["value"]) * 100, 1)
    else:
        out["缺"].append("按季净利润")
    for m, k in (("GrossProfit", "毛利率"), ("OperatingIncomeLoss", "营业利润率")):
        g = _quarters(fq, fin, m)
        if g and rq and str(g[-1].get("period_end"))[:10] == str(rq[-1].get("period_end"))[:10] and _f(rq[-1]["value"]):
            out[k] = round(_f(g[-1]["value"]) / _f(rq[-1]["value"]) * 100, 1)
            gy, ry = _year_ago(g), _year_ago(rq)
            if gy and ry and _f(ry["value"]):
                out[k + "去年同季"] = round(_f(gy["value"]) / _f(ry["value"]) * 100, 1)
    e = _quarters(fq, fin, "EarningsPerShareDiluted")
    if not e and nq:                              # 《1550》苹果 0/3：平台按季不给每股收益，用当季净利润 ÷ 当季稀释股数
        sh = {str(r.get("period_end"))[:10]: _f(r["value"]) for r in (_rows(data.get("shares_" + sym) or {}, "WeightedAverageDilutedShares", "quarterly") + _rows(fq, "WeightedAverageDilutedShares", "quarterly"))}
        def _sh(d):                               # 财年最后一季常没有单独的股数：用前一季的（差不到 1%）
            c_ = [k for k in sh if sh[k] and _days(k, d) is not None and 0 <= _days(k, d) <= 100]
            return sh[max(c_)] if c_ else None
        e = [dict(r, value=_f(r["value"]) / _sh(str(r.get("period_end"))[:10])) for r in nq if _sh(str(r.get("period_end"))[:10])]
        if e and str(e[-1].get("period_end"))[:10] == str(nq[-1].get("period_end"))[:10]:
            out["每股收益怎么来的"] = "当季净利润 ÷ 当季稀释股数；和公司公告可能差一两分钱，公司另报「调整后」的以公告为准"
        else:
            e = []
    if e:
        out["稀释每股收益"] = round(_f(e[-1]["value"]), 2)
        if _year_ago(e):
            out["稀释每股收益去年同季"] = round(_f(_year_ago(e)["value"]), 2)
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
            v4 = _last4(_quarters(fq, fin, m))     # 连着四季才加（股权激励按 ttm 有的公司会被平台退）
            an = _rows(fin, m, "annual") + _rows(fq, m, "annual")
            if v4 is not None:
                ttm[k] = _m(v4)
            elif an:
                ttm[k] = _m(_f(an[-1]["value"]))
                ttm[k + "口径"] = "最近一个财年（四季凑不齐）"
    if ttm:
        if "经营现金流" in ttm and "资本开支" in ttm:
            ttm["自由现金流（扣股权激励）"] = round(ttm["经营现金流"] - abs(ttm["资本开支"]) - (ttm.get("股权激励") or 0), 1)
        # 最近四季营收：连着四季才加
        if _last4(rq):
            rev4 = _last4(rq) / 1e6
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


def _close_on(bars, d):
    """那一天（休市就往前找最近一个交易日，最多 10 天）的收盘价。"""
    hit = None
    for b in bars:
        bd = str(b.get("date"))[:10]
        if bd > d:
            break
        hit = b
    if hit is None or (_days(hit.get("date"), d) or 0) > 10:
        return None
    return _f(hit.get("close"))


def _split_fix(e, n):
    """拆股前申报的每股收益换成现在的股数口径：净利润 ÷ 每股收益 = 股数，股数一下翻 1.8 倍以上就是拆股。"""
    ni = {str(r.get("period_end"))[:10]: _f(r["value"]) for r in n}
    out, k, prev = [], 1.0, None
    for r in reversed(e):
        d, v = str(r.get("period_end"))[:10], _f(r["value"])
        sh = ni[d] / v if d in ni and abs(v) >= 0.05 else None      # 每股收益只有几分钱时，四舍五入会让股数差很多，不拿它认拆股
        if sh and sh > 0 and prev:
            q = prev / sh
            if q >= 1.8:
                k *= round(q) if abs(q - round(q)) / q < 0.12 else q
            elif q <= 0.55:
                k /= round(1 / q) if abs(1 / q - round(1 / q)) * q < 0.12 else 1 / q
        if sh and sh > 0:
            prev = sh
        out.append(dict(r, value=v / k))
    return out[::-1]


def _eps_series(fq, fin, bars):
    """返回（现在的每股收益, 截至, 过去各时点市盈率, 口径）。先用连着四季的合计；凑不齐就用净利润除以股数；再不行用财年。"""
    rowsq = {"fields": {m: [r for f in (fq, fin) if isinstance(f, dict) for b in ("quarterly", "annual") for r in _rows(f, m, b)] for m in ("NetIncome", "EarningsPerShareDiluted")}}
    nq, eq_ = _rows(rowsq, "NetIncome", "quarterly"), _rows(rowsq, "EarningsPerShareDiluted", "quarterly")
    na, ea = _rows(rowsq, "NetIncome", "annual"), _rows(rowsq, "EarningsPerShareDiluted", "annual")
    both = sorted([dict(r, _b="q") for r in eq_] + [dict(r, _b="a") for r in ea], key=lambda r: str(r.get("period_end")))
    nall = nq + na
    if nall and both:
        # 按季、按年各自配自己的净利润认拆股，再合到一起
        nk = {("q", str(r.get("period_end"))[:10]): r for r in nq}
        nk.update({("a", str(r.get("period_end"))[:10]): r for r in na})
        e2, n2 = [], []
        for i, r in enumerate(both):
            d = "%04d" % i
            x = nk.get((r["_b"], str(r.get("period_end"))[:10]))
            e2.append(dict(r, _real=r.get("period_end"), period_end=d))
            if x:
                n2.append({"period_end": d, "value": x["value"]})
        both = [dict(r, period_end=r["_real"]) for r in _split_fix(e2, n2)]
    fx = {"fields": {"EarningsPerShareDiluted": both, "NetIncome": nall}}
    eq2 = _quarters(fx, None, "EarningsPerShareDiluted")
    ea2 = [r for r in both if r["_b"] == "a"]
    w = _windows(eq2)
    newest = str(eq2[-1].get("period_end"))[:10] if eq2 else ""
    nqs = _quarters(fx, None, "NetIncome")
    nw = _windows(nqs)
    if nw and not (w and w[-1][0] >= nw[-1][0]):     # 平台按季不给每股收益：最近四季净利润 ÷ 股数（股数 = 最近一期净利润 ÷ 每股收益）
        nd = {(b_, str(r.get("period_end"))[:10]): _f(r["value"]) for b_, rs in (("q", nq), ("a", na)) for r in rs}
        for r in sorted(both, key=lambda r: (abs(_f(r["value"])) >= 0.3, str(r.get("period_end"))), reverse=True):   # 最近一期、且每股收益不太小的（英特尔 2025 年 −0.06，拿它除股数会偏）
            v, n_ = _f(r["value"]), nd.get((r["_b"], str(r.get("period_end"))[:10]))
            if v and n_ and n_ / v > 0:
                w = [(d, x / (n_ / v)) for d, x in nw]
                break
    kind = "最近四季合计"
    if not w and ea2:
        w = [(str(r.get("period_end"))[:10], _f(r["value"])) for r in ea2]
        kind = "最近一个财年"
    if not w:
        return None, None, [], None
    hs = dict((str(r.get("period_end"))[:10], _f(r["value"])) for r in ea2)     # 每个财年一个点，再加最近几个季末
    hs.update(dict(w))
    hs = sorted(hs.items())
    pes = [_close_on(bars, d) / v for d, v in hs if v > 0 and _close_on(bars, d)]
    return w[-1][1], w[-1][0], pes, kind


def _band(now, hist, name):
    h = sorted(hist)
    n = len(h)
    def at(f):          # 点数少，两个点之间按比例取，不然中间值会贴着上沿（《1492》特斯拉 355 对 357）
        x = f * (n - 1)
        i = int(x)
        return h[i] + (h[min(i + 1, n - 1)] - h[i]) * (x - i)
    lo, mid, hi = at(.25), at(.5), at(.75)
    b = {"偏低": round(now * lo, 2), "中间": round(now * mid, 2), "偏高": round(now * hi, 2), "用了几个时点": n, "尺子": "它自己过去的" + name}
    if name == "市盈率":
        b["倍数"] = "%.0f~%.0f 倍（中间 %.0f 倍）" % (lo, hi, mid)
    b["说法"] = "这是按「它自己过去 %d 个财报时点的%s」给的区间，不是现金流折现；业绩变了区间就要变" % (n, name)
    return b


def _shares(fin, fq):
    """稀释股数：最近一期、每股收益不太小的那一期，净利润 ÷ 每股收益。"""
    for b in ("annual", "quarterly"):
        ni = {str(r.get("period_end"))[:10]: _f(r["value"]) for f in (fin, fq) for r in _rows(f, "NetIncome", b)}
        for r in sorted(_rows(fin, "EarningsPerShareDiluted", b) + _rows(fq, "EarningsPerShareDiluted", b), key=lambda r: str(r.get("period_end")), reverse=True):
            d, v = str(r.get("period_end"))[:10], _f(r["value"])
            if d in ni and abs(v) >= 0.3 and ni[d] / v > 0:
                return ni[d] / v, d
    return None, None


# V0.33.71（技术 12-30 对照时查到）：ASML 按欧元报账、TSM 按新台币报账还带 ADR 换算，拿美元股价直接去除，市盈率是错的。没有汇率和换股比例，就不报。
_FX = {"EUR": ("欧元", "ASML SAP STLA RACE SPOT SNY ING SAN BBVA PHG NOK ARGX BNTX E UL STM QGEN CNH BUD AEG ABVX CRTO DB"), "TWD": ("新台币", "TSM UMC ASX CHT HIMX"),
       "CNY": ("人民币", "BABA PDD JD BIDU NTES TCOM BILI NIO LI XPEV TME BEKE ZTO VIPS YUMC HTHT EDU TAL IQ KC WB QFIN FUTU LU MNSO GDS ATAT HSAI"), "JPY": ("日元", "TM HMC SONY MUFG SMFG MFG NMR TAK ORIX IX"),
       "KRW": ("韩元", "KB SHG WF PKX SKM KEP LPL KT CPNG_"), "INR": ("印度卢比", "HDB IBN WIT RDY MMYT_"), "DKK": ("丹麦克朗", "NVO"), "SEK": ("瑞典克朗", "ERIC"), "NOK": ("挪威克朗", ""),
       "GBP": ("英镑", "GSK BCS LYG NWG RELX PSO WPP NGG BTI VOD_"), "BRL": ("巴西雷亚尔", "ITUB BBD ABEV BSBR SBS GGB SUZ ELP CIG"), "MXN": ("墨西哥比索", "AMX FMX KOF CX_ TV PAC ASR OMAB"),
       "CAD": ("加元", "RY TD BMO BNS CM ENB SU CNQ TRP CP CNI MFC SLF BCE TU GIB IMO_ CVE FTS QSR_"), "CHF": ("瑞士法郎", "UBS_ ONON"), "ZAR": ("南非兰特", ""), "ILS": ("以色列新谢克尔", ""), "HKD": ("港元", ""), "AUD": ("澳元", "")}
_FX_ZH = {k: v[0] for k, v in _FX.items()}
_FX_OF = {t: k for k, v in _FX.items() for t in v[1].split() if not t.endswith("_")}


def foreign(sym, *fins):
    """这家公司按哪种钱报账。平台的财务数据里写了币种就以它为准；没写，才看上面那张名单。美元返回空。"""
    seen = set()
    for f in fins:
        if not isinstance(f, dict):
            continue
        rows = [f] + [r for v in (f.get("fields") or {}).values() if isinstance(v, list) for r in v if isinstance(r, dict)]
        for r in rows:
            for k in ("currency", "currency_code", "reporting_currency", "reported_currency", "unit"):
                u = str(r.get(k) or "").upper().split("/")[0].strip()
                if u == "USD" or u in _FX:
                    seen.add(u)
    if seen:
        return next((_FX_ZH[u] for u in sorted(seen) if u != "USD"), "")
    return _FX_ZH.get(_FX_OF.get(str(sym or "").upper(), ""), "")


def _quick(sym, data, p):
    """「值多少钱」快答：现价、最近四季每股收益和市盈率、一年高低点、营收增速，加上检索到的分析师平均目标价。"""
    data = normalize(data)
    o = _one(sym, data)
    bars = o.pop("_bars")
    fq = data.get("finq_" + sym) or data.get("fin_q")
    fin = data.get("fin_" + sym) or data.get("financials")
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
    eps4, end4, hist, base = _eps_series(fq, fin, bars)
    fc_ = foreign(sym, fq, fin)
    if fc_:                                       # 股价是美元、每股收益不是：不除
        res["市盈率没报"] = "%s 的财报按%s算，股价是美元，直接除是错的；美股的一份还可能不等于一股。要市盈率，用联网查到的（写来源、日期），不自己除" % (sym, fc_)
        eps4, hist, p = None, [], dict(p, _no_band=True)
    if eps4 is not None:
        res["每股收益"], res["每股收益口径"], res["截至"] = round(eps4, 2), base, end4
        if eps4 <= 0:
            res["市盈率"] = "亏损，没有市盈率"
        elif px:
            res["市盈率"] = round(px / eps4, 1)
            if px / eps4 < 2:                     # 不到 2 倍，多半是口径没对上，宁可不报
                res["市盈率"] = None
                res["市盈率没报"] = "算出来不到 2 倍，多半是拆股或口径没对上，先不报；不自己另算一个"
        if res.get("市盈率"):
            res["市盈率只认这一个"] = "已经核过拆股和口径；不自己另算，不写第二个倍数，也不写「对不上」「另一计算结果」"
    band = None
    if p.get("_no_band"):
        hist = []
    if eps4 and eps4 > 0 and len(hist) >= 3:
        band = _band(eps4, hist, "市盈率")
    if band is None and not p.get("_no_band"):      # 平台没给每股收益：净利润也能当同一把尺子（股价 ÷ 净利润，默认股数没大变）
        nw = _windows(_quarters(fq, fin, "NetIncome"))
        na = [(str(r.get("period_end"))[:10], _f(r["value"])) for r in _rows(fin, "NetIncome", "annual")]
        now = nw[-1] if nw else (na[-1] if na else None)
        nh = [_close_on(bars, d) / v for d, v in (nw if len(nw) >= 3 else na) if v > 0 and _close_on(bars, d)]
        if now and now[1] > 0 and len(nh) >= 3 and eps4 is None:
            band = _band(now[1], nh, "市盈率")
            band.pop("倍数", None)
            band["提醒"] = "平台没给每股收益，按净利润算的，默认股数没大变；这几年增发、回购或拆股多的公司会有偏差"
    if band is None and not p.get("_no_band"):      # 亏损、或每股收益凑不齐：换成「市值是营收的几倍」这把尺子
        rv = _windows(_quarters(fq, fin, "Revenue")) or [(str(r.get("period_end"))[:10], _f(r["value"])) for r in _rows(fin, "Revenue", "annual")]
        rh = [(_close_on(bars, d) / v) for d, v in rv if v > 0 and _close_on(bars, d)]
        if len(rh) >= 3 and rv[-1][1] > 0:
            band = _band(rv[-1][1], rh, "市销率")
            band["提醒"] = "按股数没大变算的；这几年增发或回购多的公司会有偏差"
    if band:
        res["按它自己过去的估值算的合理价"] = band
        if px:
            res["现价落在哪"] = "比它自己过去贵" if px > band["偏高"] else ("比它自己过去便宜" if px < band["偏低"] else "在它自己过去的区间里")
            res["现价比中间价"] = _s(_pct(px, band["中间"]))
            if px < band["中间"] * 0.67:
                band["必须跟着说"] = "过去给的倍数高，是因为那几年增长快；增长慢下来倍数会降，所以这个价的前提是增长还能像过去那样"
            elif px > band["中间"] * 1.5:
                band["必须跟着说"] = "现价押的是以后赚得比现在多很多；赚不到，价格会往这个区间靠"
    elif not p.get("_no_band"):
        res["缺"] = "历史每股收益和营收都凑不满 3 个时点，给不了合理价区间；改用分析师平均目标价说，并照实说明"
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
    if isinstance(res.get("市盈率"), str):
        zh += "，最近四季亏损（每股 %s），市盈率没有意义%s" % (res["每股收益"], "" if res.get("预期市盈率") else "；预期市盈率（查到就写数、来源、日期，没查到就写「没查到」）")
    if isinstance(res.get("市盈率"), float):
        zh += "，%s每股收益 %s，市盈率 %s 倍" % ("最近四季" if res["每股收益口径"] == "最近四季合计" else "最近一个财年", res["每股收益"], res["市盈率"])
    if res.get("预期市盈率"):
        zh += "，预期市盈率 %s 倍" % res["预期市盈率"]
    if res.get("营收同比") is not None:
        zh += "；最近一季营收同比 %s" % _s(res["营收同比"])
    if res.get("离一年高点"):
        zh += "；离一年高点 %s" % res["离一年高点"]
    if band:
        zh += "；按%s%s，合理价大约 %s~%s，现价%s" % (band["尺子"], ("（%s）" % band["倍数"]) if band.get("倍数") else "", band["偏低"], band["偏高"], res.get("现价落在哪", ""))
        if band.get("必须跟着说"):
            zh += "（" + band["必须跟着说"] + "）"
    if res.get("分析师平均目标价"):
        zh += "；分析师平均目标价 %s，比现价 %s（%s）" % (res["分析师平均目标价"], res["目标价比现价"], res["目标价来源"])
    res["中文"] = zh + "。"
    return res


def _levels(sym, data, bars, p):
    """走势和支撑压力：直接用技术面那支程序，和用户单问「能不能买」时是同一套价位。"""
    try:
        import key_levels
    except Exception:
        return None
    mk = data.get("market_" + sym) or data.get("market")
    if not bars or not isinstance(mk, dict):
        return None
    cut = str(_shift_year(str(bars[-1].get("date"))[:10]))
    one = dict(mk)
    for k in ("bars", "data", "rows", "candles", "items", "prices", "results"):
        if isinstance(one.get(k), list):
            one[k] = [b for b in one[k] if str(b.get("date"))[:10] >= cut]
            break
    d = {"market": one}
    intra = data.get("intraday_" + sym) or data.get("intraday")
    if intra:
        d["intraday"] = intra
    try:
        r = key_levels.main(d, {"symbol": sym, "need": "levels", "lang": str(p.get("lang") or "zh"), "_raw": 1})
    except Exception:
        return None
    if not isinstance(r, dict) or r.get("error"):
        return None
    for k, v in r.items():
        if k.startswith("位置一行"):
            return v
    return None


def _company(sym, data, p):
    """「这家公司怎么样」：生意、贵不贵、走势和支撑压力，一次给全。"""
    raw, data = data, normalize(data)
    q = _quick(sym, data, dict(p, _no_band=True))      # 只报市盈率，不报合理价：合理价只由估值那张给，免得两处不一样
    o = _one(sym, data)
    bars = o.pop("_bars")
    res = {"代码": sym, "贵不贵": q, "生意": o}
    zh = q.get("中文", "")
    t = o.get("最近四季合计（百万美元）") or {}
    more = [("毛利率", o.get("毛利率")), ("营业利润率", o.get("营业利润率")), ("最近四季净利率", t.get("净利率")), ("最近四季自由现金流率（扣股权激励）", t.get("自由现金流率"))]
    if o.get("毛利率") is None:
        res["毛利率"] = "这家公司没单列毛利，改看营业利润率"
    more = ["%s %s%%" % kv for kv in more if kv[1] is not None]
    if more:
        zh += "生意：" + "，".join(more) + "。"
    lv = _levels(sym, raw, _bars(raw.get("market_" + sym) or raw.get("market")), p)      # 它自己会换拆股，给原始的
    if lv:
        res["走势和支撑压力"] = lv
        zh += "走势：" + str(lv.get("中文", ""))
    else:
        res["缺走势"] = "走势和支撑压力没算出来（缺行情或缺 key_levels.py）；照实说没取到，不要编价位"
    res["中文"] = zh
    try:                                              # V0.30.8：分块写好，生意、风险两块留给回答时填
        pe = "亏损，没有市盈率；预期市盈率（查到写数和来源，没查到就写没查到）" if isinstance(q.get("市盈率"), str) else ("%s 倍" % q["市盈率"] if q.get("市盈率") else "没取到")
        rev = "营收同比 %s" % _s(q["营收同比"]) if q.get("营收同比") is not None else ""
        np_ = "净利润同比 %s" % _s(q["净利润同比"]) if q.get("净利润同比") is not None else ""
        L = ["**（一句话判断：这家公司现在好不好、股价贵不贵）**", "", "- **靠什么赚钱：** （一句话）", "- **最近一季：** %s" % ("，".join(x for x in (rev, np_) if x) or "没取到"), "- **市盈率：** " + pe]
        if lv:
            L.append("- **走势：** %s，现价 %s，比一年内最高低 %s" % ({"上涨": "在涨", "下跌": "在跌", "震荡": "上上下下，没方向"}.get(lv.get("日线"), lv.get("日线")), lv.get("现价"), str(lv.get("离一年内最高")).lstrip("-")))
            L.append("- **上面的压力：** %s" % (lv.get("上方最近阻力") or "一年内没有"))
            L.append("- **下面的支撑：** " + ("收盘低于 %s，走势就坏了" % lv["下方保护线"] if lv.get("下方保护线") else "一直在跌，还没跌出站得住的位置"))
        L += ["", "**最大的风险：** （一句话）"]
        if lv:                  # V0.30.74：英特尔那题只下判断、没说现在做什么（《1661》第 3 题）
            L += ["", "**现在怎么做**", "- **还没买的：** %s想动手，就问我「现在能买吗」，我给你算买价、股数和止损。" % ("它还没走强，先不急。" if lv.get("日线") != "上涨" else "别当天追。"), "- **已经拿着的：** " + ("收盘低于 %s 就卖。没破就先拿着。" % lv["下方保护线"] if lv.get("下方保护线") else "告诉我买价和股数，我给你算卖在哪。")]
        L += ["", "**接下来盯什么：** （一件事，写清什么时候）"]
        res["回答就照这个写（分段、分行照抄；括号里的你来填，数字一个不改）"] = "\n".join(L)
    except Exception:
        pass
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
            syms = sorted({k.split("_", 1)[1].upper() for k in data if "_" in k and k.split("_", 1)[0] in ("fin", "finq", "market", "intraday") and k != "fin_q"})
        if not syms:
            return {"error": "没认出是哪几家", "怎么办": "数据集 key 写成 fin_NVDA / finq_NVDA / market_NVDA，或传 symbols"}
        mode = p.get("mode") or ("compare" if len(syms) > 1 else "earnings")
        if mode == "quick":
            return _quick(syms[0], data, p)
        if mode == "company":
            each = [_company(x, data, p) for x in syms[:3]]
            return each[0] if len(each) == 1 else {"每家": each, "中文": "\n".join(x["中文"] for x in each)}
        en = str(p.get("lang") or "").lower() == "en"
        res = {"模式": "财报速读" if mode == "earnings" else "并排比", "每家": []}
        zh = []
        raw, data = data, normalize(data)
        for s in syms:
            o = _one(s, raw if mode == "earnings" else data)      # 财报那天报的每股收益要和当时的预期比，用当时的口径
            o.pop("_bars")
            bars = _bars(data.get("market_" + s) or data.get("market"))
            if mode == "earnings":
                c = (p.get("consensus") or {}).get(s) or {}
                g_ = (p.get("guidance") or {}).get(s) or {}
                def _web(x, *keys):               # V0.30.45：B-1225-23，没检索也写出了预期，4 遍数还不一样；光看有没有链接拦不住，要交网页原文，原文里得真有这个数
                    q_ = str(x.get("quote") or "")
                    if not str(x.get("url") or "").startswith("http") or 0 < len(q_) < 12:
                        return False
                    if not q_:                    # V0.30.48：只有链接也收（测试-3 核过，数是对的，是模型自带搜索查到的），链接跟在数后面，用户点得开就能核
                        return True
                    ns = [float(v.replace(",", "")) for v in _re9.findall(r"\d[\d,]*\.?\d*", q_) if v.replace(",", "").replace(".", "")]
                    for k_ in keys:
                        v_ = x.get(k_)
                        for w_ in (v_ if isinstance(v_, (list, tuple)) else [v_]):
                            w_ = _f(w_)
                            if w_ is None or k_ == "next_q_revenue" and _pct_words(q_):
                                continue
                            if not any(abs(n_ * m_ - w_) <= abs(w_) * .006 for n_ in ns for m_ in (1, 100, 1000, .001, 1e-6)):
                                return False
                    return True
                nosrc = [n_ for n_, x_ in (("市场预期", c), ("下季指引", g_)) if x_ and not _web(x_, *(("revenue", "eps") if x_ is c else ("next_q_revenue",)))]   # V0.30.25：小星没检索就自己填了预期（《1580》）；没有网页链接的一律不收
                if not _web(c, "revenue", "eps"):
                    c = {}
                if not c and str(p.get("searched")).lower() not in ("true", "1", "2") and not en and len(syms) == 1:   # V0.30.25：先出整份，它就不去检索了（V0.30.19～24 财报题次次没有预期）
                    return {"还差一步，先别回答": "超没超预期、下季指引，只能靠公开检索，程序里没有。现在调两次 平台的联网检索（类型 news），这一步只检索、不跑程序：①「%s latest quarter earnings beat estimates EPS revenue consensus」②「%s earnings guidance next quarter revenue gross margin」。" % (s, s),
                            "检索完再调一次这个程序": "同样的 datasets；params_json 里把查到的填进 actual_eps（这季实际每股收益）、consensus 和 guidance，每个都带网页链接 url 和网页里写这个数的那句原文 quote（原文里没有这个数，程序不收），再加 \"searched\":true。真的一样都没搜到，就只加 \"searched\":true，程序给整份",
                            "已经取到": "营收 %s 百万美元、每股收益 %s（数是好的，整份等下一次调用给）" % (o.get("营收（百万美元）"), o.get("稀释每股收益"))}
                if not c and str(p.get("searched")) != "2" and not en and len(syms) == 1:   # V0.30.74：苹果 3 遍里 2 遍只写「没有可核实的来源」，第 3 遍却查得到（《1663》第七节）；没查到的，换个问法再查一次
                    return {"还差一步，先别回答": ("你填的市场预期没收：网页原文（quote）里要有这个数，还要有网页链接。" if nosrc else "") + "市场预期和下季指引多半查得到，换个问法再查一次（平台的联网检索，两句一起发）：①「%s quarterly results revenue EPS topped analysts estimates LSEG FactSet」②「%s CFO guidance next quarter revenue growth outlook」。" % (s, s),
                            "检索完再调一次这个程序": "同样的 datasets；查到的填进 consensus 和 guidance（带 url 和 quote），\"searched\" 填 2。这回真没查到，也填 \"searched\":2，程序给整份；那时才许写「这次没查到市场预期」"}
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
                    # V0.30.3：苹果那题两版都答「没核实到预期，不能判断超没超」（《1518》《1540》第 11 题）
                    res["写之前先补一次（只补这一次）"] = "公开检索「%s 最近这季 earnings beat estimates EPS revenue consensus」，发布当天的新闻里就有实际和预期；拿到后带上链接和原文（quote）再调一次程序，由程序算超了多少；没查到就照实写没查到，不许自己写一个数" % s
                if ae is not None:
                    o["稀释每股收益"] = ae
                o["和预期比"] = vs or "没传预期，不能说超没超预期"
                g = dict(g_) if _web(g_, "next_q_revenue") else {}
                if g and not _web(g, "consensus_next_q_revenue"):   # 指引和预期常在两篇里：预期对不上原文，只去掉「比预期」那一截
                    g.pop("consensus_next_q_revenue", None)
                if nosrc:
                    res["这几样没采用"] = "、".join(nosrc) + "：没给网页链接，或者给的原文（quote）里没有这个数。先公开检索再填；搜不到就写没查到，不许凭印象写"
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
                try:
                    has = isinstance(vs, dict) and (vs.get("营收比预期") or vs.get("每股收益比预期"))
                    yi = lambda x: "%.1f 亿美元" % (float(x) / 100.0) if x is not None else "—"
                    hd_ = "**（一句话下结论：这季好不好。没查到预期，就按同比和下季指引下结论，不写「无法判断」）**"
                    if has:                       # V0.30.75：预期明明查到了，小星 3 遍都扔掉、改说「没有可靠核实」（12-27 新测试-1）；第一句由程序写死
                        a_, b_ = str(vs.get("营收比预期") or ""), str(vs.get("每股收益比预期") or "")
                        lo_ = [x for x in (a_, b_) if x.startswith("-") or x.startswith("预期为负")]
                        hd_ = "**这季%s：%s。**（后面接一句：这季好不好、为什么）" % ("超过市场预期" if not lo_ else "没到市场预期" if len(lo_) == len([x for x in (a_, b_) if x]) else "一半超、一半没到市场预期", "，".join(x for x in ("营收比预期 " + a_ if a_ else "", "每股收益比预期 " + b_ if b_ else "") if x))
                    L = [hd_, "", "- **营收：** %s，同比 %s%s" % (yi(o.get("营收（百万美元）")), _s(o.get("营收同比")), "，比预期 %s（[%s](%s)）" % (vs["营收比预期"], vs["预期来源"], c.get("url")) if has and vs.get("营收比预期") else "，市场预期没查到"),
                         "- **每股收益：** %s%s%s" % (o.get("稀释每股收益", "（补查后写）"), "，去年同季 %s" % o["稀释每股收益去年同季"] if o.get("稀释每股收益去年同季") is not None else "", "，比预期 %s" % vs["每股收益比预期"] if has and vs.get("每股收益比预期") else "，市场预期没查到"),
                         "- **毛利率：** %s" % ("%s%%%s" % (o["毛利率"], "，去年同季 %s%%" % o["毛利率去年同季"] if o.get("毛利率去年同季") is not None else "") if o.get("毛利率") is not None else "没取到（补查后写；公司不单列就说不单列）"),
                         "- **下一季怎么说：** " + ("公司给的营收指引是 %s，中间值 %s（[%s](%s)）。" % ("～".join(yi(x) for x in rng), ("比市场预期 " + o["指引"]["中值比市场预期"]) if o["指引"].get("中值比市场预期") else "和市场预期比没查到", g.get("source", "来源"), g.get("url")) if o.get("指引") else "这次没查到公司的指引。"),
                         "- **股价反应：** %s" % ("财报后 %s 收盘 %s" % (rr["看的交易日"], rr["涨跌"]) if rr and rr.get("涨跌") else "（没取到就写没取到）"),
                         ] + (["- **数从哪来：** 营收和利润来自公司财报；市场预期来自 [%s](%s)%s。%s" % (vs["预期来源"], c.get("url"), ("；下季指引来自 [%s](%s)" % (g["source"], g.get("url"))) if g.get("source") else "", "" if c.get("quote") and (g.get("quote") or not g.get("source")) else "预期和指引来自网页，要紧的请点开链接看一眼。")] if isinstance(vs, dict) and vs.get("预期来源") else ["- **数从哪来：** 营收和利润来自公司财报。市场预期这次没查到，所以不说超没超预期。"]) + [
                         "", "**拉动的是：** （哪块业务，一句话）", "**要小心的是：** （最大的疑点：下季毛利率往下、哪块业务放慢、利润里有没有一次性的钱，一句话）"]
                    o["回答就照这个写（分段、分行照抄；括号里的你来填，数字一个不改）"] = "\n".join(L)
                    if has or o.get("指引"):
                        o["这几个数已经查到了"] = "带网页链接的市场预期、下季指引就是查到的，照写、带上链接；不许再说「没核实」「没有可靠来源」"
                except Exception:
                    pass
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
        if mode == "earnings" and len(res["每家"]) == 1:      # 整份挪到最前面
            k_ = next((x for x in res["每家"][0] if x.startswith("回答就照这个写")), None)
            if k_ and not en:
                res = {k_: res["每家"][0].pop(k_), **res}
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
        if any(x.startswith("回答就照这个写") for x in res):
            zh = []
            res["单位"] = "百万美元；实际数来自公司向 SEC 的申报，经平台财务数据集"
        else:
            res["中文"] = "".join(zh) + "（单位百万美元；实际数来自公司向 SEC 的申报，经平台财务数据集）"
        if en:
            res.pop("中文", None)
            res["English"] = "Figures computed above (USD millions, from SEC filings via the platform dataset); write the answer in English from them."
        return res
    except Exception as e:
        return {"error": "没算成", "原因": type(e).__name__ + ": " + str(e)[:200]}
