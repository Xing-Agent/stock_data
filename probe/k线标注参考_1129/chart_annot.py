"""K 线图标注 · 参考实现（戊，2026-11-29）

大白话：输入一只票的 K 线，输出一份「标注清单」（格式见《871》），前端照着画。
这里只放「算点」的部分：认高低点、支撑压力带子、斐波那契默认段、量幅度默认段、
跳空缺口、成交量分布、横着磨的判断，再加一个「文字和图对账」的检查。
技术面大师卡里的计划价位（等待区、止损、目标）不在这里算，仍由卡里那次计算出，
只是按同一格式写进清单。

默认值出处：《870》第二节「用户没指定时的默认做法」（照 Gemini 两窗口，没回测）。
不偷看未来：高低点右边要等 N 根 K 线走完才确认（《329》）。

用法：python3 -I chart_annot.py <daily.json> [截止日期 YYYY-MM-DD]
"""
import hashlib
import json
import math
import re
import sys

ATR_N = 14
ADX_N = 14
ADX_FLAT = 20.0          # 低于它算横着磨：不画趋势线、不拉回撤
PIVOT_N = {"1d": 5, "1h": 10, "4h": 5}
SR_LOOKBACK = 200        # 支撑压力回看根数（当前周期）
SR_MERGE_ATR = 0.5       # 高低点相差 0.5 倍 ATR 以内并成一簇
SR_BAND_ATR = 0.3        # 带子宽度
SR_PER_SIDE = 2          # 上下各最多 2 条
SR_MIN_TOUCH = 2         # 只碰过 1 次的不算支撑压力
BOX_BARS = 20            # 横着磨时标的箱体：最近 20 根的最高最低（和第一屏条件线、证伪线同一口径）
GAP_MIN_ATR = 0.1        # 太小的缺口不标
FIB_MIN_ATR = 3.0        # 默认回撤段：幅度至少 3 倍 ATR
FIB_MIN_BARS = 8         # 且至少 8 根
FIB_LEVELS = (0.382, 0.5, 0.618, 0.786)
MEASURE_PULLBACK_ATR = 1.5
GAP_LOOKBACK = 250
VP_LOOKBACK = 120        # 卡里：最近 50~120 根里收盘最集中的价格带
VP_BIN_ATR = 0.25


# ---------- 数据 ----------

def load_daily(path, asof=None):
    """读 daily.json；原始价是不复权的，这里按拆股系数改成前复权（拆股前的价除以系数）。"""
    d = json.load(open(path, encoding="utf-8"))
    bars = [b for b in d["data"] if asof is None or b["date"] <= asof]
    splits = [(e["effective_date"], float(e["split_coefficient"]))
              for e in d.get("corporate_actions", {}).get("events", [])
              if e.get("action_type") == "split" and e.get("split_coefficient")]
    basis = d.get("adjustment", "unknown")
    if basis == "raw" and splits:
        out = []
        for b in bars:
            k = 1.0
            for dt, c in splits:
                if b["date"] < dt:
                    k *= c
            out.append({"date": b["date"], "open": b["open"] / k, "high": b["high"] / k,
                        "low": b["low"] / k, "close": b["close"] / k,
                        "volume": b["volume"] * k})
        bars, basis = out, "adjusted_forward_splits_only"
    else:
        bars = [{k: b[k] for k in ("date", "open", "high", "low", "close", "volume")} for b in bars]
    events = d.get("corporate_actions", {}).get("events", [])
    return d["symbol"], bars, basis, events


# ---------- 指标 ----------

def atr(bars, n=ATR_N):
    tr = []
    for i, b in enumerate(bars):
        pc = bars[i - 1]["close"] if i else b["close"]
        tr.append(max(b["high"] - b["low"], abs(b["high"] - pc), abs(b["low"] - pc)))
    out, a = [None] * len(bars), None
    for i, t in enumerate(tr):
        if i + 1 == n:
            a = sum(tr[:n]) / n
        elif i + 1 > n:
            a = (a * (n - 1) + t) / n
        out[i] = a
    return out


def adx(bars, n=ADX_N):
    """Wilder 的 ADX，只返回最后一个值。"""
    if len(bars) < 2 * n + 1:
        return None
    pdm, ndm, tr = [], [], []
    for i in range(1, len(bars)):
        up = bars[i]["high"] - bars[i - 1]["high"]
        dn = bars[i - 1]["low"] - bars[i]["low"]
        pdm.append(up if up > dn and up > 0 else 0.0)
        ndm.append(dn if dn > up and dn > 0 else 0.0)
        pc = bars[i - 1]["close"]
        tr.append(max(bars[i]["high"] - bars[i]["low"], abs(bars[i]["high"] - pc), abs(bars[i]["low"] - pc)))
    s_tr, s_p, s_n = sum(tr[:n]), sum(pdm[:n]), sum(ndm[:n])
    dxs = []
    for i in range(n, len(tr) + 1):
        if i > n:
            s_tr = s_tr - s_tr / n + tr[i - 1]
            s_p = s_p - s_p / n + pdm[i - 1]
            s_n = s_n - s_n / n + ndm[i - 1]
        pdi = 100 * s_p / s_tr if s_tr else 0
        ndi = 100 * s_n / s_tr if s_tr else 0
        dxs.append(100 * abs(pdi - ndi) / (pdi + ndi) if pdi + ndi else 0)
    a = sum(dxs[:n]) / n
    for x in dxs[n:]:
        a = (a * (n - 1) + x) / n
    return a


def pivots(bars, n):
    """左右各 n 根里最高 / 最低才算；右边不满 n 根的不确认。"""
    out = []
    for i in range(n, len(bars) - n):
        hs = [bars[j]["high"] for j in range(i - n, i + n + 1)]
        ls = [bars[j]["low"] for j in range(i - n, i + n + 1)]
        if bars[i]["high"] == max(hs) and hs.count(bars[i]["high"]) == 1:
            out.append(("H", i, bars[i]["high"]))
        if bars[i]["low"] == min(ls) and ls.count(bars[i]["low"]) == 1:
            out.append(("L", i, bars[i]["low"]))
    out.sort(key=lambda p: p[1])
    return out


def zigzag(pvs):
    """把高低点压成一高一低交替；连续两个同类只留更极端的。"""
    z = []
    for p in pvs:
        if z and z[-1][0] == p[0]:
            if (p[0] == "H" and p[2] > z[-1][2]) or (p[0] == "L" and p[2] < z[-1][2]):
                z[-1] = p
        else:
            z.append(p)
    return z


# ---------- 各种标注 ----------

def r2(x):
    return round(x + 1e-9, 2)


def sr_bands(bars, a, pvs, tf):
    last = len(bars) - 1
    close = bars[-1]["close"]
    pts = sorted([p for p in pvs if p[1] >= last - SR_LOOKBACK], key=lambda p: p[2])
    clusters = []
    for p in pts:
        if clusters and p[2] - clusters[-1]["mean"] <= SR_MERGE_ATR * a:
            c = clusters[-1]
            c["pts"].append(p)
            c["mean"] = sum(q[2] for q in c["pts"]) / len(c["pts"])
        else:
            clusters.append({"pts": [p], "mean": p[2]})
    clusters = [c for c in clusters if len(c["pts"]) >= SR_MIN_TOUCH]
    for c in clusters:
        c["score"] = sum(1.0 + math.exp(-(last - q[1]) / 100.0) for q in c["pts"])
    above = sorted([c for c in clusters if c["mean"] > close], key=lambda c: -c["score"])[:SR_PER_SIDE]
    below = sorted([c for c in clusters if c["mean"] <= close], key=lambda c: -c["score"])[:SR_PER_SIDE]
    out = []
    for side, cs in (("resistance", above), ("support", below)):
        for c in sorted(cs, key=lambda c: c["mean"], reverse=True):
            lo, hi = r2(c["mean"] - SR_BAND_ATR * a / 2), r2(c["mean"] + SR_BAND_ATR * a / 2)
            k, latest = len(c["pts"]), max(c["pts"], key=lambda q: q[1])
            if side == "support":
                label = f"历史 {k} 次止跌区（{lo:.2f}–{hi:.2f}）｜收盘跌破则转弱"
            else:
                label = f"历史 {k} 次受阻区（{lo:.2f}–{hi:.2f}）｜收盘站上则转强"
            out.append({"kind": "band", "role": side, "label": label, "price": lo, "price_high": hi,
                        "t_start": bars[min(q[1] for q in c["pts"])]["date"], "t_end": None,
                        "points": [{"t": bars[q[1]]["date"], "p": r2(q[2])} for q in c["pts"]],
                        "source_tf": tf, "source_note": f"碰过 {k} 次，最近一次 {bars[latest[1]]['date']}",
                        "trigger": "close", "text_only_on_chart": False})
    return out


def fib_default(bars, a, pvs, tf, flat):
    if flat:
        return None, "现在是横着磨，没有明显方向，拉回撤容易出假信号，只标了箱体上下沿。"
    z = zigzag(pvs)
    for j in range(len(z) - 1, 0, -1):
        p0, p1 = z[j - 1], z[j]
        if abs(p1[2] - p0[2]) >= FIB_MIN_ATR * a and p1[1] - p0[1] >= FIB_MIN_BARS:
            up = p1[0] == "H"
            lo, hi = (p0[2], p1[2]) if up else (p1[2], p0[2])
            levels = []
            for lv in FIB_LEVELS:
                price = hi - (hi - lo) * lv if up else lo + (hi - lo) * lv
                levels.append({"level": lv, "p": r2(price)})
            return ({"kind": "fib_retracement", "role": "info",
                     "label": f"回撤 {bars[p0[1]]['date']} → {bars[p1[1]]['date']}",
                     "price": None, "price_high": None,
                     "t_start": bars[p0[1]]["date"], "t_end": bars[p1[1]]["date"],
                     "points": [{"t": bars[p0[1]]["date"], "p": r2(p0[2]), "name": "起点"},
                                {"t": bars[p1[1]]["date"], "p": r2(p1[2]), "name": "终点"}],
                     "levels": levels, "source_tf": tf,
                     "source_note": f"最近一段幅度≥{FIB_MIN_ATR:g} 倍 ATR、≥{FIB_MIN_BARS} 根的完整一段（默认值，没回测）",
                     "trigger": "close", "text_only_on_chart": False}, None)
    return None, "最近没有一段走得够完整的行情，量不出回撤。"


def measure_default(bars, a, pvs, tf):
    if not pvs:
        return None
    start = pvs[-1]
    seg = bars[start[1]:]
    if start[0] == "L":
        k = max(range(len(seg)), key=lambda i: seg[i]["high"])
        ext = seg[k]["high"]
        end_i = start[1] + k if ext - bars[-1]["close"] > MEASURE_PULLBACK_ATR * a else len(bars) - 1
        end_p = ext if end_i != len(bars) - 1 else bars[-1]["close"]
    else:
        k = min(range(len(seg)), key=lambda i: seg[i]["low"])
        ext = seg[k]["low"]
        end_i = start[1] + k if bars[-1]["close"] - ext > MEASURE_PULLBACK_ATR * a else len(bars) - 1
        end_p = ext if end_i != len(bars) - 1 else bars[-1]["close"]
    pct = (end_p / start[2] - 1) * 100
    return {"kind": "measure", "role": "info",
            "label": f"{pct:+.1f}%，{end_i - start[1]} 根",
            "price": None, "price_high": None,
            "t_start": bars[start[1]]["date"], "t_end": bars[end_i]["date"],
            "points": [{"t": bars[start[1]]["date"], "p": r2(start[2]), "name": "起点"},
                       {"t": bars[end_i]["date"], "p": r2(end_p), "name": "终点"}],
            "pct": round(pct, 1), "bars": end_i - start[1], "source_tf": tf,
            "source_note": "从最近一个确认的转折点量起（默认值）", "trigger": "close",
            "text_only_on_chart": False}


def gaps(bars, a, tf, keep=3):
    last, close, out = len(bars) - 1, bars[-1]["close"], []
    for i in range(max(1, last - GAP_LOOKBACK), last + 1):
        prev, cur = bars[i - 1], bars[i]
        if cur["low"] > prev["high"]:
            lo, hi, kind = prev["high"], cur["low"], "向上"
            filled = any(b["low"] <= lo for b in bars[i + 1:])
        elif cur["high"] < prev["low"]:
            lo, hi, kind = cur["high"], prev["low"], "向下"
            filled = any(b["high"] >= hi for b in bars[i + 1:])
        else:
            continue
        if not filled and hi - lo >= GAP_MIN_ATR * a:
            out.append((abs((lo + hi) / 2 - close), {
                "kind": "gap", "role": "info",
                "label": f"{cur['date']} {kind}缺口（{lo:.2f}–{hi:.2f}）未补",
                "price": r2(lo), "price_high": r2(hi), "t_start": cur["date"], "t_end": None,
                "points": None, "source_tf": tf, "source_note": "今天最低高过昨天最高（或反过来）",
                "trigger": "touch", "text_only_on_chart": False}))
    return [g for _, g in sorted(out, key=lambda x: x[0])[:keep]]


def volume_profile(bars, a, tf):
    seg = bars[-VP_LOOKBACK:]
    lo = min(b["close"] for b in seg)
    w = VP_BIN_ATR * a
    bins = {}
    for b in seg:
        k = int((b["close"] - lo) // w)
        bins[k] = bins.get(k, 0) + b["volume"]
    poc = max(bins, key=bins.get)
    band_lo, band_hi = r2(lo + (poc - 0.5) * w), r2(lo + (poc + 1.5) * w)   # 最多那格 ± 半格
    return {"kind": "volume_profile", "role": "info",
            "label": f"最近 {len(seg)} 根成交最集中（{band_lo:.2f}–{band_hi:.2f}）",
            "price": band_lo, "price_high": band_hi, "t_start": seg[0]["date"], "t_end": None,
            "bins": [{"p_lo": r2(lo + k * w), "p_hi": r2(lo + (k + 1) * w), "vol": int(v)}
                     for k, v in sorted(bins.items())],
            "points": None, "source_tf": tf, "source_note": "按收盘价分格、按量加权",
            "trigger": "close", "text_only_on_chart": False}


def event_markers(events, start, end):
    out = []
    for e in events:
        dt = e.get("effective_date")
        if not dt or not (start <= dt <= end):
            continue
        if e["action_type"] == "split":
            out.append({"kind": "event", "role": "info", "label": f"拆股 1 拆 {int(e['split_coefficient'])}",
                        "event_type": "split", "t_start": dt, "price": None, "price_high": None,
                        "points": None, "source_tf": "1d", "source_note": "公司公告",
                        "trigger": None, "text_only_on_chart": False})
        elif e["action_type"] == "dividend":
            out.append({"kind": "event", "role": "info", "label": f"除息 每股 {e['cash_amount']}",
                        "event_type": "dividend", "t_start": dt, "price": None, "price_high": None,
                        "points": None, "source_tf": "1d", "source_note": "公司公告",
                        "trigger": None, "text_only_on_chart": True})
    return out


def box(bars, tf):
    seg = bars[-BOX_BARS:]
    hi, lo = max(b["high"] for b in seg), min(b["low"] for b in seg)
    mk = lambda role, p, lab: {"kind": "hline", "role": role, "label": lab, "price": r2(p), "price_high": None,
                               "t_start": seg[0]["date"], "t_end": None, "points": None, "source_tf": tf,
                               "source_note": f"最近 {BOX_BARS} 根的最高 / 最低", "trigger": "close",
                               "text_only_on_chart": False}
    return [mk("resistance", hi, f"箱体上沿 {hi:.2f}（收盘算）"), mk("support", lo, f"箱体下沿 {lo:.2f}（收盘算）")]


# ---------- 整份清单 + 对账 ----------

def build(symbol, bars, basis, events, tf="1d"):
    a_series = atr(bars)
    a = a_series[-1]
    pvs = pivots(bars, PIVOT_N[tf])
    adx_v = adx(bars)
    flat = adx_v is not None and adx_v < ADX_FLAT
    notes = []
    annos = sr_bands(bars, a, pvs, tf)
    fib, why = fib_default(bars, a, pvs, tf, flat)
    if fib:
        annos.append(fib)
    else:
        notes.append(why)
    if flat:
        annos += box(bars, tf)
    m = measure_default(bars, a, pvs, tf)
    if m:
        annos.append(m)
    annos += gaps(bars, a, tf)
    annos.append(volume_profile(bars, a, tf))
    annos += event_markers(events, bars[max(0, len(bars) - 250)]["date"], bars[-1]["date"])
    for i, x in enumerate(annos, 1):
        x["id"] = f"a{i}"
    body = json.dumps(annos, ensure_ascii=False, sort_keys=True)
    cid = "c_" + bars[-1]["date"].replace("-", "") + "_" + symbol + "_" + hashlib.sha1(body.encode()).hexdigest()[:6]
    return {"schema": "xing.chart_annotations/v0", "calc_id": cid, "symbol": symbol,
            "timeframe_shown": tf, "price_basis": basis,
            "data_asof": bars[-1]["date"] + "T16:00:00-05:00", "plan_id": None, "valid_until": None,
            "on_symbol_change": "clear", "on_timeframe_change": "keep",
            "context": {"close": r2(bars[-1]["close"]), "atr14": r2(a), "adx14": round(adx_v, 1) if adx_v else None,
                        "flat": flat, "pivot_n": PIVOT_N[tf], "notes": notes},
            "annotations": annos}


def all_prices(doc):
    """清单里出现的所有价位（两位小数的字符串）。"""
    ps = set()
    for x in doc["annotations"]:
        if x.get("text_only_on_chart"):
            continue
        for k in ("price", "price_high"):
            if isinstance(x.get(k), (int, float)):
                ps.add(f"{x[k]:.2f}")
        for p in (x.get("points") or []):
            ps.add(f"{p['p']:.2f}")
        for lv in (x.get("levels") or []):
            ps.add(f"{lv['p']:.2f}")
    ps.add(f"{doc['context']['close']:.2f}")
    return ps


def check_text(text, doc):
    """对账：文字里每个带两位小数的价位都要在清单里。返回对不上的。"""
    in_text = set(re.findall(r"(?<![\d.])\d+\.\d{2}(?![\d])", text))
    return sorted(in_text - all_prices(doc))


if __name__ == "__main__":
    sym, bars, basis, ev = load_daily(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print(json.dumps(build(sym, bars, basis, ev), ensure_ascii=False, indent=1))
