# -*- coding: utf-8 -*-
"""《967》第二版（跑批-3 · 2026-12-08 · 任务板 12-07 21:45 ②、12-08 12:50、12-08 13:15 ①②③）

改了什么：
  1. 摸高的容差：离高点 3% 以内 → 跑 3% / 4% / 5% 三档（Gemini《837》说 3% 太死，#13、#14 前面的顶差 4.6%、3.5%）。
  2. 查「漏了前面的顶」是哪一步切掉的：九个月窗口、相邻两次之间回落 >15% 就断开、还是 3% 容差。把三样分开试，改动了哪几次列出来。
  3. 两条前提（Gemini 给的，待核），都只用高点那天以前的收盘价：
     · 位置：高点离过去 252 个交易日最高收盘不超过 3% → 可能是顶；低了 8% 以上 → 下跌中继 / 反弹到头；3%~8% → 单列「离一年高点 3~8%」。
     · 200 日线：高点那天 200 日线比 20 天前不低于 −0.5%（向上或走平），且高点前 60 天里至少三分之二的日子收在 200 日线上方 → 才算顶；否则 → 下跌中继。
  4. 机器分四类：下跌中继（前提不过）/ 大型派发顶（摸高 ≥3 次、横 ≥40 天、颈线离高点 3%~15%）/ 小派发顶（摸高 ≥2 次、横 ≥15 天，够不上大型）/ 没有顶的急跌（其余）。
     「离一年高点 3~8%」那一档单列，不进四类，另报它按形态会落在哪一类。
  5. 和 Lin（《1013》对照表）、Gemini（《837》）各对一遍。
  6. 跌破后站回过颈线的，再分「站回以后又创了新低」和「站回以后就不跌了」。
🔴 这份是案例对照：高点、低点是事后切出来的，Lin 和 Gemini 认的时候也看得到后面怎么跌，所以「按认定分组、大顶跌得久」只能算描述历史。能不能提前认，看《969》（只用跌破那天以前的数的规则）。
数据：FRED NASDAQCOM 收盘价，只读到 2021-12-31。
用法：python3 派发顶二版_1208.py
"""
import os
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); FR = os.path.join(os.path.dirname(HERE), "主策略_往前到1971_1206"); OUT = os.path.join(HERE, "out")


def 读():
    d = pd.read_csv(os.path.join(FR, "NASDAQCOM.csv"), parse_dates=["observation_date"]).set_index("observation_date")["NASDAQCOM"]
    return pd.to_numeric(d, errors="coerce").dropna().loc[:"2021-12-31"]


def 量顶(v, h, l, tol=0.03, 窗=189, 断=0.15):
    """v: 收盘价数组；h、l: 高点、低点位置。返回摸高位置、回落低点、颈线、跌破位置等。"""
    pk = v[h]; d10 = h + int(np.flatnonzero(v[h:l + 1] <= pk * 0.9)[0]); s = max(0, h - 窗)
    seg = v[s:d10 + 1]; hi5 = np.flatnonzero(np.abs(seg / pk - 1) <= 0.05) + s
    tops = []
    for i in range(s, d10 + 1):
        a, b = max(0, i - 10), min(len(v), i + 11)
        if v[i] >= pk * (1 - tol) and v[i] == v[a:b].max():
            if tops and i - tops[-1] < 10:
                if v[i] > v[tops[-1]]: tops[-1] = i
                continue
            tops.append(i)
    if h not in tops: tops = sorted(set([t for t in tops if abs(t - h) >= 10] + [h]))
    if 断 is not None:
        k = tops.index(h); a_ = k; b_ = k
        while a_ > 0 and v[tops[a_ - 1]:tops[a_] + 1].min() / v[tops[a_ - 1]] - 1 >= -断: a_ -= 1
        while b_ < len(tops) - 1 and v[tops[b_]:tops[b_ + 1] + 1].min() / v[tops[b_]] - 1 >= -断: b_ += 1
        tops = tops[a_:b_ + 1]
    lows, 回落 = [], []
    for a_, b_ in zip(tops[:-1], tops[1:]):
        j = a_ + int(np.argmin(v[a_:b_ + 1])); lows.append(j); 回落.append(round((v[j] / v[a_] - 1) * 100, 1))
    if lows: nk_i = min(lows, key=lambda j: v[j]); 线 = "颈线"
    else: nk_i = max(0, h - 60) + int(np.argmin(v[max(0, h - 60):h + 1])); 线 = "参考线"
    nk = v[nk_i]; last = tops[-1]
    br = np.flatnonzero(v[last:] < nk); br = last + int(br[0]) if len(br) else None
    if br is not None and br > l + 60: br = None
    return dict(tops=tops, lows=lows, 回落=回落, nk_i=nk_i, nk=nk, 线=线, br=br, d10=d10, s=s,
                高位天数=len(hi5), 横=int(tops[-1] - tops[0]) if len(tops) > 1 else 0)


def 前提(v, ma200, h):
    y = v[max(0, h - 252):h + 1].max(); 离 = v[h] / y - 1
    斜 = ma200[h] / ma200[h - 20] - 1 if h >= 220 else np.nan
    上方 = np.mean(v[h - 60:h + 1] > ma200[h - 60:h + 1]) if h >= 260 else np.nan
    return 离, 斜, 上方


def 分类(离, 斜, 上方, q):
    ok200 = (斜 >= -0.005) and (上方 >= 2 / 3)
    nkp = (q["nk"] / 0 if False else None)
    if 离 <= -0.08 or not ok200: return "下跌中继"
    形 = 形态(q)
    if 离 < -0.03: return "离一年高点3~8%（形态：" + 形 + "）"
    return 形


def 形态(q):
    n = len(q["tops"]); 线离 = q["线离高点"]
    if n >= 3 and q["横"] >= 40 and -0.15 <= 线离 <= -0.03: return "大型派发顶"
    if n >= 2 and q["横"] >= 15: return "小派发顶"
    return "没有顶的急跌"


if __name__ == "__main__":
    c = 读(); v = c.values; idx = c.index; ma200 = c.rolling(200).mean().values
    T = pd.read_csv(os.path.join(OUT, "三方对照_机器_Lin_Gemini_64次_1208.csv"))
    旧 = pd.read_csv(os.path.join(OUT, "派发顶一列_64次.csv"))
    rows = []; 改动 = []
    for x in T.itertuples():
        h = idx.get_loc(pd.Timestamp(x.高点)); l = idx.get_loc(pd.Timestamp(x.低点)); pk = v[h]
        离, 斜, 上方 = 前提(v, ma200, h)
        row = dict(第几次=x.第几次, 高点=x.高点, 低点=x.低点, 跌幅pct=x.跌幅pct, 跌了几天=x.跌了几天, 收复几天=x.收复几天, 收回一半几天=x.收回一半几天,
                   Lin认=x.Lin认, Lin的话=x.Lin的话 if isinstance(x.Lin的话, str) else "", Gemini认=x.Gemini认, 一版初判=x.机器初判,
                   离一年高点pct=round(离 * 100, 1), 二百日线20天斜率pct=round(斜 * 100, 2), 高点前60天在200日线上方占比=round(上方, 2))
        for tol in (0.03, 0.04, 0.05):
            q = 量顶(v, h, l, tol); q["线离高点"] = q["nk"] / pk - 1
            row[f"摸高几次_{int(tol*100)}%"] = len(q["tops"]); row[f"横了几天_{int(tol*100)}%"] = q["横"]
            row[f"线离高点pct_{int(tol*100)}%"] = round(q["线离高点"] * 100, 1)
            row[f"机器四类_{int(tol*100)}%"] = 分类(离, 斜, 上方, q)
            row[f"只看形态_{int(tol*100)}%"] = 形态(q)
            if tol == 0.05: row["摸高日期_5%"] = "；".join(str(idx[t].date()) for t in q["tops"]); q5 = q
        # 查漏顶：三样分开
        q_no断 = 量顶(v, h, l, 0.03, 断=None); q_12月 = 量顶(v, h, l, 0.03, 窗=252)
        row["只去掉15%断开_摸高"] = len(q_no断["tops"]); row["窗口放到12个月_摸高"] = len(q_12月["tops"])
        # 跌破后站回过颈线的，再分（用 3% 档，和一版同口径）
        q3 = 量顶(v, h, l, 0.03); br = q3["br"]; nk = q3["nk"]
        if br is not None and br <= l:
            w = v[br + 1:br + 31]; 回 = np.flatnonzero(w >= nk)
            if len(回):
                j = br + 1 + int(回[0])
                row["跌破后"] = "站回以后又创新低" if l > j and v[l] < v[br] else "站回以后就不跌了"
                row["站回那天"] = str(idx[j].date())
            else: row["跌破后"] = "反抽不过（到线下 3% 以内）" if len(w) and w.max() >= nk * 0.97 else "没反抽到"
        else: row["跌破后"] = "低点前没跌破这条线"
        rows.append(row)
    o = pd.DataFrame(rows)
    o.to_csv(os.path.join(OUT, "派发顶二版_64次_1208.csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 300); pd.set_option("display.max_columns", 50); pd.set_option("display.unicode.east_asian_width", True); pd.set_option("display.max_rows", 100)
    print(o[["第几次", "高点", "Lin认", "Gemini认", "离一年高点pct", "二百日线20天斜率pct", "高点前60天在200日线上方占比", "摸高几次_3%", "摸高几次_4%", "摸高几次_5%",
             "只去掉15%断开_摸高", "窗口放到12个月_摸高", "机器四类_3%", "机器四类_5%", "跌破后"]].to_string(index=False))
