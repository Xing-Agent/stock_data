# -*- coding: utf-8 -*-
"""跑批-2 验《1073》共用：取 5 只真票的原始日线 + 公司行动（和平台给的格式一样），只读到 2021-12-31。"""
import gzip, json, os, importlib.util, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(SRC))
AS_OF = "2021-12-31"


def 载(name):
    sp = importlib.util.spec_from_file_location(name + "_验", os.path.join(SRC, name + ".py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def 原始(sym):
    """返回平台格式 data：{"market": {"bars": [...原始价...], "actions": [...]}}，到 2021-12-31。"""
    if sym in ("SPY", "XLE", "QQQ"):
        d = pd.read_csv(os.path.join(ROOT, f"market_ext_1105/ETF和币_1120/日线/{sym}_日线.csv"))
        d = d[d.date <= AS_OF]
        bars = [{"date": r.date, "open": r.open, "high": r.high, "low": r.low, "close": r.close, "volume": r.volume} for r in d.itertuples()]
        acts = [{"effective_date": r.date, "action_type": "dividend", "cash_amount": r.dividend_amount} for r in d.itertuples() if r.dividend_amount > 0]
        acts += [{"effective_date": r.date, "action_type": "split", "split_coefficient": r.split_coefficient} for r in d.itertuples() if r.split_coefficient not in (0, 1)]
        return {"market": {"bars": bars, "actions": acts}}
    j = json.load(gzip.open(os.path.join(ROOT, f"market_ext_1105/{sym}/daily.json.gz")))
    bars = [{k: b[k] for k in ("date", "open", "high", "low", "close", "volume")} for b in j["data"] if b["date"] <= AS_OF]
    acts = [e for e in j["corporate_actions"]["events"] if str(e["effective_date"]) <= AS_OF]
    return {"market": {"bars": bars, "actions": acts}}


def 复权表(sym):
    """我自己折的拆股复权（不调 key_levels）：拆股日以前的价格 ÷ 比例。返回 DataFrame，日期为索引。"""
    d = 原始(sym)["market"]; df = pd.DataFrame(d["bars"]).set_index("date").astype(float)
    for e in d["actions"]:
        if e["action_type"] == "split" and e.get("split_coefficient") not in (None, 0, 1, 1.0):
            m = df.index < str(e["effective_date"])[:10]; df.loc[m, ["open", "high", "low", "close"]] /= float(e["split_coefficient"]); df.loc[m, "volume"] *= float(e["split_coefficient"])
    return df[(df.open > 0) & (df.close > 0)]


票 = ["KO", "NVDA", "CELH", "XOM", "SPY"]
