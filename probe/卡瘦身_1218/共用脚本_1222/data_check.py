# -*- coding: utf-8 -*-
"""数据体检（2026-12-22）：财务数进计算之前先过一遍。只查、只换算，不取数、不编数。

大白话：模型从平台取来的财务数，常见四种毛病——太旧、量级离谱、拆股没对齐、季度数当全年用。
算估值、写研报之前先把数交给这里，它把能用的数统一成「百万美元 / 百万股」，有毛病的照实标出来，
并按固定规矩处理（借款、现金太旧按 0；拆股没对齐按拆股比例换算），处理过的每一条都写在「问题」里，回答里要照说。

用法：main(data, params)
  params:
    as_of      今天（美东），YYYY-MM-DD。不给就用日线最后一根的日期。
    items      [{"name":"operating_cf","value":64089,"unit":"百万美元","period_end":"2026-10-26","period":"ttm","source":"平台财报"}, ...]
               name 认得：revenue net_income operating_cf capex debt cash shares sbc lease ebit interest tax_rate
               period：ttm（最近四季合计）/ fy（财年）/ q（单季）/ point（时点数：debt cash shares lease）
               同一个 name 给两条（不同来源）会做比对。
    eps_hist   [{"year":2022,"eps":3.85,"year_end":"2023-01-29"}, ...]  每年的稀释每股收益，照财报原值（可不给）
    splits     [{"date":"2024-06-10","ratio":10}]  拆股（可不给；给了才换算早年的每股收益）
    revenue_hist  [数, 数, 数, 数]  近 4 个财年营收（从早到晚，单位同 revenue_unit，默认百万美元）（可不给）
    revenue_hist_unit
  data: {"market": 日线}（拿年末价对拆股、拿最后日期当 as_of）
"""
import datetime as _dt
import statistics as _st

UNIT = {"美元": 1e-6, "usd": 1e-6, "千美元": 1e-3, "thousand": 1e-3, "百万美元": 1.0, "million": 1.0, "m": 1.0,
        "亿美元": 100.0, "十亿美元": 1000.0, "billion": 1000.0, "b": 1000.0,
        "股": 1e-6, "千股": 1e-3, "百万股": 1.0, "亿股": 100.0, "十亿股": 1000.0,
        "shares": 1e-6, "share": 1e-6, "thousand shares": 1e-3, "million shares": 1.0, "millions": 1.0, "billion shares": 1000.0,
        "usd millions": 1.0, "million usd": 1.0, "usd million": 1.0, "usd thousands": 1e-3, "usd billions": 1000.0, "百万": 1.0, "亿": 100.0, "千": 1e-3}
# 模型常写的别名（《1475》附一：debt_current / debt_long 被当成不认识，股数没算成）。同一目标几个分项的，换成同一单位后相加
ALIAS = {"debt_current": "debt", "debt_long": "debt", "short_term_debt": "debt", "long_term_debt": "debt", "current_debt": "debt",
         "total_debt": "debt", "borrowings": "debt", "cash_and_equivalents": "cash", "short_term_investments": "cash",
         "cash_and_short_term_investments": "cash", "diluted_shares": "shares", "shares_diluted": "shares", "shares_outstanding": "shares",
         "stock_based_compensation": "sbc", "share_based_compensation": "sbc", "interest_expense": "interest",
         "lease_liabilities": "lease", "operating_lease": "lease", "capital_expenditures": "capex", "operating_cash_flow": "operating_cf",
         "ocf": "operating_cf", "net_income_ttm": "net_income"}
FLOW = {"revenue", "net_income", "operating_cf", "capex", "sbc", "ebit", "interest"}
POINT = {"debt", "cash", "shares", "lease", "minority_interest", "preferred", "restricted_cash"}
KNOWN = FLOW | POINT | {"tax_rate"}
PRIORITY = ["公司披露", "sec", "10-q", "10-k", "平台财报", "平台", "其他"]
ALLOWED = {"as_of", "items", "eps_hist", "splits", "revenue_hist", "revenue_hist_unit", "lang"}


def _d(s):
    try:
        return _dt.date.fromisoformat(str(s)[:10])
    except Exception:
        return None


def _bars(data):
    m = (data or {}).get("market") if isinstance(data, dict) else None
    if isinstance(m, dict):
        for k in ("bars", "data", "rows", "candles", "items", "prices", "results"):
            if isinstance(m.get(k), list):
                return m[k]
    return m if isinstance(m, list) else []


def _close_on(bars, day):
    best = None
    for b in bars:
        bd = _d(b.get("date") or b.get("t") or b.get("timestamp"))
        if bd and bd <= day:
            best = b
    return float(best["close"]) if best and best.get("close") is not None else None


def _rank(src):
    s = str(src or "").lower()
    for i, k in enumerate(PRIORITY):
        if k.lower() in s:
            return i
    return len(PRIORITY)


def main(data=None, params=None):
    try:
        p = dict(params or {})
        bad = [k for k in p if k not in ALLOWED]
        if bad:
            return {"error": "不认识的参数：" + "、".join(bad), "能用的": sorted(ALLOWED)}
        bars = _bars(data)
        as_of = _d(p.get("as_of")) or (_d(bars[-1].get("date")) if bars else None) or _dt.date.today()
        probs, clean, used = [], {}, {}
        groups = {}
        raw = [dict(x) for x in (p.get("items") or []) if isinstance(x, dict)]
        parts = {}
        for it in raw:
            a = str(it.get("name", "")).strip().lower()
            if a in ALIAS:
                parts.setdefault(ALIAS[a], []).append(it)
        items2 = [it for it in raw if str(it.get("name", "")).strip().lower() not in ALIAS]
        for tgt, its in parts.items():
            if any(str(x.get("name")) == tgt for x in items2):
                continue      # 已经直接给了合计，分项不再加
            tot, ok = 0.0, True
            for x in its:
                f = UNIT.get(str(x.get("unit") or "百万美元").strip().lower())
                try:
                    tot += float(x.get("value")) * f
                except Exception:
                    ok = False
            if ok:
                m = dict(its[0]); m.update({"name": tgt, "value": tot, "unit": "百万股" if tgt == "shares" else "百万美元",
                                            "source": "%s（由 %s 相加）" % (its[0].get("source", ""), "、".join(str(x.get("name")) for x in its))})
                items2.append(m)
        for it in items2:
            n = str(it.get("name", "")).strip()
            if n not in KNOWN:
                probs.append({"项": n, "问题": "不认识的名字，没用", "怎么处理": "照这几个名字重给：" + "、".join(sorted(KNOWN))})
                continue
            groups.setdefault(n, []).append(it)
        for n, its in groups.items():
            rows = []
            for it in its:
                v = it.get("value")
                if v is None or v == "":
                    continue
                v = float(v)
                if n == "tax_rate":
                    rows.append((it, v))
                    continue
                u = str(it.get("unit") or "百万美元").strip().lower()
                f = UNIT.get(u, UNIT.get(str(it.get("unit") or "").strip()))
                if f is None:
                    probs.append({"项": n, "问题": "单位「%s」认不得" % it.get("unit"), "怎么处理": "没用这一条，请写成 美元/千美元/百万美元/亿美元/十亿美元（股数同理）"})
                    continue
                rows.append((it, v * f))
            if not rows:
                continue
            # 多来源比对：差 2% 以上并排写，按来源优先级取
            rows.sort(key=lambda r: (_rank(r[0].get("source")), -(_d(r[0].get("period_end")) or _dt.date.min).toordinal()))
            it, v = rows[0]
            if len(rows) > 1:
                vs = [r[1] for r in rows]
                if max(vs) and (max(vs) - min(vs)) / max(abs(x) for x in vs) > 0.01:
                    probs.append({"项": n, "问题": "几个来源对不上：" + "；".join("%s %s" % (r[0].get("source", "?"), round(r[1], 2)) for r in rows),
                                  "怎么处理": "用「%s」那个（%s），两个都写出来" % (it.get("source", "?"), round(v, 2))})
            per = str(it.get("period") or ("point" if n in POINT else "")).lower()
            pe = _d(it.get("period_end"))
            if n in FLOW and per in ("q", "quarter", "季度"):
                probs.append({"项": n, "问题": "给的是单季数，不能当一年用", "怎么处理": "没用；请取最近四个季度合计（ttm）重给"})
                continue
            if pe:
                age = (as_of - pe).days
                limit = 135 if (n in POINT or per == "ttm") else 425      # 美股季报季末后 40 天、年报 60 天交，加缓冲（Gemini《1464》）
                if age > limit:
                    if n in POINT and age > 400:
                        probs.append({"项": n, "问题": "最新只取到 %s（%d 天前），太旧，已经过了好几份季报" % (pe, age),
                                      "怎么处理": "不出现金流折现的价值，改用倍数法给区间；回答顶部写明这一项没取到新数", "严重": "不出估值"})
                    else:
                        probs.append({"项": n, "问题": "最新只取到 %s（%d 天前），比该有的旧" % (pe, age),
                                      "怎么处理": "照用（不按 0 算），回答顶部写明这一项截到哪天"})
            clean[n] = round(v, 4)
            used[n] = {"截到": str(pe) if pe else "没写", "来源": it.get("source", "没写"), "口径": per or "没写"}
        # 量级检查
        rv, ni = clean.get("revenue"), clean.get("net_income")
        if rv and ni and abs(ni) > abs(rv):
            probs.append({"项": "net_income", "问题": "净利润 %s 比营收 %s 还大" % (round(ni), round(rv)), "怎么处理": "照用但要复核：可能是单位取错，也可能是大额投资收益或一次性收益（控股、投资类公司常见）"})
        ocf, cx = clean.get("operating_cf"), clean.get("capex")
        if cx is not None and cx < 0:
            clean["capex"] = -cx
        if rv and ocf and abs(ocf) > abs(rv):
            probs.append({"项": "operating_cf", "问题": "经营现金流比营收还大", "怎么处理": "照用但要复核单位和口径"})
        rh = p.get("revenue_hist") or []
        if rh:
            f = UNIT.get(str(p.get("revenue_hist_unit") or "百万美元").strip().lower(), 1.0)
            def _rv(x):
                if isinstance(x, dict):
                    for k in ("value", "revenue", "营收", "v"):
                        if x.get(k) not in (None, ""):
                            return float(x[k])
                    raise ValueError("revenue_hist 里这一项没有数：%s" % x)
                return float(x)
            if rh and isinstance(rh[0], dict):
                rh = sorted(rh, key=lambda x: str(x.get("year") or x.get("fiscal_year") or x.get("period_end") or ""))
            rh = [_rv(x) * f for x in rh]
            for a, b in zip(rh, rh[1:]):
                if a > 0 and (b / a > 4 or b / a < 0.25):
                    probs.append({"项": "revenue_hist", "问题": "营收一年里从 %s 变成 %s，跳得太大" % (round(a), round(b)), "怎么处理": "先核对是不是单位或口径（季度/全年）混了；照用但回答里点一句"})
            clean["revenue_hist"] = [round(x, 4) for x in rh]
        # 拆股对齐：日线是拆股后（复权）的价，财报里早年的每股收益常是拆股前的。
        # 给了 splits（[{"date":"2024-06-10","ratio":10}]）就按它换算——这是唯一会改数的情况；
        # 没给 splits、某年和中位数差 3 倍以上：只标出来、不改数（高市盈率也可能是真的，比如那年利润塌了）。
        eh = p.get("eps_hist") or []
        sp = [(_d(x.get("date")), float(x.get("ratio") or 0)) for x in (p.get("splits") or []) if _d(x.get("date")) and float(x.get("ratio") or 0) > 1]
        pes = []
        for e in eh:
            day = _d(e.get("year_end"))
            px = _close_on(bars, day) if (day and bars) else e.get("price")
            eps = e.get("eps")
            if eps is None:
                continue
            eps = float(eps)
            note = None
            if day and sp:
                k = 1.0
                for sd, rt in sp:
                    if day < sd:
                        k *= rt
                if k > 1:
                    eps = eps / k
                    note = "按拆股（之后共 1 拆 %g）换算成拆股后口径" % k
            row = {"年": e.get("year"), "每股收益": round(eps, 4), "年末价": round(float(px), 2) if px else None}
            if px and eps > 0:
                row["市盈率"] = round(float(px) / eps, 1)
            else:
                row["市盈率"] = None
                row["说明"] = "亏损，跳过" if eps <= 0 else "没取到年末价"
            if note:
                row["说明"] = note
            pes.append(row)
        good = [x["市盈率"] for x in pes if x.get("市盈率")]
        if len(good) >= 3:
            med = _st.median(good)
            for x in pes:
                q = x.get("市盈率")
                if q and (q / med > 3 or q / med < 1 / 3.0):
                    probs.append({"项": "eps_hist %s" % x["年"], "问题": "那年年末市盈率 %.0f 倍，和其他年份（中位数 %.0f 倍）差 3 倍以上" % (q, med),
                                  "怎么处理": ("照算；可能是那年利润很低，回答里点一句" if sp else
                                            "先查这只有没有拆过股：有的话把拆股日期和比例作为 splits 传进来重算；确认没拆过股就照算，回答里点一句那年利润很低")})
        good = sorted(x["市盈率"] for x in pes if x.get("市盈率"))
        out = {"能用的数（百万美元 / 百万股）": clean, "每项截到哪、从哪来": used, "问题": probs or "没有", "截至": str(as_of)}
        if pes:
            out["历史市盈率（每年年末）"] = pes
            if good and good[-1] <= 100:      # V0.30.34：利润刚起步那几年能算出两三百倍，和估值三档放一起读者会懵，不报
                out["历史市盈率区间"] = [good[0], good[-1]]
        zh = "数据体检（截至 %s）：" % as_of
        zh += ("没查出问题。" if not probs else "查出 %d 处：" % len(probs) + "；".join("%s——%s，%s" % (x["项"], x["问题"], x["怎么处理"]) for x in probs) + "。")
        if good and good[-1] <= 100:
            zh += "近几年年末市盈率大约在 %.1f~%.1f 倍。" % (good[0], good[-1])
        out["中文"] = zh
        return out
    except Exception as e:
        return {"error": "没查成", "原因": type(e).__name__ + ": " + str(e)[:200]}
