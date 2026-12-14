# -*- coding: utf-8 -*-
"""跑批-2 验《1073》calc_valuation（跑批-1）：5 家公司（2021 年报大致的数，只当输入，不当事实）× 四样，另算一遍比。
财务数是脚本的输入（平台以后从财报接口取），这里只验「给了这些数，算得对不对」。"""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 共用 import 载
CV = 载("calc_valuation"); HERE = os.path.dirname(os.path.abspath(__file__))
# 单位：百万美元、百万股（输入用，只是让数量级像真的）
公司 = {
    "KO":   dict(price=59.21, shares=4340, eps=2.25, revenue=38655, net_income=9771, ebitda=12620, book_value=22999, debt=42761, cash=12625, fcf=11258, dps=1.68, growth_pct=6),
    "NVDA": dict(price=294.11, shares=2535, eps=1.73 * 4, revenue=26914, net_income=9752, ebitda=11351, book_value=26612, debt=10946, cash=21208, fcf=8049, dps=0.16, growth_pct=25),
    "XOM":  dict(price=61.19, shares=4275, eps=5.39, revenue=285640, net_income=23040, ebitda=52300, book_value=168577, debt=47704, cash=6802, fcf=36054, dps=3.52, growth_pct=3),
    "CELH": dict(price=74.59, shares=75, eps=-0.05, revenue=314, net_income=-3, ebitda=10, book_value=219, debt=0, cash=15, fcf=-23, dps=0, growth_pct=60),
    "HON":  dict(price=208.51, shares=696, eps=7.91, revenue=34392, net_income=5542, ebitda=8000, book_value=18569, debt=20000, cash=10959, fcf=5182, dps=3.77, growth_pct=7),
}
行 = []; 文 = []


def 比(s, 项, 他, 我, tol=0.011):
    ok = (他 is None and 我 is None) or (他 is not None and 我 is not None and abs(float(str(他).rstrip("%")) - 我) <= max(tol, abs(我) * 1e-4))
    行.append(dict(公司=s, 项=项, 他=他, 我=None if 我 is None else round(我, 4), 对=ok))


def 我的DCF(fcf, g, r, gt):
    pv = 0; cf = fcf
    for t in range(1, 11):
        gr = g if t <= 5 else g + (gt - g) * (t - 5) / 5
        cf *= 1 + gr; pv += cf / (1 + r) ** t
    return pv + cf * (1 + gt) / (r - gt) / (1 + r) ** 10


for s, f in 公司.items():
    P = dict(f, unit="百万美元", shares_unit="百万股")
    mc = f["price"] * f["shares"]; nd = f["debt"] - f["cash"]; ev = mc + nd
    o = CV.main(None, dict(P, tool="ratios")); a = o.get("算出来的", {}); 文.append(f"### {s} 估值指标\n\n{o.get('中文', o)}\n")
    pe = f["price"] / f["eps"] if f["eps"] > 0 else None
    比(s, "市盈率", a.get("市盈率"), pe); 比(s, "市销率", a.get("市销率"), mc / f["revenue"]); 比(s, "市净率", a.get("市净率"), mc / f["book_value"])
    比(s, "EV/EBITDA", a.get("企业价值倍数（企业价值 ÷ EBITDA）"), ev / f["ebitda"]); 比(s, "自由现金流收益率%", a.get("自由现金流收益率（%）"), f["fcf"] / mc * 100)
    比(s, "股息率%", a.get("股息率（%）"), f["dps"] / f["price"] * 100); 比(s, "PEG", a.get("PEG"), pe / f["growth_pct"] if pe else None)
    peers = [8, 11, 14, 15, 19, 26] if s != "CELH" else [3, 5, 9]
    o = CV.main(None, dict(P, tool="multiples", metric="ebitda", peers=peers)); a = o.get("算出来的", {}); 文.append(f"### {s} 倍数法（EBITDA）\n\n{o.get('中文', o)}\n")
    q = (np.percentile(peers, 25), np.median(peers), np.percentile(peers, 75)) if len(peers) >= 4 else (min(peers), np.median(peers), max(peers))
    for k, (t, m) in enumerate(zip(("低", "中", "高"), q)):
        比(s, f"倍数法 EBITDA {t} 每股", a["三档"][k]["每股"], (f["ebitda"] * m - nd) / f["shares"])
    o = CV.main(None, dict(P, tool="multiples", metric="net_income", low=15, mid=20, high=25)); a = o.get("算出来的", {}); 文.append(f"### {s} 倍数法（净利润）\n\n{o.get('中文', o)}\n")
    if f["net_income"] > 0: 比(s, "倍数法 净利润 中 每股", a["三档"][1]["每股"], f["net_income"] * 20 / f["shares"])
    else: 行.append(dict(公司=s, 项="倍数法 净利润（亏损）", 他=o.get("error") or "", 我="应该说算不了", 对="算不了" in json.dumps(o, ensure_ascii=False) or "不是正数" in json.dumps(o, ensure_ascii=False)))
    o = CV.main(None, dict(P, tool="dcf")); a = o.get("算出来的", {}); 文.append(f"### {s} 现金流折现\n\n{o.get('中文', o)}\n")
    if f["fcf"] > 0:
        g, r, gt = f["growth_pct"] / 100, 0.09, 0.025
        base = (我的DCF(f["fcf"], g, r, gt) - nd) / f["shares"]; 比(s, "DCF 基准每股", a["基准值（每股）"], base)
        lo = (我的DCF(f["fcf"], g - .02, r + .01, gt) - nd) / f["shares"]; hi = (我的DCF(f["fcf"], g + .02, r - .01, gt) - nd) / f["shares"]
        if hi * f["shares"] > 2 * lo * f["shares"] and lo > 0:
            lo = (我的DCF(f["fcf"], g - .01, r + .005, gt) - nd) / f["shares"]; hi = (我的DCF(f["fcf"], g + .01, r - .005, gt) - nd) / f["shares"]
        比(s, "DCF 区间低", a["区间（每股）"][0], lo); 比(s, "DCF 区间高", a["区间（每股）"][1], hi)
        from scipy.optimize import brentq
        try:
            ig = brentq(lambda x: 我的DCF(f["fcf"], x, r, gt) - (mc + nd), -0.2, 0.6) * 100
        except ValueError: ig = None
        比(s, "DCF 现价隐含增长%", a.get("现价隐含的前 5 年增长（%）"), ig, 0.02)
    else:
        行.append(dict(公司=s, 项="DCF（自由现金流为负）", 他=o.get("error") or "", 我="应该说算不了", 对=bool(o.get("error"))))
# 分拆：HON 三块 + 总部成本 + 一块带走债
segs = [dict(name="航空", metric="ebitda", value=3500, low=12, mid=14, high=16), dict(name="自动化", metric="ebitda", value=2800, low=13, mid=15, high=18, net_debt=3000),
        dict(name="材料", metric="net_income", value=900, low=12, mid=15, high=18)]
o = CV.main(None, dict(公司["HON"], unit="百万美元", shares_unit="百万股", tool="sotp", segments=segs, corporate_cost=-600)); a = o["算出来的"]; 文.append(f"### HON 分拆\n\n{o['中文']}\n")
nd = 20000 - 10959; mids = [14, 15, 15]; ded = 600 * np.mean(mids)
for k, (i, j, m) in enumerate(((12, 13, 12), (14, 15, 15), (16, 18, 18))):
    tot = 3500 * i + 2800 * j - 3000 + 900 * m - ded - (nd - 3000)
    比("HON", f"分拆 {'低中高'[k]} 每股", a["每股（低 / 中 / 高）"][k], tot / 696)
# 分拆：净利润那块带走债（看会不会漏减）
segs2 = [dict(name="甲", metric="ebitda", value=1000, low=10, mid=10, high=10), dict(name="乙", metric="net_income", value=500, low=10, mid=10, high=10, net_debt=2000)]
o = CV.main(None, dict(price=10, shares=1000, debt=5000, cash=0, unit="百万美元", shares_unit="百万股", tool="sotp", segments=segs2)); a = o["算出来的"]
行.append(dict(公司="假数", 项="分拆：用净利润算的那块带走 20 亿债（股东价值本来就是扣过债的），总部只该剩 30 亿债；对的结果每股 = (100+50−30)/10 = 12",
              他=a["每股（低 / 中 / 高）"][1], 我=12.0, 对=abs(a["每股（低 / 中 / 高）"][1] - 12) < 0.01))
# 连跑 3 遍
P = dict(公司["KO"], unit="百万美元", shares_unit="百万股")
same = all(len({json.dumps(CV.main(None, dict(P, tool=t)), ensure_ascii=False, sort_keys=True) for _ in range(3)}) == 1 for t in ("ratios", "dcf"))
行.append(dict(公司="KO", 项="连跑 3 遍逐字相同", 他=same, 我=True, 对=same))
T = pd.DataFrame(行); T.to_csv(os.path.join(HERE, "out", "估值_比对.csv"), index=False, encoding="utf-8-sig"); open(os.path.join(HERE, "out", "估值_中文.md"), "w").write("\n".join(文))
print(T[T.对 != True].to_string()); print(T.对.value_counts())
