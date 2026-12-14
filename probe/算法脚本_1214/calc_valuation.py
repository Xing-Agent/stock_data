# -*- coding: utf-8 -*-
"""《1073》估值的算术（跑批-1 · 2026-12-14）。写死的计算器：模型只传参数，不自己现写代码算。

为什么有这个文件：Honeywell 分拆那道题连着几轮估值区间给不稳——模型每次自己现算，假设和算法每次不一样。
同样的输入，跑多少遍都是同一个结果：不用随机数，不用当前时间；「今天」取数据里最后一根 K 线的日期（没给 K 线就用 as_of，都没有就不写日期）。

用法：main(data, params)
  data：可以不给。给了日线（{"market": {"bars": [...]}}，或引用前面查好的行情）就用最后一根收盘价当现价。
  params：
    tool        必填，四样之一（中文名也行）：
                  ratios     估值指标：市盈率、市销率、市净率、企业价值倍数、PEG、自由现金流收益率、股息率——由价格和财务数算出来
                  multiples  倍数法：某个财务数 × 同行倍数的低、中、高三档 → 每股值多少
                  sotp       分拆 / 分部估值：每一块各自按倍数算，再加总，减掉债务 → 每股值多少
                  dcf        简化的现金流折现：三档增长率 × 三档折现率的表，给基准值和区间，再反算「现价押了多少增长」
    —— 财务数全部由调用方传进来，脚本不取数。缺哪个照实说缺、用什么代替。
    price       现价（每股，美元）。不传就用日线最后一根收盘价。
    shares      总股数（用摊薄后的）。shares_unit：股（默认）/ 千股 / 百万股 / 亿股。
    unit        下面金额的单位：美元（默认）/ 千美元 / 百万美元 / 亿美元。每股的数（eps、dps）永远是美元。
    revenue、net_income、ebitda、ebit、book_value（股东权益）、fcf（自由现金流 = 经营现金流 − 资本开支）、
    operating_cf、capex、debt（有息负债合计）、cash（现金和短期投资）、net_debt（直接给净债务也行）、eps、dps（每股股息）
    growth_pct  增长率，单位是 %（10 = 10%）。PEG 用它；现金流折现用它当前 5 年的增长。
    as_of       只用这一天及以前的日线。

  倍数法（multiples）另外要：
    metric      用哪个数：revenue / net_income / eps / ebitda / ebit / fcf / book_value
    low、mid、high  同行倍数三档；或者 peers = [数, 数, ...] 或 [{"name": "XX", "multiple": 数}, ...]
                → 同行 ≥ 4 家：低 = 第 25 百分位、中 = 中位数、高 = 第 75 百分位；不到 4 家：低 = 最小、中 = 中位数、高 = 最大。
  分拆（sotp）另外要：
    segments = [{"name": "航空", "metric": "ebitda", "value": 数, "low": 倍, "mid": 倍, "high": 倍（或 peers）, "net_debt": 这一块带走的净债务（可不给）}, ...]
    corporate_cost（总部每年的成本，可不给）、corporate_multiple（总部成本按几倍扣，默认用各块中档倍数的平均）
    parent_net_debt（留在总部、没分到各块的净债务；不给就用 net_debt 或 debt − cash，减去各块已经带走的）
  现金流折现（dcf）另外可传：
    fcf 或者 revenue + fcf_margin_pct；fcf_type：FCFF（默认，企业自由现金流，要减净债务）/ FCFE（股东自由现金流，不减）
    growth_pct（前 5 年）；不传就看 revenue_hist / fcf_hist（从早到晚的年度数），用最近 3 年的年均增长，并夹在 0%~15% 之间；再没有就用 5%（写明）
    discount_pct（默认 9：美股大公司常用 8%~10%，没按这家公司单独算资本成本）、terminal_pct（永续增长，默认 2.5）

口径（写死，每次输出里交代）：
  · 倍数法：EV 类倍数（营收、EBITDA、EBIT 这几样）算出来的是企业价值，要减净债务才是股东的；市盈率、市净率、市现率类算出来的直接是股东的。
  · 现金流折现：10 年两段——前 5 年按增长率涨，第 6~10 年每年线性降到永续增长率，第 10 年以后按永续增长算终值；年末折现。
    区间的两头各只挪一档：偏保守 = 增长率 −2 个点、折现率 +1 个点；偏乐观 = 增长率 +2 个点、折现率 −1 个点；永续增长率不动。
    高的一头超过低的一头两倍，就收窄成增长率 ±1、折现率 ±0.5 再报，并写明。
  · 每股 = 股东价值 ÷ 总股数。不编数，不补零。
"""
import json, os, sys

try:
    import key_levels as K
except Exception:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "skills_v2", "xing-ta-master", "scripts"))
    import key_levels as K

UNITS = {"美元": 1.0, "usd": 1.0, "千美元": 1e3, "百万美元": 1e6, "million": 1e6, "m": 1e6, "亿美元": 1e8, "十亿美元": 1e9, "billion": 1e9, "b": 1e9}
SH_UNITS = {"股": 1.0, "千股": 1e3, "百万股": 1e6, "million": 1e6, "m": 1e6, "亿股": 1e8, "十亿股": 1e9, "billion": 1e9, "b": 1e9}
EV_METRICS = {"revenue", "ebitda", "ebit"}
NAMES = {"revenue": "营收", "net_income": "净利润", "eps": "每股收益", "ebitda": "EBITDA（还没扣利息、税和折旧时赚的钱）", "ebit": "EBIT（息税前利润）",
         "fcf": "自由现金流", "book_value": "股东权益（账面净资产）"}
SHORT = {"revenue": "营收", "net_income": "净利润", "eps": "每股收益", "ebitda": "EBITDA", "ebit": "EBIT", "fcf": "自由现金流", "book_value": "账面净资产"}
MULT_NAME = {"revenue": "企业价值 ÷ 营收", "ebitda": "企业价值 ÷ EBITDA", "ebit": "企业价值 ÷ EBIT", "net_income": "市盈率", "eps": "市盈率", "fcf": "市值 ÷ 自由现金流", "book_value": "市净率"}
TOOLS = {"ratios": ["估值指标", "指标", "市盈率", "pe", "ps", "peg", "ratio"], "multiples": ["倍数法", "倍数", "同行倍数", "可比公司", "multiple", "comps"],
         "sotp": ["分拆", "分部", "分部估值", "分拆估值", "sum of the parts", "sum-of-the-parts"], "dcf": ["现金流折现", "折现", "内在价值", "dcf"]}


# ---------------------------------------------------------------- 小工具
def r2(x):
    return None if x is None else round(float(x), 2)


def _num(p, k):
    v = p.get(k)
    if v is None or v == "":
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def _money(x):
    """金额（美元）→ 大白话：亿美元 / 万美元 / 美元。"""
    if x is None:
        return "—"
    s = "-" if x < 0 else ""; a = abs(x)
    if a >= 1e8:
        return "%s%s 亿美元" % (s, "{:,.1f}".format(a / 1e8))
    if a >= 1e4:
        return "%s%s 万美元" % (s, "{:,.1f}".format(a / 1e4))
    return "%s%s 美元" % (s, "{:,.2f}".format(a))


def _ps(x):
    return "—" if x is None else ("-$%s" % "{:,.2f}".format(-x) if x < 0 else "${:,.2f}".format(x))


def _pct(x):
    return "—" if x is None else "%s%%" % r2(x)


def _med(v):
    v = sorted(v); n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2.0


def _q(v, q):
    """线性插值分位数（固定算法，和 numpy 默认一样）。"""
    v = sorted(v); pos = (len(v) - 1) * q; lo = int(pos); hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def _three(d):
    """从 low/mid/high 或 peers 取三档倍数。返回 (低, 中, 高, 说明) 或 (None, None, None, 缺什么)。"""
    if d.get("peers"):
        vals = []; names = []
        for x in d["peers"]:
            if isinstance(x, dict):
                m = _num(x, "multiple")
                if m is not None and m > 0:
                    vals.append(m); names.append("%s %s 倍" % (x.get("name", "?"), r2(m)))
            else:
                try:
                    m = float(x)
                    if m > 0:
                        vals.append(m); names.append("%s 倍" % r2(m))
                except (TypeError, ValueError):
                    pass
        if not vals:
            return None, None, None, "同行倍数（peers）里没有能用的正数"
        if len(vals) >= 4:
            return _q(vals, 0.25), _med(vals), _q(vals, 0.75), "同行 %d 家（%s），低 = 第 25 百分位、中 = 中位数、高 = 第 75 百分位" % (len(vals), "、".join(names))
        return min(vals), _med(vals), max(vals), "同行 %d 家（%s），低 = 最小、中 = 中位数、高 = 最大（不到 4 家，只能这样取）" % (len(vals), "、".join(names))
    lo, mi, hi = _num(d, "low"), _num(d, "mid"), _num(d, "high")
    if lo is None and mi is None and hi is None:
        return None, None, None, "同行倍数（low / mid / high 或 peers）"
    have = [x for x in (lo, mi, hi) if x is not None]
    if mi is None:
        mi = _med(have)
    lo = lo if lo is not None else min(have); hi = hi if hi is not None else max(have)
    lo, mi, hi = sorted([lo, mi, hi])
    return lo, mi, hi, "你给的三档倍数"


class Fin:
    """把传进来的财务数统一成美元、股。"""
    def __init__(self, p, price, date):
        u = str(p.get("unit") or "美元").strip().lower(); su = str(p.get("shares_unit") or "股").strip().lower()
        self.mul = UNITS.get(u) or UNITS.get(str(p.get("unit") or "美元").strip()); self.smul = SH_UNITS.get(su) or SH_UNITS.get(str(p.get("shares_unit") or "股").strip())
        self.bad_unit = []
        if self.mul is None:
            self.bad_unit.append("unit「%s」认不出（只认 美元 / 千美元 / 百万美元 / 亿美元）" % p.get("unit")); self.mul = 1.0
        if self.smul is None:
            self.bad_unit.append("shares_unit「%s」认不出（只认 股 / 千股 / 百万股 / 亿股）" % p.get("shares_unit")); self.smul = 1.0
        self.p = p; self.price = price; self.date = date
        g = lambda k: (_num(p, k) * self.mul) if _num(p, k) is not None else None
        self.revenue, self.net_income, self.ebitda, self.ebit, self.book, self.fcf = g("revenue"), g("net_income"), g("ebitda"), g("ebit"), g("book_value"), g("fcf")
        self.ocf, self.capex, self.debt, self.cash, self.net_debt_in = g("operating_cf"), g("capex"), g("debt"), g("cash"), g("net_debt")
        self.shares = _num(p, "shares") * self.smul if _num(p, "shares") is not None else None
        self.eps, self.dps, self.growth = _num(p, "eps"), _num(p, "dps"), _num(p, "growth_pct")
        self.notes = {}; self.fcf_src = "你给的自由现金流"
        if self.fcf is None and self.ocf is not None and self.capex is not None:
            self.fcf = self.ocf - abs(self.capex); self.fcf_src = "经营现金流 %s − 资本开支 %s" % (_money(self.ocf), _money(abs(self.capex))); self.notes["fcf"] = "自由现金流用「经营现金流 − 资本开支」算的"
        if self.eps is None and self.net_income is not None and self.shares:
            self.eps = self.net_income / self.shares; self.notes["eps"] = "每股收益用「净利润 ÷ 总股数」算的"
        if self.net_income is None and self.eps is not None and self.shares:
            self.net_income = self.eps * self.shares; self.notes["net_income"] = "净利润用「每股收益 × 总股数」算的"

    def net_debt(self):
        if self.net_debt_in is not None:
            return self.net_debt_in, "你给的净债务"
        if self.debt is not None and self.cash is not None:
            return self.debt - self.cash, "有息负债 − 现金"
        if self.debt is not None:
            return self.debt, "只给了负债、没给现金，按现金为 0 算（偏保守）"
        if self.cash is not None:
            return -self.cash, "只给了现金、没给负债，按负债为 0 算（偏乐观）"
        return None, None

    def mcap(self):
        return self.price * self.shares if (self.price and self.shares) else None

    def metric(self, m):
        return {"revenue": self.revenue, "net_income": self.net_income, "eps": self.eps, "ebitda": self.ebitda, "ebit": self.ebit, "fcf": self.fcf, "book_value": self.book}.get(m)


def _nd_say(nd, how=None):
    """净债务的大白话：正的说「减净债务」，负的说「公司有净现金，加回来」。"""
    if nd is None:
        return ""
    if nd < 0:
        return "公司有净现金 %s，加回来%s" % (_money(-nd), "（%s）" % how if how else "")
    if nd == 0:
        return "净债务按 0 算%s" % ("（%s）" % how if how else "")
    return "再减净债务 %s%s" % (_money(nd), "（%s）" % how if how else "")


def _too_far(price, mid):
    """现价离中档超过 3 倍（高或低）：这个数用来乘倍数不合适。"""
    if not price or not mid or mid <= 0:
        return ""
    if price / mid > 3 or mid / price > 3:
        return "现价和这个中档差了 %s 倍，说明用的这个数对这家公司太%s，拿它乘同行倍数不适合，换营收（市销率）试试。" % (r2(max(price / mid, mid / price)), "小" if price > mid else "大")
    return ""


def _intro(f):
    s = ""
    if f.date:
        s += "（按 %s 的数）" % f.date
    return s


# ---------------------------------------------------------------- 1. 估值指标
def v_ratios(f):
    mc = f.mcap(); nd, ndw = f.net_debt(); ev = mc + nd if (mc is not None and nd is not None) else None
    out = {}; zh = []; miss = []
    def put(k, v, z):
        if v is not None:
            out[k] = r2(v); zh.append(z)
    if f.price is None:
        miss.append("现价（price，或者给日线）")
    if f.shares is None:
        miss.append("总股数（shares）")
    pe = f.price / f.eps if (f.price and f.eps and f.eps > 0) else None
    if f.price and f.eps is not None and f.eps <= 0:
        zh.append("每股收益是 %s，亏损时市盈率没有意义，不算" % _ps(f.eps))
    put("市盈率", pe, "市盈率 %s 倍（现价 %s ÷ 每股收益 %s）" % (r2(pe), _ps(f.price), _ps(f.eps)) if pe else "")
    ps = mc / f.revenue if (mc and f.revenue and f.revenue > 0) else None
    put("市销率", ps, "市销率 %s 倍（市值 %s ÷ 营收 %s）" % (r2(ps), _money(mc), _money(f.revenue)) if ps else "")
    pb = mc / f.book if (mc and f.book and f.book > 0) else None
    if mc and f.book is not None and f.book <= 0:
        zh.append("股东权益是负的（%s），市净率没有意义，不算" % _money(f.book))
    put("市净率", pb, "市净率 %s 倍（市值 ÷ 股东权益 %s）" % (r2(pb), _money(f.book)) if pb else "")
    eve = ev / f.ebitda if (ev and f.ebitda and f.ebitda > 0) else None
    put("企业价值倍数（企业价值 ÷ EBITDA）", eve, "企业价值 ÷ EBITDA %s 倍（企业价值 %s = 市值%s）" % (r2(eve), _money(ev), (" + 净债务 %s" % _money(nd)) if nd >= 0 else (" − 净现金 %s" % _money(-nd))) if eve else "")
    evs = ev / f.revenue if (ev and f.revenue and f.revenue > 0) else None
    put("企业价值 ÷ 营收", evs, "企业价值 ÷ 营收 %s 倍" % r2(evs) if evs else "")
    fy = f.fcf / mc * 100 if (mc and f.fcf is not None) else None
    put("自由现金流收益率（%）", fy, "自由现金流收益率 %s%%（自由现金流 %s ÷ 市值）" % (r2(fy), _money(f.fcf)) if fy is not None else "")
    dy = f.dps / f.price * 100 if (f.price and f.dps is not None) else None
    put("股息率（%）", dy, "股息率 %s%%" % r2(dy) if dy is not None else "")
    peg = pe / f.growth if (pe and f.growth and f.growth > 0) else None
    if pe and (f.growth is None):
        miss.append("增长率（growth_pct，算 PEG 用）")
    elif pe and f.growth is not None and f.growth <= 0:
        zh.append("增长率是 %s%%，不增长时 PEG 没有意义，不算" % r2(f.growth))
    put("PEG", peg, "PEG %s（市盈率 ÷ 增长率 %s%%，越低越便宜；基本面卡的 GARP 打法要 0.5~1.5）" % (r2(peg), r2(f.growth)) if peg else "")
    if mc:
        out["市值"] = r2(mc)
    if ev:
        out["企业价值"] = r2(ev); out["净债务怎么算的"] = ndw
    for k, nm in (("eps", "每股收益或净利润"), ("revenue", "营收"), ("book_value", "股东权益"), ("ebitda", "EBITDA"), ("fcf", "自由现金流")):
        if f.metric(k) is None and nm not in miss:
            miss.append(nm)
    if nd is None and f.ebitda is not None:
        miss.append("负债和现金（debt、cash，或 net_debt），算企业价值用")
    zh = [z for z in zh if z]
    if not zh:
        return None, "估值指标一样都算不出来：缺 %s。" % "、".join(miss), miss
    text = "估值指标%s：%s。" % (_intro(f), "；".join(zh))
    if miss:
        text += "没算的：缺 %s。" % "、".join(dict.fromkeys(miss))
    out["缺的数"] = list(dict.fromkeys(miss))
    return out, text, miss


# ---------------------------------------------------------------- 2. 倍数法
def _from_multiple(f, metric, val, lo, mi, hi, nd):
    """返回三档的（股东价值, 每股）以及是不是 EV 类。"""
    ev_kind = metric in EV_METRICS
    if metric == "eps":
        vals = [val * m for m in (lo, mi, hi)]
        return [(v * f.shares if f.shares else None, v) for v in vals], False
    eq = []
    for m in (lo, mi, hi):
        v = val * m
        if ev_kind:
            v = v - nd
        eq.append((v, v / f.shares if f.shares else None))
    return eq, ev_kind


def v_multiples(f):
    p = f.p; metric = str(p.get("metric") or "").strip().lower()
    alias = {"营收": "revenue", "收入": "revenue", "sales": "revenue", "净利润": "net_income", "利润": "net_income", "每股收益": "eps", "ebitda": "ebitda", "ebit": "ebit",
             "自由现金流": "fcf", "净资产": "book_value", "股东权益": "book_value", "pe": "net_income", "市盈率": "net_income", "ps": "revenue", "市销率": "revenue", "pb": "book_value", "市净率": "book_value"}
    metric = alias.get(metric, metric)
    if metric not in NAMES:
        return None, "倍数法要说清用哪个数乘倍数（metric）：营收、净利润、每股收益、EBITDA、EBIT、自由现金流、股东权益 选一个。", ["metric"]
    val = _num(p, "metric_value")
    val = val * (1 if metric == "eps" else f.mul) if val is not None else f.metric(metric)
    if val is None:
        return None, "倍数法要用%s，但没传这个数（%s）。" % (NAMES[metric], metric), [metric]
    if val <= 0:
        return None, "%s是 %s，不是正数，乘倍数没有意义。换一个数（比如亏损的公司用营收 × 市销率）。" % (SHORT[metric], _money(val) if metric != "eps" else _ps(val)), [metric]
    lo, mi, hi, how = _three(p)
    if lo is None:
        return None, "倍数法缺%s。" % how, ["low/mid/high 或 peers"]
    nd, ndw = f.net_debt(); miss = []
    if metric in EV_METRICS and nd is None:
        nd = 0.0; ndw = "没给负债和现金，按净债务为 0 算（写明：这样算出来的是企业价值，不完全是股东的）"; miss.append("负债和现金")
    if not f.shares and metric != "eps":
        miss.append("总股数（算每股用）")
    eq, ev_kind = _from_multiple(f, metric, val, lo, mi, hi, nd or 0.0)
    rows = [{"档": t, "倍数": r2(m), "股东价值": r2(e), "每股": r2(s)} for t, m, (e, s) in zip(("低", "中", "高"), (lo, mi, hi), eq)]
    out = {"用的数": SHORT[metric], "这个数是": r2(val), "倍数是": MULT_NAME[metric], "倍数怎么取的": how, "三档": rows}
    if ev_kind:
        out["净债务"] = r2(nd); out["净债务怎么算的"] = ndw
    per = [s for _, s in eq]
    text = "倍数法%s：%s %s × %s（%s）三档 %s / %s / %s 倍" % (_intro(f), SHORT[metric], _money(val) if metric != "eps" else _ps(val), MULT_NAME[metric], how, r2(lo), r2(mi), r2(hi))
    if ev_kind:
        text += "，算出来是企业价值，%s，才是股东的" % _nd_say(nd, ndw)
    if per[1] is not None:
        text += "。每股大约 %s（中档），区间 %s 到 %s" % (_ps(per[1]), _ps(per[0]), _ps(per[2]))
        if f.price:
            d = (f.price / per[1] - 1) * 100; out["现价比中档"] = "%s%%" % r2(d)
            text += "；现价 %s，比中档%s %s%%。%s" % (_ps(f.price), "高" if d > 0 else "低", r2(abs(d)), _too_far(f.price, per[1]))
    else:
        text += "。股东价值大约 %s（中档），区间 %s 到 %s" % (_money(eq[1][0]), _money(eq[0][0]), _money(eq[2][0]))
    text = text.rstrip("。") + "。这是「按这组同行倍数」算出来的区间，倍数换了区间就跟着变，不是目标价。"
    if miss:
        text += "缺 %s。" % "、".join(miss)
    out["缺的数"] = miss
    return out, text, miss


# ---------------------------------------------------------------- 3. 分拆 / 分部
def v_sotp(f):
    p = f.p; segs = p.get("segments") or []
    if not isinstance(segs, list) or not segs:
        return None, "分拆估值要传 segments：每一块的名字、用哪个数（营收 / EBITDA / 净利润……）、这个数是多少、同行倍数三档。", ["segments"]
    rows = []; tot = [0.0, 0.0, 0.0]; miss = []; seg_nd = 0.0; texts = []; mids = []
    for s in segs:
        nm = str(s.get("name") or "第 %d 块" % (len(rows) + 1)); m = str(s.get("metric") or "").strip().lower()
        m = {"营收": "revenue", "收入": "revenue", "净利润": "net_income", "利润": "net_income", "自由现金流": "fcf"}.get(m, m)
        val = _num(s, "value")
        if m not in NAMES or m == "eps" or val is None:
            miss.append("「%s」的 metric 或 value" % nm); continue
        val *= f.mul; lo, mi, hi, how = _three(s)
        if lo is None:
            miss.append("「%s」的同行倍数" % nm); continue
        if val <= 0:
            miss.append("「%s」的%s是负的，不能乘倍数（换营收试）" % (nm, SHORT[m])); continue
        ev_kind = m in EV_METRICS; snd = _num(s, "net_debt")
        snd = snd * f.mul if snd is not None else 0.0; seg_nd += snd
        vals = [val * x - (snd if ev_kind else 0.0) for x in (lo, mi, hi)]
        for k in range(3):
            tot[k] += vals[k]
        mids.append(mi)
        rows.append({"哪一块": nm, "用的数": SHORT[m], "这个数是": r2(val), "倍数": "%s / %s / %s（%s）" % (r2(lo), r2(mi), r2(hi), MULT_NAME[m]), "倍数怎么取的": how,
                     "这一块带走的净债务": r2(snd) if snd else 0, "值（低 / 中 / 高）": [r2(v) for v in vals], "算的是": "企业价值减掉自己带走的债" if ev_kind else "股东价值"})
        texts.append("%s：%s %s × %s~%s 倍 = %s 到 %s（中档 %s）" % (nm, SHORT[m], _money(val), r2(lo), r2(hi), _money(vals[0]), _money(vals[2]), _money(vals[1])))
    if not rows:
        return None, "分拆估值一块都算不了：缺 %s。" % "、".join(miss), miss
    # 总部成本
    cc = _num(p, "corporate_cost"); cm = _num(p, "corporate_multiple")
    if cc is not None:
        cc *= f.mul; cm = cm if cm is not None else sum(mids) / len(mids); ded = abs(cc) * cm
        tot = [t - ded for t in tot]; cc_txt = "总部每年成本 %s × %s 倍 = 扣 %s" % (_money(abs(cc)), r2(cm), _money(ded))
    else:
        cc_txt = "没给总部成本，没扣（真分拆以后各家要自己养总部，这一块会让价值偏高一点）"
    # 总部留下的净债务
    pnd = _num(p, "parent_net_debt")
    if pnd is not None:
        pnd *= f.mul; pnd_w = "你给的留在总部的净债务"
    else:
        nd, ndw = f.net_debt()
        if nd is None:
            pnd = 0.0; pnd_w = "没给负债和现金，按 0 算（写明：结果偏高）"; miss.append("负债和现金（或 parent_net_debt）")
        else:
            pnd = nd - seg_nd; pnd_w = ("公司净债务（%s）减掉各块已经带走的 %s" % (ndw, _money(seg_nd))) if seg_nd else "各块没单独带走债务，公司净债务（%s）全算在总部" % ndw
    disc = _num(p, "holding_discount_pct") or 0.0
    eq = [(t - pnd) * (1 - disc / 100.0) for t in tot]
    per = [e / f.shares if f.shares else None for e in eq]
    out = {"每一块": rows, "总部成本": cc_txt, "留在总部的净债务": r2(pnd), "净债务怎么算的": pnd_w, "打的折扣": "%s%%" % r2(disc),
           "加总后的股东价值（低 / 中 / 高）": [r2(e) for e in eq], "每股（低 / 中 / 高）": [r2(x) for x in per]}
    text = "分拆估值%s：每一块各自按同行倍数算再加总。%s。%s；留在总部的那部分：%s%s。合起来股东价值 %s（中档），区间 %s 到 %s" % (
        _intro(f), "；".join(texts), cc_txt, _nd_say(pnd, pnd_w), "，再打 %s%% 的折扣" % r2(disc) if disc else "", _money(eq[1]), _money(eq[0]), _money(eq[2]))
    if per[1] is not None:
        text += "，每股 %s（%s 到 %s）" % (_ps(per[1]), _ps(per[0]), _ps(per[2]))
        if f.price:
            d = (f.price / per[1] - 1) * 100; out["现价比中档"] = "%s%%" % r2(d)
            text += "；现价 %s，比中档%s %s%%。%s" % (_ps(f.price), "高" if d > 0 else "低", r2(abs(d)), _too_far(f.price, per[1]))
    else:
        miss.append("总股数（算每股用）")
    text = text.rstrip("。") + "。每一块的倍数换了，区间就跟着变；这是「按这组同行倍数」算出来的，不是目标价。"
    if miss:
        text += "缺 %s。" % "、".join(dict.fromkeys(miss))
    out["缺的数"] = list(dict.fromkeys(miss))
    return out, text, miss


# ---------------------------------------------------------------- 4. 简化现金流折现
def _dcf_value(fcf0, g, r, gt, years=10, hi_years=5):
    """10 年两段：前 hi_years 年按 g，之后线性降到 gt；年末折现；第 10 年后按 gt 算终值。g、r、gt 都是小数。"""
    pv = 0.0; cf = fcf0
    for t in range(1, years + 1):
        gr = g if t <= hi_years else g + (gt - g) * (t - hi_years) / float(years - hi_years)
        cf = cf * (1 + gr); pv += cf / (1 + r) ** t
    tv = cf * (1 + gt) / (r - gt)
    return pv + tv / (1 + r) ** years, tv / (1 + r) ** years


def v_dcf(f):
    p = f.p; miss = []; notes = []
    fcf = f.fcf; src = f.fcf_src
    if fcf is None and f.revenue is not None and _num(p, "fcf_margin_pct") is not None:
        fcf = f.revenue * _num(p, "fcf_margin_pct") / 100.0; src = "营收 %s × 自由现金流率 %s%%" % (_money(f.revenue), r2(_num(p, "fcf_margin_pct")))
    if fcf is None:
        return None, "现金流折现缺起点：要传最近一年的自由现金流（fcf，或者经营现金流 operating_cf 和资本开支 capex），或者营收加自由现金流率（fcf_margin_pct）。", ["fcf"]
    if fcf <= 0:
        return None, "最近一年自由现金流是 %s，不是正的，拿它往后滚没有意义。这种公司改用倍数法（比如营收 × 同行市销率），或者先估几年后正常的现金流再折现。" % _money(fcf), ["正的自由现金流"]
    # 增长率
    g = f.growth; gsrc = "你给的"
    if g is None:
        hist = p.get("revenue_hist") or p.get("fcf_hist"); hname = "营收" if p.get("revenue_hist") else "自由现金流"
        try:
            hist = [float(x) for x in (hist or [])]
        except (TypeError, ValueError):
            hist = []
        if len(hist) >= 2 and hist[-1] > 0 and hist[max(0, len(hist) - 4)] > 0:
            a = hist[max(0, len(hist) - 4)]; n = len(hist) - 1 - max(0, len(hist) - 4); raw = ((hist[-1] / a) ** (1.0 / n) - 1) * 100
            g = min(15.0, max(0.0, raw)); gsrc = "过去 %d 年%s每年平均%s %s%%%s" % (n, hname, "涨" if raw >= 0 else "跌", r2(abs(raw)), "，按规矩夹到 0%%~15%% 之间，取 %s%%" % r2(g) if g != raw else "，直接用")
        else:
            g = 5.0; gsrc = "没给增长率，也没给过去几年的数，先按 5% 算（这是占位，不是这家公司的数，你有自己的判断就传 growth_pct）"; miss.append("增长率（growth_pct）")
    r = _num(p, "discount_pct"); rsrc = "你给的"
    if r is None:
        r = 9.0; rsrc = "默认值：美股大公司常用 8%~10%，取中间；没按这家公司单独算资本成本，你有自己的数可以换"
    gt = _num(p, "terminal_pct"); gtsrc = "你给的"
    if gt is None:
        gt = 2.5; gtsrc = "默认值，大致是长期经济增速"
    if r - 1 <= gt + 0.5:
        return None, "折现率 %s%% 太接近永续增长率 %s%%（要至少高出 1.5 个点），终值会算爆。把折现率调高或永续增长率调低再算。" % (r2(r), r2(gt)), ["discount_pct / terminal_pct"]
    ftype = str(p.get("fcf_type") or "FCFF").upper()
    nd, ndw = f.net_debt()
    if ftype == "FCFF":
        if nd is None:
            nd = 0.0; ndw = "没给负债和现金，按 0 算（写明：算出来的是企业价值，不完全是股东的）"; miss.append("负债和现金")
    else:
        nd = 0.0; ndw = "用的是股东自由现金流，不用再减债"
    if not f.shares:
        miss.append("总股数（算每股用）")

    def per(gg, rr):
        v, tvpv = _dcf_value(fcf, gg / 100.0, rr / 100.0, gt / 100.0); eq = v - nd
        return eq, (eq / f.shares if f.shares else None), tvpv / v if v else None
    gs = [g - 2, g, g + 2]; rs = [r + 1, r, r - 1]
    table = []
    for gg in gs:
        row = {"前 5 年增长": "%s%%" % r2(gg)}
        for rr in rs:
            eq, ps_, _ = per(gg, rr); row["折现率 %s%%" % r2(rr)] = r2(ps_) if ps_ is not None else r2(eq)
        table.append(row)
    base_eq, base_ps, tvshare = per(g, r)
    lo_eq, lo_ps, _ = per(g - 2, r + 1); hi_eq, hi_ps, _ = per(g + 2, r - 1); narrowed = False
    if lo_eq > 0 and hi_eq > 2 * lo_eq:
        lo_eq, lo_ps, _ = per(g - 1, r + 0.5); hi_eq, hi_ps, _ = per(g + 1, r - 0.5); narrowed = True
    unit = "每股" if f.shares else "股东价值"
    show = (lambda x: _ps(x)) if f.shares else (lambda x: _money(x))
    b, lo_, hi_ = (base_ps, lo_ps, hi_ps) if f.shares else (base_eq, lo_eq, hi_eq)
    out = {"起点自由现金流": r2(fcf), "起点怎么来的": src, "前 5 年增长率（%）": r2(g), "增长率怎么取的": gsrc, "折现率（%）": r2(r), "折现率怎么取的": rsrc,
           "永续增长率（%）": r2(gt), "永续增长率怎么取的": gtsrc, "自由现金流口径": ftype, "净债务": r2(nd), "净债务怎么算的": ndw,
           "基准值（%s）" % unit: r2(b), "区间（%s）" % unit: [r2(lo_), r2(hi_)], "区间收窄过": narrowed, "终值占基准的比例（%）": r2(tvshare * 100) if tvshare else None,
           "三档增长 × 三档折现（%s）" % unit: table}
    text = "现金流折现%s：基准值%s %s（前 5 年每年增长 %s%%、折现率 %s%%、永续增长 %s%%）。" % (_intro(f), unit, show(b), r2(g), r2(r), r2(gt))
    if narrowed:
        text += "区间 %s 到 %s（两头原本按增长 ±2 个点、折现率 ±1 个点算，高的一头超过低的两倍，收窄成增长 ±1、折现率 ±0.5：偏保守 = 增长 %s%%、折现 %s%%；偏乐观 = 增长 %s%%、折现 %s%%）。" % (
            show(lo_), show(hi_), r2(g - 1), r2(r + 0.5), r2(g + 1), r2(r - 0.5))
    else:
        text += "区间 %s 到 %s（偏保守 = 增长 %s%%、折现 %s%%；偏乐观 = 增长 %s%%、折现 %s%%；永续增长不动）。" % (show(lo_), show(hi_), r2(g - 2), r2(r + 1), r2(g + 2), r2(r - 1))
    text += "最要紧的三个假设：① 起点自由现金流 %s（%s）；② 前 5 年增长 %s%%（%s）；③ 折现率 %s%%（%s）。" % (_money(fcf), src, r2(g), gsrc, r2(r), rsrc)
    if ftype == "FCFF" and nd:
        text += "折出来的是企业价值，%s，才是股东的。" % _nd_say(nd)
    if tvshare:
        text += "终值占了基准值的 %s%%，所以永续那一段的假设很要紧。" % r2(tvshare * 100)
    # 反算现价押了多少增长
    if f.price and f.shares:
        target = f.price * f.shares + nd
        lo_g, hi_g = -20.0, 60.0
        if _dcf_value(fcf, lo_g / 100, r / 100, gt / 100)[0] <= target <= _dcf_value(fcf, hi_g / 100, r / 100, gt / 100)[0]:
            for _ in range(60):
                mid = (lo_g + hi_g) / 2.0
                if _dcf_value(fcf, mid / 100, r / 100, gt / 100)[0] < target:
                    lo_g = mid
                else:
                    hi_g = mid
            ig = (lo_g + hi_g) / 2.0; out["现价隐含的前 5 年增长（%）"] = r2(ig)
        else:
            ig = None
        d = (f.price / base_ps - 1) * 100; out["现价比基准"] = "%s%%" % r2(d)
        text += "现价 %s，比这个基准%s %s%%。" % (_ps(f.price), "高" if d > 0 else "低", r2(abs(d)))
        if abs(d) > 30:
            text += "这不等于它%s：说明市场押的增长比我这组假设%s，" % ("贵了" if d > 0 else "便宜了", "高" if d > 0 else "低")
            text += ("在同样的折现率下，大约要前 5 年每年增长 %s%% 才撑得住现价。" % r2(ig)) if ig is not None else "差得太远，前 5 年增长在 −20%~60% 之间都撑不住现价。"
        elif ig is not None:
            text += "同样的折现率下，现价大约对应前 5 年每年增长 %s%%。" % r2(ig)
    text += "这是「按这三个假设算出来的区间」，不是目标价。"
    if miss:
        text += "缺 %s。" % "、".join(miss)
    out["缺的数"] = miss
    return out, text, miss


# ---------------------------------------------------------------- 入口
KOUJING = {
    "ratios": "口径：市值 = 现价 × 总股数；企业价值 = 市值 + 净债务（有息负债 − 现金）；亏损、净资产为负、不增长时对应的倍数不算。",
    "multiples": "口径：营收、EBITDA、EBIT 乘出来的是企业价值，要减净债务才是股东的；净利润、每股收益、自由现金流、净资产乘出来的直接是股东的；同行 ≥ 4 家取第 25 百分位 / 中位数 / 第 75 百分位。",
    "sotp": "口径：每一块按自己的数 × 同行倍数算；EV 类倍数要减掉这一块带走的债；加总后扣总部成本、减留在总部的净债务，再除以总股数。",
    "dcf": "口径：10 年两段（前 5 年按增长率，第 6~10 年线性降到永续增长率），年末折现，第 10 年后按永续增长算终值；企业自由现金流要减净债务；区间两头各只挪一档。",
}
FN = {"ratios": v_ratios, "multiples": v_multiples, "sotp": v_sotp, "dcf": v_dcf}
ZH = {"ratios": "估值指标", "multiples": "倍数法", "sotp": "分拆 / 分部估值", "dcf": "现金流折现"}


def _find(t):
    t = str(t or "").strip().lower()
    if t in FN:
        return t
    for k, al in TOOLS.items():
        if t in [a.lower() for a in al]:
            return k
    for k, al in TOOLS.items():
        if any(a.lower() in t or (t and t in a.lower()) for a in al):
            return k
    return None


KNOWN = {"tool", "method", "price", "shares", "shares_unit", "unit", "revenue", "net_income", "ebitda", "ebit", "book_value", "fcf", "operating_cf", "capex", "debt", "cash",
         "net_debt", "eps", "dps", "growth_pct", "as_of", "metric", "metric_value", "low", "mid", "high", "peers", "segments", "corporate_cost", "corporate_multiple",
         "parent_net_debt", "holding_discount_pct", "fcf_margin_pct", "fcf_type", "revenue_hist", "fcf_hist", "discount_pct", "terminal_pct"}
SEG_KNOWN = {"name", "metric", "value", "low", "mid", "high", "peers", "net_debt"}
EXAMPLE = {"tool": "multiples", "metric": "net_income", "net_income": 7.7, "unit": "十亿美元", "shares": 4.32, "shares_unit": "十亿股", "peers": [22, 24, 26, 28], "debt": 42.8, "cash": 8.1}
TAG = "以上由固定脚本计算，同样的问题每次结果相同。"
TAG_EN = "Calculated by a fixed script; the same question always gives the same result."


def _check_names(p):
    bad = sorted(k for k in p if k not in KNOWN)
    for s in p.get("segments") or []:
        if isinstance(s, dict):
            bad += ["segments 里的 %s" % k for k in sorted(s) if k not in SEG_KNOWN]
    for x in p.get("peers") or []:
        if isinstance(x, dict):
            bad += ["peers 里的 %s" % k for k in sorted(x) if k not in ("name", "multiple")]
    return bad


def _main(data, params=None):
    p = K._as_params(params)
    bad = _check_names(p)
    if bad:
        return {"error": "有认不出的参数名：%s" % "、".join(bad), "认得的参数名": sorted(KNOWN), "segments 每一块认得的": sorted(SEG_KNOWN),
                "一个正确的例子": EXAMPLE, "怎么办": "把参数名改对重调（比如增长率是 growth_pct，单位是 %；折现率是 discount_pct）。不要换个名字猜，也不要自己现算。"}
    key = _find(p.get("tool") or p.get("method"))
    if not key:
        return {"error": "估值脚本里没有「%s」" % (p.get("tool") or ""), "能算的": [{"代号": k, "名字": ZH[k]} for k in FN],
                "怎么办": "tool 传 ratios（估值指标）、multiples（倍数法）、sotp（分拆 / 分部）、dcf（现金流折现）之一重调。"}
    price = _num(p, "price"); date = None; psrc = None
    if data:
        try:
            d = K._as_data(data)
            mk = (d or {}).get("market") or {}
            if mk.get("bars"):
                daily, _ = K.adjust_for_splits(mk["bars"], mk.get("actions"))
                if p.get("as_of"):
                    daily = [b for b in daily if b["date"][:10] <= str(p["as_of"])[:10]]
                if daily:
                    date = daily[-1]["date"][:10]
                    if price is None:
                        price = daily[-1]["close"]; psrc = "日线最后一根（%s）的收盘价" % date
        except Exception:
            pass
    if date is None and p.get("as_of"):
        date = str(p["as_of"])[:10]
    if price is not None and psrc is None:
        psrc = "你给的现价"
    f = Fin(p, price, date)
    out, text, miss = FN[key](f)
    if f.bad_unit:
        text += "注意：" + "；".join(f.bad_unit) + "，这里按美元、股算的，单位不对的话结果差几个数量级。"
    use = {"ratios": ("fcf", "eps", "net_income"), "dcf": (), "multiples": (str(p.get("metric") or "").lower(),), "sotp": ()}[key]
    nts = [v for k, v in f.notes.items() if k in use]
    if nts:
        text += "（" + "；".join(nts) + "。）"
    if out is None:
        return {"error": "%s算不了" % ZH[key], "工具": ZH[key], "原因": text, "缺的数": miss, "怎么办": "把缺的数补上重调；拿不到就照实告诉用户缺什么，不要自己编一个数。"}
    if price is not None:
        out["现价"] = r2(price); out["现价从哪来"] = psrc
    if date:
        out["日期"] = date
    text += KOUJING[key] + TAG
    en = _english(key, out, f) + " " + TAG_EN
    return {"工具": ZH[key], "算出来的": out, "中文": text, "English": en}


def _english(key, out, f):
    if key == "ratios":
        parts = ["%s %s" % (k, v) for k, v in out.items() if k in ("市盈率", "市销率", "市净率", "PEG")]
        m = {"市盈率": "P/E", "市销率": "P/S", "市净率": "P/B", "PEG": "PEG"}
        return "Valuation ratios: " + ", ".join("%s %s" % (m[k], out[k]) for k in ("市盈率", "市销率", "市净率", "PEG") if k in out) + "."
    if key == "multiples":
        rows = out["三档"]
        return "Multiples: %s x %s / %s / %s gives %s per share (low / mid / high: %s / %s / %s)." % (out["用的数"], rows[0]["倍数"], rows[1]["倍数"], rows[2]["倍数"], rows[1]["每股"], rows[0]["每股"], rows[1]["每股"], rows[2]["每股"])
    if key == "sotp":
        return "Sum of the parts: equity value %s (low %s, high %s); per share %s." % tuple([out["加总后的股东价值（低 / 中 / 高）"][1], out["加总后的股东价值（低 / 中 / 高）"][0], out["加总后的股东价值（低 / 中 / 高）"][2], out["每股（低 / 中 / 高）"][1]])
    k = [x for x in out if x.startswith("基准值")][0]; k2 = [x for x in out if x.startswith("区间（")][0]
    return "DCF: base value %s (range %s to %s) at %s%% growth for 5 years, %s%% discount rate, %s%% terminal growth. A range from these assumptions, not a price target." % (
        out[k], out[k2][0], out[k2][1], out["前 5 年增长率（%）"], out["折现率（%）"], out["永续增长率（%）"])


def main(data=None, params=None):
    try:
        return _main(data, params)
    except Exception as e:
        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就照实告诉用户这次没算出来，不要自己现算。"}


if __name__ == "__main__":
    print(json.dumps(main(json.load(sys.stdin) if not sys.stdin.isatty() else None, json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}), ensure_ascii=False, indent=1))
