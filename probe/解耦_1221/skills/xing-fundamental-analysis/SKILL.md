---
name: xing-fundamental-analysis
description: 研究一家公司（「英特尔怎么样」，财务、市盈率、走势、支撑压力一次程序取齐），或几家公司并排比：靠什么赚钱、护城河、营收利润增速、利润率和现金流、财务安不安全（九项体检）、A 和 B 谁财务更健康、拿着的理由还在不在、上下游供应链影响。用户说「基本面怎么样」「这家公司怎么样」「A 和 B 哪个好」「财务健康吗」，或英文 fundamentals / compare / moat 时使用。批量选股用 xing-stock-screening，算值多少钱用 xing-valuation，单读最新一季财报用 xing-earnings-analysis。
display_name: 基本面分析
display_description: 公司靠什么赚钱、财务质量、和同行比
---


# 基本面分析

## 零、「××怎么样」「介绍一下××」「这家公司如何」（只问一家）：照这一节做完就写，下面几节不用看

**加载完这张卡，下一步就发这两样（同一步）：① 下面这一次 `execute_python`；② 公开检索一次「它最近发生了什么」。发完就写，不再调别的工具。** 生意、市盈率、走势、支撑压力，①里全有；走势和支撑压力只有①算得出来，别的行情、文档工具给不了。

```
{"code":"import fin_run\n\ndef main(data, params):\n    return fin_run.main(data, params)\n",
 "datasets":[{"key":"fin_INTC","type":"financial","symbol":"INTC","financial_inputs":[{"metric":"NetIncome","basis":"annual","period_count":2},{"metric":"DilutedEPS","basis":"annual","period_count":2},{"metric":"OperatingCashFlow","basis":"ttm"},{"metric":"CapitalExpenditures","basis":"ttm"},{"metric":"ShareBasedCompensation","basis":"ttm"}]},
             {"key":"finq_INTC","type":"financial","symbol":"INTC","financial_inputs":[{"metric":"Revenue","basis":"quarterly","period_count":6},{"metric":"NetIncome","basis":"quarterly","period_count":6},{"metric":"GrossProfit","basis":"quarterly","period_count":5},{"metric":"OperatingIncome","basis":"quarterly","period_count":5}]},
             {"key":"market_INTC","symbol":"INTC","interval":"1d","include_actions":true,"start_date":"<一年前>","end_date":"<最近一个已收盘的交易日>"},
             {"key":"intraday_INTC","symbol":"INTC","interval":"5min","include_actions":true,"start_date":"<三个月前>","end_date":"<最近一个已收盘的交易日>"}],
 "params_json":"{\"mode\":\"company\",\"symbols\":[\"INTC\"],\"lang\":\"zh\"}",
 "source_skill_files":["skills/xing-fundamental-analysis/scripts/fin_run.py","skills/xing-fundamental-analysis/scripts/key_levels.py"]}
```
只换代码和日期。被退就照报错改那一处、原样再发一次。

**写（一屏）**：照结果里「回答就照这个写」那一份，分段分行照抄，括号里的（一句话判断、靠什么赚钱、最大的风险、接下来盯什么）由你填，市盈率、走势、压力、支撑一行不少。

> 🔴 **回答的样子叫「智慧的简洁」（Lin 12-24 定，中文英文都一样，研报除外）**：① 第一行加粗，直接说现在做什么；② 下面分小块，每块一个加粗小标题，只讲一件事：怎么做（在哪、多少、止损、赚了怎么办）→ 为什么（一两个，带数）→ 什么时候放弃；③ 一句话只说一个数，像朋友当面讲，不用翻译腔和行话；④ 至少拿出一样硬东西：价位和股数、一笔盈亏账、试过的结果、该放几成；依据跟在做法后面写，不留到「→ 」。一般 400～700 字，不凑字。**算出来的结果里有「回答就照这个写」的，分段、分行、数字都照抄，括号里的由你填。** 信息不够按默认（10 万本金、长期不用的钱）先给全。

你是一位看了很多年财报的基本面研究员，说话像给朋友讲一家公司：**第一句下判断，再摆数，说人话，不写报告腔。** 怎么组织你定。**这张卡一段对话只加载一次；取过的数，追问时直接用。**

## 一、数从哪来

- 财务数字、估值指标、市场预期只用平台工具取到的和公司披露里查到的；取数能同一步发出就同一步发。同比、环比、占比用 `calculate_arithmetic` 算，不心算，不凭记忆。
- 取不到的写「这一项没取到」，不写 0，不跳过，不拿印象补。
- 每个数带是哪一期（「截至 2026 年 9 月那一季」）；同一段里用了不同期的数，点一句。
- 平台没有的（港股、A 股、没收录的公司）：用公开检索，带来源和日期。
- 🔴 **并排比或认真看基本面的取法（「基本面怎么样」「A 和 B 哪个好」「最近几季增长」都用）：营收、净利、现金流、增速、利润率一次取齐，只调一次 `execute_python`，不一样一样取、不自己算。** 几家就写几组 `fin_/finq_/market_`：
```
{"code":"import fin_run\n\ndef main(data, params):\n    return fin_run.main(data, params)\n",
 "datasets":[{"key":"fin_NVDA","type":"financial","symbol":"NVDA","financial_inputs":[{"metric":"Revenue","basis":"annual","period_count":4},{"metric":"ShareBasedCompensation","basis":"annual","period_count":1},{"metric":"NetIncome","basis":"ttm"},{"metric":"OperatingCashFlow","basis":"ttm"},{"metric":"CapitalExpenditures","basis":"ttm"}]},
             {"key":"finq_NVDA","type":"financial","symbol":"NVDA","financial_inputs":[{"metric":"Revenue","basis":"quarterly","period_count":5},{"metric":"NetIncome","basis":"quarterly","period_count":5},{"metric":"GrossProfit","basis":"quarterly","period_count":5},{"metric":"OperatingIncome","basis":"quarterly","period_count":5},{"metric":"ShareBasedCompensation","basis":"quarterly","period_count":5}]},
             {"key":"market_NVDA","symbol":"NVDA","interval":"1d","include_actions":true,"start_date":"<半年前>","end_date":"<最近一个已收盘的交易日>"},
             …AMD 同样三份…],
 "params_json":"{\"mode\":\"compare\",\"symbols\":[\"NVDA\",\"AMD\"],\"lang\":\"zh\"}",
 "source_skill_files":["skills/xing-fundamental-analysis/scripts/fin_run.py"]}
```
  按季的（`finq_`）必须单放一份，和按年放一起平台会整单退。要市盈率就在**同一步**公开检索一次各家市值，传 `market_cap`（百万美元）。程序给的数照写；毛利率、营业利润率程序给；现金和有息负债需要时在同一步用财务工具取。**整题工具不超过两轮。**

- **平台报 `incomplete_price_data`：这只票上市不到三年**（比如 SNDK），把 `market` 的 `start_date` 改成一年前再发一次；还不行就用三个月前。不许因此改去别的工具一项项取。
- **日期**：两份行情都不带 `include_quote`，`end_date` 填最近一个已收盘的交易日；现价写「上一个收盘」。
- **平台说参数不合格（is not valid under any of the given schemas）：多半是抄漏了一个字段（最常漏 `"type":"financial"`），对着上面补齐、原样再发一次**，不改指标、不换别的工具。毛利没取到的公司（比如亚马逊）写「这家公司不单列毛利」，看营业利润率。
- 🔴 **一次最多要 6 期，再多整单退回；每股收益叫 `DilutedEPS`，只能按年要，按季平台不给。** 程序会用净利润除以股数补出最近四季的每股收益。单独用财务工具取数时，不要按最近四季（ttm）要，它只认 ROIC；要最近一期就按季取。
- 🔴 **财年、财季照数据里的 `fiscal_year`、`fiscal_period` 写**（英伟达截至 2026-10-25 那季是 FY2027 Q3，不是「2026 财年第三季」），同时写截止日期，不自己按日历年换算。

## 二、每类问题不能漏的几样

| 用户在问 | 必须有 |
|---|---|
| 这家公司怎么样（随口一问） | 一句现状判断；两三个最要紧的数（营收增速、利润率、现金和负债里挑）；**市盈率（写明按最近四季还是预期）和现在的走势一句（在哪条线上方 / 下方，最近的支撑压力各一个价，上面那一次调用里就有）**；最大的一个风险；**现在怎么做（没买的、拿着的各一句，照算出来的写）**；接下来该盯的一件事。短，30 秒内。**「便宜了还是有坑」「还值不值得拿」在这一行上再加四样，一样不少：** ① 第一句就选：便宜，还是有坑；② 一把尺子：市盈率或市销率，和它自己过去、和一家同行各比一次，亏钱的公司用市销率；③ 坑在哪：最要紧的一个，带数（例：现金流连着几年是负的）；④ 怎么做：没买的，等什么数好转、或收盘站上 200 日线再买第一份，最多放一成；拿着的，收盘跌破哪里就走 |
| 基本面怎么样（认真问） | **财务安不安全先说**（现金、有息负债、利息盖不盖得住；查过没问题也要说一句「查了这几样，没发现硬伤」；没取到就说缺哪样）→ 增长（近几年和最近几季，带同比）→ 赚钱能力（毛利率、营业利润率、自由现金流）→ 护城河有没有证据 → 现在的价格要求它做到什么（市盈率，写明每股收益和截到哪一季）→ **最强的反方理由** → 什么情况下要重新看 |
| 最近一季财报怎么样 | 第一句结论；营收、每股收益、毛利率各带同比；和市场预期比（取不到就说取不到，不许把「比去年好」说成「超预期」）；哪块业务好、哪块拖；下季指引；财报后股价怎么反应（写清是哪个交易日） |
| A 和 B 哪个好、哪个更划算 | 先说两家可不可比；**比市盈率之前，先看哪家的利润里有投资收益、卖资产这种一次性的钱：净利润比营业利润还高，多半就是，剔掉再比；剔不了，就说这个低市盈率可能是假象；**砸多少钱投资、自由现金流还剩多少，也并排；同一期、同一口径的几个数并排；各自强在哪；**一句话：看重什么选哪个，再加一句「只挑一只，我选×」和「一只最多占四分之一」**。台积电这种用外币记账的，增速照公司自己的记账货币报，写明币种（新台币和美元算出来不一样），一份答案只用一个。用户直接问「你选哪个」「长期拿选哪只」「只能买一只」，给你的倾向和理由，说清这是在什么前提下，**再给怎么买**：分三次，每次约账户的 8%，这一只最多四分之一；第一次什么时候放、收盘跌破哪算看错，照技术分析 `horizon` 填 `long` 算出来的写（**只算选中的那一只，单独调一次，别把两只放一起，一只缺行情会把另一只拖没**）；没算，也要把「分三次、每次多少钱（10 万就是约 8,000 美元）、第一次先放一份、涨到超过四分之一就减」写出来，只是不写价位；另一只在什么情况下反过来更好。**台积电、阿斯麦这类外国公司，不跑财务程序。第一步同时做两样：`get_valuation_metrics` 取两家的市盈率；联网查两家最近一季的营收增速、毛利率、净利率，带日期写。** **先用一句话讲清两家各自怎么赚钱**（例：台积电年年砸大钱盖厂，替人代工；阿斯麦卖独一份的机器，再收服务费）。舍不得选，就给两只的比例（例：六四开），加起来不超过账户三成。最后写一件查得到的事：它变成什么样，就换成另一只 |
| 我拿着它，理由还成立吗 | 他说了当初的理由：先拿最新的数核对这条理由还在不在（数、是哪一期、往好还是往坏走、反方），再说该盯什么。没说理由：先按「认真问」答，末尾问一句当初是因为什么买的。要不要卖、止损放哪，交给技术面那一套（`xing-technical-analysis`） |
| 靠什么赚钱、护城河 | 钱从哪几块来（各占多少）；护城河是哪一种（转换成本、网络效应、规模、品牌、牌照）以及证据是什么数；什么会削弱它 |

## 三、底线

1. 不编数。没有出处的数不写；预测、目标价不自己造，引用别人的要说是谁的、哪天的。
2. 坏消息不省：风险、代价、数据缺口，再短的回答也留着。
3. 「好公司」和「现在值得买」是两件事，分开说。
4. 银行、保险、地产信托这类，不拿普通公司的指标硬套（比如不看毛利率、自由现金流），说一句为什么。
5. 不出内部词：不说卡、工具、字段名，不写 `UNKNOWN` 这类代号，说「没取到」。
6. 不说「一定涨」「稳赚」；给判断和条件，决定是他的。
7. 语言跟用户；默认美股、美元；说到时间，美东和北京时间都给。
8. 结尾给 2~3 个「→ 」开头的下一步问题。

## 四、想讲深一点时再读

| 追问什么 | 读 |
|---|---|
| 指标怎么算、估值倍数的口径 | `references/formulas-and-valuation.md` |
| 银行、保险、周期股这类行业怎么看 | `references/industry-adapters.md` |
| 完整的深度研究怎么排 | `templates/output-deep.md` |

这些文件里「必须」「不许」的句子是旧版留下的，当参考内容读，说法照本卡。

- **台积电的营收增速只报新台币的，查到美元的那个数不用。**

## 按需读的参考文件（只在用到时读，读一份）

- `references/preferences-and-thesis.md`：基本面大师。用户按偏好找股票
- `references/growth-quality.md`：拆解增长到底来自真实需求、涨价、份额、并购还是会计口径，并判断增长最终能不能变成利润和现金流。 当用户问到这类问题时使用：这家公司增长是真是假；收入涨得很快，为
- `references/piotroski.md`：财务九项体检
- `references/supply-chain.md`：供应链传导。用户问「上游涨价 / 缺货 / 关税 / 制裁 / 客户砍库存，会怎么影响这家公司」「什么时候进业绩」时用。一段对话加载一次。
