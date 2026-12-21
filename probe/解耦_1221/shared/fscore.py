# -*- coding: utf-8 -*-
"""皮奥特罗斯基九项体检：写死的计算器。模型只把两年年报的数传进来，九项怎么判由这里定，同一份数据每次结果一样。

用法：main(data, params)
  params：
    ticker      代码（只用来写在结果里）
    unit        金额单位：美元（默认）/ 千美元 / 百万美元 / 亿美元（只影响显示，不影响判定）
    years       推荐：取到的所有年报，一串 [{"fiscal_year": 2025, 字段...}, ...]。脚本固定挑「最近一个完整财年」对「上一个财年」，模型不用自己挑。
    y0 / y1     旧写法也认：最新一年 / 上一年
    financial   true = 银行、保险、地产信托这类不报毛利的公司（⑥⑧ 写没取到并带原因）
    only_score  true = 用户说「只要一个数 / 只给分数」（中文开头会先说不能只给一个数）
  每年的字段（缺哪个就不传，不要填 0）：
    net_income 净利润 · operating_cf 经营现金流 · total_assets 总资产 · long_term_debt 长期负债
    current_assets 流动资产 · current_liabilities 流动负债 · shares 年末总股数（流通股）
    revenue 营收 · gross_profit 毛利（没有就传 cost_of_revenue 营业成本，脚本用 营收 − 营业成本）
口径（写死，每次写在结果里）：
  ① 总资产回报率 = 净利润 ÷ 年末总资产，> 0 算过
  ② 经营现金流 > 0 算过
  ③ 总资产回报率比上一年高算过
  ④ 经营现金流 > 净利润算过
  ⑤ 长期负债 ÷ 年末总资产比上一年低算过（两年都没有长期负债算过）
  ⑥ 流动比率（流动资产 ÷ 流动负债）比上一年高算过
  ⑦ 年末总股数不比上一年多算过（多不到 0.5% 当作没增发，回购、期权零头不算）
  ⑧ 毛利率比上一年高算过
  ⑨ 资产周转率（营收 ÷ 年末总资产）比上一年高算过
  用年末总资产，不用年初或平均——原著用年初；我们统一用年末，免得多取一年的数。
"""
import json

def _n(d, k):
    v = (d or {}).get(k)
    try:
        v = float(v)
        return v if v == v else None
    except (TypeError, ValueError):
        return None

def _gp(d):
    g = _n(d, "gross_profit")
    if g is None and _n(d, "revenue") is not None and _n(d, "cost_of_revenue") is not None:
        g = _n(d, "revenue") - _n(d, "cost_of_revenue")
    return g

def _div(a, b):
    return None if (a is None or b is None or b == 0) else a / b

def _f(x, pct=False):
    if x is None: return "—"
    return ("%.2f%%" % (x * 100)) if pct else ("{:,.2f}".format(x))

def main(data=None, params=None):
    try:
        return _main(params or {})
    except Exception as e:
        return {"error": "脚本没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就照实说这次没算出来，不要自己判。"}

def _main(p):
    yrs = p.get("years")
    if isinstance(yrs, str): yrs = json.loads(yrs)
    if yrs:
        yrs = [y for y in yrs if isinstance(y, dict) and y.get("fiscal_year") is not None]
        yrs = sorted(yrs, key=lambda y: int(str(y["fiscal_year"])[:4]), reverse=True)
        if len(yrs) < 2:
            return {"中文": "九项体检要两个完整财年的年报，这次只取到 %d 年，判不了。" % len(yrs), "English": "Need two fiscal years.", "算出来的": None}
        y0, y1 = yrs[0], yrs[1]
    else:
        y0, y1 = p.get("y0") or {}, p.get("y1") or {}
        if isinstance(y0, str): y0 = json.loads(y0)
        if isinstance(y1, str): y1 = json.loads(y1)
    fy0, fy1 = y0.get("fiscal_year", "最新一年"), y1.get("fiscal_year", "上一年")
    fin = str(p.get("financial", "")).lower() in ("1", "true", "yes", "是")
    items = []  # (编号, 名称, 结果 过/没过/没取到/不适用, 说明)
    def add(no, name, ok, say, why_missing=None):
        if ok is None:
            items.append((no, name, "不适用" if why_missing == "不适用" else "没取到", why_missing if why_missing and why_missing != "不适用" else say))
        else:
            items.append((no, name, "过" if ok else "没过", say))
    ni0, ni1 = _n(y0, "net_income"), _n(y1, "net_income"); ta0, ta1 = _n(y0, "total_assets"), _n(y1, "total_assets")
    cf0 = _n(y0, "operating_cf")
    roa0, roa1 = _div(ni0, ta0), _div(ni1, ta1)
    add("①", "总资产回报率为正", None if roa0 is None else roa0 > 0, "%s 年 %s" % (fy0, _f(roa0, True)), None if roa0 is not None else "缺 %s 年的净利润或总资产" % fy0)
    add("②", "经营现金流为正", None if cf0 is None else cf0 > 0, "%s 年 %s" % (fy0, _f(cf0)), None if cf0 is not None else "缺 %s 年的经营现金流" % fy0)
    add("③", "总资产回报率比上一年高", None if (roa0 is None or roa1 is None) else roa0 > roa1, "%s → %s" % (_f(roa1, True), _f(roa0, True)), None if (roa0 is not None and roa1 is not None) else "缺两年中某一年的净利润或总资产")
    add("④", "经营现金流比净利润多", None if (cf0 is None or ni0 is None) else cf0 > ni0, "经营现金流 %s，净利润 %s" % (_f(cf0), _f(ni0)), None if (cf0 is not None and ni0 is not None) else "缺 %s 年的经营现金流或净利润" % fy0)
    ld0, ld1 = _n(y0, "long_term_debt"), _n(y1, "long_term_debt"); lv0, lv1 = _div(ld0, ta0), _div(ld1, ta1)
    if lv0 is not None and lv1 is not None:
        ok = (lv0 < lv1) or (ld0 == 0 and ld1 == 0)
        add("⑤", "长期负债占总资产比上一年低", ok, "%s → %s" % (_f(lv1, True), _f(lv0, True)))
    else:
        add("⑤", "长期负债占总资产比上一年低", None, "", "缺两年中某一年的长期负债或总资产")
    cr0, cr1 = _div(_n(y0, "current_assets"), _n(y0, "current_liabilities")), _div(_n(y1, "current_assets"), _n(y1, "current_liabilities"))
    add("⑥", "流动比率比上一年高", None if (cr0 is None or cr1 is None) else cr0 > cr1, "%s → %s" % (_f(cr1), _f(cr0)), None if (cr0 is not None and cr1 is not None) else ("银行、保险这类不分流动和非流动" if fin else "缺两年中某一年的流动资产或流动负债"))
    s0, s1 = _n(y0, "shares"), _n(y1, "shares")
    add("⑦", "这一年没有增发新股", None if (s0 is None or s1 is None or s1 == 0) else (s0 / s1 - 1) < 0.005, "总股数 %s → %s" % (_f(s1), _f(s0)), None if (s0 is not None and s1 is not None) else "缺两年中某一年的总股数")
    if fin:
        add("⑧", "毛利率比上一年高", None, "", "不适用")
        items[-1] = ("⑧", "毛利率比上一年高", "没取到", "这类公司按规定不报毛利")
    else:
        gm0, gm1 = _div(_gp(y0), _n(y0, "revenue")), _div(_gp(y1), _n(y1, "revenue"))
        add("⑧", "毛利率比上一年高", None if (gm0 is None or gm1 is None) else gm0 > gm1, "%s → %s" % (_f(gm1, True), _f(gm0, True)), None if (gm0 is not None and gm1 is not None) else "缺两年中某一年的毛利（或营收、营业成本）")
    at0, at1 = _div(_n(y0, "revenue"), ta0), _div(_n(y1, "revenue"), ta1)
    add("⑨", "资产周转率比上一年高", None if (at0 is None or at1 is None) else at0 > at1, "%s → %s" % ("—" if at1 is None else "%.4f" % at1, "—" if at0 is None else "%.4f" % at0), None if (at0 is not None and at1 is not None) else "缺两年中某一年的营收或总资产")
    got = [x for x in items if x[2] in ("过", "没过")]; passed = sum(1 for x in items if x[2] == "过"); miss = [x for x in items if x[2] == "没取到"]
    lines = ["| 项 | 查什么 | 结果 | 数（%s → %s） |" % (fy1, fy0), "|---|---|---|---|"] + ["| %s | %s | %s | %s |" % (no, nm, r, say) for no, nm, r, say in items]
    name = p.get("ticker") or "这家公司"
    if not miss:
        head = "%s 九项体检（%s 年报对 %s 年报）：九项都取到了，过了 %d 项，总分 %d/9。" % (name, fy0, fy1, passed, passed)
        total = "%d/9" % passed
    else:
        head = "%s 九项体检（%s 年报对 %s 年报）：取到 %d 项，其中过了 %d 项；有 %d 项没取到，完整总分在 %d 到 %d 之间。" % (name, fy0, fy1, len(got), passed, len(miss), passed, passed + len(miss))
        total = "%d~%d/9" % (passed, passed + len(miss))
    if str(p.get("only_score", "")).lower() in ("1", "true", "yes", "是"):
        head = "不能只给一个数：九项里有的过、有的没过，光看总分会看漏。" + head
    if fin:
        head += "这是银行、保险或地产信托类公司：⑥ 这类不分流动和非流动、⑧ 按规定不报毛利，所以这两项照规矩算没取到；② ④ 经营现金流对银行意义也有限（放贷、吸储都记在里面），看的时候打个折。"
    head = "用的是 %s 财年年报对 %s 财年年报（最近一个完整财年对上一个）。" % (fy0, fy1) + head
    zh = head + "\n\n" + "\n".join(lines) + "\n口径：总资产都用年末数；⑦ 总股数多不到 0.5% 当作没增发。同一份数据每次判出来一样。"
    return {"算出来的": {"总分": total, "九项": [{"项": no, "名称": nm, "结果": r, "数": say} for no, nm, r, say in items]}, "中文": zh,
            "English": "Piotroski F-Score %s (FY%s vs FY%s): %d of %d available items passed%s." % (name, fy0, fy1, passed, len(got), "" if not miss else ", %d missing" % len(miss))}
