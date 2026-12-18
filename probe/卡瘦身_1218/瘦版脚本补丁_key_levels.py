
# ===== 瘦版补丁（卡瘦身 2026-12-19）：接在 key_levels.py 原文后面，原文一个字不动 =====
# ① 输出里的「原样写」「一样不许少」这类管说法的字样去掉：数照旧，话交给模型自己说。
# ② 用户说了持仓（params 里有 shares）：算出「到哪卖多少股、剩下的止损放哪、跌破哪全走」，按他的股数给。
import re as _re

_strict_main = main
_KEY_RENAME = (
    ("现价这一句", "现价"), ("涨跌（", "涨跌（已算好）"), ("大周期体检", "大周期体检（周线、日线各一句）"),
    ("照这六行排", "计划六样（数不许改，话自己说）"), ("最后一句实话", "实话（个股计划带上这层意思；一段对话说一次）"),
    ("必须原样写进回答的话", "要讲到的意思（用自己的话）"), ("仓位这一段", "仓位（数不许改）"),
    ("用户拿着多单问「止损放哪」", "已经拿着多单：保护线"), ("用户拿着多单问「要不要止盈", "已经拿着多单：止盈"),
    ("成交额提醒", "成交额提醒"), ("上方阻力", "上方阻力（由近到远：价位、碰过几次、最近一次）"),
    ("下方支撑", "下方支撑（由近到远：价位、碰过几次、最近一次）"), ("下跌行情里用户问", "下跌行情里问能不能买"),
    ("比特币的大方向", "比特币的大方向（以太坊的计划带上）"),
)
_KEY_DROP = ("回答照这个顺序写", "先看这一句", "🔴 给模型看的")
_VAL_STRIP = _re.compile(r"（[^（）]*(?:这句放在|这一句放在|原样|四点都要有)[^（）]*）")


def _free(x):
    if isinstance(x, dict):
        o = {}
        for k, v in x.items():
            if k.startswith(_KEY_DROP):
                continue
            nk = next((b for a, b in _KEY_RENAME if k.startswith(a)), k)
            o[nk] = _free(v)
        return o
    if isinstance(x, list):
        return [_free(v) for v in x]
    if isinstance(x, tuple):
        return tuple(_free(v) for v in x)
    if isinstance(x, str):
        return _VAL_STRIP.sub("", x).replace("🔴 ", "")
    return x


def _first(d, prefix):
    for k, v in d.items():
        if k.startswith(prefix):
            return v
    return None


def _holding(full, shares, cost):
    """拿着多单的人：按他的股数给动作。只用 full 里已经算好的数。"""
    last = float(full.get("最新收盘") or 0)
    a = float(full.get("ATR14") or 0)
    n = int(shares)
    if last <= 0 or n <= 0:
        return None
    hs = _first(full, "用户拿着多单问「止损放哪」") or {}
    line = hs.get("保护线")
    sup1 = hs.get("最近的支撑")
    if line is None:
        line = r2(last - 2 * a)
    res = _first(full, "上方阻力") or []
    r1 = res[0][0] if res else None
    lp = ((full.get("计划") or {}).get("long") or {})
    t1 = _first(lp, "第一目标")
    up = None
    for cand, why in ((t1, "这一段的终点"), (r1, "上方最近的阻力")):
        if isinstance(cand, (int, float)) and cand > last * 1.003:
            up, up_why = r2(cand), why
            break
    if up is None:
        up, up_why = r2(last + 2 * a), "现价上方 2 倍 ATR（上方一年内没有碰过的阻力）"
    half = n // 2 if n >= 2 else n
    rest = n - half
    have_cost = isinstance(cost, (int, float)) and cost > 0
    winning = have_cost and last > cost
    # 到上方那一档以后，剩下的止损：赚着的挪到成本；还亏着的（成本在更上面）放保护线
    trail = r2(cost) if (winning and cost < up) else line
    o = {"现价": r2(last), "股数": n, "往上": {"到": up, "这是": up_why, "先平": half, "剩下": rest, "剩下的止损挪到": trail},
         "往下": {"收盘跌破": line, "全走": n, "想分两步": "先走 %d 股；之后反抽站不回 %s，再走剩下 %d 股" % (half, sup1 if sup1 is not None else line, rest)}}
    zh = "按你的 %d 股算：涨到 %s（%s）先平 %d 股，剩下 %d 股的止损挪到 %s；收盘跌破 %s，%d 股全走。" % (n, up, up_why, half, rest, trail, line, n)
    en = "On your %d shares: at %s (%s) sell %d and move the stop on the remaining %d to %s; on a daily close below %s, sell all %d." % (
        n, up, "the end of this leg" if up_why == "这一段的终点" else "nearest resistance above" if up_why == "上方最近的阻力" else "2 x ATR above the price", half, rest, trail, line, n)
    if have_cost:
        pnl = (last - cost) * n
        o["成本"] = r2(cost)
        o["现在浮动盈亏"] = {"金额": round(pnl), "百分比": "%+.1f%%" % ((last / cost - 1) * 100)}
        o["往上"]["平掉的这部分盈亏"] = round((up - cost) * half)
        o["往下"]["在这里全走的盈亏"] = round((line - cost) * n)
        zh = "你 %d 股、成本 %s，现价 %s，现在浮动%s约 %s（%+.1f%%）。" % (n, r2(cost), r2(last), "盈利" if pnl >= 0 else "亏损", "{:,.0f}".format(abs(pnl)), (last / cost - 1) * 100) + zh[zh.index("：") + 1:]
        zh += "在 %s 全走的话，合计%s约 %s。" % (line, "赚" if line >= cost else "亏", "{:,.0f}".format(abs((line - cost) * n)))
        en = "You hold %d shares at a cost of %s; at %s that is an open %s of about $%s (%+.1f%%). " % (n, r2(cost), r2(last), "gain" if pnl >= 0 else "loss", "{:,.0f}".format(abs(pnl)), (last / cost - 1) * 100) + en[en.index(":") + 2:]
        en += " Selling everything at %s would lock in a total %s of about $%s." % (line, "gain" if line >= cost else "loss", "{:,.0f}".format(abs((line - cost) * n)))
    o["中文"], o["English"] = zh, en
    return o


def main(data, params=None):
    try:
        p = _as_params(params)
        p = dict(p) if isinstance(p, dict) else {}
        need = str(p.pop("need", "")).lower()
        lang = str(p.pop("lang", "")).lower()
        shares = p.pop("shares", None)
        cost = p.pop("cost", None)
        if need == "buy" and str(p.get("side", "")).lower() == "short":
            need = "short"
        full = _main(data, p)
        if not isinstance(full, dict) or "error" in full:
            return full
        hold = None
        try:
            if shares is not None and float(shares) > 0:
                hold = _holding(full, float(shares), float(cost) if cost not in (None, "") else None)
        except Exception:
            hold = None
        if hold and need in ("", "buy"):
            need = "stop" if need == "buy" else need
        out = _pick(full, need, "")
        if hold:
            out = dict(out)
            out["持仓动作（按用户的股数算好了，数不许改）"] = hold
        out = _free(out)
        if lang in ("zh", "en"):
            out = _only_lang(out, lang)
        return out
    except Exception as e:
        return {"error": "没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "原样再调一次；还不成就照实告诉用户这次价位没算出来，只讲方向，不要自己编价位。"}
