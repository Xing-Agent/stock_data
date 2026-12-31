

# ---- portfolio_plan 原样装进来（不改写）
import types as _types
_pp = _types.ModuleType("portfolio_plan")
exec(compile('"""整个仓位怎么调：按「单只上限 + 整体最多亏多少」算每只留多少股、减多少股。只算数，同样的输入每次结果一样。\n\n用法：main(data, params)。params：\n  positions     [{"symbol":"NVDA","shares":567,"price":141.22,"stop":120.5,"cost":95}, ...]\n                price = 现价（日线收盘），stop = 这只票的退出线（技术面那一套算出来的保护线或作废线）。cost 可不给。\n  account_value 账户总额（美元）。不给就用「持仓市值合计 + cash」。\n  cash          现金，可不给。\n  max_single_pct 单只最多占账户的百分之几，默认 25。\n  max_loss      整体最多亏多少钱（美元），可不给；也可以给 max_loss_pct（占账户的百分之几）。都不给，默认 10%。\n"""\nimport math\n\nALLOWED = {"positions", "account_value", "capital", "cash", "max_single_pct", "max_loss", "max_loss_pct", "lang"}\nP_ALLOWED = {"symbol", "shares", "price", "stop", "cost"}\nBROAD = set("SPY VOO IVV SPLG VTI ITOT SCHB VT VXUS VEA QQQ QQQM RSP DIA SCHD VYM VIG".split())\n\n\ndef _f(x):\n    return "{:,.0f}".format(x)\n\n\ndef main(data=None, params=None):\n    try:\n        p = dict(params or {})\n        bad = [k for k in p if k not in ALLOWED]\n        if bad:\n            return {"error": "不认识的参数：" + "、".join(bad), "能用的": sorted(ALLOWED)}\n        pos = p.get("positions") or []\n        if not pos:\n            return {"error": "没给持仓", "例子": \'{"positions":[{"symbol":"NVDA","shares":100,"price":140,"stop":125}],"account_value":200000,"max_loss":30000}\'}\n        rows = []\n        for q in pos:\n            bad = [k for k in q if k not in P_ALLOWED]\n            if bad:\n                return {"error": "持仓里不认识的名字：" + "、".join(bad), "能用的": sorted(P_ALLOWED)}\n            sh, px = float(q.get("shares") or 0), float(q.get("price") or 0)\n            if sh <= 0 or px <= 0:\n                return {"error": "%s 缺股数或现价" % q.get("symbol")}\n            st = q.get("stop")\n            st = float(st) if st not in (None, "") else None\n            if st is None or st <= 0 or st >= px:\n                st = None\n            rows.append({"symbol": str(q.get("symbol", "")).upper(), "shares": int(sh), "price": px, "stop": st, "cost": q.get("cost")})\n        mv = sum(r["shares"] * r["price"] for r in rows)\n        cash = float(p.get("cash") or 0)\n        acct = float(p.get("account_value") or p.get("capital") or 0) or (mv + cash)\n        if not cash and acct > mv:\n            cash = acct - mv\n        cap_pct = float(p.get("max_single_pct") or 25)\n        default_loss = not (p.get("max_loss") or p.get("max_loss_pct"))\n        max_loss = float(p.get("max_loss") or 0) or acct * float(p.get("max_loss_pct") or 10) / 100.0\n        # 第一步：单只上限\n        for r in rows:\n            cap_sh = int(math.floor(acct * cap_pct / 100.0 / r["price"]))\n            r["keep"] = min(r["shares"], cap_sh)\n            if r["symbol"] in BROAD or (not p.get("max_single_pct") and r["shares"] * r["price"] <= acct * (cap_pct + 2) / 100.0):   # V0.30.89：宽基是一篮子股票，不算单只；只超一点点（25%～27%）不叫人卖 1 股\n                r["keep"] = r["shares"]\n            r["why"] = ["超过单只上限 %g%%" % cap_pct] if r["keep"] < r["shares"] else []\n        # 第二步：整体最多亏多少（每只按跌到退出线算；没给退出线的按跌 15% 算）\n        def risk(r):\n            return r["keep"] * (r["price"] - (r["stop"] if r["stop"] else r["price"] * 0.85))\n        tot = sum(risk(r) for r in rows)\n        if tot > max_loss and tot > 0:\n            f = max_loss / tot\n            for r in rows:\n                k2 = int(math.floor(r["keep"] * f))\n                if k2 < r["keep"]:\n                    r["why"].append("整体风险超过上限，按同一个比例减")\n                r["keep"] = k2\n        out_rows, zh_parts, en_parts = [], [], []\n        new_mv = 0.0\n        for r in rows:\n            cut = r["shares"] - r["keep"]\n            val = r["keep"] * r["price"]\n            new_mv += val\n            exit_line = r["stop"] if r["stop"] else round(r["price"] * 0.85, 2)\n            out_rows.append({"代码": r["symbol"], "现在": r["shares"], "留": r["keep"], "减": cut, "退出线": exit_line,\n                             "退出线怎么来的": "技术面算出来的" if r["stop"] else "没给，按现价下方 15% 估的",\n                             "留下的占账户": "%.0f%%" % (val / acct * 100), "跌到退出线亏": round(r["keep"] * (r["price"] - exit_line)),\n                             "为什么减": "；".join(r["why"]) if cut else "不用减"})\n            pl = ("，成本 %s、现在%s %s 美元" % (r["cost"], "浮盈" if r["price"] >= float(r["cost"]) else "浮亏", _f(abs((r["price"] - float(r["cost"])) * r["shares"])))) if r.get("cost") else ""\n            zh_parts.append("%s %s（留 %d 股，占 %.0f%%，退出线 %s%s）" % (r["symbol"], ("减 %d 股" % cut) if cut else "不动", r["keep"], val / acct * 100, exit_line, pl))\n            en_parts.append("%s: %s (keep %d, %.0f%% of the account, exit line %s)" % (r["symbol"], ("sell %d" % cut) if cut else "no change", r["keep"], val / acct * 100, exit_line))\n        new_tot = sum(x["跌到退出线亏"] for x in out_rows)\n        sold = sum((r["shares"] - r["keep"]) * r["price"] for r in rows)\n        gap = acct - mv - cash\n        new_cash = cash + sold if (p.get("cash") not in (None, "") and abs(gap) > acct * 0.01) else acct - new_mv\n        res = {"账户总额": round(acct), "单只上限": "%g%%" % cap_pct,\n               "整体最多亏": {"金额": round(max_loss), "来源": "默认值（账户的 10%，用户可以改）" if default_loss else "用户给的"},\n               "每只": out_rows, "调完以后": {"现金": round(new_cash), "现金占": "%.0f%%" % (new_cash / acct * 100), "全部跌到退出线合计亏": new_tot,\n                                         "占账户": "%.1f%%" % (new_tot / acct * 100)},\n               "调之前": {"全部跌到退出线合计亏": round(tot if tot else 0)}}\n        res["中文"] = "按单只不超过账户 %g%%、整体最多亏 %s%s 算：" % (cap_pct, _f(max_loss), "（默认值，你可以改）" if default_loss else "") + "；".join(zh_parts) + \\\n                    "。调完现金约 %s（占 %.0f%%）；全部跌到退出线合计亏约 %s，占账户 %.1f%%。" % (_f(new_cash), new_cash / acct * 100, _f(new_tot), new_tot / acct * 100) + (("（调完现金 = 你报的现金 %s + 卖出所得 %s；你报的账户总额比持仓加现金多 %s，这笔差额没当成现金，请核一下）" % (_f(cash), _f(sold), _f(gap))) if (p.get("cash") not in (None, "") and abs(gap) > acct * 0.01) else "")\n        res["English"] = "With a %g%% cap per position and a total loss limit of $%s%s: " % (cap_pct, _f(max_loss), " (a default you can change)" if default_loss else "") + "; ".join(en_parts) + \\\n                         ". After that, cash is about $%s (%.0f%%); if every exit line is hit the total loss is about $%s, %.1f%% of the account." % (_f(new_cash), new_cash / acct * 100, _f(new_tot), new_tot / acct * 100)\n        lang = str(p.get("lang") or "").lower()\n        if lang == "zh":\n            res.pop("English")\n        elif lang == "en":\n            res.pop("中文")\n        return res\n    except Exception as e:\n        return {"error": "没算成", "原因": type(e).__name__ + ": " + str(e)[:200]}\n', "portfolio_plan.py", "exec"), _pp.__dict__)


# ===== 多只一起算（卡瘦身 v0.7，2026-12-19）：比强弱、整个仓位怎么调，都只调这一次 =====
# data 里每只票两份：market_代码（日线）、intraday_代码（5 分钟线）。params：
#   比强弱：    {"symbols":["TQQQ","SOXL"],"lang":"zh"}
#   整个仓位：  {"positions":[{"symbol":"NVDA","weight_pct":40},{"symbol":"TSLA","shares":153,"cost":300}],
#               "account_value":200000,"max_loss":30000,"max_single_pct":25,"lang":"zh"}
#   每只给 shares（股数）、weight_pct（占账户百分之几）、value（市值）三样里的一样就行。
_one_main = main
_BRIEF[0] = False                                # 几只一起算，要整份的来拆
_CHART_NEW = False                            # 名单要用旧的 chart_plan 认买点，不画图
_GATE = False                                 # 几只一起算、选股只带日线的，不拦


_SKIP9 = set("JPM BAC WFC C USB PNC TFC COF MTB FITB HBAN RF KEY CFG ZION CMA EWBC WAL FHN SSB PNFP BOKF CFR WBS ALLY SYF GS MS SCHW RJF LPLA IBKR HOOD SF JEF STT NTRS BK TW MKTX VIRT CBOE CME ICE NDAQ BRK.A BRK.B ALL PGR TRV CB AIG MET PRU AFL HIG ACGL RNR EG WRB CINF L LNC UNM PFG GL AIZ RGA RLI KNSL ERIE AFG ORI FNF FAF AXS ESGR THG KMPR PRI EQH CRBG JXN VOYA BHF MCY GNW "
              "PLD AMT EQIX CCI SPG PSA O WELL DLR VICI AVB EQR EXR INVH MAA ARE VTR SBAC WY ESS KIM REG UDR HST CPT BXP DOC IRM GLPI WPC LAMR CBRE JLL CSGP Z OPEN COMP CWK NLY AGNC STWD RITM BXMT".split())      # 银行、保险、券商、地产：强势成长不看


def it0_(d):
    return isinstance(d, dict) and any(str(k).startswith("intraday") for k in d)


def _sub(data, sym):
    d = _as_data(data) or {}
    def g(prefix):
        for k in (prefix + "_" + sym, prefix + "_" + sym.lower(), sym + "_" + prefix, sym.lower() + "_" + prefix):
            if k in d:
                return d[k]
        return None
    mk, it = g("market"), g("intraday")
    if mk is None:
        return None
    return {"market": mk, **({"intraday": it} if it is not None else {}), **({"bench": d["bench"]} if d.get("bench") else {})}


def _say_pick(rows, risk):
    """选股名单出来以后，每只一行：在哪买、几股、跌到哪走、涨到哪先卖（V0.30.50；Gemini 判卷第 13、16 题输在「只扔名单，没法照做」）。rows = [(代码, 那只的整份买入计划)]"""
    L, ok, wait, T, N = [], [], [], [], []      # V0.33.37：有买点的排成一张表，一眼看完；没买点的一行一句
    for s, t in rows:
        g = lambda q: (_re.search(q, t) or [None, None])[1]
        px, stop, tgt, n = g(r"现价 (\d+(?:\.\d+)?)"), g(r"(?:跌到|收盘价低于) (\d+(?:\.\d+)?) 就卖"), g(r"涨到 (\d+(?:\.\d+)?) 先卖一半"), g(r"买 (\d+) 股")
        z = _re.search(r"(?:等它跌到|就在) (\d+(?:\.\d+)?)～(\d+(?:\.\d+)?)", t)
        z1 = None if z else g(r"等它跌到 (\d+(?:\.\d+)?) 附近")
        up = g(r"收盘价?(?:超过|重新涨过|涨过) (\d+(?:\.\d+)?)")
        if px and stop and tgt and n and int(n) > 0 and (z or z1) and not t.startswith(("**现在别买", "**现在没有")):
            hi = float(z[2]) if z else float(z1)
            weak = "小仓位" in t[:80]
            (wait if weak else ok).append((abs(float(px) / hi - 1), s))
            T.append((s, px, "跌到 %s" % ("%s～%s" % (z[1], z[2]) if z else z1 + " 附近") if float(px) > hi else "已经到了", n, ("收盘低于 " if weak else "跌到 ") + stop, "%s，卖 %d 股" % (tgt, (int(n) + 1) // 2)))
            if weak:
                N.append("%s 还在跌，只能小试。" % s)
            continue
            L.append("- **%s：** 现价 %s，%s，买 %s 股。%s %s 就走，大约亏 %s 美元；涨到 %s 先卖一半。%s" % (s, px, ("等它跌到 %s" % ("%s～%s" % (z[1], z[2]) if z else z1 + " 附近")) if float(px) > hi else "已经到了能买的价", n, "收盘低于" if weak else "跌到", stop, _m0(int(n) * (hi - float(stop))), tgt, "它还在跌，只能小试。" if weak else ""))
        elif "正在被收购" in t[:60]:
            L.append("- **%s：** 不买。它看着像正在被收购，价格钉住了，涨幅是过去的。先查一下有没有这回事。" % s)
        else:
            wait.append((9, s))
            nb_ = _re.search(r"\*\*还没买的：\*\* 先不买。(收盘涨过 [\d.]+)，也别当天追；等它跌回 ([\d.]+) 附近、跌不动了，再买 (\d+) 股.*?收盘低于 ([\d.]+) 就卖，大约亏 ([\d,]+) 美元；涨到 ([\d.]+) 先卖一半", t)
            if nb_:                                # V0.30.64：苹果、好市多只说「再重新看」，没给价和股数（工单 B-1226-12）
                L.append("- **%s：** 现价 %s，现在先不买。%s 以后，等它跌回 %s 附近、跌不动了，买 %s 股。收盘低于 %s 就走，大约亏 %s 美元；涨到 %s 先卖一半。" % ((s, px or "没取到") + nb_.groups()))
                continue
            try:                                   # V0.30.73：STRL 现价 292.79 写「涨过 574.9 再来看」（《1661》第 7 题），太远，等于没说
                if up and px and float(up) > 1.25 * float(px):
                    L.append("- **%s：** 现价 %s，跌得太深，要再涨 %.0f%% 才算转强。先不等它，换一只看。" % (s, px, (float(up) / float(px) - 1) * 100))
                    continue
            except Exception:
                pass
            L.append("- **%s：** 最近收盘 %s，现在没有好买点，先不买。%s" % (s, px or "没取到", "收盘涨过 %s 再来看。" % (up or g(r"三个月最高 (\d+(?:\.\d+)?)")) if (up or "三个月最高" in t) else ""))
    if T:
        L = ["| 股票 | 最近收盘 | 等到哪买 | 买几股 | 跌到哪全卖 | 涨到哪先卖一半 |", "|---|---|---|---|---|---|"] + ["| **%s** | %s | %s | %s | %s | %s |" % x for x in T] + ([""] + L if L else []) + (["", "".join(N)] if N else [])
    if not L:
        return None
    first = min(ok)[1] if ok else None
    return "\n".join(["**每只怎么买（先按 10 万美元举例，每只亏不超过 %d）**" % risk] + L + ["", "**先看哪只：** " + ("%s，离能买的价最近。" % first if first else "一只都不急，现在都没到好买点，等。"),
        "**到了价也别马上买：** 等有一天跌不动了、收在当天的高处，第二天再往上走，才买。%s" % ("大盘现在还没站稳，上面的股数已经减半。" if risk < 400 else "大盘要是转弱，股数减半。"), "**别挤在一起：** 同一个行业最多两只，一只最多放四分之一。"])


def _blk(o, prefix):
    return next((v for k, v in o.items() if k.startswith(prefix)), None)


# V0.29.9：示范配置由程序给现成的一段话（《1527》：写在提示词里的样子，小星 3 遍都不照说；程序返回的单子它照说）
_TPL = {
    "starter": [("VTI", 60, "美国全市场，一只买下几千家公司"), ("VXUS", 20, "美国以外的市场，不全押一个国家"), ("SGOV", 20, "超短期美国国债，跌的时候垫底")],
    "mid": [("VTI", 20, "美国全市场，一只买下几千家公司"), ("SGOV", 80, "超短期美国国债，有利息，几乎不晃，到时候拿得出来")],   # V0.30.84：B-1228-08「两年内用不上」接口和页面答成两个方向
    "retire": [("VTI", 40, "美国全市场，一只买下几千家公司"), ("VXUS", 10, "美国以外的市场，不全押一个国家"), ("SGOV", 50, "超短期美国国债，有利息，几乎不晃")],   # Lin 12-25 定：上了年纪的养老钱，股票最多一半
    "edu": [("VTI", 45, "美国全市场，一只买下几千家公司"), ("VXUS", 15, "美国以外的市场，不全押一个国家"), ("SGOV", 40, "超短期美国国债，跌的时候垫底")],   # V0.33.42：孩子的学费照搬年终奖那份（《1757》第 8 题）
    "tech5": [("MSFT", 18, "软件和云"), ("GOOGL", 18, "搜索广告和云"), ("AMZN", 18, "电商和云"), ("NVDA", 18, "人工智能芯片"), ("AAPL", 18, "手机和服务")],
    "dca": [("SPY", 100, "五百家大公司，比 QQQ 分散，跌的时候轻一些")],
}


_FN = {"接着问这几只（买法、买几股）": "照常带 5 分钟线单独算，不加 from_list：和这份名单是同一套价位。",
       "🔴 他点「专业版」": "**名单里的数不够写专业版，不许拿它自己拼。** 加载 xing-technical-analysis，新跑第一只（他点了哪只就哪只），params_json 里 \"need\":\"buy\"、\"detail\":\"pro\" 两样都要有，出来的整份照抄：有周线、日线、关键价位、两边计划、为什么是这几个价，才叫专业版。"}
_FL = {"接着问这几只（买法、买几股、专业版），一定这样调": "params_json 加 \"from_list\":true，算出来的价位和这份名单是同一套；不加就会换成另一套价，前后对不上。"}


def _weak30(c):
    """在往下走的 30 周线下面 = 弱（V0.30.63：谷歌自己有买点，原来只看有没有买点，还是叫人换过去买弱的）。"""
    if len(c) < 170:
        return False
    a, b = sum(c[-150:]) / 150.0, sum(c[-170:-20]) / 150.0
    return c[-1] < a and a < b


def _say_two(L):
    """两三只放一起问（买哪个、打法一样吗）：每只多会晃、大方向、现在怎么做，整份写好（V0.30.40，《1630》第 20 题只答了两百字，停在道理上）。"""
    R = []
    for s, plan, D in L:
        if len(D) < 60:
            return None
        px = D[-1]["close"]
        pq_ = _re.search(r"现价 (\d+(?:\.\d+)?)", plan)
        px = float(pq_.group(1)) if pq_ else px      # V0.30.58：一边是最新报价、一边是收盘，小星说「有两个不一致的现价」（工单 B-1226-09）
        c = [b["close"] for b in D]
        hi = max(b["high"] for b in D[-240:])
        a_ = atr(D[-60:]) / px * 100
        tr = _re.search(r"\*\*大方向：\*\* (.*?)\n", plan + "\n")
        i = plan.find("**怎么买**"); i = i if i >= 0 else plan.find("**真想买，这么做**")
        blk = []
        if i >= 0:
            j = plan.find("\n\n", i + 10)
            blk = [x for x in plan[i:j if j > 0 else None].split("\n")[1:] if x.startswith("- ")]
        ag = _re.search(r"\*\*什么时候再看：\*\* (.*?)(?:\n|$)", plan)
        if ag and not blk:
            blk = ["- **什么时候再看：** " + ag.group(1)]
        nb = _re.search(r"- \*\*还没买的：\*\* [^\n]*", plan)
        if nb and not blk:
            blk = [nb.group(0)]
        R.append(dict(ln=plan.split("@@")[-1].strip() if "@@" in plan else "", ok0=i >= 0, s=s, a=a_, head=_re.sub(r"我们试过[^。]*。", "", plan.split("现价")[0].replace("**", "")).strip(), px=px, tr=(tr.group(1) if tr else ""), blk=blk, up=(c[-1] / c[-61] - 1) * 100 if len(c) > 61 else 0, off=(1 - px / hi) * 100, ok=i >= 0 and "小仓位" not in plan[:60], weak=_weak30(c), m30=sum(c[-150:]) / 150.0 if len(c) >= 150 else 0))
    if len(R) == 2 and sum(x["weak"] for x in R) == 1:      # V0.30.67：叫人空手等，却又给弱的那只整份买入计划，自己打架（工单 C-1226-08）
        for x in R:
            if x["weak"]:
                m3_ = _re.search(r"30 周平均价 (\d+(?:\.\d+)?)", x["tr"])      # V0.30.68：和上面那句用同一个数（《1620附》二十三：327.39 对 332.01）
                x["m30"] = float(m3_.group(1)) if m3_ else x["m30"]
                x["head"], x["ok"] = "两只里，先不挑它。", False
                x["blk"] = ["- **想买它：** 等收盘站回 %s（30 周平均价）上面，再来问我。要是我前面已经给过它的买法，那份不变，价到了照做。" % r2(x["m30"])]      # V0.30.92（《1704》）：「空手等」和「那份还算数」打架，3/3
    kind = lambda a: ("晃得厉害", "止损要放宽，股数就得少") if a >= 3 else ("走得慢", "止损可以放近，股数能多一点；涨得也慢，别指望赚快钱") if a < 1.6 else ("不快不慢", "照平常的办法来")
    b = sorted(R, key=lambda x: (x["ok"] and not x["weak"], x["ok"], x["up"]), reverse=True)[0]
    diff = max(x["a"] for x in R) / max(0.01, min(x["a"] for x in R)) >= 1.5
    dz_ = "这%s只每天晃的幅度%s，买的价和股数各算各的。" % ({2: "两", 3: "三", 4: "四"}.get(len(R), "几"), "差得多" if diff else "差不多")      # V0.33.73：原来第一句「打法不一样。」没头没尾（工单 C-1230-04）
    o = ["**真要先挑一只，先看 %s。**%s" % (b["s"], dz_) if any(x["ok"] for x in R) else "**现在哪只都没到好买点，先别急。**%s" % dz_, "",
         "**先看它们多会晃**"]
    for x in R:
        k = kind(x["a"])
        o.append("- **%s：** 平常一天里，最高和最低差 %.1f%%，%s。%s。" % (x["s"], x["a"], k[0], k[1]))
    for x in R:
        o += ["", "**%s 现在怎么做**" % x["s"], "%s现价 %s。" % (x["head"], r2(x["px"]))] + (["大方向：" + x["tr"]] if x["tr"] else []) + x["blk"] + (["- **已经拿着的：** 收盘低于 %s，手里剩多少全卖。" % x["ln"]] if x["ln"] else [])
    o += ["", "**为什么先看 %s：** %s近三个月%s %.0f%%，离一年高点低 %.0f%%。" % (b["s"], "它现在有能等的买点。" if b["ok"] else "", "涨" if b["up"] >= 0 else "跌", abs(b["up"]), b["off"])] if any(x["ok"] for x in R) else []
    if len(R) == 2 and any(x["ok"] for x in R):
        z_ = [x for x in R if x["s"] != b["s"]][0]
        # V0.30.62：Gemini 判第 6 题「等不到好的，就降格去买偏弱的那只」（《1639》）
        o += ["", ("**什么时候改看 %s：** %s 收盘跌破自己的等待价，或者 %s 先跌到能买的价、跌不动了，就换过去。" % (z_["s"], b["s"], z_["s"])) if z_["ok"] and (not z_["weak"] or b["weak"]) else
              "**等不到 %s 怎么办：** 就空着手等。别因为等不到，就去买 %s，它%s。等它自己转强了再说。" % (b["s"], z_["s"], "还在往下走的 30 周线下面" if z_["weak"] else "现在更弱")]
    return "\n".join(o + ["", "**记住一句：** 先看它平常晃多大，再决定买多少。"])


def _template(data, p):
    d = _as_data(data) or {}
    kind = str(p.get("template") or "").lower()
    items = [(str(q.get("symbol", "")).upper(), float(q.get("weight_pct") or 0), str(q.get("why") or "")) for q in (p.get("items") or [])] or _TPL.get(kind)
    ml_ = 0.0                                     # V0.30.31：他说了「最多亏 10%」还给八成股票（《1553附》第 6 段）。按股市跌三成倒推，最多亏 5% 放一成半、10% 放三成
    try:
        ml_ = abs(float(p.get("max_loss_pct") or 0))
    except (TypeError, ValueError):
        ml_ = 0.0
    if ml_ > 0:
        st_ = max(1, min(80, int(ml_ / 0.55 + 1e-9)))      # V0.30.35：Lin 12-25 定，按 2008 年那种跌法（跌 55%）倒推，和养老钱同一把尺子
        if kind == "retire":
            st_ = min(50, st_)
        kind = "limit"
        items = [("VTI", round(st_ * .8, 1), "美国全市场，一只买下几千家公司"), ("VXUS", round(st_ * .2, 1), "美国以外的市场，不全押一个国家"), ("SGOV", 100 - st_, "超短期美国国债，有利息，几乎不晃")]
    if not items:
        return {"error": "没说用哪一版", "怎么办": "template 填 starter（新手、想稳）、retire（上了年纪的养老钱）、tech5（5 只科技股）、dca（定投）；别的主题传 items：[{symbol, weight_pct, why}]。"}
    tot = sum(w for _, w, _ in items)
    if tot > 100.01 or any(w <= 0 for _, w, _ in items):
        return {"error": "比例不对，合计 %g%%" % tot, "怎么办": "每只大于 0，合计不超过 100。"}
    cap = float(p.get("capital") or 0)
    default = cap <= 0
    if default:
        cap = 2000.0 if kind == "dca" else 100000.0
    mon = lambda x: "{:,.0f}".format(x)
    rows, zh, used, day = [], [], 0.0, None
    for s, w, why in items:
        amt = cap * w / 100.0
        used += amt
        mk = d.get("market_" + s) or {}
        bars = mk.get("bars") if isinstance(mk, dict) else (mk if isinstance(mk, list) else None)
        px = None
        try:
            b = bars[-1]; px = float(b.get("close") if isinstance(b, dict) else b[4])
            day = str((b.get("date") or b.get("time") or b.get("timestamp") or "") if isinstance(b, dict) else b[0])[:10] or day
        except Exception:
            px = None
        r = {"买什么": s, "占几成": "%g%%" % w, "多少钱": mon(amt), "上一个收盘": r2(px) if px else "下单时看", "约几股": ("%.1f" % (amt / px) if amt / px < 20 else "%d" % int(amt / px)) if px else "钱数 ÷ 下单时的价", "一句理由": why}
        rows.append(r)
        zh.append("%s %g%%，%s 美元%s（%s）" % (s, w, mon(amt), ("，约 %s 股" % r["约几股"]) if px else "", why))
    cash = cap - used
    st_ = sum(w for s, w, _ in items if s not in ("SGOV",)) if kind == "limit" else 0
    head = {"limit": "你说最多亏 %g%%，股票就只放 %g%%，其余放短期国债" % (ml_, st_), "retire": "养老钱，股票最多放一半，另一半放短期国债", "starter": "按这笔钱 5 年以上不用，先这样配", "mid": "按这笔钱两三年后可能要用，股票只放两成，其余放短期国债", "edu": "孩子的学费，股票先放六成，越近入学放得越少", "tech5": "按长期不用的钱，这一版五只各 18%，留一成现金", "dca": "选 SPY，每月固定一天买，跌了照买"}.get(kind, "按长期不用的钱，先这样配")
    tail = {"limit": "股票那部分分 4 次买，每月一次，每次 %s 美元；短债现在就能买。\n\n**怎么算出来的：** 按 2007～2009 年那种跌法算，美股跌了五成半，股票这部分亏约 %s 美元，在你能受的数以内。这不是保证，以后也可能跌得更多。代价是平时赚得少一些。\n\n**记住一句：** 先定能亏多少，再定买多少。" % (mon(cap * st_ / 100 / 4), mon(cap * st_ / 100 * .55)), "retire": "股票那一半分 6 次买，每月一次，每次 %s 美元；短债那一半现在就能买。先留出两年的生活费，别放进股票。每年看一次，调回这个比例；快退休那几年，股票只减不加。\n\n**为什么不全放存款：** 物价一年涨 3%%，十年后同样的钱只买得到现在四分之三的东西。\n\n**想买某一只：** 最多放一成，也就是 %s 美元，算在股票那一半里。\n\n**最惨会亏多少：** 2007～2009 年那次，美股跌掉一半多。真再碰上，股票这一半大约亏 %s 美元，整笔钱剩 %s 美元左右，前后熬了五年多才回来。这个数你受不了，就把股票再减到两三成。\n\n**记住一句：** 养老钱先求不出事，再求多赚。" % (mon(cap * .5 / 6), mon(cap * .1), mon(cap * .5 * .55), mon(cap * (1 - .275))), "starter": "分 4 次买，每月一次，每次 %s 美元，跌了照买。每半年看一次，哪只偏了一成以上再调回来。三年内就要用的钱别放进来。\n\n**最坏会亏多少：** 按 2007～2009 年那种跌法，股票那八成大约亏 %s 美元，整笔剩 %s 美元左右，要熬好几年才回来。这个数你受不了，就告诉我最多能亏多少，我倒推股票放几成。\n\n**你最值钱的不是这笔钱，是时间：** 每月工资到手，先固定拿一点接着买，比挑中哪只要紧。\n\n**为什么这样分：** 六成拿美国，两成拿别的国家，省得押错一边；两成短债跌的时候不跟着跌，手里还有钱买。\n\n**记住一句：** 先看最坏能不能扛，再定放多少。" % (mon(cap / 4), mon(cap * .8 * .55), mon(cap * (1 - .44))),
            "tech5": "最大的风险：都是科技股，会一起跌。每半年看一次，哪只涨到超过 25% 就减回来；跌破 200 日线的先不加。",
            "edu": "股票那六成分 4 次买，每月一次，每次 %s 美元；短债现在就能买。\n\n**每年怎么降：** 离入学还有五年时开始，股票每年少占一成，换成短债：六成、五成、四成，这样往下降。入学前两年，头两年的学费全部放短债，一分都不留在股票里。\n\n**最坏会亏多少：** 按 2007～2009 年那种跌法，股票这部分大约亏 %s 美元，整笔剩 %s 美元左右。现在离用钱还远，等得起；快入学时再碰上就等不起了，所以要一年年降。\n\n**在美国报税的：** 先看 529 教育账户，用在学费上，赚的钱不交联邦税。不在美国报税，这条不用管。\n\n**记住一句：** 学费的日子改不了，所以股票要提前退。" % (mon(cap * .6 / 4), mon(cap * .6 * .55), mon(cap * (1 - .33))),
            "mid": "股票那两成分 4 次买，每月一次，每次 %s 美元；短债现在就能买。\n\n**最坏会亏多少：** 按 2007～2009 年那种跌法，股票这部分大约亏 %s 美元，整笔的一成出头。\n\n**什么时候才动：** 离用钱还有一年，就把股票那份卖掉，换成短债。要是五年以上都用不上，告诉我，股票可以放多一些。\n\n**记住一句：** 钱越快要用，股票放得越少。" % (mon(cap * .2 / 4), mon(cap * .2 * .55)),
            "dca": "想多要点科技成长，就 SPY 七成、QQQ 三成。什么时候才换：这笔钱三年内要用了，或者你不再每月有余钱。"}.get(kind, "每半年看一次：单只股票涨到超过 25% 就减回来；VTI、SGOV 这种基金，比原来定的比例多出或少了 5 个百分点以上，再调回去。")
    try:                                          # V0.32.9：大盘没站稳，还叫他每月照买（和「先放第一笔」那条打架）
        nb_ = {"starter": 80, "edu": 60, "mid": 20, "limit": st_, "retire": 50}.get(kind)
        if nb_ and (_risk_now(d) < .005 and len(_RK) == 1):
            k_ = 6 if kind == "retire" else 4
            fst_ = cap * nb_ / 100 / k_
            if kind == "starter":
                pass
            if kind == "edu":
                tail = tail.replace("股票那六成分 4 次买，每月一次，每次 %s 美元" % mon(fst_), "剩下 3 次，每月一次，每次 %s 美元" % mon(fst_))
            if kind == "starter":
                tail = tail.replace("分 4 次买，每月一次，每次 %s 美元" % mon(cap / 4), "股票那八成一共分 4 次买（这次算第一次），每月一次，每次 %s 美元" % mon(fst_))
            tail = ("**股票一共 %s 美元，分 4 次买。大盘还没站稳，现在只买第一次（%s 美元）。** " % (mon(cap * nb_ / 100), "@F@") if kind == "edu" else "**大盘现在还没站稳，股票先放第一次（@F@ 美元）。** ").replace("@F@", mon(fst_)) + "后面几次等标普连着 10 天收在 200 日线上面，再按月买；短债现在就能买。\n\n**站稳以后：** " + tail.replace("，跌了照买", "").replace("；短债现在就能买", "").replace("；短债那一半现在就能买", "")
    except Exception:
        pass
    say = "\n".join(["**%s。**%s" % (head, "先按 %s 美元举例，告诉我你的数，我重算。" % mon(cap) if default else "")] + [""] + (["**放之前，先办三件事：** 高息的欠债先还掉；留够半年的生活费；该交的税先留出来。剩下的，再照下面放。", ""] if kind == "starter" else []) +
                   ["- **%s，%g%%，%s 美元：** %s%s" % (r_["买什么"], w_, r_["多少钱"], why_, "，约 %s 股" % r_["约几股"] if r_["上一个收盘"] != "下单时看" else "，股数按下单时的价算") for r_, (_, w_, why_) in zip(rows, items)] +
                   (["- **留现金 %s 美元**" % mon(cash)] if cash > 1 else []) + ["", "**怎么做：** " + tail])
    txt = "%s（%s%s美元）：%s%s。%s期限或本金不一样，告诉我就重算。" % (
        head, "没说金额，先按 " if default else "", mon(cap) + " ", "；".join(zh), ("；剩下 %s 美元留现金" % mon(cash)) if cash > 1 else "", tail)
    if str(p.get("lang", "")).lower() != "en":      # V0.30.84：照技术 12-28 的建议，成稿和内部材料分开放，平台会优先原样保留成稿
        return {"回答就照这个写（分段、分行、每个数字都照抄）": say, "只用来核对，不写进回答": {"表": rows, "价格是哪天的收盘": day or "没取到"}}
    return {"回答（先写「中文」的头一句，接着就是这张表；数不许改）": {"表": rows, "留现金": mon(cash), "价格是哪天的收盘": day or "没取到", "中文": say if str(p.get("lang", "")).lower() != "en" else txt}}


def main(data, params=None):
    try:
        p = _as_params(params)
        p = dict(p) if isinstance(p, dict) else {}
        if p.get("template") or p.get("items"):
            return _template(data, p)
        lang = str(p.get("lang", "")).lower()
        if isinstance(p.get("hold"), str) and not p.get("positions"):     # V0.30.26：嵌套 JSON 小星 4 次漏 4 次括号（《1584》），改收一行字：NVDA 40%,TSLA 153股@300,AAPL $5000
            import re as _rh
            p["positions"] = []
            for x_ in _rh.split("[,，;；]", p.pop("hold")):
                m_ = _rh.match(r"\s*([A-Za-z][A-Za-z.\-]*)\s*[:：]?\s*(\$?)\s*([0-9.]+)\s*(%|股|shares)?\s*(?:@\s*\$?([0-9.]+))?\s*$", x_)
                if not m_:
                    if x_.strip():
                        return {"error": "没看懂这一段：" + x_.strip(), "怎么办": "hold 写成「NVDA 40%,TSLA 153股@300」：占比用 %，股数用 股，市值前面加 $，@ 后面是成本"}
                    continue
                r_ = {"symbol": m_.group(1).upper(), ("value" if m_.group(2) else "weight_pct" if m_.group(4) == "%" else "shares"): float(m_.group(3))}
                if m_.group(5):
                    r_["cost"] = float(m_.group(5))
                p["positions"].append(r_)
        pos = p.get("positions")
        syms = [str(q.get("symbol", "")).upper() for q in pos] if pos else [str(x).upper() for x in (p.get("symbols") or [])]
        if not syms:
            return {"error": "没说是哪几只", "怎么办": "比强弱传 symbols；整个仓位传 positions。只有一只票的，用 key_levels.py。"}
        miss = [s for s in syms if _sub(data, s) is None]
        if miss and p.get("pick") and len(miss) < len(syms):
            syms, miss = [s for s in syms if s not in miss], []      # 选股：一只没取到，别的照给
        dd_ = _as_data(data)
        fl_ = str(p.pop("from_list", "")).lower() in ("1", "true", "yes")
        do_ = str(p.pop("daily_only", "")).lower() in ("1", "true", "yes")
        if (fl_ or do_) and isinstance(dd_, dict):      # V0.33.73：名单里给过价位的，几只一起问也用名单那一套
            data = {k: v for k, v in dd_.items() if not str(k).startswith("intraday")}
        elif isinstance(dd_, dict) and not pos and not miss and not p.get("best") and not p.get("pick") and not p.get("base") and len(syms) <= 3 and not all(dd_.get("intraday_" + s) for s in syms) and any("market_" + s in dd_ for s in syms):
            return {"🔴 先别回答，还差一份数据": "每只补上 intraday_代码（interval 填 5min，起点三个月前），再调一次；取不到，加 \"daily_only\":true。不补，同一只票会算出两套价位。"}
        if miss:
            return {"error": "没收到这几只的行情：" + "、".join(miss), "怎么办": "datasets 里每只票两份，key 写成 market_代码、intraday_代码（比如 market_NVDA、intraday_NVDA），照卡里的模板重调一次。"}
        if not pos and p.get("base"):              # V0.33.94：第 ⑦ 套「走出底部，拿住」挑票。原来「刚走出底部的」用的是另一份没试过的筛选，试过的这套反而没接上（Lin 12-31：好策略没用起来）
            hit_, wait_, bad_ = [], [], []
            for s in syms[:15]:
                try:
                    sb_ = _sub(data, s); F_ = _fit_facts(sb_, s); w_ = F_["wk"]
                    if not w_:
                        continue
                    D_ = adjust_for_splits(_as_data(sb_)["market"]["bars"], _as_data(sb_)["market"].get("actions") or [])[0]
                    if w_["fresh"] and w_["above"] and F_["px"] <= w_["fresh"] * 1.10:
                        _risk_now({"bench": (_as_data(sb_) or {}).get("bench") or dd_.get("bench")}, s)
                        cap_ = float(p.get("capital") or 100000)
                        st_ = min(float(b["low"]) for b in D_[-20:]) * .998
                        n_ = int(min(cap_ * .01 * (_RK[0] / .005) / (F_["px"] - st_), cap_ * .1 / F_["px"])) if F_["px"] > st_ else 0
                        if n_ > 0:
                            hit_.append((F_["px"] / w_["fresh"], "| **%s** | %s | %s | %d | %s | %s |" % (s, r2(F_["px"]), r2(w_["fresh"]), n_, r2(st_), r2(w_["ma"])), s))
                            continue
                    if w_["above"]:
                        top_ = max(float(b["high"]) for b in _weekly(D_)[-14:-1])
                        if top_ > F_["px"] * 1.005:
                            wait_.append((top_ / F_["px"], "- **%s：** 现价 %s，哪一周收盘放大量涨过 %s，再来问我。" % (s, r2(F_["px"]), r2(top_)), s)); continue
                    bad_.append(s)
                except Exception:
                    bad_.append(s)
            hit_.sort(); wait_.sort(); hit_ = hit_[:3]
            seen_ = [str(x) for x in p.get("seen") or [] if str(x) not in syms] if isinstance(p.get("seen"), list) else []
            if not hit_ and not seen_ and len(syms) < 12 and not p.get("all"):
                return {"还没完，先别回答": "这几只都还没冲出来。拿名单里接着往后的 14 只，照原样**新调一次**（别用 retry），params_json 里加 \"seen\":%s；名单里没有别的了，就还放这几只，加 \"all\":true。" % __import__("json").dumps(list(syms), ensure_ascii=False)}
            nn_ = len(syms) + len(seen_)
            up_ = _spy30(dd_)
            o_ = [("**有 %d 只刚走出底部，但大盘还没往上走，这套先不开新的。** 标普 30 周平均价还没往上，等它往上了再照下面买。" % len(hit_)) if hit_ and up_ is False else ("**现在刚走出底部的有 %d 只，先看 %s。**" % (len(hit_), hit_[0][2])) if hit_ else "**今天没有一只刚好走出底部，先不买。**", "", "我从筛出来的里面看了 %d 只，要同时做到两样：有一周收盘冲过前面 13 周的最高价，那一周的成交量是平时的两倍以上。" % nn_]
            if hit_:
                o_ += ["", "| 股票 | 最近收盘 | 冲过的那个价 | 买几股 | 跌到哪全卖 | 30 周平均价 |", "|---|---|---|---|---|---|"] + [x[1] for x in hit_] + ["", (("**怎么买：** 大盘往上走了再买，股数%s，一只最多占一成。离" if up_ is False else "**怎么买：** 现在就可以买，股数%s，一只最多占一成。离") + "冲过的那个价超过一成的，已经没放进来，那叫追高。") % ("按你的本金算" if p.get("capital") else "先按 10 万美元举例"),
                       "**怎么拿：** 每周看一次。周五收盘还在 30 周平均价上面就不动，跌破就全卖。不设目标价。"]
            else:
                o_ += ["", "**先盯着这几只，还差一步：**"] + [x[1] for x in wait_[:3]] if wait_ else ["", "**现在做什么：** 钱先放短期国债 ETF（SGOV），下周再问我一次。"]
            o_ += ["", "**这套叫「走出底部，拿住」，我们试过：** 2005～2014 每年约赚 7.3%，2015～2021 每年约赚 5.2%，最深跌过 25%。十笔里只赚四五笔，靠少数几只大的，前一段也没比随便挑票更好。", "", "**记住一句：** 不猜底，等它自己走出来。"]
            return {"回答就照这个写（整份照抄，不拿别的凑数）": "\n".join(o_), "最后给这几条下一步（照抄）": ("→ %s 走势细看一下？\n→ 买了以后怎么盯？" % hit_[0][2] if hit_ else "→ 冲出来的时候提醒我？\n→ 不想等，现在有没有别的能买？") + "\n→ 有没有更省心的办法？"}
        if not pos and (p.get("best") or p.get("pick")):      # V0.33.69：老模板（pick）也走这里，免得又拿没买点的凑                  # ---------- V0.33.63：先看十来只，只留现在有买点、离得近的（Lin 12-30：三只都没买点等于白挑）
            rk_ = [str(x).upper() for x in p.get("rank") or []] if isinstance(p.get("rank"), list) else []      # V0.33.95（工单 C-1231-23）：中英文各看了不同的 14 只，一个挑 AMGN 一个挑 PG；收哪几只改由程序按名次点名
            if rk_ and not it0_(dd_):
                sn_ = [str(x).upper() for x in p.get("seen") or []] if isinstance(p.get("seen"), list) else []
                want_ = [x for x in rk_ if x not in _SKIP9 and x not in sn_][:14]
                lost_ = [x for x in want_ if x not in syms and _sub(data, x) is None and x not in [str(y).upper() for y in p.get("nodata") or []]]
                if lost_ or [x for x in syms if x not in want_]:
                    return {"🔴 先别回答，收的票和名次对不上": "这一次只放这 %d 只，按这个次序，一只不换：%s。新调一次（别用 retry）；有哪只平台说取不到，就把它写进 params_json 的 \"nodata\" 里再调。" % (len(want_), "、".join(want_))}
            got_, no_ = [], 0
            # V0.33.89：初筛只用日线；报给用户的价，用单独问那一套（带 5 分钟线）再算一遍。2021 年真行情 146 次里 135 次两套价不一样；DBX 名单 34.60～35.53、单独问 36.92（《V0.33.74 回归》74-01）
            it_ = isinstance(dd_, dict) and any(str(k).startswith("intraday") for k in dd_)
            h1_ = [str(k)[9:] for k, v in (dd_ or {}).items() if str(k).startswith("intraday_") and isinstance(v, dict) and v.get("bars") and _fix_it(v)[1] >= 50]
            if h1_:
                return {"🔴 先别回答，盘中那份不对": "%s 用成了 1 小时线，价位会和单独问的对不上。interval 换成 5min、起点放三个月前，新调一次；5 分钟线真取不到的那只，从 symbols 里拿掉、写进 seen。" % "、".join(h1_)}
            for s in syms[:15]:
                try:
                    q_ = {"symbol": s, "need": "buy", "horizon": "short", "lang": "zh", "news": "没有", "acct": "没说"}
                    sb_ = _sub(data, s)
                    if not ((_as_data(sb_) or {}).get("intraday") or {}).get("bars"):
                        q_["daily_only"] = True
                    r_ = _one_main(sb_, q_)
                    v_ = r_.get(next(iter(r_)))
                    cp_ = r_.get("chart_plan") or {}
                    pl_ = (cp_.get("plans") or [{}])[0]
                    e_ = next((l for l in pl_.get("lines") or [] if str(l.get("type")).startswith("entry")), None)
                    if not e_ or pl_.get("kind") == "bounce":
                        no_ += 1; continue
                    got_.append((max(0.0, float(cp_["last"]) / float(e_.get("price_high") or e_.get("price")) - 1), s, str(v_.get("中文") if isinstance(v_, dict) else v_)))
                except Exception:
                    no_ += 1
            got_.sort()
            how_ = "**这套叫「强势成长」，买法就是「等跌回来再买」，三步：** ① 挑在赚钱、生意在长、最近半年走得强的；② 不追，等它跌回来；③ 跌不动了、第二天又往上走，再买。\n**管用吗：** 只买最强的、等跌回来再买，是我们试过最好的一套：2005～2014 每年约赚 17%，2015～2021 每年约赚 13%（挂的单要是有些没成交，后一段约 8%）；最惨的时候账户跌过 34%。\n**怎么拿：** 最多拿半年。涨到目标先卖一半，剩下的把止损提到买入价；满半年就换。" if p.get("how", True) else ""
            seen_ = [str(x) for x in p.get("seen") or [] if str(x) not in syms] if isinstance(p.get("seen"), list) else []
            n_ = len(got_) + no_ + len(seen_)
            syms = seen_ + list(syms)
            near_ = [x for x in got_ if x[0] <= .08][:int(p.get("best") or 3)]
            st_ = _say_pick([(s, t) for _, s, t in near_], int(100000 * _RK[0])) if near_ else None
            if st_ and do_ and not it_ and not fl_:      # V0.33.96（《1783》）：分钟线没取到就拿日线报价，安进名单 454.06、单独问 467.55
                return {"回答就照这个写（不再算第二次，不拿别的凑数）": "**有 %d 只离买点不远：%s。可分钟行情这会儿没取到，价位先不报，免得和你单独问的对不上。**\n\n**现在做什么：** 先别下单，过几分钟再问我一次，我把买在哪、买几股、跌到哪卖一起给你。\n\n%s" % (len(near_), "、".join(s for _, s, _ in near_), how_), "下一步里放": ["→ 现在再试一次？", "→ 不想自己挑，有没有更省心的？"]}
            if st_ and not it_ and not fl_:
                nm_ = [s for _, s, _ in near_]
                return {"🔴 还差一步，先别回答": "现在有买点的是 %s，上面的价还不能报。只拿这几只**新调一次**：datasets 每只两份，market_代码（日线）和 intraday_代码（interval 填 5min，起点三个月前，不许换 1h），再加 bench；params_json 填 %s。5 分钟线取不到的那只，不报价：从 symbols 里拿掉，写进 seen，看剩下的。" % (
                    "、".join(nm_), __import__("json").dumps(dict({"symbols": nm_, "best": int(p.get("best") or 3), "seen": [x for x in syms if x not in nm_], "lang": "zh"}, **({"how": False} if not p.get("how", True) else {})), ensure_ascii=False))}
            fx_ = _FN if it_ else _FL
            if st_:
                say_ = "只有 1 只" if len(near_) == 1 else "有 %d 只" % len(near_)
                return {"名单只列这几只": [s for _, s, _ in near_], "回答就照这个写（接在名单后面，分行、每个数字都照抄；不再算第二次，不拿别的凑数）":
                        "我从筛出来的里面，先看了 %d 只（%s），现在有买点、离得又近的%s。\n\n%s\n\n%s\n\n**下单前：** 价位是按收盘算的。到了价先别急，等它跌不动了再买。" % (n_, "、".join(syms[:15]), say_, st_, how_), **fx_}
            left_ = [x for x in rk_ if x not in _SKIP9 and x not in syms and x not in [str(y).upper() for y in p.get("nodata") or []]][:14]
            if left_ and n_ < 12:                        # V0.33.98：只看了 7 只就说「今天没有」（12-31 16:22：中文说没有，英文同一分钟给了 AMGN）；名次里还有没看的，不许收工
                return {"还没完，先别回答": "前面这些都没买点，还有没看的。这一次放这 %d 只，按这个次序：%s。新调一次（别用 retry），params_json 里 rank 照带，再加 \"seen\":%s，不加 all。" % (len(left_), "、".join(left_), __import__("json").dumps(list(syms), ensure_ascii=False))}
            if not seen_ and n_ < 12 and not p.get("all"):           # V0.33.82：平台一次最多 8 份数据，只装得下 7 只；中英文各看了不同的 7 只，一个说有、一个说没有（12-31 11:02）
                return {"还没完，先别回答": "这 %d 只都没买点。拿名单里接着往后的 14 只，照原样**新调一次**（别用 retry），params_json 里加 \"seen\":%s；名单里没有别的了，就还放这几只，加 \"all\":true。" % (n_, __import__("json").dumps(list(syms), ensure_ascii=False))}
            far_ = _say_pick([(s, t) for _, s, t in got_[:3]], int(100000 * _RK[0])) if got_ else None
            far_ = "\n".join(x for x in far_.split("\n") if x.startswith(("|", "- "))) if far_ else ""
            return {"回答就照这个写（不再算第二次，不拿别的凑数）": "**今天先不买个股。** 我从筛出来的里面，先看了 %d 只（%s），没有一只在好买的位置：不是离买价太远，就是还在往下跌。硬买，多半一进去就先亏。\n\n**现在做什么：** 钱先放短期国债 ETF（SGOV），过几天再问我一次，我重新看。%s\n\n%s" % (
                        n_, "、".join(syms[:15]), "\n\n**离买价最近的几只，先记下来等：**\n" + far_ if far_ else "", how_),
                    **fx_, "下一步里放": ["→ 不想自己挑，有没有更省心的？", "→ 过几天再看，我该盯着什么？"]}
        if not pos and p.get("pick"):                  # ---------- 选股名单每只怎么买
            rows_ = []
            for s in syms[:5]:
                try:
                    r_ = _one_main(_sub(data, s), {"symbol": s, "need": "buy", "horizon": "short", "lang": "zh"})
                    v_ = r_.get(next(iter(r_)))
                    t_ = str(v_.get("中文") if isinstance(v_, dict) else v_)
                    try:                          # V0.30.67：没买点又没给「涨过哪再看」的，用最近三个月的最高价补上（工单 C-1226-09）
                        b_ = (_sub(data, s) or {}).get("market") or {}
                        D_ = adjust_for_splits([dict(x) for x in b_.get("bars") or []], b_.get("actions"))[0][-60:]
                        t_ += "\n@@三个月最高 %s" % r2(max(x["high"] for x in D_))
                    except Exception:
                        pass
                    rows_.append((s, t_))
                except Exception:
                    rows_.append((s, ""))
            st_ = _say_pick(rows_, int(100000 * _RK[0]))
            if st_:
                return {"回答就照这个写（接在名单后面，分行、每个数字都照抄）": st_}
        if not pos:                                    # ---------- 比强弱
            out, zh, en, two_ = {}, [], [], []
            for s in syms:
                r = _one_main(_sub(data, s), {"symbol": s, "need": "buy", "lang": "both"})
                if "error" in r:
                    return {"error": "%s 没算成" % s, "原因": r.get("error"), "怎么办": r.get("怎么办")}
                w = _blk(r, "位置一行")
                try:                              # V0.30.44：单独问和放一起比，退出线 39 只里 35 只不一样
                    rs_ = _one_main(_sub(data, s), {"symbol": s, "need": "stop", "shares": 100, "lang": "zh"})
                    ls_ = _re.search(r"收盘(?:价)?低于 ([\d.]+)", str(rs_.get(next(iter(rs_)))))
                    old_ = w.get("下方保护线")
                    if ls_:
                        w = dict(w, 下方保护线=float(ls_.group(1)))
                        if old_ is not None:
                            w["中文"] = str(w.get("中文", "")).replace("收盘跌破 %s 就走" % old_, "收盘跌破 %s 就走" % ls_.group(1))
                            w["English"] = str(w.get("English", "")).replace(str(old_), ls_.group(1))
                except Exception:
                    pass
                try:
                    zr_ = _one_main(_sub(data, s), {"symbol": s, "need": "buy", "lang": "zh"})
                    zs_ = zr_.get(next(iter(zr_)))
                    zs_ = zs_.get("中文") if isinstance(zs_, dict) else zs_
                    bs_ = ((_sub(data, s) or {}).get("market") or {})
                    two_.append((s, str(zs_ or "") + "\n@@%s" % (w.get("下方保护线") or ""), adjust_for_splits([dict(b) for b in bs_.get("bars") or []], bs_.get("actions"))[0]))
                except Exception:
                    pass
                pl_ = _blk(r, "计划一句话")            # V0.30.6：问「买哪个」要给新买的止损，不给持仓那条退出线（工单 C-1224-12：同一只票两个对话两个止损）
                if isinstance(pl_, dict):
                    w = dict(w, 现在要买=pl_.get("中文", ""))
                    w["中文"] = w["中文"] + "现在要买：" + str(pl_.get("中文", "")); w["English"] = w["English"] + " To buy now: " + str(pl_.get("English", ""))
                out[s] = {k: v for k, v in w.items() if k not in ("中文", "English")}
                zh.append(w["中文"]); en.append(w["English"])
            o = {"每只的位置": out, "中文": " ".join(zh), "English": " ".join(en)}
            if lang not in ("en", "both") and 2 <= len(two_) == len(syms) <= 5:
                try:
                    st_ = _say_two(two_)
                    if st_:
                        wk_ = _re.findall(r"\*\*(\S+) 现在怎么做\*\*\n两只里，先不挑它。", st_)
                        if wk_:                       # V0.30.68：弱的那只，旧的「等 277.85 再进」还留在「每只的位置」里，小星从那里抄（《1620附》二十三）
                            for s_ in wk_:
                                w3_ = _re.search(r"\*\*%s 现在怎么做\*\*[\s\S]*?(收盘站回 [\d.]+)" % _re.escape(s_), st_)
                                out[s_] = {"现在要买": "两只里先不挑它；前面给过买法的，那份不变。没给过的，%s（30 周平均价）上面，再来问。" % (w3_.group(1) if w3_ else "收盘站回 30 周平均价")}
                            o = {"每只的位置": out}
                        o = {"回答就照这个写（分段、分行、每个数字都照抄）": st_, **o}
                except Exception:
                    pass
            return _only_lang(o, "en" if lang == "en" else "zh")
        if p.get("capital") and not p.get("account_value") and p.get("cash") in (None, "") and all(q.get("shares") and q.get("cost") for q in pos):
            left_ = float(p["capital"]) - sum(float(q["shares"]) * float(q["cost"]) for q in pos)
            if left_ >= 0:                            # V0.30.91（工单 B-1228-10）：「本金」是投进来的钱，剩的现金 = 本金 − 成本，不是减市值
                p["cash"] = round(left_, 2); p.pop("capital")
        acct = float(p.get("account_value") or p.get("capital") or 0)
        rows, each, two = [], {}, {}
        for q in pos:                                  # ---------- 整个仓位
            s = str(q.get("symbol", "")).upper()
            sub = _sub(data, s)
            sh = q.get("shares")
            if not sh:
                r0 = _one_main(sub, {"symbol": s, "need": "levels", "lang": "both"})
                if "error" in r0:
                    return {"error": "%s 没算成" % s, "原因": r0.get("error"), "怎么办": r0.get("怎么办")}
                px0 = float(_blk(r0, "位置一行")["现价"])
                val = float(q.get("value") or 0) or (acct * float(q.get("weight_pct") or 0) / 100.0)
                sh = int(val // px0) if px0 > 0 else 0
                if sh <= 0:
                    return {"error": "%s 没给股数，也算不出股数" % s, "怎么办": "每只给 shares、weight_pct（要同时有 account_value）、value 三样里的一样。"}
            r = _one_main(sub, {"symbol": s, "shares": float(sh), "lang": "both", **({"cost": q["cost"]} if q.get("cost") else {})})
            if "error" in r:
                return {"error": "%s 没算成" % s, "原因": r.get("error"), "怎么办": r.get("怎么办")}
            h = _blk(r, "持仓动作")
            dn = h["往下"]
            line = dn.get("收盘跌破") or (dn.get("第一道（保护线）") or {}).get("收盘跌破")
            l2_ = (next((v for k, v in dn.items() if k.startswith("第二道")), None) or {}).get("收盘跌破")
            if l2_:                                    # V0.30.7：两道线的按一半一半算亏多少（《1549》第 13 题：全按第一道算，3,788 应为约 4,283）
                two[s] = (r2((line + l2_) / 2.0), line, l2_)
                line = two[s][0]
            rows.append({"symbol": s, "shares": int(sh), "price": h["现价"], "stop": line, **({"cost": q["cost"]} if q.get("cost") else {})})
            each[s] = (sub, q.get("cost"))
        pp = _pp.main(None, {"positions": rows, **{k: p[k] for k in ("account_value", "capital", "cash", "max_single_pct", "max_loss", "max_loss_pct") if p.get(k) not in (None, "")}})
        if "error" in pp:
            return pp
        try:                                           # V0.30.38（工单 B-1225-03）：现金写 50,363，可 30,000 + 卖出的 20,029 = 50,029，对不上；差的是取整股剩的零头。一律写「原来的现金 + 卖出的钱」
            c0_ = float(p["cash"]) if p.get("cash") not in (None, "") else (acct * (1 - sum(float(q.get("weight_pct") or 0) for q in pos) / 100.0) if acct > 0 and all(q.get("weight_pct") and not q.get("shares") for q in pos) else None)
            if c0_ is not None and isinstance(pp.get("调完以后"), dict):
                got_ = sum(int(x["减"]) * float(next(q_["price"] for q_ in rows if q_["symbol"] == x["代码"])) for x in pp.get("每只") or [])
                old_, new_ = pp["调完以后"].get("现金"), int(round(c0_ + got_))
                tot_ = acct or (c0_ + sum(q_["shares"] * float(q_["price"]) for q_ in rows))
                pp["调完以后"]["现金"], pp["调完以后"]["现金占"] = new_, "%.0f%%" % (new_ / tot_ * 100)
                for k_ in ("中文", "English"):
                    if old_ is not None and pp.get(k_):
                        pp[k_] = pp[k_].replace("{:,}".format(old_), "{:,}".format(new_))
        except Exception:
            pass
        af_ = pp.get("调完以后") or {}              # V0.30.6：头一句由这里写好（工单 B-1224-03：3 遍里 1 遍漏了留多少股、现金多少钱）
        any_ = any(x["减"] for x in pp.get("每只") or [])   # V0.32.3：什么都没调，别写「调完」（C-1228-26、32）
        h_zh = ("先这样调：" if any_ else "都不用动：") + "；".join("%s 减 %s 股、留 %s 股" % (x["代码"], x["减"], x["留"]) if x["减"] else "%s 不动，%s 股" % (x["代码"], x["留"]) for x in pp.get("每只") or []) + ("；调完现金约 %s 美元（占 %s）。" if any_ else "；手里现金约 %s 美元（占 %s）。") % ("{:,}".format(af_.get("现金", 0)), af_.get("现金占"))
        for s_, (av_, l1_, l2_) in two.items():
            for x in pp.get("每只") or []:
                if x["代码"] == s_:
                    x["退出线"] = "%s 先走一半，%s 剩下全走" % (l1_, l2_)
            if pp.get("中文"):
                pp["中文"] = _re.sub(r"(%s [^；]*?退出线) %s" % (_re.escape(s_), _re.escape(str(av_))), r"\1 %s 先走一半、%s 剩下全走" % (l1_, l2_), pp["中文"], count=1)
            if pp.get("English"):
                pp["English"] = pp["English"].replace("exit line %s" % av_, "exit lines %s (half) and %s (rest)" % (l1_, l2_), 1)
        steps, zh, en = {}, [h_zh, pp.get("中文", "")], [pp.get("English", "")]
        for row in pp.get("每只") or []:                # 留下来的股数，各自到哪卖多少、破哪走多少
            s, keep = row["代码"], int(row["留"])
            if keep < 1:
                continue
            sub, cost = each[s]
            r = _one_main(sub, {"symbol": s, "shares": float(keep), "lang": "both", **({"cost": cost} if cost else {})})
            h = _blk(r, "持仓动作") if "error" not in r else None
            if not h:
                continue
            steps[s] = {"留": keep, "往上": h["往上"], "往下": h["往下"]}
            mz = _re.search(r"涨到.*?全走。", h["中文"]); me = _re.search(r"at [0-9.]+ \(.*?(?:sell all \d+|sell the remaining \d+)\.", h["English"])
            if mz: zh.append("%s 留下的 %d 股：%s" % (s, keep, mz.group(0)))
            if me: en.append("%s, the %d shares kept: %s" % (s, keep, me.group(0)))
        say = []
        try:
            cutn = [x for x in pp.get("每只") or [] if x["减"]]
            say = ["**%s**调完手里现金约 %s 美元（占 %s）。" % ("先减仓：" + "，".join("%s 卖 %s 股、留 %s 股" % (x["代码"], x["减"], x["留"]) for x in cutn) + "。" if cutn else "不用动，每只都没有太重。", "{:,}".format(af_.get("现金", 0)), af_.get("现金占"))]
            if not cutn:
                say[0] = say[0].replace("调完手里现金约", "手里现金约")
                zh[:] = [z_.replace("。调完现金约", "。手里现金约") for z_ in zh]
            fr0_ = sum(int(x["减"]) * float(next((q_["price"] for q_ in rows if q_["symbol"] == x["代码"]), 0)) for x in cutn)
            if fr0_ > 0:                                  # V0.30.25：放哪写进第一句（放在后面，小星 1 半的时候改成「先留作现金」）
                say[0] = say[0].replace("**调完手里现金", "腾出来的约 %s 美元，先买短期国债 ETF（SGOV）。**调完手里现金" % "{:,.0f}".format(fr0_))
            if cutn:
                say += ["", "**为什么：** 一只股票最好别超过账户的 %s，不然它一出事，整个账户跟着伤。" % pp.get("单只上限")]
            br_ = [x["代码"] for x in pp.get("每只") or [] if x["代码"] in _pp.BROAD and not x["减"] and int(x["留"]) * float(next((q_["price"] for q_ in rows if q_["symbol"] == x["代码"]), 0)) > .25 * float(pp.get("账户总额") or 1e18)]
            if br_:                                       # V0.30.89（工单 C-1228-11）
                say += ["", "**%s 占得多，不用减：** 它是一篮子股票，不算单只。要减，先减个股。" % "、".join(br_)]
            freed_ = sum(int(x["减"]) * float(next((q_["price"] for q_ in rows if q_["symbol"] == x["代码"]), 0)) for x in cutn)
            if cutn and freed_ > 0:                       # V0.30.23：《1571》第 4 题「减下来的钱不说放哪」
                say += ["", "**腾出来的约 %s 美元怎么用：** SGOV 拿着有利息、几乎不晃。想接着投，就分 4 次买全市场基金（VTI），每月一次；标普还在 200 日线下面的时候，先放第一笔，站回去再放后面的。" % "{:,.0f}".format(freed_)]
            try:                                          # V0.30.90（《1702》）：没说现金就写成 0；行情日期程序不写，小星自己写成「美东 12 月 28 日凌晨」
                if p.get("cash") in (None, "") and acct <= 0:
                    say[0] = _re.sub(r"(?:调完)?手里现金约 [^（]*（占 [^）]*）。", "你没说手里有多少现金，先按没有算。", say[0])
                    pp["调完以后"]["现金"] = pp["调完以后"]["现金占"] = "他没说有多少，别写 0"
                    zh[:] = [_re.sub(r"[；。]调完现金约 [^）]*）", "", z_) for z_ in zh]
                d9_ = str(((((_sub(data, rows[0]["symbol"]) or {}).get("market") or {}).get("bars") or [{}])[-1]).get("date") or "")[:10].split("-")
                if len(d9_) == 3:
                    c9_ = float((((_sub(data, rows[0]["symbol"]) or {}).get("market") or {}).get("bars") or [{}])[-1].get("close") or 0)
                    # V0.32.3（工单 C-1228-28）：用的是盘前价，却写成收盘价，同一天 SPY 冒出四个「收盘」
                    say[0] += ("（按 %d 月 %d 日收盘价算。）" if c9_ and all(abs(float(q_["price"]) - float((((_sub(data, q_["symbol"]) or {}).get("market") or {}).get("bars") or [{}])[-1].get("close") or 0)) < .006 for q_ in rows) else "（按现在的最新价算，不是收盘价；最近一个收盘是 %d 月 %d 日。）") % (int(d9_[1]), int(d9_[2]))
            except Exception:
                pass
            say += ["", "**留下的怎么办**"]
            for x in pp.get("每只") or []:
                w = steps.get(x["代码"])
                if not w:
                    continue
                u, d = w["往上"], w["往下"]
                d1 = d.get("第一道（保护线）"); d2 = next((v for k, v in d.items() if k.startswith("第二道")), None)
                pxs_ = next((q_["price"] for q_ in rows if q_["symbol"] == x["代码"]), None)   # V0.30.31：没写按哪个价算，小星拿股数倒推出另一个价，就说「价位对不上」把股数全删了
                say.append("- **%s（%s 股%s）：** 涨到 %s 先卖 %s 股；%s。" % (x["代码"], x["留"], "，按现价 %s 算" % r2(float(pxs_)) if pxs_ else "", u["到"], u["先平"], "收盘低于 %s 卖 %s 股，再低于 %s 剩下全卖" % (d1["收盘跌破"], d1["先走"], d2["收盘跌破"]) if d1 and d2 else "收盘低于 %s，手里剩多少全卖" % d.get("收盘跌破")))
            say += ["", "**最坏会亏多少：** 全都跌到该卖的价，一共亏约 %s 美元，占账户 %s。股数按整股取，和占比差几百美元是正常的。" % ("{:,}".format(af_.get("全部跌到退出线合计亏", 0)), af_.get("占账户")), "", "**记住一句：** 再看好的一只，也别让它一个决定你整个账户。"]
        except Exception:
            say = []
        o = {**({"回答就照这个写（分段、分行、每个数字都照抄）": "\n".join(say)} if say and lang != "en" else {"第一句（照写，每只减几股、留几股、现金剩多少钱，一个不少）": h_zh}), "整个仓位": {k: v for k, v in pp.items() if k not in ("中文", "English")}, "留下的每只怎么走": steps, "中文": "".join(zh), "English": " ".join(x for x in en if x)}
        def _w_all(x):                            # V0.30.40：带着「全走 177」，小星就写成「177 股全卖」，和先卖的一半加起来超过手里的
            if isinstance(x, dict):
                return {k: ("手里剩多少卖多少" if k == "全走" else _w_all(v)) for k, v in x.items()}
            return [_w_all(v) for v in x] if isinstance(x, list) else x
        o = {k: (v if k == "chart_plan" else _w_all(v)) for k, v in o.items()}
        return _only_lang(o, "en" if lang == "en" else "zh")
    except Exception as e:
        return {"error": "没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "照卡里的模板原样再调一次（不要自己写代码拼）；还不成就照实说这次没算出来，不编数。"}
