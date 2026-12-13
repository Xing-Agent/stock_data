# -*- coding: utf-8 -*-
"""《1064》跑批-2：验主-策略那 28 样（tool_calc.py）。5 只真票（大票 KO、NVDA；小票 CELH；ETF SPY、XLE），数据到 2021-12-31。
每样工具用三种传参各跑一遍（不给本金 / 本金 10 万 / 本金 10 万 + 已经拿着、进场日 2021-10-01 进场价取那天收盘），
再用独立写的算法（pandas，不调 tool_calc 和 key_levels 的函数）把价位和股数重算一遍，比对。逐条差异写进 out_验算/差异.csv，「中文」全文写进 out_验算/中文全文.md。"""
import os, sys, json, importlib.util, numpy as np, pandas as pd, pyarrow.parquet as pq
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out_验算"); os.makedirs(OUT, exist_ok=True)
sp = importlib.util.spec_from_file_location("TC", os.path.join(HERE, "tool_calc.py")); TC = importlib.util.module_from_spec(sp); sp.loader.exec_module(TC)


def 读股(s):
    f = os.path.join(ROOT, "probe/newpool_1106/ohlcv_panel_newpool.parquet"); cols = [f"('{x}', '{s}')" for x in ("open", "high", "low", "close", "volume")]
    t = pq.read_table(f, columns=cols + ["date"]).to_pandas(); t = t.set_index("date") if "date" in t.columns else t; t.index = pd.to_datetime(t.index)
    t.columns = [c[0] if isinstance(c, tuple) else c.split("'")[1] for c in t.columns]; return t.dropna(subset=["close"]).loc[:"2021-12-31"]


def 读ETF(s):
    d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{s}_日线.csv"), parse_dates=["date"]).set_index("date").sort_index().loc[:"2021-12-31"]
    k = d.adjusted_close / d.close
    return pd.DataFrame({"open": d.open * k, "high": d.high * k, "low": d.low * k, "close": d.adjusted_close, "volume": d.volume})


票们 = {"KO": 读股("KO"), "NVDA": 读股("NVDA"), "CELH": 读股("CELH"), "SPY": 读ETF("SPY"), "XLE": 读ETF("XLE")}
CAP = 100000.0; RP = 0.5


# ---------------- 独立重算
def 独立(df, tool, p):
    b = df.iloc[-260:].reset_index(); o, h, l, c, v = (b[x].to_numpy(float) for x in ("open", "high", "low", "close", "volume")); n = len(c)
    pc = np.r_[c[0], c[:-1]]; tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc))); A = tr[-14:].mean(); last = c[-1]
    held = bool(p.get("entry_date")); E = float(p["entry"]) if p.get("entry") else last
    S = l[-10:].min() - 0.5 * A
    if S >= E: S = E - A
    cap = p.get("capital"); R = E - S
    since = b[b.date >= pd.Timestamp(p["entry_date"])] if held else b.iloc[-1:]
    sma = lambda k: c[-k:].mean()
    def 股(d):
        if not cap: return None
        nn = int(cap * RP / 100 / d); return min(nn, int(cap // E))
    def 摆(k=5, bb=None):
        bb = b if bb is None else bb; hh, ll = bb.high.to_numpy(), bb.low.to_numpy(); H, L = [], []
        for i in range(k, len(bb) - k):
            if hh[i] == hh[i - k:i + k + 1].max() and (hh[i - k:i] < hh[i]).all(): H.append(i)
            if ll[i] == ll[i - k:i + k + 1].min() and (ll[i - k:i] > ll[i]).all(): L.append(i)
        return H, L
    r = {}
    if tool == "stop_pct": r = {"止损7%": E * 0.93, "股数": 股(E * 0.07)}
    elif tool == "stop_atr": r = {"止损2ATR": E - 2 * A, "股数": 股(2 * A)}
    elif tool == "stop_ma": r = {"20日线": sma(20), "50日线": sma(50)}
    elif tool == "stop_time": r = {"0.5R价": E + 0.5 * R, "拿了几天": len(since) if held else 0}
    elif tool == "stop_chandelier": hh = since.high.max(); r = {"吊灯3倍": hh - 3 * A, "股数": 股(abs(E - (hh - 3 * A)))}
    elif tool == "stop_sar":
        bb = b.iloc[-120:].reset_index(drop=True); hi, lo, cl = bb.high.to_numpy(), bb.low.to_numpy(), bb.close.to_numpy()
        up = cl[1] >= cl[0]; sar = lo[0] if up else hi[0]; ep = hi[0] if up else lo[0]; af = 0.02
        for i in range(1, len(bb)):
            sar = sar + af * (ep - sar)
            if up:
                sar = min(sar, lo[i - 1], lo[i - 2] if i > 1 else lo[i - 1])
                if lo[i] < sar: up = False; sar = ep; ep = lo[i]; af = 0.02
                elif hi[i] > ep: ep = hi[i]; af = min(af + 0.02, 0.2)
            else:
                sar = max(sar, hi[i - 1], hi[i - 2] if i > 1 else hi[i - 1])
                if hi[i] > sar: up = True; sar = ep; ep = hi[i]; af = 0.02
                elif lo[i] < ep: ep = lo[i]; af = min(af + 0.02, 0.2)
        nx = sar + af * (ep - sar); nx_clamp = min(nx, lo[-1], lo[-2]) if up else max(nx, hi[-1], hi[-2])
        r = {"明天SAR_原样": nx, "明天SAR_照规矩夹住": nx_clamp, "看涨": up}
    elif tool == "stop_breakeven": r = {"1.5R价": E + 1.5 * R}
    elif tool == "tp_rr": r = {"2R": E + 2 * R, "3R": E + 3 * R}
    elif tool == "tp_pct": r = {"20%": E * 1.2}
    elif tool == "tp_ma_trail":
        vp = A / last * 100; k = 10 if vp >= 5 else (20 if vp >= 2.8 else 50); r = {"用几日线": k, "线价": sma(k)}
    elif tool == "tp_prev_low":
        H, L = 摆(); lows = [i for i in L if l[i] < last][-3:]
        r = {"止损": (l[lows[-1]] - 0.5 * A) if lows else None}
    elif tool == "tp_resistance":
        bb = b.iloc[-250:].reset_index(drop=True); H, L = 摆(5, bb); vals = sorted(bb.high.to_numpy()[H]); grp = []
        for x in vals:
            if grp and x - grp[-1][-1] <= 0.5 * A: grp[-1].append(x)
            else: grp.append([x])
        res = sorted(np.mean(g) for g in grp if np.mean(g) > last); r = {"最近压力": res[0] if res else None}
    elif tool == "tp_measured":
        top, bot = h[-40:].max(), l[-40:].min(); top_x, bot_x = h[-41:-1].max(), l[-41:-1].min()
        r = {"目标40天": 2 * top - bot, "箱顶含今天": top, "箱顶不含今天": top_x, "今天创了40天新高": h[-1] >= top}
    elif tool == "tp_fib":
        H, L = 摆()
        if H and [i for i in L if i < H[-1]]:
            hi_ = H[-1]; lo_ = [i for i in L if i < hi_][-1]; d = h[hi_] - l[lo_]; pull = l[hi_:].min(); r = {"1.272": pull + 1.272 * d, "1.618": pull + 1.618 * d}
    elif tool == "tp_climax": v20 = v[-21:-1].mean(); r = {"量倍数": v[-1] / v20, "振幅ATR": (h[-1] - l[-1]) / A}
    elif tool == "entry_pullback_ma":
        m20 = sma(20); v50 = v[-51:-1].mean(); st = m20 - A
        nn = None
        if cap: nn = min(int(cap * RP / 100 / A), int(cap // m20))
        r = {"20日线": m20, "止损": st, "量占比": v[-1] / v50 * 100, "股数": nn}
    elif tool == "entry_breakout_day":
        top = h[-41:-1].max(); v50 = v[-51:-1].mean(); nn = min(int(cap * RP / 100 / A), int(cap // top)) if cap else None
        r = {"箱顶": top, "止损": top - A, "量门槛": 1.5 * v50, "股数": nn}
    elif tool == "entry_false_break":
        H, L = 摆(5, b.iloc[:-1].reset_index(drop=True)); r = {"前低": l[L[-1]] if L else None}
    elif tool == "add_pyramid":
        n1 = int(cap * RP / 100 / R) if cap else None; tot = int(n1 / 0.5) if cap else None
        r = {"第二笔价": E + 1.5 * R, "第三笔价": E + 3 * R, "第一笔股": n1, "第二笔股": int(tot * 0.3) if cap else None}
    elif tool == "add_oneil":
        n1 = int(cap * RP / 100 / (E * 0.07)) if cap else None; r = {"第二笔价": E * 1.0225, "第一笔股": n1, "止损": E * 0.93}
    elif tool == "add_turtle": r = {"一份股数": int(cap * 0.01 / A) if cap else None, "第四份止损": E + 1.5 * A - 2 * A, "一份占本金%": (int(cap * 0.01 / A) * E / cap * 100) if cap else None}
    elif tool == "add_box3":
        top, bot = h[-40:].max(), l[-40:].min(); e1 = bot + 0.25 * A; s1 = bot - 0.3 * A; n1 = int(cap * RP / 100 / (e1 - s1)) if cap else None
        r = {"箱顶": top, "箱底": bot, "第一笔价": e1, "止损": s1, "第一笔股": n1, "第三笔股": int(int(n1 / 0.4) * 0.2) if cap else None}
    elif tool == "size_fixed_risk": r = {"股数": 股(R)}
    elif tool == "size_vol": r = {"一份股数": int(cap * 0.01 / A) if cap else None, "一份占本金%": (int(cap * 0.01 / A) * E / cap * 100) if cap else None}
    elif tool == "size_equal": r = {"股数": int((cap / 10) // E) if cap else None}
    elif tool == "size_half_kelly":
        w, pay = 0.45, 2.0; k = w - (1 - w) / pay; r = {"半凯利%": k / 2 * 100 if p.get("win_rate") else None}
    elif tool == "sel_52w": hh = h[-252:].max(); r = {"离新高%": (hh - last) / hh * 100}
    elif tool == "sel_template":
        cc = df.close.to_numpy()[-260:]; m50, m150, m200 = cc[-50:].mean(), cc[-150:].mean(), cc[-200:].mean(); m200p = cc[-222:-22].mean()
        lo, hi = l[-252:].min(), h[-252:].max()
        r = {"过了几条": sum([last > m50, last > m150, last > m200, m50 > m150, m150 > m200, m200 > m200p, last >= lo * 1.3, last >= hi * 0.75])}
    return r, dict(ATR=A, 默认止损=S, 进场=E)


# ---------------- 从工具输出里取对应的数
def 取(out, tool):
    x = out.get("算出来的", {}); g = lambda *ks: _dig(x, ks)
    m = {
        "stop_pct": lambda: {"止损7%": g("止损价", "7%"), "股数": g("建议股数")},
        "stop_atr": lambda: {"止损2ATR": g("止损价", "2 倍（默认）"), "股数": g("建议股数")},
        "stop_ma": lambda: {"20日线": g("各条均线", "20 日线", "现在在") or g("20 日线", "现在在"), "50日线": g("各条均线", "50 日线", "现在在") or g("50 日线", "现在在")},
        "stop_time": lambda: {"0.5R价": g("0.5 倍风险对应的价"), "拿了几天": g("拿了几个交易日")},
        "stop_chandelier": lambda: {"吊灯3倍": g("止损价", "3 倍（默认）"), "股数": g("建议股数")},
        "stop_sar": lambda: {"明天SAR_原样": g("明天的 SAR"), "看涨": g("状态") == "看涨" if g("状态") else None},
        "stop_breakeven": lambda: {"1.5R价": g("涨到这个价平一半并把止损挪到成本")},
        "tp_rr": lambda: {"2R": g("目标价", "2 倍"), "3R": g("目标价", "3 倍")},
        "tp_pct": lambda: {"20%": g("涨 20%")},
        "tp_ma_trail": lambda: {"用几日线": int(str(g("建议用")).split(" ")[0]) if g("建议用") else None, "线价": g(str(g("建议用")))},
        "tp_prev_low": lambda: {"止损": g("止损放在")},
        "tp_resistance": lambda: {"最近压力": (g("上方的压力位") or [{}])[0].get("价") if g("上方的压力位") else None},
        "tp_measured": lambda: {"目标40天": g("看 40 天", "量出来的目标")},
        "tp_fib": lambda: {"1.272": g("1.272 倍"), "1.618": g("1.618 倍")},
        "tp_climax": lambda: {"量倍数": g("今天的量是 20 日均量的几倍"), "振幅ATR": g("今天振幅是几个 ATR")},
        "entry_pullback_ma": lambda: {"20日线": g("均线", "20 日线", "价"), "止损": g("按 20 日线进的止损（线下一个 ATR）"), "股数": g("建议股数")},
        "entry_breakout_day": lambda: {"箱顶": g("箱顶（前 40 天最高）"), "止损": g("止损（箱顶下一个 ATR）"), "量门槛": g("量要到（1.5 倍）"), "股数": g("建议股数")},
        "entry_false_break": lambda: {"前低": g("前低")},
        "add_pyramid": lambda: {"第二笔价": g("三笔")[1]["价"] if g("三笔") else None, "第三笔价": g("三笔")[2]["价"] if g("三笔") else None, "第一笔股": g("三笔")[0]["股数"] if g("三笔") else None, "第二笔股": g("三笔")[1]["股数"] if g("三笔") else None},
        "add_oneil": lambda: {"第二笔价": g("三笔")[1]["价"] if g("三笔") else None, "第一笔股": g("三笔")[0]["股数"] if g("三笔") else None, "止损": g("止损（买点下 7%）")},
        "add_turtle": lambda: {"一份股数": g("四份")[0]["股数"] if g("四份") else None, "第四份止损": g("四份")[3]["加完后所有份的止损"] if g("四份") else None},
        "add_box3": lambda: {"箱顶": g("箱体", "箱顶"), "箱底": g("箱体", "箱底"), "第一笔价": g("三笔")[0]["价"] if g("三笔") else None, "止损": g("三笔")[0]["止损"] if g("三笔") else None,
                     "第一笔股": g("三笔")[0]["股数"] if g("三笔") else None, "第三笔股": g("三笔")[2]["股数"] if g("三笔") else None},
        "size_fixed_risk": lambda: {"股数": g("建议股数")},
        "size_vol": lambda: {"一份股数": g("一份的股数")},
        "size_equal": lambda: {"股数": g("这只买几股")},
        "size_half_kelly": lambda: {"半凯利%": float(str(g("半凯利")).rstrip("%")) if g("半凯利") else None},
        "sel_52w": lambda: {"离新高%": float(str(g("离一年新高")).rstrip("%")) if g("离一年新高") else None},
        "sel_template": lambda: {"过了几条": int(str(g("过了几条")).split(" ")[0]) if g("过了几条") else None},
    }
    return m[tool]() if tool in m else {}


def _dig(x, ks):
    for k in ks:
        if isinstance(x, dict) and k in x: x = x[k]
        else: return None
    return x


rows = []; 文 = []; 坏词 = ["None", "nan", "NaN", "inf", "_", "ctx", "True", "False"]
for s, df in 票们.items():
    bars = [{"date": d.strftime("%Y-%m-%d"), "open": float(r.open), "high": float(r.high), "low": float(r.low), "close": float(r.close), "volume": float(r.volume)} for d, r in df.iterrows()]
    e_held = float(df.close.loc[:"2021-10-01"].iloc[-1])
    for 名, p0 in (("不给本金", {}), ("本金10万", {"capital": CAP}), ("拿着", {"capital": CAP, "entry_date": "2021-10-01", "entry": e_held})):
        for tool in TC.TOOLS:
            if tool not in [k for k in TC.TOOLS][:28]: continue
            p = dict(p0, tool=tool)
            if tool == "size_half_kelly" and 名 != "不给本金": p.update(win_rate=45, payoff=2.0)
            out = TC.main({"market": {"bars": bars}}, p)
            if "error" in out: rows.append(dict(票=s, 传参=名, 工具=tool, 项="报错", 工具给的=out.get("原因") or out.get("error"), 我算的="", 对不对="报错")); continue
            mine, base = 独立(df, tool, p); theirs = 取(out, tool)
            # 通用三项
            for k_, v_ in (("ATR", out.get("ATR（14 天）")), ("默认止损", out.get("用的止损"))):
                mv = base["ATR"] if k_ == "ATR" else base["默认止损"]
                if isinstance(v_, (int, float)): rows.append(dict(票=s, 传参=名, 工具=tool, 项=k_, 工具给的=v_, 我算的=round(mv, 2), 对不对="对" if abs(v_ - mv) <= 0.011 else "不对"))
            for k_, mv in mine.items():
                tv = theirs.get(k_, "（工具没给这一项）")
                if mv is None and tv in (None, "（工具没给这一项）"): ok = "对（都没有）"
                elif isinstance(mv, (bool, np.bool_)): ok = "对" if tv == bool(mv) else ("（工具没给这一项）" if tv == "（工具没给这一项）" else "不对")
                elif isinstance(tv, (int, float)) and mv is not None: ok = "对" if abs(float(tv) - float(mv)) <= max(0.011, 0.0005 * abs(float(mv))) or (isinstance(mv, (int, np.integer)) and abs(tv - mv) <= 1) else "不对"
                else: ok = "（工具没给这一项）" if tv == "（工具没给这一项）" else "不对"
                rows.append(dict(票=s, 传参=名, 工具=tool, 项=k_, 工具给的=tv, 我算的=(round(float(mv), 2) if isinstance(mv, (float, np.floating)) else mv), 对不对=ok))
            zh = out.get("中文", ""); bad = [w for w in 坏词 if w in zh]
            文.append(f"### {s} · {名} · {out.get('工具')}（{tool}）\n\n{zh}\n\n" + (f"> ⚠ 文字里出现了：{'、'.join(bad)}\n\n" if bad else ""))
            if bad: rows.append(dict(票=s, 传参=名, 工具=tool, 项="中文里有不该出现的词", 工具给的="、".join(bad), 我算的="", 对不对="不对"))
D = pd.DataFrame(rows); D.to_csv(os.path.join(OUT, "差异.csv"), index=False, encoding="utf-8-sig")
open(os.path.join(OUT, "中文全文.md"), "w", encoding="utf-8").write("# 28 样工具 × 5 只票 × 3 种传参的「中文」全文（跑批-2 验算用）\n\n" + "".join(文))
print(D.对不对.value_counts()); print(D[D.对不对.isin(["不对", "报错"])].groupby(["工具", "项"]).size())
