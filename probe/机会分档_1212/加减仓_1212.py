# -*- coding: utf-8 -*-
"""《1130》第 5 步：先下初始仓，进场以后再加或减（预备-组合 · 2026-12-12）

单子：默认做法（《682》对照 B，1 小时线出场）进成了的 1,007 + 413 笔。原来的进出（进场、到 1.5 倍风险平一半挪成本、最后出场）照逐笔不动；
加的、减的部分在**日线**上模拟（逐笔里没有它们）。每一条都只用当天收盘以前知道的东西，动作在第二天做。

  5a 赚了再加：收盘比参照价高出 k 倍初始风险（k = 1 / 1.5 / 2；第一次的参照价是进场价，之后是上一次加的价），
     之后出现「回踩不破、再创新高」（先有一天收盘低于此前最高收盘，再有一天收盘创新高）→ 第二天开盘加一份。最多加 2 次。
     一份 = 初始股数 ×（1 → 0.5 → 0.25 递减，或 1 → 1 一样多）。加的时候把整笔的止损抬到：全部打掉也只亏「初始那 0.5%」的价位
     （而且不低于原来的止损、不低于成本——k=1 时原来的止损还没挪到成本，这里一并挪）。之后哪天最低价碰到这条线，整笔（含加的）按这条线或开盘价走；
     没碰到就和原来那部分一起在原定的出场日、出场价走。相邻做法：整笔止损抬到「全部打掉不亏」（可亏 0 份），只跑 1 倍、1.5 倍递减两档。
  5b 不对就减：进场后第 N 个交易日收盘（N = 5 / 10 / 15）最高价还没到过「进场价 + 0.5 倍风险」→ 第二天收盘卖一半。
     大周期灯（照技术面大师卡 references 的定义，用在这只票自己身上）：黄灯 = 周收盘创 13 周新低、且 40 周线这周没创新高 → 下一个交易日收盘卖一半；
     红灯 = 10 个交易日跌一成以上 → 下一个交易日收盘全卖。（卡上红灯的另一种「跌破箱底反弹收不回」没做。）
  5c 基本面变了再动（只在拿着的时候出了财报的单子上）：财报（10-Q / 10-K，SEC 受理时间）出来的下一个交易日看最新一季：
     写法甲：营收、净利润的同比增速**都比上一季的同比增速高** → 允许加一份（还要 10 天内出现 5a 那种「回踩后创新高」才加）；都比上一季低 → 卖一半。
     写法乙：营收、净利润同比**都在增长** → 允许加；**都在下降** → 卖一半。
     每股收益用净利润代（股数变化没算），第四季 = 全年 − 前三季。基本面只读 SEC 受理时间在 2021-12-31 以前的（读进来就先砍）。
  5d 合起来：5a（1.5 倍、递减）+ 5b（10 天）。
  对照：不加不减；「一开始就下同样多」= 每笔开头就按 5a 那一版平均每笔多出来的股数一次下足。
另外照 Gemini《1221》跑分档：B 档 0.5%，A 档 0.8%（相邻 0.7 / 0.9%），A 档同时最多 2 笔，A 档 = 大周期共振（《1129》标签 a 只看这只票那一版）。
以及它的降档：连亏 4 笔或从高点回撤 3% → 停 A 档、全部打 7 折；连亏 6 笔或回撤 5% → 一律 0.2%、最多拿 3 笔；连着赚 2 笔升一级。
账户照《1127》：同时最多 6 笔（推保本也算；加仓不另占名额），单只 ≤ 净值 20%（加仓以后也算在内），不加杠杆，进出各 5 个基点，同一天先开哪笔随机排 50 次取中位。
用法：python3 加减仓_1212.py     输出 out/加减仓.csv、out/加减仓_加的那部分.csv、out/分档AB.csv
"""
import os, gzip, json, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(HERE, "out")
CACHE2 = os.environ.get("XING_CACHE2", "/tmp/w2")
sp = importlib.util.spec_from_file_location("v2", os.path.join(ROOT, "probe/组合总风险_1209/账户上限v2_1210.py")); V2 = importlib.util.module_from_spec(sp); sp.loader.exec_module(V2)
费 = 0.0005


# ———————————— 每笔单子的「腿」 ————————————
# 一条腿 = (开始日, 进场价, 股数倍数（相对初始股数）, [(出场日, 出场价, 卖掉这条腿当时还剩的几成), ...])
def 日线(段):
    D = pd.read_parquet(os.path.join(CACHE2, f"日线_{段}.parquet"), columns=["symbol", "date", "open", "high", "low", "close"])
    return {s: g.set_index("date").sort_index() for s, g in D.groupby("symbol")}


def 基本腿(tr, k):
    e, f, h = tr["e"][k], tr["f"][k], tr["h"][k]
    if h >= 0: return [[e, tr["ep"][k], 1.0, [(h, tr["hp"][k], 0.5), (f, tr["fp"][k], 1.0)]]]
    return [[e, tr["ep"][k], 1.0, [(f, tr["fp"][k], 1.0)]]]


def 腿R(legs, R0):
    """整笔（所有腿）按腿上的进出价算，单位 = 初始风险 R（初始 1 份）。"""
    tot = 0.0
    for st, pin, m, exits in legs:
        left = m
        for d, p, fr in sorted(exits, key=lambda x: (x[0], x[2])):
            q = left * fr; tot += q * (p - pin) / R0; left -= q
    return tot


def 加仓(tr, k, g, di, 门槛, 份, 止加=2, 只在=None, 可亏=1.0):
    """5a。g = 这只票的日线（index 是日期），di = 日期 -> P 里的天序号。返回腿列表和加仓记录。"""
    legs = 基本腿(tr, k); e, f, h = tr["e"][k], tr["f"][k], tr["h"][k]
    ep, R0 = tr["ep"][k], tr["ep"][k] - tr["sp"][k]
    if R0 <= 0: return legs, []
    days = [d for d in g.index if e <= di.get(d, -1) <= f]
    if len(days) < 3: return legs, []
    idx = np.array([di[d] for d in days]); O, H, L, C = (g.loc[days, c].to_numpy() for c in ("open", "high", "low", "close"))
    参照 = ep; 到了 = False; maxc = C[0]; 回踩 = False; adds = []; stop = None
    for i in range(1, len(days)):
        t = idx[i]
        if stop is not None and L[i] <= stop:                       # 抬上去的止损被打到 → 整笔今天走（出场日当天也查）
            px = min(O[i], stop)
            for lg in legs:
                lg[3] = [(d, p, fr) for d, p, fr in lg[3] if d < t] + [(t, px, 1.0)]
            return legs, adds
        if i == len(days) - 1: break                                   # 出场日当天不再加
        if 只在 is not None and not 只在(t): maxc = max(maxc, C[i]); continue
        if len(adds) >= 止加:
            if stop is None: break
            continue                                                 # 加满了也要继续查止损
        if not 到了 and C[i] >= 参照 + 门槛 * R0: 到了 = True; 回踩 = False; maxc = max(maxc, C[i]); continue
        if 到了:
            if C[i] < maxc: 回踩 = True
            elif 回踩 and C[i] > maxc:
                ta = idx[i + 1]; pa = O[i + 1]; m = 份[len(adds)]
                if ta >= f: break
                adds.append((ta, pa, m)); legs.append([ta, pa, m, [(f, tr["fp"][k], 1.0)]])
                # 整笔止损：全部打掉也只亏初始 1 份风险；不低于原止损、不低于成本
                base_left = 0.5 if (h >= 0 and h < ta) else 1.0
                held = [(base_left, ep)] + [(mm, pp) for _, pp, mm in adds]
                tot = sum(a for a, _ in held)
                S = (sum(a * p for a, p in held) - 可亏 * R0) / tot
                stop = max(S, ep, tr["sp"][k], stop if stop is not None else -np.inf)
                参照 = pa; 到了 = False; 回踩 = False
            maxc = max(maxc, C[i])
        else:
            maxc = max(maxc, C[i])
    return legs, adds


def 减仓_N天(tr, k, g, di, N):
    legs = 基本腿(tr, k); e, f, h = tr["e"][k], tr["f"][k], tr["h"][k]; ep, R0 = tr["ep"][k], tr["ep"][k] - tr["sp"][k]
    days = [d for d in g.index if e <= di.get(d, -1) <= f]
    if len(days) <= N + 1: return legs
    idx = np.array([di[d] for d in days]); Hh = g.loc[days, "high"].to_numpy(); Cc = g.loc[days, "close"].to_numpy()
    if Hh[:N + 1].max() >= ep + 0.5 * R0: return legs
    t = idx[N + 1]
    if (h >= 0 and h <= t) or t >= f: return legs
    legs[0][3] = [(t, Cc[N + 1], 0.5)] + legs[0][3]
    return legs


def 灯(tr, k, g, di):
    legs = 基本腿(tr, k); e, f = tr["e"][k], tr["f"][k]
    w = g.close.resample("W-FRI").last().dropna(); lo13 = w.rolling(13).min(); m40 = w.rolling(40, min_periods=40).mean()
    黄 = (w <= lo13) & (m40 < m40.cummax())
    days = [d for d in g.index if e < di.get(d, -1) <= f]
    c = g.close; 红 = c / c.shift(10) - 1 <= -0.10
    sold_half = False
    for j, d in enumerate(days[:-1]):
        t1 = di[days[j + 1]]; px = g.close.loc[days[j + 1]]
        if 红.get(d, False):
            lg = legs[0]; lg[3] = [(dd, p, fr) for dd, p, fr in lg[3] if dd < t1] + [(t1, px, 1.0)]; return legs
        if not sold_half and d.weekday() == 4 and bool(黄.get(d, False)):
            legs[0][3] = [(t1, px, 0.5)] + legs[0][3]; sold_half = True
    return legs


# ———————————— 财报（5c） ————————————
def 季报(sym):
    p = os.path.join(ROOT, "fundamentals_ext", sym, "fundamentals.json.gz")
    if not os.path.exists(p): return None
    fv = json.load(gzip.open(p))["financial_versions"]
    out = {}
    for m in ("Revenue", "NetIncome"):
        rs = [r for r in fv.get(m, []) if r.get("pit_eligible") and r.get("value") not in (None, "") and str(r.get("accepted_at", "9999"))[:10] <= "2021-12-31"]   # 2022 起封存：读进来就先砍
        if not rs: return None
        df = pd.DataFrame([dict(fy=r["fiscal_year"], fp=r["fiscal_period"], acc=r["accepted_at"][:10], v=float(r["value"]),
                                d=(pd.Timestamp(r["period_end"]) - pd.Timestamp(r["period_start"])).days if r.get("period_start") else 0) for r in rs])
        q = df[(df.fp.isin(["Q1", "Q2", "Q3"])) & (df.d.between(75, 105))].sort_values("acc").drop_duplicates(["fy", "fp"], keep="first")[["fy", "fp", "acc", "v"]]   # 只要单季（不要半年、九个月累计），第一次报出来的数
        fy = df[(df.fp == "FY") & (df.d.between(340, 380))].sort_values("acc").drop_duplicates(["fy"], keep="first")
        q4 = []
        for r in fy.itertuples():
            qs = q[q.fy == r.fy]
            if len(qs) == 3: q4.append(dict(fy=r.fy, fp="Q4", acc=r.acc, v=r.v - qs.v.sum()))
        out[m] = pd.concat([q, pd.DataFrame(q4)], ignore_index=True)
    a = out["Revenue"].merge(out["NetIncome"], on=["fy", "fp"], suffixes=("_rev", "_ni"))
    a["acc"] = a[["acc_rev", "acc_ni"]].max(axis=1); a["qn"] = a.fy * 4 + a.fp.str[1].astype(int)
    a = a.sort_values("qn").set_index("qn")
    for c in ("rev", "ni"):
        prev = a[f"v_{c}"].reindex(a.index - 4).to_numpy()
        a[f"yoy_{c}"] = np.where(np.abs(prev) > 0, (a[f"v_{c}"].to_numpy() - prev) / np.abs(prev), np.nan)
        a[f"yoy_{c}_上季"] = a[f"yoy_{c}"].reindex(a.index - 1).to_numpy()
    return a.reset_index()


def 财报动(tr, k, g, di, 季, 写法):
    legs = 基本腿(tr, k); e, f = tr["e"][k], tr["f"][k]
    if 季 is None: return legs, None
    dates = g.index
    for r in 季.itertuples():
        ad = pd.Timestamp(r.acc)
        nxt = dates[dates > ad]
        if len(nxt) == 0: continue
        t = di.get(nxt[0], -1)
        if not (e < t < f): continue
        if 写法 == "甲":
            好 = r.yoy_rev > r.yoy_rev_上季 and r.yoy_ni > r.yoy_ni_上季; 坏 = r.yoy_rev < r.yoy_rev_上季 and r.yoy_ni < r.yoy_ni_上季
        else:
            好 = r.yoy_rev > 0 and r.yoy_ni > 0; 坏 = r.yoy_rev < 0 and r.yoy_ni < 0
        if not (np.isfinite(r.yoy_rev) and np.isfinite(r.yoy_ni)): return legs, "数据不全"
        if 坏:
            px = g.close.loc[nxt[0]]; legs[0][3] = [(t, px, 0.5)] + legs[0][3]
            return legs, "减"
        if 好:
            l2, adds = 加仓(tr, k, g, di, 0.0, [1.0], 止加=1, 只在=lambda tt: t <= tt <= t + 10)
            return l2, ("加" if adds else "好但没信号")
        return legs, "不动"
    return legs, None


# ———————————— 账户（带腿） ————————————
def 账户(P, 腿表, 种子=0, 风险=0.005, 档=None, A上限=2, 降档=False, 笔数=6):
    """腿表[k] = 这一笔的腿。档[k] = 这一笔的风险倍数（None = 都是 1）。A 档 = 倍数 > 1 的，同时最多 A上限 笔，超了按 1 倍。"""
    tr = P["tr"]; C = P["C"]; days = P["days"]; nd = len(days); d0 = P["d0"]; rng = np.random.default_rng(种子)
    by_e = {}
    for k in range(P["n"]): by_e.setdefault(tr["e"][k], []).append(k)
    ev = {}                                                      # 天 -> [(k, 腿号)] 要开的加仓腿
    for k in range(P["n"]):
        for j, lg in enumerate(腿表[k][1:], start=1): ev.setdefault(lg[0], []).append((k, j))
    ex = {}                                                      # 天 -> [(k, 腿号, 价, 几成)]
    for k in range(P["n"]):
        for j, lg in enumerate(腿表[k]):
            for d, p, fr in lg[3]: ex.setdefault(d, []).append((k, j, p, fr))
    cash = 1.0; pos = {}; eq = np.full(nd, np.nan); 开 = np.zeros(P["n"], bool); 加了 = []; 级 = 0; 连亏 = 连赢 = 0; 峰 = 1.0
    for t in range(d0, nd):
        E0 = eq[t - 1] if t > d0 else 1.0; 峰 = max(峰, E0)
        if 降档:
            dd = 1 - E0 / 峰
            if 级 < 2 and (连亏 >= 6 or dd >= 0.05): 级 = 2; 连赢 = 0
            elif 级 < 1 and (连亏 >= 4 or dd >= 0.03): 级 = 1; 连赢 = 0
            elif 级 > 0 and 连赢 >= 2: 级 -= 1; 连赢 = 0
        cap = 笔数 if not (降档 and 级 == 2) else 笔数 // 2
        cand = list(by_e.get(t, [])); rng.shuffle(cand)
        for k in cand:
            if len(pos) >= cap: continue
            m = 1.0 if 档 is None else 档[k]
            nA = sum(1 for v in pos.values() if v["A"])
            if m > 1 and (nA >= A上限 or (降档 and 级 >= 1)): m = 1.0
            r = 风险 * m
            if 降档 and 级 == 1: r *= 0.7
            if 降档 and 级 == 2: r = 0.002
            a = tr["atr"][k]
            if not np.isfinite(a) or a <= 0: a = tr["ep"][k] - tr["sp"][k]
            sh0 = r * E0 / (0.8 * a) * 腿表[k][0][2]; sh0 = min(sh0, 0.20 * E0 / tr["ep"][k])   # 腿表[k][0][2] = 初始仓的倍数（对照「一开始就多下」用）
            cost = sh0 * tr["ep"][k] * (1 + 费)
            if cost > cash:
                if cash <= 0.01 * E0: continue
                sh0 = cash / (tr["ep"][k] * (1 + 费)); cost = cash
            cash -= cost; 开[k] = True
            pos[k] = dict(sh0=sh0, A=m > 1, legs={0: sh0}, cost=cost)
        for k, j in ev.get(t, []):
            if k not in pos: continue
            lg = 腿表[k][j]; sh = lg[2] * pos[k]["sh0"]
            held = sum(pos[k]["legs"].values()) * C[t - 1, tr["j"][k]] if np.isfinite(C[t - 1, tr["j"][k]]) else 0
            sh = min(sh, max(0.0, (0.20 * E0 - held) / lg[1]))
            cost = sh * lg[1] * (1 + 费)
            if cost > cash: sh = cash / (lg[1] * (1 + 费)); cost = cash
            if sh <= 0: continue
            cash -= cost; pos[k]["legs"][j] = sh; pos[k]["cost"] += cost; 加了.append((k, j, sh, lg[1]))
        for k, j, p, fr in sorted(ex.get(t, []), key=lambda x: x[3]):     # 同一天先卖「一半」再卖「全部」
            if k not in pos or j not in pos[k]["legs"]: continue
            q = pos[k]["legs"][j] * fr                               # fr = 卖掉这条腿「现在还剩的」几成
            cash += q * p * (1 - 费); pos[k]["legs"][j] -= q; pos[k]["回"] = pos[k].get("回", 0.0) + q * p * (1 - 费)
            if all(v <= 1e-12 for v in pos[k]["legs"].values()) and all(d <= t for lg in 腿表[k] for d, _, _ in lg[3]):
                pnl = pos[k]["回"] - pos[k]["cost"]
                if pnl < 0: 连亏 += 1; 连赢 = 0
                else: 连亏 = 0; 连赢 += 1
                del pos[k]
        mv = sum(sh * C[t, tr["j"][k]] for k, v in pos.items() for sh in v["legs"].values() if np.isfinite(C[t, tr["j"][k]]))
        eq[t] = cash + mv
    return eq[d0:], 开, 加了


def 指标(eq, P, 开):
    x = V2.指标(eq, P, 开); s = pd.Series(eq, index=P["days"][P["d0"]:].to_numpy()); ya = s.resample("YE").last()
    yr = ya.pct_change(); yr.iloc[0] = ya.iloc[0] - 1; x["最差一年"] = yr.min(); return x


def main():
    L = pd.read_parquet(os.path.join(OUT, "标签.parquet"))
    rows, addrows, abrows = [], [], []
    for 段 in "一二":
        P = V2.备(段); tr = P["tr"]; T = P["T"]; 名 = V2.段名[段]; G = 日线(段)
        di = {d: i for i, d in enumerate(P["days"])}
        syms = T["票"].to_numpy()
        def 全部(fn):
            out = []
            for k in range(P["n"]):
                g = G.get(syms[k]); out.append(fn(k, g) if g is not None else (基本腿(tr, k), []))
            return out
        版 = {}
        版["不加不减（现在的做法）"] = ([基本腿(tr, k) for k in range(P["n"])], None)
        for 门 in (1.0, 1.5, 2.0):
            for 份名, 份 in (("递减 1→0.5→0.25", [0.5, 0.25]), ("一样多 1→1→1", [1.0, 1.0])):
                r = 全部(lambda k, g: 加仓(tr, k, g, di, 门, 份)); 版[f"5a 到 {门:g} 倍风险后再加·{份名}"] = ([x[0] for x in r], [x[1] for x in r])
        for 门 in (1.0, 1.5):
            r = 全部(lambda k, g: 加仓(tr, k, g, di, 门, [0.5, 0.25], 可亏=0.0)); 版[f"5a 到 {门:g} 倍风险后再加·递减·整笔止损抬到「全部打掉不亏」（相邻做法）"] = ([x[0] for x in r], [x[1] for x in r])
        for N in (5, 10, 15):
            版[f"5b {N} 天没到 0.5 倍风险减一半"] = ([减仓_N天(tr, k, G[syms[k]], di, N) if syms[k] in G else 基本腿(tr, k) for k in range(P["n"])], None)
        版["5b 大周期黄灯减一半、红灯清掉"] = ([灯(tr, k, G[syms[k]], di) if syms[k] in G else 基本腿(tr, k) for k in range(P["n"])], None)
        季cache = {}
        for 写法 in ("甲", "乙"):
            legs = []; 动 = []
            for k in range(P["n"]):
                s = syms[k]
                if s not in 季cache:
                    try: 季cache[s] = 季报(s)
                    except Exception: 季cache[s] = None
                if s in G: lg, a = 财报动(tr, k, G[s], di, 季cache[s], 写法)
                else: lg, a = 基本腿(tr, k), None
                legs.append(lg); 动.append(a)
            版[f"5c 财报·写法{写法}（{'增速都比上一季快就加、都慢就减' if 写法 == '甲' else '同比都增长就加、都下降就减'}）"] = (legs, None)
            vc = pd.Series([a for a in 动 if a is not None]).value_counts().to_dict()
            addrows.append(dict(段=名, 版本=f"5c 写法{写法}", 拿着时出过财报的笔数=sum(1 for a in 动 if a is not None), **{f"动作_{kk}": vv for kk, vv in vc.items()}))
        r = 全部(lambda k, g: 加仓(tr, k, g, di, 1.5, [0.5, 0.25]))
        d5 = []
        for k in range(P["n"]):
            lg = r[k][0]
            if syms[k] in G:
                cut = 减仓_N天(tr, k, G[syms[k]], di, 10)[0][3]
                if len(cut) > len(基本腿(tr, k)[0][3]):                  # 这一笔触发了「10 天没到 0.5 倍就减一半」
                    t, px, _ = cut[0]
                    if t < max(d for d, _, _ in lg[0][3]): lg[0][3] = [(t, px, 0.5)] + lg[0][3]
            d5.append(lg)
        版["5d 合起来：5a（1.5 倍、递减）+ 5b（10 天）"] = (d5, None)
        # 对照：一开始就下同样多（按 5a 1.5 倍递减那一版，平均每笔加了几份）
        ref = 版["5a 到 1.5 倍风险后再加·递减 1→0.5→0.25"][1]; 多 = np.mean([sum(m for _, _, m in a) for a in ref])
        版[f"对照：一开始就多下 {多:.2f} 份（和 5a 1.5 倍递减平均加的一样多）"] = ([[[lg[0], lg[1], lg[2] * (1 + 多), lg[3]] for lg in 基本腿(tr, k)] for k in range(P["n"])], None)
        for nm, (legs, adds) in 版.items():
            xs = []; 加记 = []
            for s in range(50):
                eq, 开, 加了 = 账户(P, legs, 种子=s); xs.append(指标(eq, P, 开)); 加记.append(加了)
            X = pd.DataFrame(xs); med = X.median()
            row = dict(段=名, 版本=nm, **med.to_dict(), 年化_最低=X.年化.min(), 年化_最高=X.年化.max())
            if adds is not None:
                有加 = np.array([len(a) > 0 for a in adds]); row["加过仓的单子占"] = 有加.mean(); row["加过仓的笔数"] = int(有加.sum())
                # 加上去那部分自己是赚是亏（按每一条加仓腿的进出价，单位：初始风险 R）
                rs = []
                for k in np.where(有加)[0]:
                    R0 = tr["ep"][k] - tr["sp"][k]
                    for lg in legs[k][1:]:
                        p_out = lg[3][-1][1]; rs.append(dict(k=k, m=lg[2], R=(p_out - lg[1]) / R0 * lg[2], 当天掉头=(lg[3][-1][0] - lg[0]) <= 5 and p_out < lg[1]))
                RS = pd.DataFrame(rs)
                if len(RS):
                    row.update(加仓腿数=len(RS), 加仓腿_赚的占=(RS.R > 0).mean(), 加仓腿_合计R=RS.R.sum(), 加仓腿_平均R=RS.R.mean(),
                               加仓腿_最差一条R=RS.R.min(), 加完5天内就出场且亏的条数=int(RS.当天掉头.sum()))
                    整笔 = pd.Series({k: 腿R(legs[k], tr["ep"][k] - tr["sp"][k]) for k in np.where(有加)[0]})
                    原来 = pd.Series({k: 腿R(基本腿(tr, k), tr["ep"][k] - tr["sp"][k]) for k in np.where(有加)[0]})
                    row["加过仓的单子_整笔最差R"] = 整笔.min(); row["加过仓的单子_整笔亏钱的笔数"] = int((整笔 < 0).sum())
                    row["加过仓的单子_不加时亏钱的笔数"] = int((原来 < 0).sum()); row["加过仓的单子_加了反而变亏的笔数"] = int(((整笔 < 0) & (原来 >= 0)).sum())
            rows.append(row); print(名, nm, round(med.年化, 4), round(med.最深亏损, 4), flush=True)
        # —— Gemini 分档：A = 标签 a（只看这只票）——
        lab = T.merge(L[["票", "信号日", "票共振"]], on=["票", "信号日"], how="left")["票共振"].to_numpy()
        isA = np.array([x is True or x == True for x in lab])
        R = tr["R"]; 有 = np.array([x is not None and x == x for x in lab])
        # 先按 1R 看 A 档每笔是不是更赚；三段行情（SPY 200 日线：上且向上 = 牛，下且向下 = 熊，其余 = 震荡）
        spy = pd.read_parquet(os.path.join(CACHE2, f"日线_{段}.parquet"), columns=["symbol", "date", "close"]) if False else None
        from 打标签_1212 import SPY线
        S = SPY线(); sig = pd.to_datetime(T["信号日"]).to_numpy()
        up = S.上200.reindex(sig).to_numpy(); rise = S["200向上"].reindex(sig).to_numpy()
        市 = np.where((up == True) & (rise == True), "牛", np.where((up == False) & (rise == False), "熊", "震荡"))
        rng = np.random.default_rng(3)
        for 区 in ("全部", "牛", "震荡", "熊"):
            m = 有 & ((市 == 区) if 区 != "全部" else True)
            a = R[m & isA]; b = R[m & ~isA]
            if len(a) < 5 or len(b) < 5: abrows.append(dict(段=名, 行情=区, A笔数=len(a), B笔数=len(b))); continue
            boot = np.mean([rng.choice(a, len(a)).mean() > rng.choice(b, len(b)).mean() for _ in range(2000)])
            abrows.append(dict(段=名, 行情=区, A笔数=len(a), B笔数=len(b), A每笔R=a.mean(), B每笔R=b.mean(), A胜率=(a > 0).mean(), B胜率=(b > 0).mean(),
                               重抽样里A比B好的把握=boot))
        base_legs = 版["不加不减（现在的做法）"][0]
        for 名档, Am in (("A 档 0.7%", 1.4), ("A 档 0.8%", 1.6), ("A 档 0.9%", 1.8)):
            档 = np.where(isA, Am, 1.0)
            for 降 in (False, True):
                xs = [指标(*(lambda r: (r[0], P, r[1]))(账户(P, base_legs, 种子=s, 档=档, 降档=降))) for s in range(50)]
                med = pd.DataFrame(xs).median(); nm = f"Gemini 分档：B 0.5% / {名档}，A 同时最多 2 笔" + ("，加它的降档" if 降 else "")
                rows.append(dict(段=名, 版本=nm, **med.to_dict())); print(名, nm, round(med.年化, 4), round(med.最深亏损, 4), flush=True)
        平均 = np.mean(np.where(isA, 1.6, 1.0))
        xs = [指标(*(lambda r: (r[0], P, r[1]))(账户(P, base_legs, 种子=s, 档=np.full(P["n"], 平均), A上限=999))) for s in range(50)]
        rows.append(dict(段=名, 版本=f"对照：不分档、每笔都按 {0.5 * 平均:.2f}%（A 档 0.8% 那一版的平均下注）", **pd.DataFrame(xs).median().to_dict()))
        # 随机分档：A 的位置随机打乱 100 次
        rs = []
        for r_ in range(100):
            档 = np.where(rng.permutation(isA), 1.6, 1.0); eq, 开, _ = 账户(P, base_legs, 种子=r_, 档=档); rs.append(指标(eq, P, 开))
        RS = pd.DataFrame(rs); g = [x for x in rows if x["段"] == 名 and x["版本"] == "Gemini 分档：B 0.5% / A 档 0.8%，A 同时最多 2 笔"][0]
        g["随机分档100次里：年化分位"] = (RS.年化 < g["年化"]).mean() * 100; g["年化÷回撤分位"] = (RS.年化除回撤 < g["年化除回撤"]).mean() * 100
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "加减仓.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(addrows).to_csv(os.path.join(OUT, "加减仓_财报动作.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(abrows).to_csv(os.path.join(OUT, "分档AB.csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 300); print(pd.DataFrame(rows)[["段", "版本", "年化", "最深亏损", "年化除回撤", "最差一年", "最差单月"]].round(3).to_string())


if __name__ == "__main__":
    import sys; sys.path.insert(0, HERE); main()
