

# ===== 多只一起算（卡瘦身 v0.7，2026-12-19）：比强弱、整个仓位怎么调，都只调这一次 =====
# data 里每只票两份：market_代码（日线）、intraday_代码（5 分钟线）。params：
#   比强弱：    {"symbols":["TQQQ","SOXL"],"lang":"zh"}
#   整个仓位：  {"positions":[{"symbol":"NVDA","weight_pct":40},{"symbol":"TSLA","shares":153,"cost":300}],
#               "account_value":200000,"max_loss":30000,"max_single_pct":25,"lang":"zh"}
#   每只给 shares（股数）、weight_pct（占账户百分之几）、value（市值）三样里的一样就行。
_one_main = main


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
    return {"market": mk, **({"intraday": it} if it is not None else {})}


def _blk(o, prefix):
    return next((v for k, v in o.items() if k.startswith(prefix)), None)


def main(data, params=None):
    try:
        p = _as_params(params)
        p = dict(p) if isinstance(p, dict) else {}
        lang = str(p.get("lang", "")).lower()
        pos = p.get("positions")
        syms = [str(q.get("symbol", "")).upper() for q in pos] if pos else [str(x).upper() for x in (p.get("symbols") or [])]
        if not syms:
            return {"error": "没说是哪几只", "怎么办": "比强弱传 symbols；整个仓位传 positions。只有一只票的，用 key_levels.py。"}
        miss = [s for s in syms if _sub(data, s) is None]
        if miss:
            return {"error": "没收到这几只的行情：" + "、".join(miss), "怎么办": "datasets 里每只票两份，key 写成 market_代码、intraday_代码（比如 market_NVDA、intraday_NVDA），照卡里的模板重调一次。"}
        if not pos:                                    # ---------- 比强弱
            out, zh, en = {}, [], []
            for s in syms:
                r = _one_main(_sub(data, s), {"symbol": s, "need": "levels", "lang": "both"})
                if "error" in r:
                    return {"error": "%s 没算成" % s, "原因": r.get("error"), "怎么办": r.get("怎么办")}
                w = _blk(r, "位置一行")
                out[s] = {k: v for k, v in w.items() if k not in ("中文", "English")}
                zh.append(w["中文"]); en.append(w["English"])
            o = {"每只的位置": out, "中文": " ".join(zh), "English": " ".join(en)}
            return _only_lang(o, "en" if lang == "en" else "zh")
        acct = float(p.get("account_value") or p.get("capital") or 0)
        rows, each = [], {}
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
            rows.append({"symbol": s, "shares": int(sh), "price": h["现价"], "stop": line, **({"cost": q["cost"]} if q.get("cost") else {})})
            each[s] = (sub, q.get("cost"))
        pp = _pp.main(None, {"positions": rows, **{k: p[k] for k in ("account_value", "capital", "cash", "max_single_pct", "max_loss", "max_loss_pct") if p.get(k) not in (None, "")}})
        if "error" in pp:
            return pp
        steps, zh, en = {}, [pp.get("中文", "")], [pp.get("English", "")]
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
        o = {"整个仓位": {k: v for k, v in pp.items() if k not in ("中文", "English")}, "留下的每只怎么走": steps, "中文": "".join(zh), "English": " ".join(x for x in en if x)}
        return _only_lang(o, "en" if lang == "en" else "zh")
    except Exception as e:
        return {"error": "没算成", "原因": type(e).__name__ + ": " + str(e)[:200], "怎么办": "照卡里的模板原样再调一次（不要自己写代码拼）；还不成就照实说这次没算出来，不编数。"}
