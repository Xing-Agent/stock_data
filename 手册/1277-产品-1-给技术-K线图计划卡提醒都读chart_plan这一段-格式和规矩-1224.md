# 1277 · 给技术：K 线图、计划卡、提醒都读 `chart_plan` 这一段 · 产品-1 · 2026-12-24

**一句话：小星每次给计划，都会附一段固定格式的数据，叫 `chart_plan`。计划卡、图、提醒只读这一段，不自己算，也不从回答文字里抠数字。**

已经对过：21 只股票、567 种问法，这段数据里的每个价都和小星说的一样。界面按产品的 V3.33.2 做，已经定稿。

> 12-25 更新：界面定稿到 V3.33.2；苹果的例子换了，小星现在会直接说「这笔不划算」。**字段和格式没变。**

## 一、突破不是一份计划
Lin 12-24 定的：**突破不当第二个买点，只留一句「收盘站上 × 说明转强」。** 图上画一条淡线，标「站上转强」，不配止损和目标。V3.33.2 已经这样画了。

## 二、从哪里取
- `chart_plan` 在技术分析卡的脚本 `key_levels.py` 的返回里，也就是对话里 `execute_python` 那次的结果。
- **用小星 V0.30.5 或更新的版本。** 更早的版本没有这一段。没接上之前，先用第六节的例子开发。
- 收到就存下来，连同会话号、消息号和时间。用户点「在图上看」，直接读存下来的，不重新算。

## 三、三条规矩
1. **这次回答没有 `chart_plan`，图和卡都不动。** 用户只问一句「现在多少钱」，不能把原来的计划冲掉。没有这一段的回答，也不出「在图上看」。
2. **有新的 `chart_plan`，就换掉同一只票的旧线。** 旧提醒不自动改，先问用户。
3. **`kind` 是 `short`（做空）时，不出图，也不换掉旧图。**

## 四、字段

| 字段 | 意思 |
|---|---|
| `v` | 格式版本，现在是 1。以后字段只加不改；真要改会先说，并把它加 1 |
| `symbol`、`bar_date`、`last` | 代码、行情到哪天、当时的价 |
| `kind` | 哪种计划，见下表 |
| `plans` | 计划，可能是空的。请当成「可能没有」来做 |
| `watch` | 「站上转强」那条线，可能没有 |
| `support`、`resistance` | 支撑、压力，由近到远，各最多两档，可能是空的 |
| `short_data` | 有这一项就提示「这次拿到的行情比平时少几天，价位可能略有出入」 |

| `kind` | 卡片标题 | 画什么 |
|---|---|---|
| `pullback` | 等回踩 | 等待区、止损（暂定）、第一目标 |
| `bounce` | 逆势单，仓位减半 | 等的价位、止损（暂定）、第一目标 |
| `by_plan` | 照计划买的 | 成本、止损、先卖一部分 |
| `holding` | 早就拿着 | 成本、保护线、先卖一部分；有的还有第二道退出线 |
| `none` | 现在没有合适的位置 | 只画支撑、压力和「站上转强」 |
| `short` | 做空 | 不出图 |
| `breakout` | 突破 | 用户坚持要追突破时才有，照给的线画 |

**每条线：**

| 字段 | 取值 |
|---|---|
| `type` | `entry_zone` 等待区 · `entry` 等的价位 · `stop` 止损 · `target` 第一目标 · `cost` 成本 · `protect` 保护线 · `exit` 第二道，全走 · `reduce` 先卖一部分 · `breakout` 突破位 · `strength` 站上转强 |
| `price`、`price_high` | 价位。等待区有上下沿，`price` 是下沿；两个相同就画一条线 |
| `basis` | 什么时候算：`intraday` 盘中碰到 · `daily_close` 日线收盘 · `h1_signal` 到了还要等 1 小时线止跌 |
| `text` | 那句人话，点线时直接显示 |
| `shares` | 这条线卖几股。币按枚，可以是小数。旁边有 `shares_assumed` 时，是用户没说数量、我们举的例子（股票按 100 股，币按 1 枚），**图上不要写数量** |
| `half_size` | 在计划上，`true` 表示仓位减半，卡片上要写出来 |

## 五、提醒怎么设
- **看盘中还是看收盘，一律照 `basis`，前端不要写死。** 普通计划的止损是盘中碰到就提醒，逆势单的止损是收盘跌破才提醒。
- `h1_signal` 的线：价格到了就提醒，文字写「到等待区了，等 1 小时线止跌再买」。不要写成「可以买了」。
- `cost` 成本线不默认勾选。
- 「站上转强」和压力常常是同一个价（苹果、特斯拉都是）。同价只画一条，两个意思写在一起。

## 六、开发用的例子
行情是原型自带的，除了注明的那条，都到 10 月 5 日。

**英伟达「能不能买」：等回踩**
```json
{"v": 1, "symbol": "NVDA", "bar_date": "2026-10-05", "last": 142.38, "kind": "pullback", "plans": [{"kind": "pullback", "half_size": false, "lines": [{"type": "entry_zone", "price": 135.55, "basis": "h1_signal", "text": "回到这一带，等 1 小时线止跌再买", "price_high": 135.55}, {"type": "stop", "price": 128.59, "basis": "intraday", "text": "跌到就走"}, {"type": "target", "price": 158.21, "basis": "intraday", "text": "到了先卖一半，剩下的止损挪到买入价"}]}], "resistance": [150.81], "support": [127.15], "watch": [{"type": "strength", "price": 161.3, "basis": "daily_close", "text": "收盘站上说明转强，别追，等它回踩再买"}]}
```
**苹果「能不能买」：不划算，没有计划**
```json
{"v": 1, "symbol": "AAPL", "bar_date": "2026-10-05", "last": 231.54, "kind": "none", "plans": [], "resistance": [262.78], "support": [223.17], "watch": [{"type": "strength", "price": 262.78, "basis": "daily_close", "text": "收盘站上说明转强，别追，等它回踩再买"}]}
```
**英伟达 8 月 24 日「能不能买」：逆势单**
```json
{"v": 1, "symbol": "NVDA", "bar_date": "2026-08-24", "last": 135.84, "kind": "bounce", "plans": [{"kind": "bounce", "half_size": true, "lines": [{"type": "entry", "price": 126.9, "basis": "h1_signal", "text": "到这附近，等 1 小时线止跌再买，仓位减半"}, {"type": "stop", "price": 118.49, "basis": "daily_close", "text": "收盘跌破就走，不补仓"}, {"type": "target", "price": 149.83, "basis": "intraday", "text": "到了先卖一半，剩下的止损挪到买入价"}]}], "resistance": [149.83, 161.3], "support": [126.9], "watch": [{"type": "strength", "price": 149.83, "basis": "daily_close", "text": "收盘站上说明转强，别追，等它回踩再买"}]}
```
**特斯拉「能不能买」：现在没有位置**
```json
{"v": 1, "symbol": "TSLA", "bar_date": "2026-10-05", "last": 312.61, "kind": "none", "plans": [], "resistance": [349.3], "support": [293.37], "watch": [{"type": "strength", "price": 349.3, "basis": "daily_close", "text": "收盘站上说明转强，别追，等它回踩再买"}]}
```
**英伟达，100 股、成本 136：照计划买的**
```json
{"v": 1, "symbol": "NVDA", "bar_date": "2026-10-05", "last": 142.38, "kind": "by_plan", "plans": [{"kind": "by_plan", "lines": [{"type": "cost", "price": 136.0, "basis": "intraday", "text": "你的买入价"}, {"type": "stop", "price": 128.59, "basis": "intraday", "text": "跌到就全走", "shares": 100}, {"type": "target", "price": 158.21, "basis": "intraday", "text": "到了先卖一半，剩下的止损挪到买入价", "shares": 50}]}], "resistance": [150.81], "support": [127.15]}
```
**英伟达，100 股、成本 120：早就拿着**
```json
{"v": 1, "symbol": "NVDA", "bar_date": "2026-10-05", "last": 142.38, "kind": "holding", "plans": [{"kind": "holding", "lines": [{"type": "cost", "price": 120.0, "basis": "intraday", "text": "你的买入价"}, {"type": "protect", "price": 122.45, "basis": "daily_close", "text": "收盘跌破就全走", "shares": 100}, {"type": "reduce", "price": 158.21, "basis": "intraday", "text": "到了先卖一半", "shares": 50}]}], "resistance": [150.81], "support": [127.15]}
```
**英伟达，成本 120、没说股数**
```json
{"v": 1, "symbol": "NVDA", "bar_date": "2026-10-05", "last": 142.38, "kind": "holding", "plans": [{"kind": "holding", "lines": [{"type": "cost", "price": 120.0, "basis": "intraday", "text": "你的买入价"}, {"type": "protect", "price": 122.45, "basis": "daily_close", "text": "收盘跌破就全走", "shares": 100, "shares_assumed": true}, {"type": "reduce", "price": 158.21, "basis": "intraday", "text": "到了先卖一半", "shares": 50, "shares_assumed": true}]}], "resistance": [150.81], "support": [127.15]}
```

## 七、怎么算做好
英伟达、苹果、特斯拉各问一次「能不能买」，再各报两次持仓（一次成本比计划价高一点，一次是很早以前的低价）。然后逐个核对：
1. 卡片、图、提醒三处的价，和小星说的完全一样。
2. 报完持仓再问一句「现在多少钱」，图不变。
3. 逆势单的止损提醒看收盘，普通计划的看盘中。拿第六节的两个例子对。

4. BTC、ETH 也各报一次持仓，核对数量是按枚。

**请回一句：要几天？** 如果从 `execute_python` 的结果里取不到这一段，也请马上说。
