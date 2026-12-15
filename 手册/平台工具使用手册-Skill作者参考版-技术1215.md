# XING 工具使用手册 · Skill 作者参考版

生成时间 2026-12-15T09:39:26+00:00 · Git 2538d4063343（含未提交改动）

本地代码静态导出。会话权限、分析模式、启用指标及实时可用工具以当轮为准。必填表示必须传键，允许 null 时可传空值。本文不包含运行时注入的 Skill、Read 和条件兜底工具。

## 按需求选工具

- 查单个财务指标用 `query_cold_data`，不确定指标名先用 `discover_financial_metric`。公司多期概览用 `collect_fundamental_snapshot`。
- 查财报原文先用 `get_warm_document_index` 选章节，再用 `retrieve_warm_evidence` 取证。电话会用 `get_earnings_call_transcripts`。
- 行情查询用 `get_market_data`。固定脚本回测用 `execute_python`，已加载技能且知道调用接口时直接传 `source_skill_files`，例如 `["skills/xing-strategy-catalog/scripts/backtest.py"]`。无需为获取引用而先 Read。
- 查选股条件用 `get_stock_screening_catalog`，运行用 `screen_stocks`，追问已有结果用 `read_stock_screen_result`。
- 算术用 `calculate_arithmetic`，基于财务证据集计算用 `calculate_metrics`。独立查询优先批量提交。

> 已知差异：create_price_alert 的历史说明仅提到收盘价，现有平台也支持盘中触发。该工具会创建真实提醒。

## 调用示例 · 给 execute_python 传参数

params_json 传 JSON 对象字符串，入口函数从 params 取值。下面的纯计算示例返回含 product 的对象。

```json
{
  "code": "def main(data, params):\n    return {\"product\": params[\"a\"] * params[\"b\"]}",
  "params_json": "{\"a\": 37, \"b\": 19}"
}
```

## 研究与数据工具

- [get_stock_screening_catalog](#get_stock_screening_catalog) — Verify screening factors in one call. For specific conditions pass all metric
- [screen_stocks](#screen_stocks) — Screen the fixed stock universe and return results in this call.
- [read_stock_screen_result](#read_stock_screen_result) — Read an existing screen in this conversation without rerunning it.
- [search_personal_documents](#search_personal_documents) — 检索当前会话资料范围内的一个或多个主题。
- [create_price_alert](#create_price_alert) — Create a one-time daily closing-price alert for a fixed-universe stock.
- [discover_financial_metric](#discover_financial_metric) — 通过 CompanyFacts 指标向量索引发现候选原始 tag。
- [query_cold_data](#query_cold_data) — 查询结构化财务事实，优先读取 ClickHouse 中已发布的 SEC 基本面。
- [collect_fundamental_snapshot](#collect_fundamental_snapshot) — 批量采集公司三年基本面及最新季度快照。
- [get_warm_document_index](#get_warm_document_index) — 批量确定已发布的 SEC 申报并返回可选择的章节目录。
- [retrieve_warm_evidence](#retrieve_warm_evidence) — 批量返回已选 SEC 申报章节的原文片段和标准引用。
- [search_stock_news](#search_stock_news) — 批量查询股票新闻归档；日期范围未覆盖或过期时按需抓取通用新闻。
- [search_official_web_evidence](#search_official_web_evidence) — 批量检索已验证的官方网页证据。
- [get_market_data](#get_market_data) — 批量获取美股／ETF 当前报价、历史日线或指定日期范围的 5 分钟原始行情；VIX 仅支持日线。
- [get_event_calendar](#get_event_calendar) — 查询财报公告、正式申报、除息、支付、拆股及未来财报排期。
- [execute_python](#execute_python) — 在无网络的 E2B 中受控执行通用 Python，不限定算法或回测返回格式。
- [get_consensus_estimates](#get_consensus_estimates) — 批量获取收入与 EPS 一致预期。
- [get_earnings_call_transcripts](#get_earnings_call_transcripts) — 批量获取指定财季的财报电话会文字稿。
- [get_valuation_metrics](#get_valuation_metrics) — 批量获取企业价值、Trailing P/E、Forward P/E 与关键估值指标。
- [get_macro_indicators](#get_macro_indicators) — 批量获取允许清单内的美国官方宏观与行业指标。
- [calculate_metrics](#calculate_metrics) — 从会话证据集批量计算确定性财务指标。
- [calculate_arithmetic](#calculate_arithmetic) — 批量四则运算，一次调用可返回多个结果。
## 个人资源工具（默认 Agent，受权限限制）

- [find_personal_resources](#find_personal_resources) — Search the signed-in user's resources. query is a literal resource name, symbol or
- [read_personal_skill_file](#read_personal_skill_file) — Read a personal Skill's Markdown file by known skill_id after selection or to inspect an attachment.
- [propose_skill_change](#propose_skill_change) — Create a reviewable Diff in chat, never install or publish. For a new Skill use null
- [read_personal_expert](#read_personal_expert) — Read an expert when the user asks about its configuration or the edit depends on its
- [propose_agent_change](#propose_agent_change) — Propose creating or editing the user's personal expert. Null agent_id creates:
- [read_personal_report](#read_personal_report) — Read the user's published report for editing; return authoritative version and Markdown.
- [propose_report_edit](#propose_report_edit) — Propose localized edits using content and base_version_id from report search or read. Each
- [propose_stock_screen](#propose_stock_screen) — Preview editable stock screening conditions for user review; show the run button.

## get_stock_screening_catalog

Verify screening factors in one call. For specific conditions pass all metric
keys or exact display labels together (e.g. Revenue, net_margin, close, ma).
Omit metrics to discover available keys by kind. Unknown names return the index
for recovery. Reuse verified factors for threshold-only follow-ups.

### 入参

- `metrics` · 可省略 · string[] 或 null default=null  

<details><summary>完整输入 Schema</summary>

```json
{
  "properties": {
    "metrics": {
      "anyOf": [
        {
          "items": {
            "minLength": 1,
            "type": "string"
          },
          "maxItems": 40,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    }
  },
  "type": "object",
  "additionalProperties": false
}
```

</details>


## screen_stocks

Screen the fixed stock universe and return results in this call.
For a threshold-only follow-up, reuse the verified spec from this conversation,
change only the requested value and call this tool directly. Otherwise consult
get_stock_screening_catalog for new or unverified criteria. Translate only explicit user
criteria; for numeric financial thresholds use TTM when supported and no period was
specified. Clarify ambiguous metrics, volume windows or valuation limits
before executing. Never drop unsupported conditions or loosen thresholds.
Financial period_end identifies each factor's covered period. Use fiscal_year for
annual labels only when supplied; never infer FY from the date. market_data_as_of
dates the daily prices; a newer earnings release may precede structured coverage.
Present matches in the result card. Include missing_data_note verbatim for a Chinese reply;
translate it for other languages. Omit it when absent.
Explain coverage only if asked. excluded_breakdown counts each excluded security once
(not_applicable, ambiguous, stale, not_meaningful, then missing in priority order).
Missing includes insufficient or incomparable inputs and does not prove non-disclosure.
Detailed excluded_reasons may overlap. Omit limit for ordinary screens.
For an explicit top N in the answer pass limit=N and the 1-based sort_by_condition;
ties and unranked results use ticker order. The card receives all matching
rows. For follow-ups about an existing result or its ranking, use
read_stock_screen_result; do not run a new screen.

### 入参

- `spec` · 必填 · ScreenSpec   
- `sort_by_condition` · 可省略 · integer 或 null default=null  
- `ascending` · 可省略 · boolean default=false  
- `limit` · 可省略 · integer 或 null default=null  

#### AnnualPE

- `kind` · 必填 · string const="valuation"  
- `metric` · 必填 · string const="annual_pe"  

#### Condition

- `left` · 必填 · FinancialFactor 或 TechnicalFactor 或 AnnualPE   
- `op` · 必填 · string enum=["gt", "gte", "lt", "lte", "eq"]  
- `right` · 必填 · FinancialFactor 或 TechnicalFactor 或 AnnualPE 或 number 或 string   

#### FinancialFactor

- `kind` · 必填 · string const="financial"  
- `metric` · 必填 · string   
- `basis` · 必填 · string enum=["annual", "quarterly", "ttm", "instant"]  
- `unit` · 可省略 · string 或 null default=null  

#### ScreenSpec

- `conditions` · 必填 · Condition[] minItems=1 maxItems=20  
- `match` · 可省略 · string default="all" enum=["all", "any"]  

#### TechnicalFactor

- `kind` · 必填 · string const="technical"  
- `metric` · 必填 · string   
- `period` · 可省略 · integer 或 null default=null  
- `fast` · 可省略 · integer 或 null default=null  
- `slow` · 可省略 · integer 或 null default=null  
- `signal` · 可省略 · integer 或 null default=null  
- `deviations` · 可省略 · number 或 null default=null  
- `component` · 可省略 · string 或 null default=null  

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "AnnualPE": {
      "additionalProperties": false,
      "properties": {
        "kind": {
          "const": "valuation",
          "type": "string"
        },
        "metric": {
          "const": "annual_pe",
          "type": "string"
        }
      },
      "required": [
        "kind",
        "metric"
      ],
      "type": "object"
    },
    "Condition": {
      "additionalProperties": false,
      "properties": {
        "left": {
          "discriminator": {
            "mapping": {
              "financial": "#/$defs/FinancialFactor",
              "technical": "#/$defs/TechnicalFactor",
              "valuation": "#/$defs/AnnualPE"
            },
            "propertyName": "kind"
          },
          "oneOf": [
            {
              "$ref": "#/$defs/FinancialFactor"
            },
            {
              "$ref": "#/$defs/TechnicalFactor"
            },
            {
              "$ref": "#/$defs/AnnualPE"
            }
          ]
        },
        "op": {
          "enum": [
            "gt",
            "gte",
            "lt",
            "lte",
            "eq"
          ],
          "type": "string"
        },
        "right": {
          "anyOf": [
            {
              "discriminator": {
                "mapping": {
                  "financial": "#/$defs/FinancialFactor",
                  "technical": "#/$defs/TechnicalFactor",
                  "valuation": "#/$defs/AnnualPE"
                },
                "propertyName": "kind"
              },
              "oneOf": [
                {
                  "$ref": "#/$defs/FinancialFactor"
                },
                {
                  "$ref": "#/$defs/TechnicalFactor"
                },
                {
                  "$ref": "#/$defs/AnnualPE"
                }
              ]
            },
            {
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
              "type": "string"
            }
          ]
        }
      },
      "required": [
        "left",
        "op",
        "right"
      ],
      "type": "object"
    },
    "FinancialFactor": {
      "additionalProperties": false,
      "properties": {
        "kind": {
          "const": "financial",
          "type": "string"
        },
        "metric": {
          "type": "string"
        },
        "basis": {
          "enum": [
            "annual",
            "quarterly",
            "ttm",
            "instant"
          ],
          "type": "string"
        },
        "unit": {
          "anyOf": [
            {
              "pattern": "^(?:[A-Z]{3}(?:/shares)?|shares|pure|reported)$",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        }
      },
      "required": [
        "kind",
        "metric",
        "basis"
      ],
      "type": "object"
    },
    "ScreenSpec": {
      "additionalProperties": false,
      "properties": {
        "conditions": {
          "items": {
            "$ref": "#/$defs/Condition"
          },
          "maxItems": 20,
          "minItems": 1,
          "type": "array"
        },
        "match": {
          "default": "all",
          "enum": [
            "all",
            "any"
          ],
          "type": "string"
        }
      },
      "required": [
        "conditions"
      ],
      "type": "object"
    },
    "TechnicalFactor": {
      "additionalProperties": false,
      "properties": {
        "kind": {
          "const": "technical",
          "type": "string"
        },
        "metric": {
          "type": "string"
        },
        "period": {
          "anyOf": [
            {
              "maximum": 2520,
              "minimum": 2,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "fast": {
          "anyOf": [
            {
              "maximum": 2520,
              "minimum": 2,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "slow": {
          "anyOf": [
            {
              "maximum": 2520,
              "minimum": 2,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "signal": {
          "anyOf": [
            {
              "maximum": 2520,
              "minimum": 2,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "deviations": {
          "anyOf": [
            {
              "exclusiveMinimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "component": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        }
      },
      "required": [
        "kind",
        "metric"
      ],
      "type": "object"
    }
  },
  "properties": {
    "spec": {
      "$ref": "#/$defs/ScreenSpec"
    },
    "sort_by_condition": {
      "anyOf": [
        {
          "maximum": 20,
          "minimum": 1,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "ascending": {
      "default": false,
      "type": "boolean"
    },
    "limit": {
      "anyOf": [
        {
          "description": "Number of rows requested in the text answer, capped at 25; omit to preview at most 10 rows.",
          "minimum": 1,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    }
  },
  "required": [
    "spec"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## read_stock_screen_result

Read an existing screen in this conversation without rerunning it.
Use card-order ranks (1-based) for ordinal questions, or tickers for named stocks.
For exclusions request tickers. excluded_checks lists unavailable inputs by 1-based
condition. missing_tickers alone cannot establish why a stock was absent.
Omit artifact_id for the newest executed screen, including confirmed screens.
Pass a known artifact_id for an explicitly referenced older screen.
If neither selector is supplied, return the first 10 matching rows.
The saved conditions and checks are the evidence for why a stock matched.
When asked only why it matched, explain the returned checks directly.
Do not fetch financial data or prices again to verify the saved checks.
Fetch fresh data only for a separate request about current or missing data.

### 入参

- `ranks` · 可省略 · integer[] 或 null default=null  
- `tickers` · 可省略 · string[] 或 null default=null  
- `artifact_id` · 可省略 · string 或 null default=null  

<details><summary>完整输入 Schema</summary>

```json
{
  "properties": {
    "ranks": {
      "anyOf": [
        {
          "items": {
            "minimum": 1,
            "type": "integer"
          },
          "maxItems": 10,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "tickers": {
      "anyOf": [
        {
          "items": {
            "maxLength": 20,
            "minLength": 1,
            "type": "string"
          },
          "maxItems": 10,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "artifact_id": {
      "anyOf": [
        {
          "pattern": "^[0-9a-f]{32}$",
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    }
  },
  "type": "object",
  "additionalProperties": false
}
```

</details>


## search_personal_documents

检索当前会话资料范围内的一个或多个主题。
每项结果保留 request_id、query、可选 topic、状态和 evidence。evidence 的
citation 是完整引用文本；PDF 页码使用资料库原始 PDF 页序。

### 入参

- `requests` · 必填 · PersonalEvidenceQueryInput[] minItems=1 maxItems=8  一至八个检索请求；每项可用 limit 限制返回片段数。

#### PersonalEvidenceQueryInput

- `request_id` · 必填 · string   调用方提供的请求标识，响应中原样返回。
- `query` · 必填 · string   只用于个人资料库的检索问题。
- `topic` · 可省略 · string   可选报告章节或证据主题。
- `limit` · 可省略 · integer minimum=1 maximum=8  该主题最多返回的证据片段数，默认 6。
- `public_evidence` · 可省略 · string[] maxItems=6  最多六条公开权威事实摘要，每条最多 4000 字符；仅用于识别重复证据，不会发送给外部服务。

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "PersonalEvidenceQueryInput": {
      "description": "One personal-knowledge search request.",
      "properties": {
        "request_id": {
          "description": "调用方提供的请求标识，响应中原样返回。",
          "type": "string"
        },
        "query": {
          "description": "只用于个人资料库的检索问题。",
          "type": "string"
        },
        "topic": {
          "description": "可选报告章节或证据主题。",
          "type": "string"
        },
        "limit": {
          "description": "该主题最多返回的证据片段数，默认 6。",
          "maximum": 8,
          "minimum": 1,
          "type": "integer"
        },
        "public_evidence": {
          "description": "最多六条公开权威事实摘要，每条最多 4000 字符；仅用于识别重复证据，不会发送给外部服务。",
          "items": {
            "maxLength": 4000,
            "type": "string"
          },
          "maxItems": 6,
          "type": "array"
        }
      },
      "required": [
        "request_id",
        "query"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "description": "一至八个检索请求；每项可用 limit 限制返回片段数。",
      "items": {
        "$ref": "#/$defs/PersonalEvidenceQueryInput"
      },
      "maxItems": 8,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## create_price_alert

Create a one-time daily closing-price alert for a fixed-universe stock.
For “到300提醒我” use auto: the service compares the target with its validated
quote. Only specify above/below when the user explicitly states the direction.
Report the returned operator (gte: 涨到或高于; lte: 跌到或低于) and target on creation.
Report already_met with the observed quote,
price_unavailable if the threshold could not be checked, or the returned
eligibility reason if the stock cannot be used for observations.

### 入参

- `symbol` · 必填 · string   
- `target_price` · 必填 · string   Positive finite closing price as a decimal string.
- `direction` · 可省略 · string default="auto" enum=["auto", "at_or_above", "at_or_below"]  
- `currency` · 可省略 · string default="USD"  

<details><summary>完整输入 Schema</summary>

```json
{
  "properties": {
    "symbol": {
      "type": "string"
    },
    "target_price": {
      "description": "Positive finite closing price as a decimal string.",
      "type": "string"
    },
    "direction": {
      "default": "auto",
      "enum": [
        "auto",
        "at_or_above",
        "at_or_below"
      ],
      "type": "string"
    },
    "currency": {
      "default": "USD",
      "type": "string"
    }
  },
  "required": [
    "symbol",
    "target_price"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## discover_financial_metric

通过 CompanyFacts 指标向量索引发现候选原始 tag。
每项传 request_id、query。未指定公司时直接跨公司搜索，无须追问股票代码。
查指定标签（如 NetIncomeLoss）传 exact_tag=true；查常用指标的原始标签用其指标名
（如 NetIncome）作为 query；其他主题按语义搜索。
只问标签或名称时直接返回候选；要求财务数值时才用 query_cold_data。

### 入参

- `requests` · 必填 · MetricDiscoveryInput[] minItems=1 maxItems=20  

#### MetricDiscoveryInput

- `request_id` · 必填 · string minLength=1  
- `query` · 可省略 · string   必填的指标搜索词。缺失时该项返回 invalid_input，其余项继续。
- `symbol` · 可省略 · string   仅在用户限定公司时填写；省略即跨公司查询。
- `exact_tag` · 可省略 · boolean   用户给出具体原始 tag 时设为 true，query 只填标签名，taxonomy 单独传；无匹配返回空。主题搜索省略。
- `taxonomy` · 可省略 · string   
- `limit` · 可省略 · integer minimum=1 maximum=20  

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "MetricDiscoveryInput": {
      "properties": {
        "request_id": {
          "minLength": 1,
          "type": "string"
        },
        "query": {
          "description": "必填的指标搜索词。缺失时该项返回 invalid_input，其余项继续。",
          "type": "string"
        },
        "symbol": {
          "description": "仅在用户限定公司时填写；省略即跨公司查询。",
          "type": "string"
        },
        "exact_tag": {
          "description": "用户给出具体原始 tag 时设为 true，query 只填标签名，taxonomy 单独传；无匹配返回空。主题搜索省略。",
          "type": "boolean"
        },
        "taxonomy": {
          "type": "string"
        },
        "limit": {
          "maximum": 20,
          "minimum": 1,
          "type": "integer"
        }
      },
      "required": [
        "request_id"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "items": {
        "$ref": "#/$defs/MetricDiscoveryInput"
      },
      "maxItems": 20,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## query_cold_data

查询结构化财务事实，优先读取 ClickHouse 中已发布的 SEC 基本面。
未指定历史截止时间的单公司请求，可对受支持的指标用 FMP 补缺，包括可识别的池外公司。
已确定比较名单后，用一次 requests 批量取各公司的公式输入。当前财务比较设 fill_current_gaps=true，
在一次调用内完成可支持的补缺，最多 12 家。默认多公司批次仅读 SEC。历史时点仍仅用 SEC。
FMP 依赖标的身份、供应商配置和覆盖，返回当前数据视图。历史时点查询仅使用 SEC。
FMP 原生指标包括 fmp.netDebt、fmp.ebitda、fmp.freeCashFlow。
将同一公司、同一信息截止时点的独立指标合并查询。例如查询指定财年营收和最近两年基本 EPS，
在同一个 requests 中传两项：Revenue 设置 period，BasicEPS 设置 period_type="annual" 和 period_count=2。

返回 results 与 requests 顺序一致，每项包含 request_id、独立状态、财务事实、
来源及可用的 evidence_set_id；顶层 summary 汇总各状态。省略 period 时，
period_selection_scope=latest_available_for_metric_and_frequency 表示该指标在该频率下的最新可用数据，
不能据此确认这是最新已披露财报。不同指标可能返回不同期间；核对期间起止和累计口径再并列数值。
有 latest_report_period_end 时，用户问最新财报截止日应使用该日期。旧的 period_end 仅对应本项数值。
ROIC 返回严格 PIT 计算值、公式和输入链。最新滚动四季度 ROIC 使用 metric="ROIC"、
period_type="ttm"，不传 period，period_count=1。年度 ROIC 使用 annual，不能替代 TTM。
普通研报默认省略时间边界；用户只指定截至日期时用 as_of_date；仅明确精确历史时点
时用带时区的 decision_at。财年/季度不是截止时间，两个时间参数互斥。
历史可用性以返回的 pit_status 和 pit_reasons 为准，不能仅凭 accepted_at 判断。
同一公司在同一批次中必须使用相同时间边界；不同时间边界须分开查询并使用不同证据集。

### 入参

- `requests` · 必填 · ColdDataQueryInput[] minItems=1 maxItems=64  一次调用支持一至六十四项，可含多家公司；同一公司的项必须使用同一信息截止时点。每项包含 request_id、symbol、metric，
可选 period、period_type、period_count 和 evidence_set_id。用户已指定 FY 或 Q 期间时，
每个精确期间都应在同一批次中单独传入 period；period_count 只用于最近期间。
- `fill_current_gaps` · 可省略 · boolean default=false  当前财务比较需要补缺时设为 true。批次最多 12 家，历史时点仍仅使用 SEC。

#### ColdDataQueryInput

- `request_id` · 必填 · string   调用方提供的请求标识，响应中原样返回。
- `symbol` · 必填 · string   公司代码，例如 "AAPL"。
- `metric` · 必填 · string   规范财务指标名或常见 SEC/IFRS 原始标签。规范指标：后台启用的常用投研指标。
- `period` · 可省略 · string 或 null   精确查询一个财务期间，例如 "FY2026" 或 "Q1 FY2026"；Q2/Q3 表示 SEC 标注的报告期，而非三个月单季；流量项目保留返回事实的起止日期和累计口径。设置后 period_count 自动按 1 处理；省略 period_type 时根据 FY/Q 自动确定类型，显式冲突会返回 invalid_input。
- `period_type` · 可省略 · string enum=["annual", "quarterly", "ttm"]  仅 ROIC 支持 "ttm"，只查最新一期，不传 period，period_count=1。年度使用 "annual"，SEC 报告期使用 "quarterly"；"quarterly" 不代表自动拆分为三个月单季。省略时按 period 中的 FY/Q 确定；没有精确期间时默认 annual。不得与 period 的年度/季度类型冲突。
- `period_count` · 可省略 · integer minimum=1 maximum=6  仅在省略 period 时使用，返回该指标在所选频率下最新可用的一至六个期间，默认 1；不代表最新已披露报告。
- `as_of_date` · 可省略 · string 或 null   可选截至日期，格式 "YYYY-MM-DD"，按 UTC 日末包含，不代表纽约收盘前可见。设置后仅使用在该日期或之前 被 SEC 接受的事实；缺少接受时间的旧记录会明确降级为 filing date 判断。
- `evidence_set_id` · 可省略 · string   重试或补缺时传入主批次返回的证据集 ID。
- `decision_at` · 可省略 · string 或 null   精确决策时点，ISO 8601 且必须带 Z 或 UTC 偏移；与 as_of_date 互斥。仅返回此前已被 SEC 接受的事实，不按提交日期兜底。

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "ColdDataQueryInput": {
      "description": "One cold-data query request.",
      "properties": {
        "request_id": {
          "description": "调用方提供的请求标识，响应中原样返回。",
          "type": "string"
        },
        "symbol": {
          "description": "公司代码，例如 \"AAPL\"。",
          "type": "string"
        },
        "metric": {
          "description": "规范财务指标名或常见 SEC/IFRS 原始标签。规范指标：后台启用的常用投研指标。",
          "type": "string"
        },
        "period": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "精确查询一个财务期间，例如 \"FY2026\" 或 \"Q1 FY2026\"；Q2/Q3 表示 SEC 标注的报告期，而非三个月单季；流量项目保留返回事实的起止日期和累计口径。设置后 period_count 自动按 1 处理；省略 period_type 时根据 FY/Q 自动确定类型，显式冲突会返回 invalid_input。"
        },
        "period_type": {
          "description": "仅 ROIC 支持 \"ttm\"，只查最新一期，不传 period，period_count=1。年度使用 \"annual\"，SEC 报告期使用 \"quarterly\"；\"quarterly\" 不代表自动拆分为三个月单季。省略时按 period 中的 FY/Q 确定；没有精确期间时默认 annual。不得与 period 的年度/季度类型冲突。",
          "enum": [
            "annual",
            "quarterly",
            "ttm"
          ],
          "type": "string"
        },
        "period_count": {
          "description": "仅在省略 period 时使用，返回该指标在所选频率下最新可用的一至六个期间，默认 1；不代表最新已披露报告。",
          "maximum": 6,
          "minimum": 1,
          "type": "integer"
        },
        "as_of_date": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "可选截至日期，格式 \"YYYY-MM-DD\"，按 UTC 日末包含，不代表纽约收盘前可见。设置后仅使用在该日期或之前 被 SEC 接受的事实；缺少接受时间的旧记录会明确降级为 filing date 判断。"
        },
        "evidence_set_id": {
          "description": "重试或补缺时传入主批次返回的证据集 ID。",
          "type": "string"
        },
        "decision_at": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "精确决策时点，ISO 8601 且必须带 Z 或 UTC 偏移；与 as_of_date 互斥。仅返回此前已被 SEC 接受的事实，不按提交日期兜底。"
        }
      },
      "required": [
        "request_id",
        "symbol",
        "metric"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "description": "一次调用支持一至六十四项，可含多家公司；同一公司的项必须使用同一信息截止时点。每项包含 request_id、symbol、metric，\n可选 period、period_type、period_count 和 evidence_set_id。用户已指定 FY 或 Q 期间时，\n每个精确期间都应在同一批次中单独传入 period；period_count 只用于最近期间。",
      "items": {
        "$ref": "#/$defs/ColdDataQueryInput"
      },
      "maxItems": 64,
      "minItems": 1,
      "type": "array"
    },
    "fill_current_gaps": {
      "default": false,
      "description": "当前财务比较需要补缺时设为 true。批次最多 12 家，历史时点仍仅使用 SEC。",
      "type": "boolean"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## collect_fundamental_snapshot

批量采集公司三年基本面及最新季度快照。
普通单公司研报优先读取已发布财务底座，明确缺口可使用 FMP 当前数据补缺。
历史时点请求仅使用已发布财务事实并执行财务 PIT 验证。
一次返回研报核心指标、确定性派生指标、覆盖、来源、最终一致性校验
及 evidence_set_id。指标缺失按单项报告，不会使有效公司快照失败。

### 入参

- `requests` · 必填 · FundamentalSnapshotRequestInput[] minItems=1 maxItems=20  一至二十个请求；每项包含 request_id、symbol、可选 market 和
as_of_date 或带时区的 decision_at（二者互斥）。普通研报默认省略；只有用户明确
指定截至日期时用 as_of_date，精确历史时点时用 decision_at。快照固定展示最近三个可用年度，并额外读取一个前置年度
用于同比计算；同时返回最新季度与上年可比期间。
用户未明确指定历史截至时点时必须省略 as_of_date；目标财季不是
信息截至时点，不得据此推测季末、公布日或任意历史日期。

#### FundamentalSnapshotRequestInput

- `decision_at` · 可省略 · string 或 null   仅在用户指定精确历史时点时填写带时区的 ISO 8601 decision_at；与 as_of_date 互斥。普通研报省略，财年/季度不代表截止时间。
- `request_id` · 必填 · string   调用方提供的请求标识，响应中原样返回。
- `symbol` · 必填 · string   公司代码。
- `market` · 可省略 · string const="US"  当前仅支持 "US"。
- `as_of_date` · 可省略 · string 或 null   可选截至日期，格式 "YYYY-MM-DD"。仅使用该日结束前被 SEC 接受的事实；省略时按当前最新可用事实选择。仅当用户明确指定历史截至时点时填写；否则必须省略。目标财年或财季不是截至时点，不得据此推测季末、公布日或任意历史日期。

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "FundamentalSnapshotRequestInput": {
      "properties": {
        "decision_at": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "仅在用户指定精确历史时点时填写带时区的 ISO 8601 decision_at；与 as_of_date 互斥。普通研报省略，财年/季度不代表截止时间。"
        },
        "request_id": {
          "description": "调用方提供的请求标识，响应中原样返回。",
          "type": "string"
        },
        "symbol": {
          "description": "公司代码。",
          "type": "string"
        },
        "market": {
          "const": "US",
          "description": "当前仅支持 \"US\"。",
          "type": "string"
        },
        "as_of_date": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "可选截至日期，格式 \"YYYY-MM-DD\"。仅使用该日结束前被 SEC 接受的事实；省略时按当前最新可用事实选择。仅当用户明确指定历史截至时点时填写；否则必须省略。目标财年或财季不是截至时点，不得据此推测季末、公布日或任意历史日期。"
        }
      },
      "required": [
        "request_id",
        "symbol"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "description": "一至二十个请求；每项包含 request_id、symbol、可选 market 和\nas_of_date 或带时区的 decision_at（二者互斥）。普通研报默认省略；只有用户明确\n指定截至日期时用 as_of_date，精确历史时点时用 decision_at。快照固定展示最近三个可用年度，并额外读取一个前置年度\n用于同比计算；同时返回最新季度与上年可比期间。\n用户未明确指定历史截至时点时必须省略 as_of_date；目标财季不是\n信息截至时点，不得据此推测季末、公布日或任意历史日期。",
      "items": {
        "$ref": "#/$defs/FundamentalSnapshotRequestInput"
      },
      "maxItems": 20,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## get_warm_document_index

批量确定已发布的 SEC 申报并返回可选择的章节目录。
用于定位披露原文或研报所需的文档证据。标准财务数值优先用 query_cold_data，
只核实申报日期或文件身份可查 get_event_calendar 的 filing。需要读最新财报原文且未限定年报或季报时用 latest；
暖文档归档覆盖 10-K、10-Q、20-F、40-F 及其修订与财报正文附件。
由服务端选择具体表单。annual 用于年度报告，quarterly 用于季度定期报告。
已归档的外资发行人季报或半年报用 quarterly 查询，包括符合财务报告条件的 6-K。
明确指定财季时使用 fiscal_quarter。半年报传 Q2，从原文确认披露的是半年累计还是单季。
需要查询业绩公告或归档缺失的 SEC 原文时，使用 search_official_web_evidence。
annual 可用 count=2 获取最近两个不同财年的申报；研报需要两个年度时使用此参数。
只有用户明确指定目标财年（例如“FY2025 年报”）时才传 fiscal_year；不能因为当前日期
是 2026 年就自行传 FY2026。请求最新披露时省略 fiscal_year 或传 null，不能填 1 等占位值。fiscal_year 先精确
选取该财年 filing，as_of_date 只负责再按 SEC accepted_at 作历史可得性截断，不能代替财年。
每份文件返回章节 node_id 和路径。先一次选齐相关节点，再调用 retrieve_warm_evidence；
分段章节可按子节点标题和预览定位。知道英文原文关键词时可传 keywords，优先读取
keyword_node_ids 指向的节点。文档不可读时如实说明缺口。
找具体产品、地区或经营指标时，优先使用标题与主题匹配的叶节点；缺少明确匹配时，从路径和摘要选择覆盖
该主题的经营讨论节点。只在其他产品或地区说明中顺带提及目标的节点，不能作为替代。
精确历史决策使用带时区的 decision_at，与 as_of_date 互斥；索引和原文证据必须传同一时点。
普通研报默认省略时间边界；仅指定截至日期用 as_of_date，仅指定精确历史时点用 decision_at。

### 入参

- `requests` · 必填 · WarmDocumentIndexRequestInput[] minItems=1 maxItems=20  

#### WarmDocumentIndexRequestInput

- `keywords` · 可省略 · string[] maxItems=5  目录标题不明确时，在已选申报正文中定位英文关键词或短语。返回匹配节点 ID；正式引用仍须读取原文。
- `decision_at` · 可省略 · string 或 null   精确决策时点，ISO 8601 且带时区；与 as_of_date 互斥。仅选择此时已被 SEC 接受的文件，不按提交日期兜底。
- `request_id` · 必填 · string   调用方提供的请求标识，响应中原样返回。
- `symbol` · 必填 · string   公司代码。
- `filing_period` · 可省略 · string enum=["latest", "annual", "quarterly", "event"]  可选披露语义，默认 latest。annual 选择年报，quarterly 选择季报；暖文档覆盖定期申报和符合条件的外资发行人 6-K 季报或半年报。event 为旧调用参数；需要查询公司业绩公告时使用 search_official_web_evidence。
- `count` · 可省略 · integer enum=[1, 2]  默认 1。annual 传 2 可取两个不同财年；旧 event 调用按此数量选择主申报。latest 和 quarterly 自动选文档，忽略 count。
- `fiscal_quarter` · 可省略 · string 或 null   仅当明确指定第一、第二或第三财季时使用，并设置 filing_period=quarterly。半年报对应 Q2。
- `as_of_date` · 可省略 · string 或 null   可选截至日期，格式 "YYYY-MM-DD"；仅选择该 UTC 日末前被 SEC 接受的文件，不代表纽约收盘前可见。
- `fiscal_year` · 可省略 · integer 或 null   仅当用户明确指定财年时填写真实四位财年，例如 2025；请求最新 filing 时省略或传 null。禁止编造年份或填 1、0、1900、2100 等占位值。先精确选择该财年 filing，再应用 as_of_date。

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "WarmDocumentIndexRequestInput": {
      "properties": {
        "keywords": {
          "description": "目录标题不明确时，在已选申报正文中定位英文关键词或短语。返回匹配节点 ID；正式引用仍须读取原文。",
          "items": {
            "maxLength": 80,
            "minLength": 1,
            "type": "string"
          },
          "maxItems": 5,
          "type": "array"
        },
        "decision_at": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "精确决策时点，ISO 8601 且带时区；与 as_of_date 互斥。仅选择此时已被 SEC 接受的文件，不按提交日期兜底。"
        },
        "request_id": {
          "description": "调用方提供的请求标识，响应中原样返回。",
          "type": "string"
        },
        "symbol": {
          "description": "公司代码。",
          "type": "string"
        },
        "filing_period": {
          "description": "可选披露语义，默认 latest。annual 选择年报，quarterly 选择季报；暖文档覆盖定期申报和符合条件的外资发行人 6-K 季报或半年报。event 为旧调用参数；需要查询公司业绩公告时使用 search_official_web_evidence。",
          "enum": [
            "latest",
            "annual",
            "quarterly",
            "event"
          ],
          "type": "string"
        },
        "count": {
          "description": "默认 1。annual 传 2 可取两个不同财年；旧 event 调用按此数量选择主申报。latest 和 quarterly 自动选文档，忽略 count。",
          "enum": [
            1,
            2
          ],
          "type": "integer"
        },
        "fiscal_quarter": {
          "anyOf": [
            {
              "enum": [
                "Q1",
                "Q2",
                "Q3"
              ],
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "仅当明确指定第一、第二或第三财季时使用，并设置 filing_period=quarterly。半年报对应 Q2。"
        },
        "as_of_date": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "可选截至日期，格式 \"YYYY-MM-DD\"；仅选择该 UTC 日末前被 SEC 接受的文件，不代表纽约收盘前可见。"
        },
        "fiscal_year": {
          "anyOf": [
            {
              "maximum": 2100,
              "minimum": 1900,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "description": "仅当用户明确指定财年时填写真实四位财年，例如 2025；请求最新 filing 时省略或传 null。禁止编造年份或填 1、0、1900、2100 等占位值。先精确选择该财年 filing，再应用 as_of_date。"
        }
      },
      "required": [
        "request_id",
        "symbol"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "items": {
        "$ref": "#/$defs/WarmDocumentIndexRequestInput"
      },
      "maxItems": 20,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## retrieve_warm_evidence

批量返回已选 SEC 申报章节的原文片段和标准引用。
node_ids 必须来自 get_warm_document_index 返回的完整大纲。历史时点请求应继续传入
同一 as_of_date 或 decision_at（二者互斥），服务端会再次验证该版本当时已可得。
返回的 fragments 是可引用的原文，表格按行列顺序阅读；summary 只用于
前一步索引导航，不作为可定位证据。三大表及标准财务指标必须使用冷数据工具。写作时
只能引用实际支持论点的片段对应证据 ID。选中父节点会返回可选子节点，不得将章节容器
当作原文证据。

### 入参

- `requests` · 必填 · WarmEvidenceRequestInput[] minItems=1 maxItems=20  

#### WarmEvidenceRequestInput

- `decision_at` · 可省略 · string 或 null   继续传入索引查询的 decision_at（带时区的 ISO 8601）；再次校验原文文件在决策时点已可见，与 as_of_date 互斥。
- `request_id` · 必填 · string   调用方提供的请求标识，响应中原样返回。
- `symbol` · 必填 · string   公司代码。
- `document_id` · 必填 · string   get_warm_document_index 返回的已选文件 ID。
- `node_ids` · 必填 · string[] minItems=1 maxItems=12  从完整索引大纲中一次选取的一至十二个 node_id。
- `as_of_date` · 可省略 · string 或 null   可选截至日期，格式 "YYYY-MM-DD"；再次校验 document_id 对应文件在该 UTC 日末前已被 SEC 接受，不代表纽约收盘前可见。

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "WarmEvidenceRequestInput": {
      "properties": {
        "decision_at": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "继续传入索引查询的 decision_at（带时区的 ISO 8601）；再次校验原文文件在决策时点已可见，与 as_of_date 互斥。"
        },
        "request_id": {
          "description": "调用方提供的请求标识，响应中原样返回。",
          "type": "string"
        },
        "symbol": {
          "description": "公司代码。",
          "type": "string"
        },
        "document_id": {
          "description": "get_warm_document_index 返回的已选文件 ID。",
          "type": "string"
        },
        "node_ids": {
          "description": "从完整索引大纲中一次选取的一至十二个 node_id。",
          "items": {
            "minLength": 1,
            "type": "string"
          },
          "maxItems": 12,
          "minItems": 1,
          "type": "array"
        },
        "as_of_date": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "可选截至日期，格式 \"YYYY-MM-DD\"；再次校验 document_id 对应文件在该 UTC 日末前已被 SEC 接受，不代表纽约收盘前可见。"
        }
      },
      "required": [
        "request_id",
        "symbol",
        "document_id",
        "node_ids"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "items": {
        "$ref": "#/$defs/WarmEvidenceRequestInput"
      },
      "maxItems": 20,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## search_stock_news

批量查询股票新闻归档；日期范围未覆盖或过期时按需抓取通用新闻。
每个主题默认返回五条、最多十条结果；主题只用于归档内筛选。
返回新闻来源、发布时间和覆盖限制，不暴露归档刷新及分页状态。
as_of_date 会按发布时间截断事件窗口；这是 publication-filtered 历史检索，
不是可完整回放的历史新闻索引。

### 入参

- `requests` · 必填 · HotEventQueryInput[] minItems=1 maxItems=3  一至三个请求；每项包含 request_id、symbol，并可包含
query、lookback_days、as_of_date 和 limit。

#### HotEventQueryInput

- `request_id` · 必填 · string   调用方提供的请求标识，响应中原样返回。
- `symbol` · 必填 · string   公司代码。
- `query` · 可省略 · string 或 null   可选主题；仅筛选该股票已归档的新闻，不改变供应商的通用新闻抓取。
- `lookback_days` · 可省略 · integer minimum=1  向前搜索天数，默认 30。
- `as_of_date` · 可省略 · string   新闻发布日期的截至日（YYYY-MM-DD）；缺省为今日。结果按发布日期过滤，不代表可重放的完整历史新闻索引。
- `limit` · 可省略 · integer minimum=1 maximum=10  最多返回 10 条，默认 5 条。

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "HotEventQueryInput": {
      "properties": {
        "request_id": {
          "description": "调用方提供的请求标识，响应中原样返回。",
          "type": "string"
        },
        "symbol": {
          "description": "公司代码。",
          "type": "string"
        },
        "query": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "可选主题；仅筛选该股票已归档的新闻，不改变供应商的通用新闻抓取。"
        },
        "lookback_days": {
          "description": "向前搜索天数，默认 30。",
          "minimum": 1,
          "type": "integer"
        },
        "as_of_date": {
          "description": "新闻发布日期的截至日（YYYY-MM-DD）；缺省为今日。结果按发布日期过滤，不代表可重放的完整历史新闻索引。",
          "type": "string"
        },
        "limit": {
          "description": "最多返回 10 条，默认 5 条。",
          "maximum": 10,
          "minimum": 1,
          "type": "integer"
        }
      },
      "required": [
        "request_id",
        "symbol"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "description": "一至三个请求；每项包含 request_id、symbol，并可包含\nquery、lookback_days、as_of_date 和 limit。",
      "items": {
        "$ref": "#/$defs/HotEventQueryInput"
      },
      "maxItems": 3,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## search_official_web_evidence

批量检索已验证的官方网页证据。
后端按 topic 选择来源：政策、监管、出口管制等主题检索扩展政府/监管域名池，其他公司
主题检索已验证的公司投资者关系页面；symbol 仅用于识别公司和扩展查询。未命中时才动态
发现并验证政府官网。只有取得可核验的网页正文时才返回结果；不以新闻摘要替代。
公司级标准财务指标统一用基本面工具，最新一期缺失也不得用网页数值补齐。
查询公司最新进展时，在 topic 明确写「最新」或 latest 和待核实的事项，工具会优先检索近期披露。
若 recent_evidence_status 为 not_found，返回的网页只作背景，不可据此确认最新进展。
历史 as_of_date 仅过滤发布日期，不可重放搜索服务当时的完整索引，因此不属于严格 PIT。

### 入参

- `requests` · 必填 · OfficialWebEvidenceInput[] minItems=1 maxItems=3  一至三个请求；每项包含 request_id、topic，可选 symbol、as_of_date 和 limit。

#### OfficialWebEvidenceInput

- `request_id` · 必填 · string   调用方提供的请求标识，响应中原样返回。
- `topic` · 必填 · string minLength=2  用发布机构的语言填写主题和相关期间。查公司最新进展时写明「最新」或 latest、公司名和要核实的事项。省略回答格式要求。
- `symbol` · 可省略 · string 或 null   公司官网查询优先填写已知代码（如 TSM、SSNLF），每家公司一项。政府或监管机构查询可省略代码。
- `limit` · 可省略 · integer minimum=1 maximum=5  最多返回 5 个已验证官方页面，默认 3。
- `as_of_date` · 可省略 · string 或 null   网页发布日期的截至日（YYYY-MM-DD）；缺省为今日。历史查询仅按可验证的发布日期过滤，不代表可重放的完整历史网页搜索索引。

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "OfficialWebEvidenceInput": {
      "properties": {
        "request_id": {
          "description": "调用方提供的请求标识，响应中原样返回。",
          "type": "string"
        },
        "topic": {
          "description": "用发布机构的语言填写主题和相关期间。查公司最新进展时写明「最新」或 latest、公司名和要核实的事项。省略回答格式要求。",
          "minLength": 2,
          "type": "string"
        },
        "symbol": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "公司官网查询优先填写已知代码（如 TSM、SSNLF），每家公司一项。政府或监管机构查询可省略代码。"
        },
        "limit": {
          "description": "最多返回 5 个已验证官方页面，默认 3。",
          "maximum": 5,
          "minimum": 1,
          "type": "integer"
        },
        "as_of_date": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "网页发布日期的截至日（YYYY-MM-DD）；缺省为今日。历史查询仅按可验证的发布日期过滤，不代表可重放的完整历史网页搜索索引。"
        }
      },
      "required": [
        "request_id",
        "topic"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "description": "一至三个请求；每项包含 request_id、topic，可选 symbol、as_of_date 和 limit。",
      "items": {
        "$ref": "#/$defs/OfficialWebEvidenceInput"
      },
      "maxItems": 3,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## get_market_data

批量获取美股／ETF 当前报价、历史日线或指定日期范围的 5 分钟原始行情；VIX 仅支持日线。
无日期范围时默认返回当前 quote；有日期范围时默认返回 daily_bars。当前报价和
历史日线分别保留 provider、retrieved_at 和状态，避免混淆盘中价格与完整交易日。
当前市值用当前报价的 quote.market_data.market_cap（可用时），按 quote_at 标明报价时点。
多个同日同币种报价的市值顺序见 market_cap_order（可用时），只覆盖本次查到的代码。
从该顺序按用户要求的行业和证券范围选出前 N 后，再取财务数据。
历史日线优先读取已发布归档，未覆盖时在支持范围内从 Massive 补充。复权在本地计算。
直接读取 5 分钟线最多包含 7 个自然日。做数周或数月的技术分析时，直接在
execute_python.datasets 传入所需的日线和 5 分钟线范围，避免先在这里请求长区间。
BTC、ETH 默认视为加密资产并返回 unavailable；仅在用户明确指定同代码的美股或 ETF 时传 asset_type="us_security"。
分析代理标的时直接查询 IBIT 或 ETHA，并注明是美股 ETF，价格和交易时段不能当作现货。
明确查询加密资产时传 asset_type="crypto"，不映射成同名证券。
无日期范围的当前报价可省略
as_of_date；若显式传入当日日期，服务端按当前报价处理。历史 as_of_date 必须同时提供
日期范围，并只应用该日及之前实际生效的拆股和分红。
不返回公司资料或一致预期。

### 入参

- `requests` · 必填 · MarketDataRequestInput[] minItems=1 maxItems=20  一至二十个请求；每项包含 request_id、symbol，可选 asset_type、start_date、
end_date、as_of_date、adjusted、include_quote 和 include_daily_bars。日期范围必须成对
提供；历史范围以供应商实际覆盖为准。

#### MarketDataRequestInput

- `interval` · 可省略 · string enum=["1d", "5min"]  5min 查常规时段原始 OHLCV，仅传 symbol、request_id、interval 和起止日期（最多七个自然日）；若需填全字段，as_of_date=null，adjusted、include_quote、include_daily_bars 均为 false。长区间分析用 execute_python.datasets。
- `request_id` · 必填 · string   调用方提供的请求标识，响应中原样返回。
- `symbol` · 必填 · string   美股或 ETF 代码；VIX 支持指定日期范围的指数日线点位，不支持公司行动复权或当前报价。
- `asset_type` · 可省略 · string enum=["us_security", "crypto"]  BTC、ETH 未指定时按加密资产处理，平台不提供其报价。仅当用户明确要查同代码的美股或 ETF 时传 us_security；明确查询加密资产时传 crypto。其他美股、ETF 和 VIX 可省略。
- `start_date` · 可省略 · string 或 null   历史日线开始日期，格式 "YYYY-MM-DD"；必须与 end_date 同时传入。
- `end_date` · 可省略 · string 或 null   历史日线结束日期，格式 "YYYY-MM-DD"；必须与 start_date 同时传入。
- `as_of_date` · 可省略 · string 或 null   历史复权截至日期，格式 "YYYY-MM-DD"；默认今天。仅应用该日及之前实际生效的公司行动。
- `adjusted` · 可省略 · boolean   历史日线是否使用 XING 基于实际生效日计算的本地公司行动复权 OHLCV；默认 false，返回原始 OHLCV。
- `include_quote` · 可省略 · boolean   是否返回当前报价（有数据时含市值和报价时点）；无历史区间时默认 true。
- `include_daily_bars` · 可省略 · boolean   是否返回历史日线；有历史区间时默认 true。

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "MarketDataRequestInput": {
      "properties": {
        "interval": {
          "description": "5min 查常规时段原始 OHLCV，仅传 symbol、request_id、interval 和起止日期（最多七个自然日）；若需填全字段，as_of_date=null，adjusted、include_quote、include_daily_bars 均为 false。长区间分析用 execute_python.datasets。",
          "enum": [
            "1d",
            "5min"
          ],
          "type": "string"
        },
        "request_id": {
          "description": "调用方提供的请求标识，响应中原样返回。",
          "type": "string"
        },
        "symbol": {
          "description": "美股或 ETF 代码；VIX 支持指定日期范围的指数日线点位，不支持公司行动复权或当前报价。",
          "type": "string"
        },
        "asset_type": {
          "description": "BTC、ETH 未指定时按加密资产处理，平台不提供其报价。仅当用户明确要查同代码的美股或 ETF 时传 us_security；明确查询加密资产时传 crypto。其他美股、ETF 和 VIX 可省略。",
          "enum": [
            "us_security",
            "crypto"
          ],
          "type": "string"
        },
        "start_date": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "历史日线开始日期，格式 \"YYYY-MM-DD\"；必须与 end_date 同时传入。"
        },
        "end_date": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "历史日线结束日期，格式 \"YYYY-MM-DD\"；必须与 start_date 同时传入。"
        },
        "as_of_date": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "历史复权截至日期，格式 \"YYYY-MM-DD\"；默认今天。仅应用该日及之前实际生效的公司行动。"
        },
        "adjusted": {
          "description": "历史日线是否使用 XING 基于实际生效日计算的本地公司行动复权 OHLCV；默认 false，返回原始 OHLCV。",
          "type": "boolean"
        },
        "include_quote": {
          "description": "是否返回当前报价（有数据时含市值和报价时点）；无历史区间时默认 true。",
          "type": "boolean"
        },
        "include_daily_bars": {
          "description": "是否返回历史日线；有历史区间时默认 true。",
          "type": "boolean"
        }
      },
      "required": [
        "request_id",
        "symbol"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "description": "一至二十个请求；每项包含 request_id、symbol，可选 asset_type、start_date、\nend_date、as_of_date、adjusted、include_quote 和 include_daily_bars。日期范围必须成对\n提供；历史范围以供应商实际覆盖为准。",
      "items": {
        "$ref": "#/$defs/MarketDataRequestInput"
      },
      "maxItems": 20,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## get_event_calendar

查询财报公告、正式申报、除息、支付、拆股及未来财报排期。
日期按各事件原始日期筛选；SEC 受理时间不等于业绩公布时间。
decision_at 按 SEC 公开时刻和已保存的排期观测筛选，关键行动缺历史公告时间会明确拒绝。
coverage 表示各来源实际覆盖；空结果不证明没有事件，不保证找到首次公告。
earnings_scheduled 是供应商预计排期，不是已发生公告；仅从平台已保存的观测版本重放。
仅问预计财报时选择 earnings_scheduled；普通当前查询的 decision_at 为 null，不填空字符串或自行生成时点。
时刻或时区缺失不推算，排期消失不等于确认取消；受理时间与平台观测时间不同。

### 入参

- `requests` · 必填 · EventCalendarRequestInput[] minItems=1 maxItems=20  

#### EventCalendarRequestInput

- `request_id` · 必填 · string   调用方提供的请求标识。
- `symbol` · 必填 · string   美股或 ETF 代码。
- `start_date` · 必填 · string   事件日期范围起点 YYYY-MM-DD。
- `end_date` · 必填 · string   事件日期范围终点 YYYY-MM-DD；未来排期最多查询未来12个月。
- `decision_at` · 可省略 · string 或 null   普通当前查询为null；仅历史重放填写带时区决策时刻。SEC按受理时刻筛选，排期仅重放已保存观测，关键行动缺历史公告时刻则拒绝。
- `event_types` · 可省略 · string[] 或 null   预计财报排期用earnings_scheduled，已发生公告用earnings；null按日期范围自动选择。

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "EventCalendarRequestInput": {
      "properties": {
        "request_id": {
          "description": "调用方提供的请求标识。",
          "type": "string"
        },
        "symbol": {
          "description": "美股或 ETF 代码。",
          "type": "string"
        },
        "start_date": {
          "description": "事件日期范围起点 YYYY-MM-DD。",
          "type": "string"
        },
        "end_date": {
          "description": "事件日期范围终点 YYYY-MM-DD；未来排期最多查询未来12个月。",
          "type": "string"
        },
        "decision_at": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "普通当前查询为null；仅历史重放填写带时区决策时刻。SEC按受理时刻筛选，排期仅重放已保存观测，关键行动缺历史公告时刻则拒绝。"
        },
        "event_types": {
          "anyOf": [
            {
              "items": {
                "enum": [
                  "earnings",
                  "filing",
                  "dividend_ex",
                  "dividend_payment",
                  "split",
                  "earnings_scheduled"
                ],
                "type": "string"
              },
              "type": "array"
            },
            {
              "type": "null"
            }
          ],
          "description": "预计财报排期用earnings_scheduled，已发生公告用earnings；null按日期范围自动选择。"
        }
      },
      "required": [
        "request_id",
        "symbol",
        "start_date",
        "end_date"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "items": {
        "$ref": "#/$defs/EventCalendarRequestInput"
      },
      "maxItems": 20,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## execute_python

在无网络的 E2B 中受控执行通用 Python，不限定算法或回测返回格式。
Skill脚本和动态脚本使用相同入口；main(data, params)返回JSON对象。
已知已加载 Skill 的脚本路径和调用接口时，直接用 source_skill_files；脚本与行情 datasets
可以在同一次调用传入，无须提前抄脚本或取历史行情。报价等独立工具可在同轮发出。
datasets 和 tool_result_refs 互斥。脚本需要 bars、拆合股或多周期行情时，一次用 datasets 传齐，
普通技术计算用 include_actions=false，bars 默认已按拆合股前复权，不计分红，不要重复调整。
回测或脚本自行复权时设 include_actions=true，返回原始 bars 和 actions。tool_result_refs 的 data[key] 保留完整
工具结果（包括批量 results 外壳），即使 key 相同也不能直接当作 datasets 传给脚本。
引用 get_market_data 时，按 request_id 从 data[key]["results"] 选出对应结果 r。
r["daily_bars"]["data"] 和 r["intraday_bars"]["data"] 均为字典列表，直接逐行读 bar["close"]。
columns/rows 仅用于压缩模型预览，Python 输入和重试都用原列表。
datasets 的 bars 中，日线使用 date（日期），5min 使用 time（含时区的时间戳）。
同一计算目的默认执行一次。例如比较多个方案时，在 main 中调用所需模块，
用其返回值检查所有已知约束，算出各方案结果后一并返回。可预先写出的分支直接在代码内处理；
若下一步需要新输入或无法预先确定的判断，再另行调用。标准财务公式仍走 calculate_metrics。
两者均按已收盘的常规交易日取完整数据；5min 可在同一次执行中聚合为更长周期。
纯计算可省略数据引用。Skill不是必需条件，算法全部在脚本内执行。
失败结果提供 retry_execution_id 时，用该 ID 和修正后的代码重试。
若只返回 execution_id，修正后按普通调用重新提交必要输入。
ready只表示执行及JSON交付成功，不证明任意算法正确、无未来函数或回测有效；
仍需检查result中的业务状态。失败必须说明真实原因，不伪造数值。
只使用标准库，不联网、不安装依赖、不访问宿主文件或凭据。

### 入参

- `code` · 必填 · string   标准库源码，定义 main(data, params)->JSON对象。为同一目的所需的代码默认合并执行一次，可调用多个函数或模块，一次返回多个结果。
- `datasets` · 可省略 · ExecutionDateRange 或 ExecutionLookback[] 或 null default=null  行情输入：5min 用明确日期区间，可在脚本内按交易时段聚合成 5 分钟整数倍周期；1d 可用 as_of_date 和 lookback_bars 固定交易日窗口。已有取数工具结果用 tool_result_refs。不得与引用或 retry_execution_id 混用。
- `params_json` · 可省略 · string 或 null default=null  计算参数JSON对象字符串；纯计算可包含用户提供的数据。纠错重试必须省略，继承原参数。
- `files` · 可省略 · PythonSourceFile[] 或 null default=null  仅传新编写的辅助模块，path 为 Python 文件名，source 为完整可执行源码。已加载的技能脚本优先用 source_skill_files。
- `source_skill_files` · 可省略 · string[] 或 null default=null  已加载的 Skill 已给出路径及 Python 调用接口时，直接传 skills/<技能名>/<包内脚本.py>，无需先 Read。最多16个文件，连同入口代码共1 MiB。与 files、source_read_refs 三选一。
- `source_read_refs` · 可省略 · object 或 null default=null  仅复用已完整读取的源码。键为含 .py 后缀的沙箱文件名，值为本会话成功的 Read ID。勿为获取 ID 专门读取脚本。例如文件名 strategy.py，在 code 中先 import strategy，再调用 strategy.main。可与 datasets 合用。
- `tool_result_refs` · 可省略 · object 或 null default=null  输入名到当前会话已完成tool_call ID的映射，例如{"prices":"call_123"}。data[输入名]是工具原始返回结果，不要复制工具数据进参数或代码。
- `retry_execution_id` · 可省略 · string 或 null default=null  仅使用工具失败结果明确返回的 retry_execution_id。传该 ID 和修正后的代码即可继承原数据、参数及未替换的源码。

#### ExecutionDateRange

- `key` · 必填 · string pattern="^[A-Za-z][A-Za-z0-9_]{0,31}$"  脚本data中的数据集名，例如market、stock、benchmark。
- `symbol` · 必填 · string pattern="^[A-Za-z][A-Za-z0-9.-]{0,14}$"  股票代码。
- `interval` · 可省略 · string enum=["1d", "5min"]  
- `include_actions` · 可省略 · boolean   回测或脚本自行处理拆合股时传true，返回原价和公司行动。普通技术分析传false，默认由平台处理拆合股。
- `price_basis` · 可省略 · string 或 null   通常省略或传null。技术分析默认split_adjusted，仅按截至末日的拆合股调整价格和成交量，不计分红。明确需要原价时传raw。include_actions=true时仅允许原价。
- `financial_inputs` · 可省略 · FinancialBacktestInput[]   只声明策略实际需要的财务指标；量价计算省略或传空列表。
- `financial_missing_policy` · 可省略 · string enum=["reject", "cash"]  
- `earnings_lookback_days` · 可省略 · integer 或 null   仅公告后策略声明回看天数；其他脚本传null或省略，不能随便填1。
- `start_date` · 必填 · string   显式区间开始日YYYY-MM-DD；此结构不含as_of_date或lookback_bars。
- `end_date` · 必填 · string   区间截止日YYYY-MM-DD。日线和5分钟数据集只包含已收盘的常规交易日。

#### ExecutionLookback

- `key` · 必填 · string pattern="^[A-Za-z][A-Za-z0-9_]{0,31}$"  脚本data中的数据集名，例如market、stock、benchmark。
- `symbol` · 必填 · string pattern="^[A-Za-z][A-Za-z0-9.-]{0,14}$"  股票代码。
- `interval` · 可省略 · string enum=["1d", "5min"]  
- `include_actions` · 可省略 · boolean   回测或脚本自行处理拆合股时传true，返回原价和公司行动。普通技术分析传false，默认由平台处理拆合股。
- `price_basis` · 可省略 · string 或 null   通常省略或传null。技术分析默认split_adjusted，仅按截至末日的拆合股调整价格和成交量，不计分红。明确需要原价时传raw。include_actions=true时仅允许原价。
- `financial_inputs` · 可省略 · FinancialBacktestInput[]   只声明策略实际需要的财务指标；量价计算省略或传空列表。
- `financial_missing_policy` · 可省略 · string enum=["reject", "cash"]  
- `earnings_lookback_days` · 可省略 · integer 或 null   仅公告后策略声明回看天数；其他脚本传null或省略，不能随便填1。
- `as_of_date` · 必填 · string   日线回看窗口的截止日YYYY-MM-DD；此结构不含start_date或end_date。
- `lookback_bars` · 必填 · integer minimum=1 maximum=5000  实际交易日根数；技术分析示范使用400，不自动取最大值。

#### FinancialBacktestInput

- `metric` · 必填 · string   平台财务指标名，例如 Revenue、OperatingCashFlow。
- `basis` · 可省略 · string enum=["annual", "quarterly", "cumulative", "ttm"]  
- `period_count` · 可省略 · integer minimum=1 maximum=6  

#### PythonSourceFile

- `path` · 必填 · string   
- `source` · 必填 · string   

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "ExecutionDateRange": {
      "properties": {
        "key": {
          "description": "脚本data中的数据集名，例如market、stock、benchmark。",
          "pattern": "^[A-Za-z][A-Za-z0-9_]{0,31}$",
          "type": "string"
        },
        "symbol": {
          "description": "股票代码。",
          "pattern": "^[A-Za-z][A-Za-z0-9.-]{0,14}$",
          "type": "string"
        },
        "interval": {
          "enum": [
            "1d",
            "5min"
          ],
          "type": "string"
        },
        "include_actions": {
          "description": "回测或脚本自行处理拆合股时传true，返回原价和公司行动。普通技术分析传false，默认由平台处理拆合股。",
          "type": "boolean"
        },
        "price_basis": {
          "anyOf": [
            {
              "enum": [
                "raw",
                "split_adjusted"
              ],
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "通常省略或传null。技术分析默认split_adjusted，仅按截至末日的拆合股调整价格和成交量，不计分红。明确需要原价时传raw。include_actions=true时仅允许原价。"
        },
        "financial_inputs": {
          "description": "只声明策略实际需要的财务指标；量价计算省略或传空列表。",
          "items": {
            "$ref": "#/$defs/FinancialBacktestInput"
          },
          "type": "array"
        },
        "financial_missing_policy": {
          "enum": [
            "reject",
            "cash"
          ],
          "type": "string"
        },
        "earnings_lookback_days": {
          "anyOf": [
            {
              "maximum": 3660,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "description": "仅公告后策略声明回看天数；其他脚本传null或省略，不能随便填1。"
        },
        "start_date": {
          "description": "显式区间开始日YYYY-MM-DD；此结构不含as_of_date或lookback_bars。",
          "type": "string"
        },
        "end_date": {
          "description": "区间截止日YYYY-MM-DD。日线和5分钟数据集只包含已收盘的常规交易日。",
          "type": "string"
        }
      },
      "required": [
        "key",
        "symbol",
        "start_date",
        "end_date"
      ],
      "type": "object",
      "additionalProperties": false
    },
    "ExecutionLookback": {
      "properties": {
        "key": {
          "description": "脚本data中的数据集名，例如market、stock、benchmark。",
          "pattern": "^[A-Za-z][A-Za-z0-9_]{0,31}$",
          "type": "string"
        },
        "symbol": {
          "description": "股票代码。",
          "pattern": "^[A-Za-z][A-Za-z0-9.-]{0,14}$",
          "type": "string"
        },
        "interval": {
          "enum": [
            "1d",
            "5min"
          ],
          "type": "string"
        },
        "include_actions": {
          "description": "回测或脚本自行处理拆合股时传true，返回原价和公司行动。普通技术分析传false，默认由平台处理拆合股。",
          "type": "boolean"
        },
        "price_basis": {
          "anyOf": [
            {
              "enum": [
                "raw",
                "split_adjusted"
              ],
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "通常省略或传null。技术分析默认split_adjusted，仅按截至末日的拆合股调整价格和成交量，不计分红。明确需要原价时传raw。include_actions=true时仅允许原价。"
        },
        "financial_inputs": {
          "description": "只声明策略实际需要的财务指标；量价计算省略或传空列表。",
          "items": {
            "$ref": "#/$defs/FinancialBacktestInput"
          },
          "type": "array"
        },
        "financial_missing_policy": {
          "enum": [
            "reject",
            "cash"
          ],
          "type": "string"
        },
        "earnings_lookback_days": {
          "anyOf": [
            {
              "maximum": 3660,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "description": "仅公告后策略声明回看天数；其他脚本传null或省略，不能随便填1。"
        },
        "as_of_date": {
          "description": "日线回看窗口的截止日YYYY-MM-DD；此结构不含start_date或end_date。",
          "type": "string"
        },
        "lookback_bars": {
          "description": "实际交易日根数；技术分析示范使用400，不自动取最大值。",
          "maximum": 5000,
          "minimum": 1,
          "type": "integer"
        }
      },
      "required": [
        "key",
        "symbol",
        "as_of_date",
        "lookback_bars"
      ],
      "type": "object",
      "additionalProperties": false
    },
    "FinancialBacktestInput": {
      "properties": {
        "metric": {
          "description": "平台财务指标名，例如 Revenue、OperatingCashFlow。",
          "type": "string"
        },
        "basis": {
          "enum": [
            "annual",
            "quarterly",
            "cumulative",
            "ttm"
          ],
          "type": "string"
        },
        "period_count": {
          "maximum": 6,
          "minimum": 1,
          "type": "integer"
        }
      },
      "required": [
        "metric"
      ],
      "type": "object",
      "additionalProperties": false
    },
    "PythonSourceFile": {
      "properties": {
        "path": {
          "type": "string"
        },
        "source": {
          "type": "string"
        }
      },
      "required": [
        "path",
        "source"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "code": {
      "description": "标准库源码，定义 main(data, params)->JSON对象。为同一目的所需的代码默认合并执行一次，可调用多个函数或模块，一次返回多个结果。",
      "type": "string"
    },
    "datasets": {
      "anyOf": [
        {
          "items": {
            "anyOf": [
              {
                "$ref": "#/$defs/ExecutionDateRange"
              },
              {
                "$ref": "#/$defs/ExecutionLookback"
              }
            ]
          },
          "maxItems": 8,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "行情输入：5min 用明确日期区间，可在脚本内按交易时段聚合成 5 分钟整数倍周期；1d 可用 as_of_date 和 lookback_bars 固定交易日窗口。已有取数工具结果用 tool_result_refs。不得与引用或 retry_execution_id 混用。"
    },
    "params_json": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "计算参数JSON对象字符串；纯计算可包含用户提供的数据。纠错重试必须省略，继承原参数。"
    },
    "files": {
      "anyOf": [
        {
          "items": {
            "$ref": "#/$defs/PythonSourceFile"
          },
          "maxItems": 16,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "仅传新编写的辅助模块，path 为 Python 文件名，source 为完整可执行源码。已加载的技能脚本优先用 source_skill_files。"
    },
    "source_skill_files": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "maxItems": 16,
          "minItems": 1,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "已加载的 Skill 已给出路径及 Python 调用接口时，直接传 skills/<技能名>/<包内脚本.py>，无需先 Read。最多16个文件，连同入口代码共1 MiB。与 files、source_read_refs 三选一。"
    },
    "source_read_refs": {
      "anyOf": [
        {
          "additionalProperties": {
            "type": "string"
          },
          "maxProperties": 16,
          "type": "object"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "仅复用已完整读取的源码。键为含 .py 后缀的沙箱文件名，值为本会话成功的 Read ID。勿为获取 ID 专门读取脚本。例如文件名 strategy.py，在 code 中先 import strategy，再调用 strategy.main。可与 datasets 合用。"
    },
    "tool_result_refs": {
      "anyOf": [
        {
          "additionalProperties": {
            "type": "string"
          },
          "maxProperties": 8,
          "type": "object"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "输入名到当前会话已完成tool_call ID的映射，例如{\"prices\":\"call_123\"}。data[输入名]是工具原始返回结果，不要复制工具数据进参数或代码。"
    },
    "retry_execution_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "仅使用工具失败结果明确返回的 retry_execution_id。传该 ID 和修正后的代码即可继承原数据、参数及未替换的源码。"
    }
  },
  "required": [
    "code"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## get_consensus_estimates

批量获取收入与 EPS 一致预期。
每项返回实际 provider、期间、预期区间、分析师数量、来源和采集时间。
EPS 与营收分别携带币种、每股/报告口径及单位验证状态；未验证单位不得推断。
当前由 Alpha Vantage 提供，provider 只支持 auto 或 alpha_vantage。
只提供当前共识快照；若传入 as_of_date，严格历史
回放会返回 unavailable_for_strict_pit，绝不会把今天的预期写成历史预期。

### 入参

- `requests` · 必填 · ConsensusEstimateRequestInput[] minItems=1 maxItems=20  一至二十个请求；每项包含 request_id、symbol，可选 period、
year、quarter、limit、provider 和 as_of_date。

#### ConsensusEstimateRequestInput

- `request_id` · 必填 · string   调用方提供的请求标识，响应中原样返回。
- `symbol` · 必填 · string   美股代码。
- `period` · 可省略 · string enum=["annual", "quarter"]  财务期间类型；省略时，有 quarter 则使用 quarter，否则使用 annual。显式 annual 不得同时传 quarter。
- `limit` · 可省略 · integer minimum=1 maximum=20  最多返回的期间数，默认 5。
- `year` · 可省略 · integer 或 null   用户明确指定的四位财年，例如 2026；查询最新期间时省略或传 null，不得填写 0、1 等占位值。
- `quarter` · 可省略 · integer 或 null   财季，范围 1 至 4；年度查询省略或传 null。指定财季后省略 period 会按季度查询，与显式 period=annual 互斥。
- `as_of_date` · 可省略 · string 或 null   历史时点（YYYY-MM-DD）。当前一致预期供应商没有可查询的历史版本；传入后会明确返回 unavailable_for_strict_pit，不会用当前修订值替代。查询当前数据时省略或传 null，不传空字符串。
- `provider` · 可省略 · string enum=["auto", "alpha_vantage"]  一致预期由 Alpha Vantage 提供；省略或 auto 均选择 Alpha Vantage，不支持指定 FMP。

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "ConsensusEstimateRequestInput": {
      "description": "Company-research request restricted to current consensus snapshots.",
      "properties": {
        "request_id": {
          "description": "调用方提供的请求标识，响应中原样返回。",
          "type": "string"
        },
        "symbol": {
          "description": "美股代码。",
          "type": "string"
        },
        "period": {
          "description": "财务期间类型；省略时，有 quarter 则使用 quarter，否则使用 annual。显式 annual 不得同时传 quarter。",
          "enum": [
            "annual",
            "quarter"
          ],
          "type": "string"
        },
        "limit": {
          "description": "最多返回的期间数，默认 5。",
          "maximum": 20,
          "minimum": 1,
          "type": "integer"
        },
        "year": {
          "anyOf": [
            {
              "maximum": 2100,
              "minimum": 1900,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "description": "用户明确指定的四位财年，例如 2026；查询最新期间时省略或传 null，不得填写 0、1 等占位值。"
        },
        "quarter": {
          "anyOf": [
            {
              "maximum": 4,
              "minimum": 1,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "description": "财季，范围 1 至 4；年度查询省略或传 null。指定财季后省略 period 会按季度查询，与显式 period=annual 互斥。"
        },
        "as_of_date": {
          "anyOf": [
            {
              "pattern": "^\\d{4}-\\d{2}-\\d{2}$",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "历史时点（YYYY-MM-DD）。当前一致预期供应商没有可查询的历史版本；传入后会明确返回 unavailable_for_strict_pit，不会用当前修订值替代。查询当前数据时省略或传 null，不传空字符串。"
        },
        "provider": {
          "description": "一致预期由 Alpha Vantage 提供；省略或 auto 均选择 Alpha Vantage，不支持指定 FMP。",
          "enum": [
            "auto",
            "alpha_vantage"
          ],
          "type": "string"
        }
      },
      "required": [
        "request_id",
        "symbol"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "description": "一至二十个请求；每项包含 request_id、symbol，可选 period、\nyear、quarter、limit、provider 和 as_of_date。",
      "items": {
        "$ref": "#/$defs/ConsensusEstimateRequestInput"
      },
      "maxItems": 20,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## get_earnings_call_transcripts

批量获取指定财季的财报电话会文字稿。
自动模式优先使用 Alpha Vantage 的逐发言文字稿；只有 Alpha Vantage 无法返回时，
才回退至 FMP。查一句原话优先传 find_text（发言人姓名或原文关键词），每段最多
1,600 字符。未命中仅表示该字串未找到。核实归属后引用；勿把他人介绍当作本人发言。
用户要“一句原话”时只引一句文字稿原文。附翻译时，先列原文，再另起一行标“译文”；
只要中文翻译时仅列“译文”。概述或译文不得标成原话。
通读时省略 find_text，每页最多 20,000 字符，可按 next_offset 续读至末尾。

### 入参

- `requests` · 必填 · EarningsCallTranscriptRequestInput[] minItems=1 maxItems=20  一至二十个请求；每项必须包含 request_id、symbol、year 和 quarter。

#### EarningsCallTranscriptRequestInput

- `request_id` · 必填 · string   调用方提供的请求标识，响应中原样返回。
- `symbol` · 必填 · string   美股代码。
- `year` · 必填 · integer minimum=1900 maximum=2100  财报电话会所属的真实四位财年，例如 2026；不得填写 0、1 等占位值。
- `quarter` · 必填 · integer minimum=1 maximum=4  财报电话会所属财季。
- `find_text` · 可省略 · string pattern="\\S" minLength=1 maxLength=120  查原话传发言人姓名或原文关键词（通常为英文），忽略大小写，返回命中处上下文。
- `offset` · 可省略 · integer minimum=0  从此字符位置开始阅读或检索；后续页使用返回的 next_offset。
- `provider` · 可省略 · string enum=["auto", "fmp", "alpha_vantage"]  省略或 auto 时先使用 Alpha Vantage，不可用时回退 FMP；显式指定时只使用该供应商。

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "EarningsCallTranscriptRequestInput": {
      "properties": {
        "request_id": {
          "description": "调用方提供的请求标识，响应中原样返回。",
          "type": "string"
        },
        "symbol": {
          "description": "美股代码。",
          "type": "string"
        },
        "year": {
          "description": "财报电话会所属的真实四位财年，例如 2026；不得填写 0、1 等占位值。",
          "maximum": 2100,
          "minimum": 1900,
          "type": "integer"
        },
        "quarter": {
          "description": "财报电话会所属财季。",
          "maximum": 4,
          "minimum": 1,
          "type": "integer"
        },
        "find_text": {
          "description": "查原话传发言人姓名或原文关键词（通常为英文），忽略大小写，返回命中处上下文。",
          "maxLength": 120,
          "minLength": 1,
          "pattern": "\\S",
          "type": "string"
        },
        "offset": {
          "description": "从此字符位置开始阅读或检索；后续页使用返回的 next_offset。",
          "minimum": 0,
          "type": "integer"
        },
        "provider": {
          "description": "省略或 auto 时先使用 Alpha Vantage，不可用时回退 FMP；显式指定时只使用该供应商。",
          "enum": [
            "auto",
            "fmp",
            "alpha_vantage"
          ],
          "type": "string"
        }
      },
      "required": [
        "request_id",
        "symbol",
        "year",
        "quarter"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "description": "一至二十个请求；每项必须包含 request_id、symbol、year 和 quarter。",
      "items": {
        "$ref": "#/$defs/EarningsCallTranscriptRequestInput"
      },
      "maxItems": 20,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## get_valuation_metrics

批量获取企业价值、Trailing P/E、Forward P/E 与关键估值指标。
每项返回统一币种后的 EV、市值、现金与债务，以及已筛选的估值指标：TTM/Forward
P/E、EV/Sales、EV/EBITDA、EV/FCF、EV/OCF、P/S、P/FCF、P/OCF、P/B、收益率、
FCF Yield、ROIC、股息率和每股股利。不会向 Agent 透传 FMP 的周转、杠杆等非估值
原始字段。
EV 返回的市值属于估值快照，日期见对应数据行。仅查询当前市值时使用 get_market_data。

### 入参

- `requests` · 必填 · ValuationRequestInput[] minItems=1 maxItems=20  一至二十个请求；每项包含 request_id、symbol，可选 period、
limit 和 provider。该工具组合的是当前市场快照与当前/TTM 估值；不接受
year 或 quarter 历史请求，以免混用不同日期的市场价格和财务数据。

#### ValuationRequestInput

- `request_id` · 必填 · string   调用方提供的请求标识，响应中原样返回。
- `symbol` · 必填 · string   美股代码。
- `period` · 可省略 · string enum=["annual", "quarter"]  
- `limit` · 可省略 · integer minimum=1 maximum=20  
- `provider` · 可省略 · string enum=["auto", "fmp"]  估值主体数据由 FMP 提供；省略或 auto 均选择 FMP。一致预期部分独立使用 Alpha Vantage。

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "ValuationRequestInput": {
      "description": "Current valuation request only; historical valuation is unavailable.",
      "properties": {
        "request_id": {
          "description": "调用方提供的请求标识，响应中原样返回。",
          "type": "string"
        },
        "symbol": {
          "description": "美股代码。",
          "type": "string"
        },
        "period": {
          "enum": [
            "annual",
            "quarter"
          ],
          "type": "string"
        },
        "limit": {
          "maximum": 20,
          "minimum": 1,
          "type": "integer"
        },
        "provider": {
          "description": "估值主体数据由 FMP 提供；省略或 auto 均选择 FMP。一致预期部分独立使用 Alpha Vantage。",
          "enum": [
            "auto",
            "fmp"
          ],
          "type": "string"
        }
      },
      "required": [
        "request_id",
        "symbol"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "description": "一至二十个请求；每项包含 request_id、symbol，可选 period、\nlimit 和 provider。该工具组合的是当前市场快照与当前/TTM 估值；不接受\nyear 或 quarter 历史请求，以免混用不同日期的市场价格和财务数据。",
      "items": {
        "$ref": "#/$defs/ValuationRequestInput"
      },
      "maxItems": 20,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## get_macro_indicators

批量获取允许清单内的美国官方宏观与行业指标。
每项返回 ALFRED vintage provider、原始发布机构、series ID、单位、频率、季调
状态、观测值和采集时间；结果顺序与请求一致，部分失败不丢弃成功项。
“最近三个月”取最近三个已发布月度观测，仅传 limit=3；明确指定起止月份
或历史可得时点时，才传相应日期。

### 入参

- `requests` · 必填 · MacroIndicatorRequestInput[] minItems=1 maxItems=20  一至二十个请求；每项包含 request_id、indicator，可选观测
日期范围、as_of_date（ALFRED vintage）和 limit。indicator 只能使用
Schema 中的允许清单。

#### MacroIndicatorRequestInput

- `request_id` · 必填 · string   调用方提供的请求标识，响应中原样返回。
- `indicator` · 必填 · string enum=["federal_funds_rate", "industrial_production", "bea_corporate_profits", "bls_cpi_all_urban", "bls_manufacturing_employment"]  
- `start_date` · 可省略 · string 或 null   
- `end_date` · 可省略 · string 或 null   
- `as_of_date` · 可省略 · string 或 null   最新数据传 null 或省略。只有用户明确指定历史时点才填写该日期。
- `limit` · 可省略 · integer minimum=1 maximum=100  

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "MacroIndicatorRequestInput": {
      "properties": {
        "request_id": {
          "description": "调用方提供的请求标识，响应中原样返回。",
          "type": "string"
        },
        "indicator": {
          "enum": [
            "federal_funds_rate",
            "industrial_production",
            "bea_corporate_profits",
            "bls_cpi_all_urban",
            "bls_manufacturing_employment"
          ],
          "type": "string"
        },
        "start_date": {
          "anyOf": [
            {
              "pattern": "^\\d{4}-\\d{2}-\\d{2}$",
              "type": "string"
            },
            {
              "type": "null"
            }
          ]
        },
        "end_date": {
          "anyOf": [
            {
              "pattern": "^\\d{4}-\\d{2}-\\d{2}$",
              "type": "string"
            },
            {
              "type": "null"
            }
          ]
        },
        "as_of_date": {
          "anyOf": [
            {
              "pattern": "^\\d{4}-\\d{2}-\\d{2}$",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "description": "最新数据传 null 或省略。只有用户明确指定历史时点才填写该日期。"
        },
        "limit": {
          "maximum": 100,
          "minimum": 1,
          "type": "integer"
        }
      },
      "required": [
        "request_id",
        "indicator"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "description": "一至二十个请求；每项包含 request_id、indicator，可选观测\n日期范围、as_of_date（ALFRED vintage）和 limit。indicator 只能使用\nSchema 中的允许清单。",
      "items": {
        "$ref": "#/$defs/MacroIndicatorRequestInput"
      },
      "maxItems": 20,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## calculate_metrics

从会话证据集批量计算确定性财务指标。
比较多家公司的同一指标时，把这些公司的证据集放进同一个 evidence_set_ids 数组，
例如 {"evidence_set_ids":["id1","id2"],"metrics":["gross_margin"]}。
单家公司用 evidence_set_id。二选一。模型不得复制财务数值、期间或来源 URL。

period_count 只控制已有年度、季度口径各返回多少期。需要 FY 全年自由现金流时，
先在同一批 query_cold_data 查询目标 FY 的 OperatingCashFlow 和 CapitalExpenditures。
若某期返回 missing_input，按同一报告期只补查缺少的事实，然后沿用证据集。

每项返回计算状态、公式版本、输入期间、来源和结果。

### 入参

- `metrics` · 必填 · string[] minItems=1 maxItems=64  直接从 evidence_set_id 计算的派生指标标准名，例如 free_cash_flow、gross_margin、net_margin；不得重复传入事实数值和来源。
- `period_count` · 可省略 · integer default=1 minimum=1 maximum=5  每种已提供报告期间返回的最近期数，默认 1。Q2/Q3 按 SEC 披露的累计期间口径计算；本工具不自行拆分为单季度。
- `evidence_set_id` · 可省略 · string 或 null default=null  单家公司由 query_cold_data 返回的证据集 ID。
- `evidence_set_ids` · 可省略 · string[] 或 null default=null  比较多家公司时一次提交其各自的证据集 ID，所有证据集使用相同 metrics。

<details><summary>完整输入 Schema</summary>

```json
{
  "properties": {
    "metrics": {
      "description": "直接从 evidence_set_id 计算的派生指标标准名，例如 free_cash_flow、gross_margin、net_margin；不得重复传入事实数值和来源。",
      "items": {
        "type": "string"
      },
      "maxItems": 64,
      "minItems": 1,
      "type": "array"
    },
    "period_count": {
      "default": 1,
      "description": "每种已提供报告期间返回的最近期数，默认 1。Q2/Q3 按 SEC 披露的累计期间口径计算；本工具不自行拆分为单季度。",
      "maximum": 5,
      "minimum": 1,
      "type": "integer"
    },
    "evidence_set_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "单家公司由 query_cold_data 返回的证据集 ID。"
    },
    "evidence_set_ids": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "maxItems": 12,
          "minItems": 1,
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "比较多家公司时一次提交其各自的证据集 ID，所有证据集使用相同 metrics。"
    }
  },
  "required": [
    "metrics"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## calculate_arithmetic

批量四则运算，一次调用可返回多个结果。
先列出回答需要展示的计算结果，再用一次调用提交整个 requests 数组。每个结果一个唯一 request_id；
只需要一个结果就传一项。例如要展示 A 和 B，就传两项：A 的 steps 算到 A，B 的 steps 算到 B。
每项只把最后一步作为该项的结果，前序步骤用于中间计算。每项各有 1–12 步，可复用步骤名，
引用仅限同一 request_id 的前序步骤。例如 stop 项的 stop_value 不能供另一项写 $stop_value。
如果止损 321.30 在调用前已知，直接传数值；如果要在本批算出，就在每个需要它的项里
先计算 stop_value，再在该项后续步骤引用 $stop_value。
results 按输入顺序返回各 request_id 的最终值或错误。
此前工具已给出的结果直接使用。输入变化时只补算受影响的结果。
比率同时返回小数和百分比，无需再乘 100。收入同比、毛利率等已登记指标使用 calculate_metrics。

### 入参

- `requests` · 必填 · ArithmeticRequestInput[] minItems=1 maxItems=20  

#### ArithmeticRequestInput

- `request_id` · 必填 · string   此结果的唯一标识，如 a 或 b。
- `steps` · 必填 · ArithmeticStepInput[] minItems=1 maxItems=12  仅在本任务内引用前序步骤。最后一步给出此任务的结果。

#### ArithmeticStepInput

- `id` · 必填 · string minLength=1 maxLength=64  当前 requests 项的 steps 内唯一的步骤 ID。
- `operation` · 必填 · string enum=["add", "subtract", "multiply", "divide"]  仅允许加、减、乘、除。
- `left` · 必填 · number 或 string   左操作数：数值，或当前 request_id 的 steps 内在本步之前定义的 $步骤ID。
- `right` · 必填 · number 或 string   右操作数：数值，或当前 request_id 的 steps 内在本步之前定义的 $步骤ID。

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "ArithmeticRequestInput": {
      "properties": {
        "request_id": {
          "description": "此结果的唯一标识，如 a 或 b。",
          "type": "string"
        },
        "steps": {
          "description": "仅在本任务内引用前序步骤。最后一步给出此任务的结果。",
          "items": {
            "$ref": "#/$defs/ArithmeticStepInput"
          },
          "maxItems": 12,
          "minItems": 1,
          "type": "array"
        }
      },
      "required": [
        "request_id",
        "steps"
      ],
      "type": "object",
      "additionalProperties": false
    },
    "ArithmeticStepInput": {
      "description": "A single safe arithmetic operation over numbers and earlier steps.",
      "properties": {
        "id": {
          "description": "当前 requests 项的 steps 内唯一的步骤 ID。",
          "maxLength": 64,
          "minLength": 1,
          "type": "string"
        },
        "operation": {
          "description": "仅允许加、减、乘、除。",
          "enum": [
            "add",
            "subtract",
            "multiply",
            "divide"
          ],
          "type": "string"
        },
        "left": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "pattern": "^\\$([A-Za-z][A-Za-z0-9_-]{0,63})$",
              "type": "string"
            }
          ],
          "description": "左操作数：数值，或当前 request_id 的 steps 内在本步之前定义的 $步骤ID。"
        },
        "right": {
          "anyOf": [
            {
              "type": "number"
            },
            {
              "pattern": "^\\$([A-Za-z][A-Za-z0-9_-]{0,63})$",
              "type": "string"
            }
          ],
          "description": "右操作数：数值，或当前 request_id 的 steps 内在本步之前定义的 $步骤ID。"
        }
      },
      "required": [
        "id",
        "operation",
        "left",
        "right"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "requests": {
      "items": {
        "$ref": "#/$defs/ArithmeticRequestInput"
      },
      "maxItems": 20,
      "minItems": 1,
      "type": "array"
    }
  },
  "required": [
    "requests"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## find_personal_resources

Search the signed-in user's resources. query is a literal resource name, symbol or
title fragment. To list all resources of a type, pass query="" (never "全部个人技能",
"我的技能", or "all"). For "列出我创建的个人技能" use query="", resource_type="skill",
select_target=false and for_edit=false. Expert IDs remain stable after edits.
Use bindable_skill to find new bindings among active system Skills and installed personal Skills.
Both kinds can be bound together. For bindable_skill, set binding_source="system" or
"personal" when the user specifies that source. Otherwise omit it. For
uninstalled_personal_skills relay the installation guidance as an action for an
existing Skill, never as confirmation that this turn created it.
For “刚建的技能” use resource_type=skill, for_edit=true and the creation's
skill_proposal_id from this conversation. Its live status determines the edit target.
For editing a report, use report, for_edit=true and select_target=false. First scope by
report_symbol when the ticker is known. For “KO 快速研报” pass report_symbol="KO"
and query="快速研报"; for “我的 KO 研报” use query="". Section names and editing
instructions are not title qualifiers. If unsure of the company spelling, search the
provided name without guessing a ticker. One match includes current
content and base_version_id: propose immediately from that content. Multiple matches
display a picker; stop and wait. When exact_match=false, the picker shows alternatives:
wait for selection even if only one is listed. If resources is empty, ask for clarification.
For personal Skill edits use resource_type=skill, for_edit=true, select_target=false
with the named Skill. A unique match returns its ID, draft-aware content and baseline:
propose directly. For descriptions/instructions use SKILL.md. For an explicitly named
attachment use its relative Markdown path; if the attachment is unspecified, pass
skill_path=null for editable paths only and clarify. With multiple matches wait for
the picker; with no matches clarify. For browsing use for_edit=false (metadata only).
New Skills don't need an edit lookup. skill_path applies only to personal Skills.
Set select_target=true when the user hasn't identified a Skill: the chat displays
a searchable picker. End the turn and wait for their selection in that case.
System Skills are read-only. Do not substitute a personal copy for a system Skill.

### 入参

- `query` · 必填 · string   
- `select_target` · 必填 · boolean   
- `resource_type` · 可省略 · string default="skill" enum=["skill", "expert", "report", "bindable_skill"]  
- `for_edit` · 可省略 · boolean default=false  
- `skill_path` · 可省略 · string 或 null default="SKILL.md"  
- `report_symbol` · 可省略 · string 或 null default=null  
- `skill_proposal_id` · 可省略 · string 或 null default=null  
- `binding_source` · 可省略 · string 或 null default=null  

<details><summary>完整输入 Schema</summary>

```json
{
  "properties": {
    "query": {
      "type": "string"
    },
    "select_target": {
      "type": "boolean"
    },
    "resource_type": {
      "default": "skill",
      "enum": [
        "skill",
        "expert",
        "report",
        "bindable_skill"
      ],
      "type": "string"
    },
    "for_edit": {
      "default": false,
      "type": "boolean"
    },
    "skill_path": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": "SKILL.md"
    },
    "report_symbol": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "skill_proposal_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "binding_source": {
      "anyOf": [
        {
          "enum": [
            "system",
            "personal"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    }
  },
  "required": [
    "query",
    "select_target"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## read_personal_skill_file

Read a personal Skill's Markdown file by known skill_id after selection or to inspect an attachment.
Null path lists editable paths only. Skip this call when search already returned
the required file and baseline.

### 入参

- `skill_id` · 必填 · integer   
- `path` · 可省略 · string 或 null default="SKILL.md"  

<details><summary>完整输入 Schema</summary>

```json
{
  "properties": {
    "skill_id": {
      "type": "integer"
    },
    "path": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": "SKILL.md"
    }
  },
  "required": [
    "skill_id"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## propose_skill_change

Create a reviewable Diff in chat, never install or publish. For a new Skill use null
skill_id, empty baseline, and a complete SKILL.md with name and description in YAML
frontmatter. The name is a stable identifier matching ^[a-z0-9][a-z0-9-]*$.
If the user describes the Skill in Chinese without specifying an identifier,
choose a descriptive slug such as quick-company-analysis; keep the description
and body in the user's language. If the user supplies a Chinese title for a new
Skill, preserve that title in frontmatter display_name. Existing Skill edits can
update existing Markdown files only; explain this if asked to add an attachment.
For edits keep the existing name and use
the exact 64-character hex token from the returned "baseline" field for baseline.
Put the revised content in files; never pass Markdown as baseline. If the version
changed, read again by known skill_id before revising the proposal.
After reading an existing Skill, use previous_proposal_id=null for a fresh edit
(including edits to a saved draft). An empty pending_proposal_ids means ALWAYS use null,
even if chat history mentions an older card. Only pass a previous ID when revising
that specific still-pending card. For a pending creation use its proposal ID. The user
reviews the Diff and applies/rejects in the card. Don't claim it was saved or repeat file contents.
For a creation, include creation_receipt in your reply. Translate the sentence if needed,
preserving the exact Skill identifier.

### 入参

- `skill_id` · 必填 · integer 或 null   
- `baseline` · 必填 · string   
- `files` · 必填 · SkillAssistantFile[] minItems=1  
- `previous_proposal_id` · 必填 · string 或 null   

#### SkillAssistantFile

- `path` · 必填 · string minLength=1 maxLength=512  
- `content` · 必填 · string minLength=1 maxLength=262144  

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "SkillAssistantFile": {
      "properties": {
        "path": {
          "maxLength": 512,
          "minLength": 1,
          "type": "string"
        },
        "content": {
          "maxLength": 262144,
          "minLength": 1,
          "type": "string"
        }
      },
      "required": [
        "path",
        "content"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "skill_id": {
      "anyOf": [
        {
          "type": "integer"
        },
        {
          "type": "null"
        }
      ]
    },
    "baseline": {
      "type": "string"
    },
    "files": {
      "items": {
        "$ref": "#/$defs/SkillAssistantFile"
      },
      "minItems": 1,
      "type": "array"
    },
    "previous_proposal_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ]
    }
  },
  "required": [
    "skill_id",
    "baseline",
    "files",
    "previous_proposal_id"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## read_personal_expert

Read an expert when the user asks about its configuration or the edit depends on its
existing values (e.g. removing just one binding). Explicit field replacements, including
clearing all bindings, can go directly to propose_agent_change with the current ID.

### 入参

- `agent_id` · 必填 · string   

<details><summary>完整输入 Schema</summary>

```json
{
  "properties": {
    "agent_id": {
      "type": "string"
    }
  },
  "required": [
    "agent_id"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## propose_agent_change

Propose creating or editing the user's personal expert. Null agent_id creates:
supply a name and a nonempty system_prompt describing the requested role.
Use the known expert ID or resolve it with find_personal_resources (expert).
Revisions of a still-pending proposal
use its original agent_id and previous_proposal_id instead.
With a unique current match and explicit replacements, propose directly. This tool reads
current settings, preserves null fields and builds the Diff. To clear all bindings pass
skill_ids=[]; no configuration read or skill catalog lookup is needed.
For follow-ups supply the last pending expert proposal ID. Ask the user to review the card.

### 入参

- `agent_id` · 必填 · string 或 null   
- `name` · 必填 · string 或 null   
- `description` · 必填 · string 或 null   
- `system_prompt` · 必填 · string 或 null   
- `skill_ids` · 必填 · integer[] 或 null   
- `previous_proposal_id` · 必填 · string 或 null   

<details><summary>完整输入 Schema</summary>

```json
{
  "properties": {
    "agent_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ]
    },
    "name": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ]
    },
    "description": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ]
    },
    "system_prompt": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ]
    },
    "skill_ids": {
      "anyOf": [
        {
          "items": {
            "type": "integer"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ]
    },
    "previous_proposal_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ]
    }
  },
  "required": [
    "agent_id",
    "name",
    "description",
    "system_prompt",
    "skill_ids",
    "previous_proposal_id"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## read_personal_report

Read the user's published report for editing; return authoritative version and Markdown.

### 入参

- `report_id` · 必填 · integer   

<details><summary>完整输入 Schema</summary>

```json
{
  "properties": {
    "report_id": {
      "type": "integer"
    }
  },
  "required": [
    "report_id"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## propose_report_edit

Propose localized edits using content and base_version_id from report search or read. Each
original_text must match once in the latest candidate. To edit the opening, anchor to
body text below the top-level title; changes containing the H1 are rejected. Preserve evidence and headings.
To move a whole section, pass move_section, relative_to and position (before/after)
with exact H2 titles excluding ##. The platform moves its original Markdown and subsections.
For a revision of a pending suggestion pass its ID. User applies and publishes in chat.

### 入参

- `report_id` · 必填 · integer   
- `base_version_id` · 必填 · integer   
- `changes` · 必填 · ReportEditChange 或 ReportSectionMove[] maxItems=50  
- `previous_proposal_id` · 必填 · string 或 null   

#### ReportEditChange

- `original_text` · 必填 · string minLength=1  
- `replacement_markdown` · 必填 · string minLength=1  

#### ReportSectionMove

- `move_section` · 必填 · string minLength=1  Exact level-two heading text to move
- `relative_to` · 必填 · string minLength=1  Exact destination level-two heading text
- `position` · 必填 · string enum=["before", "after"]  

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "ReportEditChange": {
      "properties": {
        "original_text": {
          "minLength": 1,
          "type": "string"
        },
        "replacement_markdown": {
          "minLength": 1,
          "type": "string"
        }
      },
      "required": [
        "original_text",
        "replacement_markdown"
      ],
      "type": "object",
      "additionalProperties": false
    },
    "ReportSectionMove": {
      "properties": {
        "move_section": {
          "description": "Exact level-two heading text to move",
          "minLength": 1,
          "type": "string"
        },
        "relative_to": {
          "description": "Exact destination level-two heading text",
          "minLength": 1,
          "type": "string"
        },
        "position": {
          "enum": [
            "before",
            "after"
          ],
          "type": "string"
        }
      },
      "required": [
        "move_section",
        "relative_to",
        "position"
      ],
      "type": "object",
      "additionalProperties": false
    }
  },
  "properties": {
    "report_id": {
      "type": "integer"
    },
    "base_version_id": {
      "type": "integer"
    },
    "changes": {
      "items": {
        "anyOf": [
          {
            "$ref": "#/$defs/ReportEditChange"
          },
          {
            "$ref": "#/$defs/ReportSectionMove"
          }
        ]
      },
      "maxItems": 50,
      "type": "array"
    },
    "previous_proposal_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ]
    }
  },
  "required": [
    "report_id",
    "base_version_id",
    "changes",
    "previous_proposal_id"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>


## propose_stock_screen

Preview editable stock screening conditions for user review; show the run button.
For a threshold-only follow-up, copy the verified spec from this conversation,
change only the requested value and call this tool directly. Consult
get_stock_screening_catalog for new or unverified criteria, including changes
of metric or basis. For numeric financial thresholds default to TTM when supported.
Clarify metrics or conditions that remain ambiguous,
never silently drop conditions. When the user asks to prepare/revise a screen or to
review before running, use this tool and wait. Direct screening remains available.

### 入参

- `spec` · 必填 · ScreenSpec   

#### AnnualPE

- `kind` · 必填 · string const="valuation"  
- `metric` · 必填 · string const="annual_pe"  

#### Condition

- `left` · 必填 · FinancialFactor 或 TechnicalFactor 或 AnnualPE   
- `op` · 必填 · string enum=["gt", "gte", "lt", "lte", "eq"]  
- `right` · 必填 · FinancialFactor 或 TechnicalFactor 或 AnnualPE 或 number 或 string   

#### FinancialFactor

- `kind` · 必填 · string const="financial"  
- `metric` · 必填 · string   
- `basis` · 必填 · string enum=["annual", "quarterly", "ttm", "instant"]  
- `unit` · 可省略 · string 或 null default=null  

#### ScreenSpec

- `conditions` · 必填 · Condition[] minItems=1 maxItems=20  
- `match` · 可省略 · string default="all" enum=["all", "any"]  

#### TechnicalFactor

- `kind` · 必填 · string const="technical"  
- `metric` · 必填 · string   
- `period` · 可省略 · integer 或 null default=null  
- `fast` · 可省略 · integer 或 null default=null  
- `slow` · 可省略 · integer 或 null default=null  
- `signal` · 可省略 · integer 或 null default=null  
- `deviations` · 可省略 · number 或 null default=null  
- `component` · 可省略 · string 或 null default=null  

<details><summary>完整输入 Schema</summary>

```json
{
  "$defs": {
    "AnnualPE": {
      "additionalProperties": false,
      "properties": {
        "kind": {
          "const": "valuation",
          "type": "string"
        },
        "metric": {
          "const": "annual_pe",
          "type": "string"
        }
      },
      "required": [
        "kind",
        "metric"
      ],
      "type": "object"
    },
    "Condition": {
      "additionalProperties": false,
      "properties": {
        "left": {
          "discriminator": {
            "mapping": {
              "financial": "#/$defs/FinancialFactor",
              "technical": "#/$defs/TechnicalFactor",
              "valuation": "#/$defs/AnnualPE"
            },
            "propertyName": "kind"
          },
          "oneOf": [
            {
              "$ref": "#/$defs/FinancialFactor"
            },
            {
              "$ref": "#/$defs/TechnicalFactor"
            },
            {
              "$ref": "#/$defs/AnnualPE"
            }
          ]
        },
        "op": {
          "enum": [
            "gt",
            "gte",
            "lt",
            "lte",
            "eq"
          ],
          "type": "string"
        },
        "right": {
          "anyOf": [
            {
              "discriminator": {
                "mapping": {
                  "financial": "#/$defs/FinancialFactor",
                  "technical": "#/$defs/TechnicalFactor",
                  "valuation": "#/$defs/AnnualPE"
                },
                "propertyName": "kind"
              },
              "oneOf": [
                {
                  "$ref": "#/$defs/FinancialFactor"
                },
                {
                  "$ref": "#/$defs/TechnicalFactor"
                },
                {
                  "$ref": "#/$defs/AnnualPE"
                }
              ]
            },
            {
              "type": "number"
            },
            {
              "pattern": "^(?!^[-+.]*$)[+-]?0*\\d*\\.?\\d*$",
              "type": "string"
            }
          ]
        }
      },
      "required": [
        "left",
        "op",
        "right"
      ],
      "type": "object"
    },
    "FinancialFactor": {
      "additionalProperties": false,
      "properties": {
        "kind": {
          "const": "financial",
          "type": "string"
        },
        "metric": {
          "type": "string"
        },
        "basis": {
          "enum": [
            "annual",
            "quarterly",
            "ttm",
            "instant"
          ],
          "type": "string"
        },
        "unit": {
          "anyOf": [
            {
              "pattern": "^(?:[A-Z]{3}(?:/shares)?|shares|pure|reported)$",
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        }
      },
      "required": [
        "kind",
        "metric",
        "basis"
      ],
      "type": "object"
    },
    "ScreenSpec": {
      "additionalProperties": false,
      "properties": {
        "conditions": {
          "items": {
            "$ref": "#/$defs/Condition"
          },
          "maxItems": 20,
          "minItems": 1,
          "type": "array"
        },
        "match": {
          "default": "all",
          "enum": [
            "all",
            "any"
          ],
          "type": "string"
        }
      },
      "required": [
        "conditions"
      ],
      "type": "object"
    },
    "TechnicalFactor": {
      "additionalProperties": false,
      "properties": {
        "kind": {
          "const": "technical",
          "type": "string"
        },
        "metric": {
          "type": "string"
        },
        "period": {
          "anyOf": [
            {
              "maximum": 2520,
              "minimum": 2,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "fast": {
          "anyOf": [
            {
              "maximum": 2520,
              "minimum": 2,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "slow": {
          "anyOf": [
            {
              "maximum": 2520,
              "minimum": 2,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "signal": {
          "anyOf": [
            {
              "maximum": 2520,
              "minimum": 2,
              "type": "integer"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "deviations": {
          "anyOf": [
            {
              "exclusiveMinimum": 0,
              "type": "number"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        },
        "component": {
          "anyOf": [
            {
              "type": "string"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        }
      },
      "required": [
        "kind",
        "metric"
      ],
      "type": "object"
    }
  },
  "properties": {
    "spec": {
      "$ref": "#/$defs/ScreenSpec"
    }
  },
  "required": [
    "spec"
  ],
  "type": "object",
  "additionalProperties": false
}
```

</details>
