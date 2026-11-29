# -*- coding: utf-8 -*-
"""每年池子里多少只（中档掩膜：一年里任何一天在池就算），新加进来的多少、破产清零 / 被收购各多少；和主 chat 1,469 对账。"""
import io, json, os
import pandas as pd, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
rep = json.load(io.open(os.path.join(HERE, "建补退市池_报告_1129.json"), encoding="utf-8"))
meta = pd.read_parquet(os.path.join(HERE, "面板元数据_补退市_1129.parquet"))
新 = pd.read_parquet(os.path.join(HERE, "流动性池掩膜2004补退市_中_1129.parquet"))
旧 = pd.read_parquet(os.path.join(ROOT, "probe/两段时间_1120/流动性池掩膜2004_中.parquet"))
rk = pd.read_csv(os.path.join(HERE, "排名表_补退市_1129.csv"), usecols=["year", "rank", "symbol"])
rows = []
for y in range(2005, 2015):
    n = 新.loc[str(y)].any(); n = set(n[n].index)
    o = 旧.loc[str(y)].any(); o = set(o[o].index)
    add = n - o
    m = meta.reindex(sorted(add))
    死在当年 = m[(pd.to_datetime(m.last_bar).dt.year == y) & m.delisted]
    top = set(rk[(rk.year == y) & (rk["rank"] <= 2000)].symbol)
    q旧 = int(旧.loc[str(y)].sum(axis=1).median()); q新 = int(新.loc[str(y)].sum(axis=1).median())
    rows.append({"年": y, "旧池_一年里在过池_只": len(o), "新池_一年里在过池_只": len(n), "新加进来_只": len(add),
                 "旧池_每天在池_中位": q旧, "新池_每天在池_中位": q新,
                 "新加进来的里_当年破产清零": int((死在当年.settlement_basis == "破产清零").sum()),
                 "新加进来的里_当年被收购退市": int((死在当年.怎么退的 == "被收购").sum()),
                 "新加进来的里_当年其他原因退市": int(len(死在当年) - (死在当年.settlement_basis == "破产清零").sum() - (死在当年.怎么退的 == "被收购").sum()),
                 "新池里_同时排进当年前2000": len(n & top)})
t = pd.DataFrame(rows); t.to_csv(os.path.join(HERE, "每年池子只数_新旧对比_1129.csv"), index=False, encoding="utf-8-sig")
print(t.to_string(index=False))

# 十年合计：新加进来的去重只数，按结局
allnew = set(新.columns[新.any().to_numpy()]) - set(旧.columns[旧.any().to_numpy()])
m = meta.reindex(sorted(allnew))
在段内退 = m[m.delisted]
结局 = {"新加进来_十年去重_只": len(allnew),
       "其中2014年底前退市": int(len(在段内退)),
       "破产清零": int((在段内退.settlement_basis == "破产清零").sum()),
       "被收购": int((在段内退.怎么退的 == "被收购").sum()),
       "私有化": int((在段内退.怎么退的 == "私有化").sum()),
       "不达标被摘牌": int((在段内退.怎么退的 == "不达标被摘牌").sum()),
       "主动下市或注销": int((在段内退.怎么退的 == "主动下市或注销").sum()),
       "不知道": int((在段内退.怎么退的 == "不知道").sum()),
       "2014年底还在交易(2015年以后才退)": int((~m.delisted).sum())}
print(json.dumps(结局, ensure_ascii=False, indent=1))

# 和主 chat 1,469 对账
L = pd.read_csv(os.path.join(ROOT, "probe/小时线2005_1129/池子里缺的_2005到2014退市但当时够流动性的票.csv"))
L = set(L.symbol)
映射 = rep["同一家公司换代码_明细"]; 原因 = rep["每只没并进来的原因"]
def 终(x):
    while x in 映射: x = 映射[x]
    return x
在新池 = set(新.columns[新.any().to_numpy()]); pan = set(meta.index)
分 = {}; 明细 = {}
for s in sorted(L):
    if s in 在新池: k = "进了新池"
    elif s in 映射 and 终(s) in 在新池: k = "换了代码_接到后一个代码_后一个进了新池"
    elif s in 映射: k = "换了代码_接到后一个代码_但按季度规则没进过池"
    elif s in 原因: k = 原因[s].split(":")[0]
    elif s in pan: k = "并进面板了_但按季度规则没进过池(多是只够流动性几天)"
    else: k = "其他"
    分[k] = 分.get(k, 0) + 1; 明细.setdefault(k, []).append(s)
多出 = sorted(allnew - L - {终(s) for s in L})
对 = {"主chat名单": len(L), "分类": 分, "新池比主chat多出来的_只": len(多出),
     "多出来的_按退市年份": pd.Series([str(meta.at[s, "退市库年份文件"]) for s in 多出]).value_counts().sort_index().to_dict(),
     "明细": {k: v for k, v in 明细.items() if k != "进了新池"}, "多出来的明细": 多出}
print(json.dumps({k: v for k, v in 对.items() if k not in ("明细", "多出来的明细")}, ensure_ascii=False, indent=1))
io.open(os.path.join(HERE, "每年计数和对账_1129.json"), "w", encoding="utf-8").write(
    json.dumps({"每年": rows, "十年结局": 结局, "和1469对账": 对}, ensure_ascii=False, indent=1, default=str))
