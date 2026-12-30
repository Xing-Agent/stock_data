# -*- coding: utf-8 -*-
"""把 probe/卡瘦身_1218 的 xt-* 卡合成新版 10 张（技术 1428 回复的架构），输出到 probe/解耦_1221/skills/。
每张新卡：新 frontmatter + 头部说明 + 主卡正文；并进来的卡正文放 references/<名>.md；脚本从共享源码复制。"""
import os, re, shutil, sys
SRC = "probe/卡瘦身_1218"
OUT = "probe/解耦_1221/skills"
SH = "probe/解耦_1221/shared"

NEW = {
 "xing-technical-analysis": dict(main="xt-ta-master",
    refs={"quote":"xt-quote","market-stage":"xt-technical-analyst","weinstein":"xt-master-weinstein-stage-analysis",
          "wyckoff":"xt-master-wyckoff-price-volume","zweig":"xt-master-zweig-market-breadth"},
    scripts=["key_levels.py","fin_run.py","multi_levels.py","tool_calc.py","calc_personal.py","stage.py","valuation_run.py"],
    desc="一只美股、ETF 或 BTC、ETH 现在能不能做、在哪做：能不能买、值多少钱贵不贵（第一次问估值也用这张）、能不能空、在哪进、止损放哪、目标在哪、到了平不平、拿着的这只割不割、睡前怎么挂单、两只谁走势强、看 K 线截图、大盘和板块在什么阶段、是不是见顶见底、现在该留多少现金、大环境下仓位该多大、降息以后大盘怎么走、像不像 2000 年。用户说「能买吗」「在哪进」「止损」「支撑压力」「抄底」「破位」「突破」，或英文 can I buy / entry / stop loss / support / resistance / chart 时使用。只问现价、问历史回测、问整个持仓怎么分配时不用（整个持仓用 xing-portfolio-risk）。"),
 "xing-backtesting": dict(main="xt-strategy-catalog", refs={"user-rules":"xt-skill-builder"},
    scripts=["backtest.py","combo.py"],
    desc="用户用自己的话说想怎么做股票（「想做震荡」「想抓突破」「想抄底」「高抛低吸」「跟着趋势走」「老拿不住」「一赚就卖、亏了死扛」「总是赚小钱亏大钱」「财报前埋伏一把」「公司被收购赚差价」「懒人怎么投」「每月定投能有多少」「又便宜又在涨的」「好公司但想躲大跌」「我就爱买便宜货」「没空看盘」），就替他对上一套做法；也拿过去的数据试一条交易规则或一种有名的打法（海龟、温斯坦、欧奈尔、跌 X% 就买、金叉死叉、均线、连跌几天就买等），报笔数、胜率、最大回撤和与随机进出比的结果；也讲各种打法是谁的、怎么做、什么时候不灵；还按这个人的情况替他选打法（「哪种打法适合我」「受不了连着亏」「没空盯盘怎么做」「我性子急适合长线吗」）。用户说「你们有哪些策略」「过去十年这样做结果怎样」「回测」「这个办法管不管用」，或英文 backtest / historically / does this strategy work 时使用。问现在能不能买不用。"),
 "xing-fundamental-analysis": dict(main="xt-fundamental-analyst",
    refs={"preferences-and-thesis":"xt-fa-master","growth-quality":"xt-master-growth-quality","piotroski":"xt-master-piotroski-f-score",
          "supply-chain":"xt-master-supply-chain-transmission"},
    scripts=["fscore.py","fin_run.py","key_levels.py"],
    desc="研究一家公司（「英特尔怎么样」，财务、市盈率、走势、支撑压力一次程序取齐），或几家公司并排比：靠什么赚钱、护城河、营收利润增速、利润率和现金流、财务安不安全（九项体检）、A 和 B 谁财务更健康、拿着的理由还在不在、上下游供应链影响。用户说「基本面怎么样」「这家公司怎么样」「A 和 B 哪个好」「财务健康吗」，或英文 fundamentals / compare / moat 时使用。批量选股用 xing-stock-screening，算值多少钱用 xing-valuation，单读最新一季财报用 xing-earnings-analysis。"),
 "xing-stock-screening": dict(main="xt-screener", refs={"preferences":"xt-fa-master"},
    scripts=["multi_levels.py","breakout_scan.py","basket.py"],
    desc="按条件或一句话偏好批量找股票，给 3~5 只的名单：「便宜又在增长的」「市盈率低于 20、营收增长 30% 以上」「能长拿五年的好公司」「跌了很多但还在赚钱的」「小盘股」「高分红」「3 美元以下的」「半导体里便宜的」「照我的突破技能挑几只」。用户说「给我几只」「帮我找」「筛一下」，或英文 screen / find stocks / give me some 时使用。只研究一家公司时不用。"),
 "xing-valuation": dict(main="xt-master-damodaran-valuation", refs={"implied-expectations":"xt-master-mauboussin-implied-expectations"},
    scripts=["calc_valuation.py","valuation_run.py","fin_run.py","key_levels.py"],
    desc="估值的细账：坏 / 中 / 好三种情况、用了什么假设、现价押了多高的增长、折现率怎么来、和同行比贵不贵。用户追问「三种情况」「假设是什么」「怎么算的」，或直接要 DCF、现金流折现、intrinsic value 时使用。第一次问「值多少钱」「贵不贵」「现在该不该买」用 xing-technical-analysis；要成文报告用 equity-research。"),
 "xing-earnings-analysis": dict(main="xt-master-earnings-quick-read",
    refs={"terms":"xt-master-financial-translation","red-flags":"xt-master-schilit-financial-red-flags","short-forensics":"xt-master-chanos-short-forensics"},
    scripts=["fin_run.py"],
    desc="读一家公司的财报：最新一季好不好、超没超市场预期、下季指引上调还是下调、财报后股价怎么反应、财报前要注意什么；财报术语白话解释；财务造假和会计红旗排查。用户说「财报怎么样」「超预期了吗」「指引」「财报前注意什么」，或英文 earnings / quarter / beat / guidance 时使用。要成文的财报复盘报告用 equity-research。"),
 "xing-investment-frameworks": dict(main=None,
    refs={"buffett-munger":"xt-master-buffett-munger-business-quality","akre":"xt-master-akre-capital-allocation",
          "peter-lynch":"xt-master-lynch-cognitive-gap-flywheel","philip-fisher":"xt-master-fisher-scuttlebutt","klarman":"xt-klarman",
          "howard-marks":"xt-howard-marks","soros":"xt-master-soros-reflexivity","dalio":"xt-master-dalio-macro-machine",
          "kenneth-fisher":"xt-master-kenneth-fisher-style-rotation","greenblatt":"xt-master-greenblatt-special-situations"},
    scripts=["spinoff.py","calc_valuation.py"],
    desc="大环境对股票是好是坏：降息加息、通胀、美元、经济会不会衰退；也用某位投资大师的方法看一家公司或市场：巴菲特和芒格、阿克雷、彼得·林奇、菲利普·费雪、克拉曼、霍华德·马克斯、索罗斯、达利欧、肯尼斯·费雪、格林布拉特（分拆等特殊情况）。用户点名某位大师或某种框架（「巴菲特会买吗」「用达利欧的方法看现在」），或问宏观（「降息对英伟达是好是坏」「会不会衰退」「现在该留多少现金」）时使用；别的没点名大师的不用。"),
 "equity-research": dict(main="xt-equity-research", refs={}, scripts=["calc_valuation.py","valuation_run.py"],
    desc="写一份成文的美股研究报告：一页版公司深度、财报复盘、事件影响，带估值和风险。用户明确要「研报」「报告」「写一份」「research report」，或说「深度研究一下」「做个深度分析」「存到我的研报」时使用；随口问一句公司怎么样、财报好不好、值多少钱不用（分别用 xing-fundamental-analysis、xing-earnings-analysis、xing-valuation）。"),
 "xing-portfolio-risk": dict(main="xt-risk-dashboard", refs={}, scripts=["multi_levels.py"],
    desc="看整个持仓：仓位是不是太集中、每只留多少减多少、现金放多少、全部跌到退出线最多亏多少、要不要放点比特币、一家公司最大的风险是什么。用户报了好几只持仓或说「我的仓位」「整个组合」「怎么配」「帮我配一个组合」「每只放多少」，或问生意、公司、开店、进货的周转钱能不能买股票，或英文 my portfolio / allocation / position sizing 时使用。只问一只票在哪买卖用 xing-technical-analysis。"),
 "xing-trading-review": dict(main="xt-review", refs={"discipline":"xt-discipline-coach"}, scripts=[],
    desc="交易前后的纪律和复盘：下单前过一遍计划、写好什么时候认错和卖、复盘上一笔哪里做得好不好、有没有照计划做、当初买的理由还在不在。「一赚就卖、一亏就扛」怎么改，用 xing-backtesting。用户说「复盘」「帮我检查计划」「我又追高了」，或英文 review my trade / trading journal 时使用。"),
}
DISPLAY = {  # 用户端展示名称和简介（平台 12-22 新增字段；不影响模型挑卡）
 "xing-technical-analysis": ("技术分析", "看走势和关键价位，给带条件的进场、止损和目标"),
 "xing-backtesting": ("策略回测", "拿过去的数据试一条规则或一种有名的打法"),
 "xing-fundamental-analysis": ("基本面分析", "公司靠什么赚钱、财务质量、和同行比"),
 "xing-stock-screening": ("选股", "用一句话或几个条件找股票"),
 "xing-valuation": ("估值", "这家公司值多少、贵不贵、现价押了多高的增长"),
 "xing-earnings-analysis": ("财报解读", "这季财报好不好、指引变了什么"),
 "xing-investment-frameworks": ("投资大师方法", "巴菲特、林奇、达利欧等大师怎么看"),
 "equity-research": ("研究报告", "一页看懂一家公司或一季财报"),
 "xing-portfolio-risk": ("组合与风控", "整个持仓怎么调、每只留多少、最多亏多少"),
 "xing-trading-review": ("交易复盘", "下单前过一遍计划，事后复盘做得好不好"),
}
NAME = {}
for n, c in NEW.items():
    if c["main"]: NAME[c["main"]] = n
    for r, x in c["refs"].items(): NAME[x] = "%s（参考 references/%s.md）" % (n, r)
DROP = {"xt-main": "平台默认助手补充提示词", "xt-gemini-fallback": "平台联网搜索", "xt-plain-language": "平台大白话模式",
        "xt-agent-builder": "平台建专家", "xt-condition-engine": "平台观察点", "xt-implied-expectations-valuation": "停用",
        "xt-master-feynman-plain-language": "停用", "xt-master-mentor": "停用"}

def fix(t):
    t = re.sub(r"（瘦版[^）]*）", "", t)
    t = re.sub(r"skills/(xt-[a-z0-9-]+)/scripts/", lambda m: "skills/%s/scripts/" % (NAME.get(m.group(1), "").split("（")[0] or m.group(1)), t)
    def rep(m):
        k = m.group(0)
        if k in NAME: return NAME[k]
        if k in DROP: return DROP[k]
        return k
    t = re.sub(r"xt-[a-z0-9-]+", rep, t)
    return t

def body(card):
    s = open(os.path.join(SRC, card, "SKILL.md"), encoding="utf-8").read()
    m = re.match(r"---\n.*?\n---\n", s, re.S)
    return s[m.end():] if m else s

def copy_refs(card, dst):
    rd = os.path.join(SRC, card, "references")
    if not os.path.isdir(rd): return
    for root, _, files in os.walk(rd):
        for f in files:
            if f.endswith("_full.md") or "/shared" in root.replace("\\", "/"): continue
            p = os.path.join(root, f); rel = os.path.relpath(p, rd)
            q = os.path.join(dst, "references", rel)
            if os.path.exists(q): q = os.path.join(dst, "references", card.replace("xt-", "") + "__" + rel.replace("/", "__"))
            os.makedirs(os.path.dirname(q), exist_ok=True)
            if f.endswith(".md"): open(q, "w", encoding="utf-8").write(fix(open(p, encoding="utf-8").read()))
            else: shutil.copy(p, q)
    td = os.path.join(SRC, card, "templates")
    if os.path.isdir(td): shutil.copytree(td, os.path.join(dst, "templates"), dirs_exist_ok=True)

# 平台靠这几行认出「这是研报卡」，写完才有「保存草稿」、才能进「我的研报」（12-24 Lin 实测存不进去，解耦时漏带了）
REPORT_META = """analysis_modes:
  - research
workflow:
  protocol: research-report/v1
  artifact: research_report
capabilities:
  - financial-history
  - issuer-disclosure
  - market-data
  - news-events
  - consensus-estimates
  - company-segments
  - valuation-metrics
  - industry-macro
  - deterministic-calculation
reports:
  policy: SKILL.md
  templates:
    - templates/REPORT_CONTRACTS.md
"""
if os.path.exists(OUT): shutil.rmtree(OUT)
for n, c in NEW.items():
    d = os.path.join(OUT, n); os.makedirs(os.path.join(d, "references"), exist_ok=True)
    dn, dd = DISPLAY.get(n, ("", ""))
    head = "---\nname: %s\ndescription: %s\n" % (n, c["desc"]) + (("display_name: %s\ndisplay_description: %s\n" % (dn, dd)) if dn else "") + (REPORT_META if n == "equity-research" else "") + "---\n\n"
    reflist = ""
    if c["refs"]:
        reflist = "\n\n## 按需读的参考文件（只在用到时读，读一份）\n\n" + "\n".join("- `references/%s.md`：%s" % (r, re.sub(r"（.*", "", fix(open(os.path.join(SRC, x, "SKILL.md"), encoding="utf-8").read().split("description:")[1].split("\n")[0].strip()))[:80]) for r, x in c["refs"].items()) + "\n"
    if c["main"]:
        main = fix(body(c["main"]))
        copy_refs(c["main"], d)
    else:
        main = None
    for r, x in c["refs"].items():
        open(os.path.join(d, "references", r + ".md"), "w", encoding="utf-8").write("# " + r + "\n\n" + fix(body(x)))
        copy_refs(x, d)
    if main is None:
        main = open("probe/解耦_1221/工具/frameworks_body.md", encoding="utf-8").read()
    open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8").write(head + main.rstrip("\n") + reflist)
    if c["scripts"]:
        for fp in [os.path.join(rt, x) for rt, _, fs in os.walk(d) for x in fs if x.endswith(".md")]:
            t = open(fp, encoding="utf-8").read()
            t2 = re.sub(r"skills/[A-Za-z0-9_.-]+/scripts/(" + "|".join(re.escape(x) for x in c["scripts"]) + ")", lambda m: "skills/%s/scripts/%s" % (n, m.group(1)), t)
            if t2 != t: open(fp, "w", encoding="utf-8").write(t2)
        os.makedirs(os.path.join(d, "scripts"), exist_ok=True)
        for s in c["scripts"]:
            shutil.copy(os.path.join(SH, s), os.path.join(d, "scripts", s))
os.makedirs(os.path.join(OUT, "equity-research", "templates"), exist_ok=True)
shutil.copy("probe/解耦_1221/工具/研报模板/REPORT_CONTRACTS.md", os.path.join(OUT, "equity-research", "templates", "REPORT_CONTRACTS.md"))
# 持仓风险卡：补「整个仓位怎么调」那段（从技术面卡原样抄出模板）
ta = open(os.path.join(SRC, "xt-ta-master", "SKILL.md"), encoding="utf-8").read()
i = ta.index("**两只以上一起（比强弱、整个仓位怎么调）")
j = ta.index("\n## ", i)
blk = fix(ta[i:j]).replace("skills/xing-technical-analysis/scripts/multi_levels.py", "skills/xing-portfolio-risk/scripts/multi_levels.py")
rows = [l for l in ta.split("\n") if l.startswith("| 整个仓位怎么调") or l.startswith("| A 和 B 哪个强")]
p = os.path.join(OUT, "xing-portfolio-risk", "SKILL.md")
t = open(p, encoding="utf-8").read().rstrip("\n")
sec = "## 零、手里有好几只、问「合理吗」「怎么调」「太集中吗」：先看这里\n\n🔴 **加载完这张卡，下一步就跑下面这一次程序，照它的「回答就照这个写」整份抄。** 只说占几成、只说总金额也能跑：`{\"hold\":\"NVDA 40%,TSLA 30%\",\"account_value\":100000,\"lang\":\"zh\"}`。不自己定上限、不自己算，不说「20% 不一定适合你」「这不是买卖决定」。\n\n" + blk.strip() + "\n\n| 用户在问 | 回答里必须有 |\n|---|---|\n" + "\n".join(fix(r) for r in rows) + "\n"
k = t.index("## 一、数从哪来")
t = t[:k] + sec.rstrip("\n") + "\n\n" + t[k:]
open(p, "w", encoding="utf-8").write(t)
# 估值卡：去掉旧版「定位」「接入附注」里和新架构冲突的几句
p = os.path.join(OUT, "xing-valuation", "SKILL.md"); t = open(p, encoding="utf-8").read()
t = re.sub(r"用户明确询问达摩达兰估值.*?\n", "用户问一家公司值多少、贵不贵、安全边际在哪、现价隐含多高的增长，或点名现金流折现、达摩达兰时使用。\n", t, count=1)
t = "\n".join(l for l in t.split("\n") if "XING 接入附注" not in l and "优先遵守老板" not in l)
open(p, "w", encoding="utf-8").write(t)
# V0.30.29 瘦身：不再塞老边界文件；正文够不着的参考文件一律不装（老规矩里写着「不许给仓位、止损」，和现在的要求相反）
for n in NEW:
    root = os.path.join(OUT, n); md = {}
    for r_, _, fs in os.walk(root):
        for f_ in fs:
            if f_.endswith(".md"):
                pp = os.path.join(r_, f_); tt = open(pp, encoding="utf-8").read()
                t2 = "\n".join(l for l in tt.split("\n") if "references/shared/" not in l and not re.search(r"references/[A-Za-z0-9_-]+_full\.md", l))
                if t2 != tt: open(pp, "w", encoding="utf-8").write(t2)
                md[os.path.relpath(pp, root)] = t2
    keep, todo = {"SKILL.md"}, ["SKILL.md"]
    while todo:
        cur = todo.pop(); tt = md[cur]
        for k in md:
            if k in keep: continue
            b_, d_ = os.path.basename(k), os.path.dirname(k)
            if b_ in tt or k in tt or (d_.endswith(("entries", "steps", "v13_overrides")) and (d_ + "/") in tt): keep.add(k); todo.append(k)
    drop = sorted(set(md) - keep)
    for k in drop: os.remove(os.path.join(root, k))
    for r_, _, _ in list(os.walk(root, topdown=False)):
        if not os.listdir(r_): os.rmdir(r_)
    print("瘦身", n, "留", len(keep), "去", len(drop), [x for x in drop if "entries" not in x][:40])
print("ok", len(NEW))
