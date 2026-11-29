# -*- coding: utf-8 -*-
"""《852》汇总：两段（2004 年以前 / 2005–2021）+ 合起来；随机对照 1,000 次（同样 ETF、同样笔数、大势向下的日子里随机做空，风险和颈线距离从我们的单子里抽，出场同一套）；
另报「任何日子随机做空」；扣掉大盘（空单 % + 同期 SPY %）；逐年、逐只。"""
import os, json, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
sp = importlib.util.spec_from_file_location("核心", os.path.join(ROOT, "probe/做空组合_甲_1128/组合核心_1128.py")); C = importlib.util.module_from_spec(sp); sp.loader.exec_module(C)
sp = importlib.util.spec_from_file_location("主", os.path.join(HERE, "打分做空_1129.py")); M = importlib.util.module_from_spec(sp); sp.loader.exec_module(M)
P = pd.read_pickle(os.path.join(OUT, "池.pkl")); spy = P["SPY"]


def 随机同年(T, 次数=1000, 种子=0):
    """每一笔：在同一只 ETF、同一年、大势向下的日子里随机挑一天，第二天开盘空；风险、颈线距离用这一笔自己的；出场同一套。"""
    rng = np.random.default_rng(种子); 池 = P["大势向下"]; out = np.empty(次数); 候 = []
    for _, x in T.iterrows():
        o, h, l, c, a, ix = 池[x.sym]; yy = P["idx"][x.sym][ix].year; cand = ix[yy == x.t.year]
        if len(cand) == 0: cand = ix[np.abs(yy - x.t.year) <= 1]
        候.append((o, h, l, c, a, cand, x.风险ATR, x.颈ATR))
    for it in range(次数):
        rs = []
        for o, h, l, c, a, cand, rk, nk in 候:
            i = int(cand[rng.integers(len(cand))]) + 1
            if i >= len(c) - 1: continue
            e = o[i]; st = e + rk * a[i - 1]; 颈 = None if np.isnan(nk) else e + nk * a[i - 1]
            rs.append(C.出场(o, h, l, c, i, e, st, 3.0, 60, 颈)[0])
        out[it] = np.mean(rs)
    return out


def 报(T, 随=False, 种子=0, 同年=False):
    if not len(T): return {"笔": 0}
    s = C.统计(T.R, T.pct); s["时间段"] = f"{T.t.min().date()} ~ {T.出.max().date()}"
    m0 = spy.reindex(T.t - pd.Timedelta(days=1), method="ffill").to_numpy(); m1 = spy.reindex(T.出, method="ffill").to_numpy(); mk = (m1 / m0 - 1) * 100
    s["同期SPY每笔%"] = round(float(np.nanmean(mk)), 2); s["扣掉大盘后每笔%"] = round(float(np.nanmean(T.pct.to_numpy() + mk)), 2)
    s["怎么走"] = T.怎么走.value_counts().to_dict(); s["进法"] = T.进法.value_counts().to_dict()
    if 随:
        smp = list(zip(T.风险ATR, T.颈ATR))
        for 名, 池 in (("随机·大势向下的日子", P["大势向下"]), ("随机·任何日子", P["任何日子"])):
            r = C.随机对照(池, smp, 1000, 种子=种子)
            s[名] = {"随机每笔R中位": round(float(np.median(r)), 3), "5%~95%": [round(float(np.percentile(r, 5)), 3), round(float(np.percentile(r, 95)), 3)], "我们排在第几分位": C.分位(s["每笔R"], r), "过95分位": bool(s["每笔R"] > np.percentile(r, 95))}
    if 同年 and len(T):
        r = 随机同年(T, 种子=种子 + 7); s["随机·同一只同一年"] = {"随机每笔R中位": round(float(np.median(r)), 3), "5%~95%": [round(float(np.percentile(r, 5)), 3), round(float(np.percentile(r, 95)), 3)], "我们排在第几分位": C.分位(s["每笔R"], r), "过95分位": bool(s["每笔R"] > np.percentile(r, 95))}
    return s


if __name__ == "__main__":
    res = {}
    for q, nm in enumerate(M.档位):
        f = os.path.join(OUT, f"逐笔_{nm}.csv")
        if os.path.getsize(f) < 5: res[nm] = {"合起来": {"笔": 0}, "2004年以前": {"笔": 0}, "2005-2021": {"笔": 0}}; print(nm, 0); continue
        T = pd.read_csv(f, parse_dates=["跌破日", "t", "出"])
        前, 后 = T[T.t < "2005-01-01"], T[T.t >= "2005-01-01"]
        同 = nm in ("够2分（主）", "只看两条必须有", "够2分·止损贴近", "只看两条必须有·止损贴近", "够3分", "够2分·不算a", "只看必须有+排最后25%（a）", "只看必须有+b（一律等反抽完再空）", "够2分·c用「且」", "只看必须有+b·止损贴近")
        res[nm] = {"合起来": 报(T, True, q, 同), "2004年以前": 报(前, True, q + 100, 同), "2005-2021": 报(后, True, q + 200, 同)}
        if len(T):
            res[nm]["逐年"] = {int(y): (int(len(g)), round(float(g.R.mean()), 2)) for y, g in T.groupby(T.t.dt.year)}
            res[nm]["逐只"] = {s: (int(len(g)), round(float(g.R.mean()), 2)) for s, g in T.groupby("sym")}
            res[nm]["去掉2008年"] = 报(T[T.t.dt.year != 2008]); res[nm]["只看2008年"] = 报(T[T.t.dt.year == 2008])
            for k in "abcd": res[nm][f"加{k}满足的占比"] = round(float(T[f"加{k}"].mean()), 2)
        v = res[nm]["合起来"]; print(nm, v.get("笔"), v.get("每笔R"), v.get("随机·大势向下的日子", {}).get("我们排在第几分位"), v.get("随机·任何日子", {}).get("我们排在第几分位"), "同年", v.get("随机·同一只同一年", {}).get("我们排在第几分位"),
                                    "| 前", res[nm]["2004年以前"].get("笔"), res[nm]["2004年以前"].get("每笔R"), "| 后", res[nm]["2005-2021"].get("笔"), res[nm]["2005-2021"].get("每笔R"), flush=True)
    y = spy.loc[:"2021-12-31"]; reg = (y < y.rolling(200).mean()) & (y.rolling(50).mean() < y.rolling(200).mean())
    res["大势向下的天数"] = {int(k): int(v) for k, v in reg.groupby(reg.index.year).sum().items() if v > 0}
    json.dump(res, open(os.path.join(OUT, "汇总.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
