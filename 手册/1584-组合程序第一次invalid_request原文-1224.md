# 组合程序第一次 invalid_request：调用参数和返回原文（V0.30.24，测试-3，12-24）

**大白话入口：** 小星写给程序的 `params_json` 少了最后一个 `}`，JSON 不完整，程序直接退回；第二次它补上就跑通了。不是程序的事，是小星手写 JSON 时收尾漏了括号。

- 专家「V0.30.24」，对话号 `2783979f025b443396d12eb9fa288133`（对照实验 D1：「我有 10 万美元：英伟达 40%、特斯拉 30%、现金 30%，怎么调？腾出来的钱放哪？」）
- 这一轮 4 次组合题，第一次调用 4 次都是 invalid_request

## 调用参数（原文）
```json
{"code":"import multi_levels\n\ndef main(data, params):\n    return multi_levels.main(data, params)\n","datasets":[{"key":"market_NVDA","symbol":"NVDA","interval":"1d","include_actions":true,"include_quote":true,"start_date":"2025-12-24","end_date":"2026-12-23"},{"key":"intraday_NVDA","symbol":"NVDA","interval":"5min","include_actions":true,"start_date":"2026-09-24","end_date":"2026-12-23"},{"key":"market_TSLA","symbol":"TSLA","interval":"1d","include_actions":true,"include_quote":true,"start_date":"2025-12-24","end_date":"2026-12-23"},{"key":"intraday_TSLA","symbol":"TSLA","interval":"5min","include_actions":true,"start_date":"2026-09-24","end_date":"2026-12-23"}],"source_skill_files":["skills/xing-portfolio-risk/scripts/multi_levels.py"],"params_json":"{\"positions\":[{\"symbol\":\"NVDA\",\"weight_pct\":40},{\"symbol\":\"TSLA\",\"weight_pct\":30}],\"cash\":30000,\"account_value\":100000,\"lang\":\"zh\""}
```
注意 `params_json` 结尾是 `\"lang\":\"zh\"` 后直接收引号，**少了 `}`**。

## 返回（原文，已把 \u 转成汉字）
```json
{"status": "invalid_request", "message": "params_json 第 1 行第 131 列 JSON 无效。请检查括号、引号和逗号，修正后连同原代码、数据来源（datasets 或 tool_result_refs）及文件重新提交。本次未执行，不要传 retry_execution_id。"}
```

## 建议
1. 程序这边宽容一点：`params_json` 解析失败时，先试着在末尾补 `}` / `]` 再解析一次，成了就照跑。
2. 或者卡里的模板把 `params_json` 写成最短的样子，让 `lang` 不放最后（比如 `{"lang":"zh","account_value":100000,...}`），模型最常在最后一个字段后漏括号。
