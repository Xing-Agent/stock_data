# -*- coding: utf-8 -*-
"""1169 那一格：原脚本重生成的逐笔 vs 我照文字重写的逐笔（变体 0/2），逐笔对；并用我自己的标普大周期标签给原脚本的逐笔重新分组、打乱 200 次。"""
import os, numpy as np, pandas as pd, importlib.util
HERE=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(HERE,"out")
src=open(os.path.join(HERE,"重算1169_1214.py"),encoding="utf-8").read()
g2={"__file__":os.path.join(HERE,"x.py")}
exec("import numpy as np, pandas as pd\nEXT='/home/claude/stock_data/market_ext_1105/'\n封存='2021-12-31'\n"+src[src.index("def 日线"):src.index("def 摆动点")]+src[src.index("def 标签"):src.index("spy = ")], g2)
LB=g2["标签"](g2["日线"]("SPY").set_index("date").close)
O=pd.read_csv(os.path.join(OUT,"1169_原脚本重生成的逐笔_ETF核心假突破_k3_15分_缓冲0.1.csv"))
rng=np.random.default_rng(7); res=[]
def 分(T,名,col="RB"):
    for 档,lab in LB.items():
        T[档]=T.日期.map(lambda x: lab.get(pd.Timestamp(x),0)).astype(int)
        g_=T[T.方向>0]; 顺=g_[g_[档]==1][col]; 逆=g_[g_[档]==-1][col]; 真=顺.mean()-逆.mean()
        lab_=g_[档].to_numpy(); nm=g_.名.to_numpy(); r=g_[col].to_numpy(); ds=[]
        for _ in range(200):
            q=lab_.copy()
            for n in np.unique(nm):
                ix=np.flatnonzero(nm==n); q[ix]=rng.permutation(q[ix])
            ds.append(r[q==1].mean()-r[q==-1].mean())
        res.append(dict(来源=名,档="标普"+档,做多合计=len(g_),顺_笔=len(顺),顺_R=round(顺.mean(),2),逆_笔=len(逆),逆_R=round(逆.mean(),2),震荡_笔=int((g_[档]==0).sum()),顺减逆=round(真,2),打乱后不小于真值pct=round((np.array(ds)>=真).mean()*100)))
分(O.copy(),"原脚本重生成")
for v in (0,2):
    M=pd.read_csv(os.path.join(OUT,f"1169_我重跑的逐笔_ETF核心假突破_k3_15分_缓冲0.1_变体{v}.csv")); M["日期"]=M.进场.str[:10]
    分(M,f"我照文字_变体{v}")
R=pd.DataFrame(res); print(R.to_string()); R.to_csv(os.path.join(OUT,"1169_三份逐笔分大周期对照.csv"),index=False,encoding="utf-8-sig")
# 逐笔对：原脚本 vs 变体2（按 名 + 日期 + 方向 + 进场价）
M=pd.read_csv(os.path.join(OUT,"1169_我重跑的逐笔_ETF核心假突破_k3_15分_缓冲0.1_变体2.csv")); M["日期"]=M.进场.str[:10]
O["k"]=O.名+O.日期+O.方向.astype(str)+O.E.round(3).astype(str); M["k"]=M.名+M.日期+M.方向.astype(str)+M.E.round(3).astype(str)
m=O.merge(M,on="k",suffixes=("_原","_我"))
print("原",len(O),"我",len(M),"两边都有",len(m),"只在原",len(set(O.k)-set(M.k)),"只在我",len(set(M.k)-set(O.k)),"RB差中位",(m.RB_原-m.RB_我).abs().median(),"RB差>0.01的笔",int(((m.RB_原-m.RB_我).abs()>0.01).sum()))
print(O[~O.k.isin(M.k)][["名","日期","方向","E","S","P","RB"]].head(15).to_string()); print(M[~M.k.isin(O.k)][["名","进场","方向","E","S","P","RB"]].head(15).to_string())
# 按 ETF 自己的 200 日线分涨 / 跌 / 横盘（任务板要求）：只看做多那些单子
own = {t: g2["标签"](g2["日线"](t).set_index("date").close)["200日线"] for t in ["QQQ", "SPY", "SMH", "IWM"]}
rr = []
for 名, X in (("原脚本重生成", O), ("我照文字_变体0", pd.read_csv(os.path.join(OUT, "1169_我重跑的逐笔_ETF核心假突破_k3_15分_缓冲0.1_变体0.csv"))),
              ("我照文字_变体2", pd.read_csv(os.path.join(OUT, "1169_我重跑的逐笔_ETF核心假突破_k3_15分_缓冲0.1_变体2.csv")))):
    X = X[X.方向 > 0].copy()
    if "日期" not in X: X["日期"] = X.进场.str[:10]
    X["自己"] = [int(own[n].get(pd.Timestamp(d), 0)) for n, d in zip(X.名, X.日期)]
    for v, nm in ((1, "涨"), (-1, "跌"), (0, "横盘")):
        h = X[X.自己 == v]
        rr.append(dict(来源=名, ETF自己200日线=nm, 笔数=len(h), 胜率=round((h.RB > 0).mean() * 100, 1), 每笔R=round(h.RB.mean(), 2), 标记="样本不够" if len(h) < 30 else ("不到100笔" if len(h) < 100 else "")))
    rr.append(dict(来源=名, ETF自己200日线="合计", 笔数=len(X), 胜率=round((X.RB > 0).mean() * 100, 1), 每笔R=round(X.RB.mean(), 2), 标记=""))
W = pd.DataFrame(rr); print(W.to_string(index=False)); W.to_csv(os.path.join(OUT, "1169_做多按ETF自己涨跌横盘.csv"), index=False, encoding="utf-8-sig")
