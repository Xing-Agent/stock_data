"""整个仓位怎么调：按「单只上限 + 整体最多亏多少」算每只留多少股、减多少股。只算数，同样的输入每次结果一样。

用法：main(data, params)。params：
  positions     [{"symbol":"NVDA","shares":567,"price":141.22,"stop":120.5,"cost":95}, ...]
                price = 现价（日线收盘），stop = 这只票的退出线（技术面那一套算出来的保护线或作废线）。cost 可不给。
  account_value 账户总额（美元）。不给就用「持仓市值合计 + cash」。
  cash          现金，可不给。
  max_single_pct 单只最多占账户的百分之几，默认 25。
  max_loss      整体最多亏多少钱（美元），可不给；也可以给 max_loss_pct（占账户的百分之几）。都不给，默认 10%。
"""
import math

ALLOWED = {"positions", "account_value", "capital", "cash", "max_single_pct", "max_loss", "max_loss_pct", "lang"}
P_ALLOWED = {"symbol", "shares", "price", "stop", "cost"}


def _f(x):
    return "{:,.0f}".format(x)


def main(data=None, params=None):
    try:
        p = dict(params or {})
        bad = [k for k in p if k not in ALLOWED]
        if bad:
            return {"error": "不认识的参数：" + "、".join(bad), "能用的": sorted(ALLOWED)}
        pos = p.get("positions") or []
        if not pos:
            return {"error": "没给持仓", "例子": '{"positions":[{"symbol":"NVDA","shares":100,"price":140,"stop":125}],"account_value":200000,"max_loss":30000}'}
        rows = []
        for q in pos:
            bad = [k for k in q if k not in P_ALLOWED]
            if bad:
                return {"error": "持仓里不认识的名字：" + "、".join(bad), "能用的": sorted(P_ALLOWED)}
            sh, px = float(q.get("shares") or 0), float(q.get("price") or 0)
            if sh <= 0 or px <= 0:
                return {"error": "%s 缺股数或现价" % q.get("symbol")}
            st = q.get("stop")
            st = float(st) if st not in (None, "") else None
            if st is None or st <= 0 or st >= px:
                st = None
            rows.append({"symbol": str(q.get("symbol", "")).upper(), "shares": int(sh), "price": px, "stop": st, "cost": q.get("cost")})
        mv = sum(r["shares"] * r["price"] for r in rows)
        cash = float(p.get("cash") or 0)
        acct = float(p.get("account_value") or p.get("capital") or 0) or (mv + cash)
        if not cash and acct > mv:
            cash = acct - mv
        cap_pct = float(p.get("max_single_pct") or 25)
        default_loss = not (p.get("max_loss") or p.get("max_loss_pct"))
        max_loss = float(p.get("max_loss") or 0) or acct * float(p.get("max_loss_pct") or 10) / 100.0
        # 第一步：单只上限
        for r in rows:
            cap_sh = int(math.floor(acct * cap_pct / 100.0 / r["price"]))
            r["keep"] = min(r["shares"], cap_sh)
            r["why"] = ["超过单只上限 %g%%" % cap_pct] if r["keep"] < r["shares"] else []
        # 第二步：整体最多亏多少（每只按跌到退出线算；没给退出线的按跌 15% 算）
        def risk(r):
            return r["keep"] * (r["price"] - (r["stop"] if r["stop"] else r["price"] * 0.85))
        tot = sum(risk(r) for r in rows)
        if tot > max_loss and tot > 0:
            f = max_loss / tot
            for r in rows:
                k2 = int(math.floor(r["keep"] * f))
                if k2 < r["keep"]:
                    r["why"].append("整体风险超过上限，按同一个比例减")
                r["keep"] = k2
        out_rows, zh_parts, en_parts = [], [], []
        new_mv = 0.0
        for r in rows:
            cut = r["shares"] - r["keep"]
            val = r["keep"] * r["price"]
            new_mv += val
            exit_line = r["stop"] if r["stop"] else round(r["price"] * 0.85, 2)
            out_rows.append({"代码": r["symbol"], "现在": r["shares"], "留": r["keep"], "减": cut, "退出线": exit_line,
                             "退出线怎么来的": "技术面算出来的" if r["stop"] else "没给，按现价下方 15% 估的",
                             "留下的占账户": "%.0f%%" % (val / acct * 100), "跌到退出线亏": round(r["keep"] * (r["price"] - exit_line)),
                             "为什么减": "；".join(r["why"]) if cut else "不用减"})
            zh_parts.append("%s %s（留 %d 股，占 %.0f%%，退出线 %s）" % (r["symbol"], ("减 %d 股" % cut) if cut else "不动", r["keep"], val / acct * 100, exit_line))
            en_parts.append("%s: %s (keep %d, %.0f%% of the account, exit line %s)" % (r["symbol"], ("sell %d" % cut) if cut else "no change", r["keep"], val / acct * 100, exit_line))
        new_tot = sum(x["跌到退出线亏"] for x in out_rows)
        new_cash = acct - new_mv
        res = {"账户总额": round(acct), "单只上限": "%g%%" % cap_pct,
               "整体最多亏": {"金额": round(max_loss), "来源": "默认值（账户的 10%，用户可以改）" if default_loss else "用户给的"},
               "每只": out_rows, "调完以后": {"现金": round(new_cash), "现金占": "%.0f%%" % (new_cash / acct * 100), "全部跌到退出线合计亏": new_tot,
                                         "占账户": "%.1f%%" % (new_tot / acct * 100)},
               "调之前": {"全部跌到退出线合计亏": round(tot if tot else 0)}}
        res["中文"] = "按单只不超过账户 %g%%、整体最多亏 %s%s 算：" % (cap_pct, _f(max_loss), "（默认值，你可以改）" if default_loss else "") + "；".join(zh_parts) + \
                    "。调完现金约 %s（占 %.0f%%）；全部跌到退出线合计亏约 %s，占账户 %.1f%%。" % (_f(new_cash), new_cash / acct * 100, _f(new_tot), new_tot / acct * 100)
        res["English"] = "With a %g%% cap per position and a total loss limit of $%s%s: " % (cap_pct, _f(max_loss), " (a default you can change)" if default_loss else "") + "; ".join(en_parts) + \
                         ". After that, cash is about $%s (%.0f%%); if every exit line is hit the total loss is about $%s, %.1f%% of the account." % (_f(new_cash), new_cash / acct * 100, _f(new_tot), new_tot / acct * 100)
        lang = str(p.get("lang") or "").lower()
        if lang == "zh":
            res.pop("English")
        elif lang == "en":
            res.pop("中文")
        return res
    except Exception as e:
        return {"error": "没算成", "原因": type(e).__name__ + ": " + str(e)[:200]}
