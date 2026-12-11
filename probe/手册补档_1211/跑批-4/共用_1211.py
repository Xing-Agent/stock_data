# -*- coding: utf-8 -*-
"""《1036》第 3 件共用部分（跑批-4 · 2026-12-11）。引擎外脚本，engine/ 一个字节不动；只读到 2021-12-31。

行情：丁的两段池子（probe/大盘强弱换尺子_1201/数_{一,二}.npz：2005–2014 补全退市股的池子、2015–2021 新池子，去掉留出池和《875》五段）。
池子掩膜 M = 流动性中档（收盘 ≥5 美元、20 日均成交额 ≥1,000 万美元、满 60 天）。
账户（照《786》口径）：每笔亏 1%（股数 = 净值 × 1% ÷ 每股风险），单只最多 10%，最多 10 只；成本按进场那天 20 日均成交额在池子里的三分位
单边 5 / 15 / 30 个基点；同一天信号多于空位时，先买 20 日均成交额大的。空钱不算利息。
"""
import os, glob, gzip, json, bisect
import numpy as np, pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DING = os.path.join(ROOT, "probe/大盘强弱换尺子_1201"); END = "2021-12-31"
段表 = {"一": ("2005-01-03", "2005–2014"), "二": ("2015-01-02", "2015–2021")}


def 载入(段):
    z = np.load(os.path.join(DING, f"数_{段}.npz"), allow_pickle=True)
    d = {k: z[k] for k in ("O", "H", "L", "C", "M", "idx", "syms")}
    d["V"] = np.load(os.path.join(DING, f"量_{段}.npz"))["V"].astype(float)
    idx = pd.DatetimeIndex(d["idx"]); keep = idx <= pd.Timestamp(END)          # 截到 2021-12-31
    for k in ("O", "H", "L", "C", "M", "V"): d[k] = d[k][keep]
    d["idx"] = idx[keep]; d["syms"] = [str(s) for s in d["syms"]]
    spy = pd.read_csv(os.path.join(ROOT, "market_ext_1105/指数ETF长历史_1120/SPY_日线.csv"), parse_dates=["date"]).set_index("date")["adjusted_close"]
    d["spy"] = spy.loc[:END].reindex(d["idx"]).ffill().to_numpy()
    派生(d)
    d0 = int(np.searchsorted(d["idx"], pd.Timestamp(段表[段][0]))); d["d0"] = d0; d["d1"] = len(d["idx"]) - 1
    return d


def 派生(d):
    """只用当天及以前的数算出来的东西（截断数据后重算，用来查偷看）。"""
    C, V = d["C"], d["V"]
    dv = pd.DataFrame(C * V).rolling(20, min_periods=15).mean().to_numpy(); d["adv20"] = dv
    r = pd.DataFrame(np.where(d["M"], dv, np.nan)).rank(axis=1, pct=True).to_numpy()
    d["费"] = np.where(r >= 2 / 3, 0.0005, np.where(r >= 1 / 3, 0.0015, 0.0030))
    d["V50"] = pd.DataFrame(V).shift(1).rolling(50, min_periods=20).mean().to_numpy()       # 前 50 天均量（不含当天）
    for n in (10, 20): d[f"ma{n}"] = pd.DataFrame(C).rolling(n, min_periods=n).mean().to_numpy()
    s = pd.Series(d["spy"])
    for n in (20, 50, 200): d[f"spy{n}"] = s.rolling(n, min_periods=n).mean().to_numpy()


def 截断(d, cut):
    """把 cut 那天以后的行情全部抹掉，重算派生量。"""
    e = dict(d)
    for k in ("O", "H", "L", "C", "V"): a = d[k].copy(); a[cut + 1:] = np.nan; e[k] = a
    sp = d["spy"].copy(); sp[cut + 1:] = np.nan; e["spy"] = sp; 派生(e); return e


def 票cik(syms):
    uu = pd.concat([pd.read_csv(f, usecols=["year", "ticker", "cik", "is_otc_or_other"]) for f in sorted(glob.glob(os.path.join(ROOT, "universe_1107/universe_20*.csv.gz")))])
    uu = uu[uu.year <= 2021]; g = {k: v.sort_values("year") for k, v in uu.dropna(subset=["cik"]).groupby("ticker")}
    out = []
    for s in syms:
        base, yr = (s.split("__")[0], int(s.split("__")[1][:4])) if "__" in s else (s, 9999)
        v = g.get(base); c = None
        if v is not None:
            v = v[v.year <= yr]
            if len(v): c = int(v.cik.iloc[-1])
        out.append(c)
    return out, uu


def 提交记录():
    S = {}
    for f in ["sec_submissions_4028_1103.json.gz", "sec_submissions_new394_1104.json.gz"]:
        for k, v in json.load(gzip.open(os.path.join(ROOT, "probe/fund_expand_1103/raw", f))).items(): S[int(k)] = v
    return S


def 财报事件(d, ciks, S):
    """8-K 勾了 2.02（业绩公告）的每一份，按 SEC 受理时间换成美东：盘前（<9:30）→ 当天生效，其余 → 下一个交易日（同 build_earn_cal.py）。
    返回 {票序号: 生效交易日序号数组}。只要 2021-12-31 以前受理的。"""
    ET = ZoneInfo("America/New_York"); cal = [x.strftime("%Y-%m-%d") for x in d["idx"]]; out = {}; n总 = 0
    for j, c in enumerate(ciks):
        s = S.get(c) if c else None
        if not s: continue
        ks = []
        for r in s["f"]:
            if not (r[1].startswith("8-K") and "2.02" in r[4] and r[3] and r[2] <= END): continue
            et = datetime.fromisoformat(r[3].replace("Z", "+00:00")).astimezone(ET); ds = et.date().isoformat(); hm = et.hour * 60 + et.minute
            i = bisect.bisect_left(cal, ds)
            k = i if (i < len(cal) and cal[i] == ds and hm < 570) else bisect.bisect_right(cal, ds)
            if 0 < k < len(cal): ks.append(k)
        if ks: out[j] = np.unique(ks); n总 += len(out[j])
    return out, n总


def 账户(d, 单, 起点=1.0):
    """单：list of dict(sd=信号日, ed=进场日, px=进场价, rps=每股风险, legs=[(日, 价, 比例)], j=票)。比例 = 占初始股数的份额，最后一腿卖光。
    返回 净值序列、实际成交的单子（带每笔 % 和 $）、平均仓位。"""
    C = d["C"]; d0, d1 = d["d0"], d["d1"]; 费 = d["费"]; adv = d["adv20"]
    by = {}
    for q, t in enumerate(单):
        if d0 <= t["ed"] <= d1: by.setdefault(t["ed"], []).append(q)
    cash = 起点; pos = {}; eq = np.full(len(C), np.nan); inv = np.zeros(len(C)); 成 = []
    for day in range(d0, d1 + 1):
        # 先处理今天要卖的
        for q in list(pos):
            p = pos[q]; t = 单[q]
            for (ld, lp, lf) in t["legs"]:
                if ld == day and p["sh"] > 0:
                    s_ = p["sh"] if lf >= 0.999 or p["sold"] + lf >= 0.999 else min(p["sh"], p["sh0"] * lf)
                    cash += s_ * lp * (1 - p["fee"]); p["sh"] -= s_; p["sold"] += lf; p["got"] += s_ * lp * (1 - p["fee"])
            if p["sh"] <= 1e-12:
                成.append(dict(q=q, j=t["j"], sd=t["sd"], ed=t["ed"], 投=p["cost"], 回=p["got"], pct=(p["got"] / p["cost"] - 1) * 100)); del pos[q]
        ev = eq[day - 1] if day > d0 else 起点
        cand = sorted(by.get(day, []), key=lambda q: -np.nan_to_num(adv[单[q]["sd"], 单[q]["j"]]))
        for q in cand:
            if len(pos) >= 10: break
            t = 单[q]
            if any(pos[x]["j"] == t["j"] for x in pos) or not (t["rps"] > 0): continue
            fee = 费[t["sd"], t["j"]] if np.isfinite(费[t["sd"], t["j"]]) else 0.003
            sh = ev * 0.01 / t["rps"]; sh = min(sh, 0.10 * ev / t["px"])
            cost = sh * t["px"] * (1 + fee)
            if cost > cash: sh = cash / (t["px"] * (1 + fee)); cost = cash
            if sh * t["px"] < 0.002 * ev: continue
            cash -= cost; pos[q] = dict(j=t["j"], sh=sh, sh0=sh, sold=0.0, fee=fee, cost=cost, got=0.0)
            for (ld, lp, lf) in t["legs"]:                     # 进场当天就碰止损
                if ld == day and pos[q]["sh"] > 0:
                    s_ = pos[q]["sh"]; cash += s_ * lp * (1 - fee); pos[q]["got"] += s_ * lp * (1 - fee); pos[q]["sh"] = 0
            if pos[q]["sh"] <= 1e-12:
                成.append(dict(q=q, j=t["j"], sd=t["sd"], ed=t["ed"], 投=cost, 回=pos[q]["got"], pct=(pos[q]["got"] / cost - 1) * 100)); del pos[q]
        iv = 0.0
        for q, p in pos.items():
            c = C[day, p["j"]]
            if np.isfinite(c): p["last"] = c
            iv += p["sh"] * p.get("last", 单[q]["px"])
        eq[day] = cash + iv; inv[day] = iv / eq[day] if eq[day] > 0 else 0
    for q, p in pos.items():                                      # 段末还拿着的按最后收盘算
        成.append(dict(q=q, j=p["j"], sd=单[q]["sd"], ed=单[q]["ed"], 投=p["cost"], 回=p["got"] + p["sh"] * p.get("last", 单[q]["px"]), pct=((p["got"] + p["sh"] * p.get("last", 单[q]["px"])) / p["cost"] - 1) * 100))
    return eq, 成, inv


def 成绩(d, eq, 成, inv):
    idx = d["idx"]; d0, d1 = d["d0"], d["d1"]; e = pd.Series(eq[d0:d1 + 1], idx[d0:d1 + 1])
    yrs = (d1 - d0 + 1) / 252.0; cagr = (e.iloc[-1] / e.iloc[0]) ** (1 / yrs) - 1
    mdd = (e / e.cummax() - 1).min()
    yr = e.groupby(e.index.year).last(); yr0 = pd.concat([pd.Series([e.iloc[0]]), yr]).to_numpy(); 年 = yr0[1:] / yr0[:-1] - 1
    x = np.array([t["pct"] for t in 成]); usd = np.array([t["回"] - t["投"] for t in 成])
    pf = usd[usd > 0].sum() / -usd[usd < 0].sum() if (usd < 0).any() else np.nan
    return dict(每年赚pct=round(cagr * 100, 1), 最深亏pct=round(mdd * 100, 1), 最差一年pct=round(float(年.min()) * 100, 1), 利润因子=round(float(pf), 2) if np.isfinite(pf) else None,
                赚钱占比pct=round(float((x > 0).mean() * 100), 1) if len(x) else None, 笔数=int(len(x)), 每笔平均pct=round(float(x.mean()), 2) if len(x) else None,
                平均用钱pct=round(float(inv[d0:d1 + 1].mean() * 100), 1))


def 分大盘(d, 成):
    """进场前一天标普收盘在 200 日线上方 / 下方。"""
    rows = {}
    for nm, f in (("标普在200日线上", lambda k: d["spy"][k] > d["spy200"][k]), ("标普在200日线下", lambda k: d["spy"][k] <= d["spy200"][k])):
        x = np.array([t["pct"] for t in 成 if f(t["ed"] - 1)]); usd = np.array([t["回"] - t["投"] for t in 成 if f(t["ed"] - 1)])
        rows[nm] = dict(笔数=int(len(x)), 赚钱占比pct=round(float((x > 0).mean() * 100), 1) if len(x) else None,
                        利润因子=round(float(usd[usd > 0].sum() / -usd[usd < 0].sum()), 2) if (usd < 0).any() else None, 每笔平均pct=round(float(x.mean()), 2) if len(x) else None)
    return rows
