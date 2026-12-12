# -*- coding: utf-8 -*-
"""预备-盯盘 · 手册补档：每个版本 = 《786》里的哪份配置 + 装了哪些原著零件（《1036》第 1 件，2026-12-11）。

「下单那一刻知道什么」（每样零件都只用当天收盘及以前的数）：
  · 周线：一周算「走完」= 下一个交易日已经是下一周（或者是最后一天）。某一天用的周线值 = 到这天为止最后一个走完的周。
    周中的日子用的是上一周的值，不会把半周当整周。
  · 温斯坦大盘：标普（SPY 日线，含分红前的价格）周收盘在 30 周均线上方，且 30 周均线比 k 周前高。只在当天收盘决定明天买不买时用。
  · 温斯坦止损：这只票 30 周均线 ×(1 − 缓冲)，每天收盘抬一次，第二天起生效；只能往上抬，不能高于当天收盘（和引擎的移动止损同一写法）。
  · 达瓦斯止损：到这天为止最后一个「确认了的」箱底（3 天规则：箱底那天之后连续 3 天没碰破才算确认，确认那天收盘才知道）×(1 − 缓冲)。
  · 布林带：中轨 = 20 日均线，上轨 = 中轨 + 2 倍标准差，都用当天收盘及以前。收盘站上中轨 → 第二天开盘卖一半；收盘站上上轨 → 第二天开盘清掉。
  · 海龟加仓：引擎 v2 原有的写法 —— 收盘比上一份的买价高 0.5N → 第二天开盘加一份；加完止损抬到「这一份的买价 − 2N」（只上不下）。
"""
import copy
import numpy as np
import pandas as pd


def _周线(idx: pd.DatetimeIndex):
    """返回 (每天属于第几周, 这一周在哪天走完 —— 用来判断某天能看到哪一周)。"""
    wk = (idx - pd.to_timedelta(idx.weekday, unit="D")).normalize()          # 这周的周一
    nxt = np.r_[wk[1:].to_numpy(), np.datetime64("NaT")]
    走完 = (wk.to_numpy() != nxt)                                            # 下一个交易日换周了 → 这周今天收盘走完
    走完[-1] = True
    return wk, 走完


def 周均线(close: np.ndarray, idx: pd.DatetimeIndex, n: int = 30):
    """[日 × 票]：到这天为止最后一个走完的周，往前 n 周的周收盘均值。"""
    wk, 走完 = _周线(idx)
    T = len(idx)
    rows = np.nonzero(走完)[0]                                                # 每周最后一个交易日
    wc = close[rows]                                                           # 周收盘
    ma_w = pd.DataFrame(wc).rolling(n, min_periods=n).mean().to_numpy()
    # 第 t 天能看到的最后一个走完的周 = rows 里 ≤ t 的最后一个
    pos = np.searchsorted(rows, np.arange(T), side="right") - 1
    out = np.full((T,) + close.shape[1:], np.nan)
    ok = pos >= 0
    out[ok] = ma_w[pos[ok]]
    return out, wc, rows, pos


def 大盘第二阶段(spy_close: pd.Series, idx: pd.DatetimeIndex, k_weeks: int):
    """一维布尔：标普周收盘 > 30 周均线，且 30 周均线比 k 周前高。值 = 当天能看到的最后一个走完的周。"""
    c = spy_close.reindex(idx).ffill().to_numpy(float)[:, None]
    wk, 走完 = _周线(idx)
    rows = np.nonzero(走完)[0]; wc = c[rows, 0]
    ma = pd.Series(wc).rolling(30, min_periods=30).mean()
    ok_w = ((pd.Series(wc) > ma) & (ma > ma.shift(k_weeks))).to_numpy()
    pos = np.searchsorted(rows, np.arange(len(idx)), side="right") - 1
    out = np.zeros(len(idx), bool); good = pos >= 0
    out[good] = ok_w[pos[good]]
    return out


板块ETF = {"能源": "XLE", "原材料": "XLB", "工业": "XLI", "可选消费": "XLY", "日常消费": "XLP", "医疗保健": "XLV", "金融": "XLF",
          "信息技术": "XLK", "通信服务": "XLC", "公用事业": "XLU", "房地产": "XLRE"}


def 板块第二阶段(symbols, idx: pd.DatetimeIndex, k_weeks: int):
    """[日 × 票] 布尔：这只票所在板块的 SPDR 行业 ETF 也在第二阶段（周收盘 > 30 周线、30 周线比 k 周前高）。
    查不到板块、或那个板块当时还没有 ETF（通信服务 XLC 2018-06 起、房地产 XLRE 2015-10 起；房地产之前归金融）→ 放行（不拦）。
    行业分类只有现在的（SEC 不留历史），见 market_ext_1105/行业分类_1120_说明.md。ETF 用 close_adj，读进来先截到 2021-12-31。"""
    import os
    R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    cls = pd.read_csv(os.path.join(R, "market_ext_1105/行业分类_1120.csv"), usecols=["代码", "一级行业"]).drop_duplicates("代码").set_index("代码")["一级行业"]
    gate = {}
    for sec, etf in 板块ETF.items():
        x = pd.read_csv(os.path.join(R, f"market_ext_1105/ETF和币_1120/日线/{etf}_日线.csv"), usecols=["date", "close_adj"])
        x = x[x.date <= "2021-12-31"]
        c = pd.Series(x.close_adj.to_numpy(float), index=pd.to_datetime(x.date))
        g = 大盘第二阶段(c, idx, k_weeks)
        有 = c.reindex(idx).notna().to_numpy()
        # 上市不满 30 周（均线算不出来）的日子当「没有 ETF」：放行
        首 = np.argmax(有) if 有.any() else len(idx)
        能用 = np.zeros(len(idx), bool); 能用[min(len(idx), 首 + 30 * 5):] = True
        gate[sec] = (g, 能用)
    out = np.ones((len(idx), len(symbols)), bool)
    n_有 = 0
    for j, s in enumerate(symbols):
        sec = cls.get(s)
        if sec not in gate: continue
        n_有 += 1
        g, ok = gate[sec]
        if sec == "房地产":
            gf, okf = gate["金融"]; g = np.where(ok, g, gf); ok = ok | okf
        out[:, j] = np.where(ok, g, True)
    return out, n_有


def 最近箱底(symbols, confirm_days=3, 带确认日=False):
    from engine import pat6_ops
    _, bot, alive, start, _ = pat6_ops.darvas_boxes(list(symbols), confirm_days)
    b = bot.where(alive)                         # 箱子确认那天起才有值
    if 带确认日:
        return b.ffill(), start.where(alive & (start >= 0)).astype(float).ffill()   # start = 箱底确认那天的行号
    return b.ffill()                             # 箱子破了以后仍记着最后一个箱底


# ---------------------------------------------------------------- 版本表
# 名字 → (底版配置, 零件)。零件：大盘 k 周 / 30 周线止损缓冲 / 箱底止损缓冲 / 布林平一半 / 海龟加仓（总风险上限）
V: dict[str, tuple[str, dict]] = {}
# 技-1 海龟：加仓。原著另有「总共最多 12 个单位」，引擎没有单位计数，用「所有持仓打到止损总共亏多少」近似：12 个单位 × 每单位 2% = 24%
V["技-1"] = ("技-1", {})
V["技-1+加仓"] = ("技-1", {"加仓": None})
V["技-1+加仓·总风险24%"] = ("技-1", {"加仓": 0.24})
V["技-1+加仓·总风险12%"] = ("技-1", {"加仓": 0.12})
V["技-1+加仓·总风险36%"] = ("技-1", {"加仓": 0.36})
# 技-3 温斯坦：大盘（30 周线向上：比 k 周前高，k = 1 / 4 / 8，原著没给周数）；止损跟 30 周线（缓冲 0 / 2% / 4%，原著没给数）
for b in ("技-3-原著", "技-3-原著-底盘9周", "技-3-原著-机械日线", "技-3-行业", "技-3-XING"):
    V[b] = (b, {})
for k in (1, 4, 8):
    V[f"技-3-原著+大盘{k}周"] = ("技-3-原著", {"大盘": k})
for bf in (0.0, 0.02, 0.04):
    V[f"技-3-原著+30周线止损{int(bf*100)}%"] = ("技-3-原著", {"三十周": bf})
for b in ("技-3-原著", "技-3-原著-底盘9周", "技-3-原著-机械日线", "技-3-行业", "技-3-XING"):
    V[f"{b}+大盘4周+30周线止损2%"] = (b, {"大盘": 4, "三十周": 0.02})
# ★ 板块（12-11 加）：所在板块的行业 ETF 也在第二阶段（k = 4 周，和大盘同一把尺子）
V["技-3-原著+板块4周"] = ("技-3-原著", {"板块": 4})
for b in ("技-3-原著", "技-3-原著-底盘9周", "技-3-原著-机械日线", "技-3-行业", "技-3-XING"):
    V[f"{b}+大盘4周+板块4周+30周线止损2%"] = (b, {"大盘": 4, "板块": 4, "三十周": 0.02})
# ★ 12-12 加（给预备-组合《1045》借数）：温斯坦原著，同一个排名拿前 N 只、等权（每只 1/N 仓位，止损照旧；每笔风险设很大，让「单只上限 1/N」说了算）
for n in (30, 10, 5, 3):
    V[f"技-3-原著·前{n}只等权"] = ("技-3-原著", {"只数": n})
# 技-6 达瓦斯：止损跟着最近确认的箱底（缓冲 0 / 1% / 2%：原著「箱底下面一点」没给数）
for b in ("技-6-原著", "技-6-行业", "技-6-XING"):
    V[b] = (b, {})
for bf in (0.0, 0.01, 0.02):
    V[f"技-6-原著+箱底止损{int(bf*100)}%"] = ("技-6-原著", {"箱底": bf})
for b in ("技-6-行业", "技-6-XING"):
    V[f"{b}+箱底止损1%"] = (b, {"箱底": 0.01})
# ★ 12-11 改：上面那几版把「进场前那个箱子」的箱底也算进去了，等于把初始止损从 20 日最低抬到了箱底 —— 那是改 ④ 不是 ⑤。
#   原著 ⑤ 是「进场以后出现的新箱子，止损跟着新箱底上移」：下面只认进场当天及以后确认的箱底（默认）；上面几版留作参照。
for bf in (0.0, 0.01, 0.02):
    V[f"技-6-原著+新箱底止损{int(bf*100)}%"] = ("技-6-原著", {"箱底": bf, "只认新箱": True})
for b in ("技-6-行业", "技-6-XING"):
    V[f"{b}+新箱底止损1%"] = (b, {"箱底": 0.01, "只认新箱": True})
# 技-14 布林带：到中轨平一半、到上轨清（原著的数，没有我们填的）
for b in ("技-14-原著", "技-14-行业", "技-14-行业-RSI2", "技-14-XING"):
    V[b] = (b, {})
    V[f"{b}+中轨平一半上轨清"] = (b, {"布林": True})


def 配置(名: str, raw: dict) -> dict:
    """在底版配置上改离场（只有布林那条要改：离场换成收盘站上上轨）。其余零件不动配置。"""
    _, z = V[名]
    raw = copy.deepcopy(raw)
    if z.get("布林"):
        rules = raw["exit"]["rules"]
        n = 0
        for r in rules:
            if r.get("type") == "pat6_close_above_bb_mid":
                r["type"] = "pat6_close_above_bb_upper"; n += 1
        assert n == 1, "技-14 的离场规则不是一条中轨"
        raw["meta"]["name"] = raw["meta"]["name"] + "_补档_中轨平一半上轨清"
    if z.get("只数"):
        n = int(z["只数"])
        raw["sizing"]["params"].update(max_positions=n, max_weight=1.0 / n, risk_per_trade=1.0)
        if "slots" in raw: raw["slots"] = n
        raw["meta"]["name"] = raw["meta"]["name"] + f"_前{n}只等权"
    return raw


def 挂点(名: str, spy_close_fn):
    """返回给 补档链_1211.HOOK 的 dict。"""
    _, z = V[名]
    H = {}
    if "加仓" in z:
        H["pyramid"] = dict(type="turtle", initial="unit_risk", unit_risk=0.01, step_n=0.5, max_adds=3,
                            stop_on_add="turtle", cap_single=1.0, heat_cap=z["加仓"])
    need = any(k in z for k in ("大盘", "板块", "三十周", "箱底", "布林"))
    if need:
        def prep(m):
            out = {}
            if "大盘" in z:
                mk = 大盘第二阶段(spy_close_fn(), m.index, int(z["大盘"]))
                out["entry_mask"] = mk[:, None] & np.ones((1, len(m.symbols)), bool)
                out["_大盘开着的天数占比"] = float(mk.mean())
            if "板块" in z:
                bk, n_有 = 板块第二阶段(list(m.symbols), m.index, int(z["板块"]))
                out["entry_mask"] = (out["entry_mask"] & bk) if "entry_mask" in out else bk
            if "三十周" in z:
                ma, *_ = 周均线(m.close, m.index, 30)
                out["extra_trail"] = ma * (1.0 - float(z["三十周"]))
            if "箱底" in z:
                bt, cf = 最近箱底(m.symbols, 带确认日=True)
                bt = bt.reindex(index=m.index, columns=list(m.symbols)).to_numpy(float)
                out["extra_trail"] = bt * (1.0 - float(z["箱底"]))
                if z.get("只认新箱"):
                    # 箱底确认日的行号是按 cache 面板的日历算的；m.index 和它同一个日历（matrices 就是从 cache 建的），这里核一下
                    from engine import cache as _c
                    assert _c.field("close", list(m.symbols)).index.equals(m.index), "日历对不上"
                    out["extra_trail_from"] = cf.reindex(index=m.index, columns=list(m.symbols)).to_numpy(float)
            if "布林" in z:
                from engine import pat6_ops, cache
                mid, *_ = pat6_ops.bollinger(20, 2.0, list(m.symbols))
                c = cache.field("close", list(m.symbols))
                out["half_sig"] = (c > mid).reindex(index=m.index, columns=list(m.symbols)).fillna(False).to_numpy(bool)
            return out
        H["prep"] = prep
    return H
