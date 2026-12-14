import os, glob, sys, numpy as np, pandas as pd
D="/home/claude/stock_data/probe/盯盘位置_1212/"
g={"__file__":D+"备数_1212.py","__name__":"x"}; exec(open(D+"备数_1212.py",encoding="utf-8").read(),g)
fs=sorted(glob.glob(g["EXT"]+"/盘中线_2016_2021_1209/十五分钟_*.parquet")); T=["QQQ","SPY","SMH","IWM"]
x15=pd.concat([pd.read_parquet(f,filters=[("ticker","in",T)]) for f in fs])
data={t:g["etf"](t,x15) for t in T}
h={"__file__":D+"位置_1212.py","__name__":"x"}; exec(open(D+"位置_1212.py",encoding="utf-8").read(),h)
out=[]
for t in T:
    核心,A=h["核心位置表"](data[t]["日"]); df=h["跑一个"](t,data[t],"15m",3,4,核心,A,0.1); out.append(df); print(t,len(df),flush=True)
X=pd.concat(out); X=X[(X.种=="假突破")&(X.组=="核心")]
X["日期"]=[str(data[n]["日"].日期.iloc[d]) for n,d in zip(X.名,X.日序)]
X.to_csv("/home/claude/stock_data/probe/老数重算_1214/out/1169_原脚本重生成的逐笔_ETF核心假突破_k3_15分_缓冲0.1.csv",index=False,encoding="utf-8-sig")
print(len(X),(X.方向>0).sum(),X[X.方向>0].RB.mean())
