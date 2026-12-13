# 把 5 只票过去一年每个交易日都当「今天」跑一遍，专门扫几类可疑情况
import importlib.util, os, numpy as np, pandas as pd, sys
sys.argv=['x']; spec=importlib.util.spec_from_file_location("V","验算_1064_跑批2.py")
src=open("验算_1064_跑批2.py",encoding="utf-8").read().split("rows = []")[0]; g={"__file__":os.path.abspath("验算_1064_跑批2.py")}; exec(compile(src,"v","exec"),g)
TC=g["TC"]; 票们=g["票们"]; 独立=g["独立"]
cnt={k:[] for k in ["SAR越过当天低点","SAR越过前两天低点","量出目标_收盘已破箱顶却说要等","突破当天_没放量也说突破了","按波动_超过本金","海龟一份_超过本金","报错"]}
for s,df in 票们.items():
    for i in range(len(df)-250,len(df)):
        d=df.iloc[:i+1]; day=d.index[-1].strftime("%Y-%m-%d")
        bars=[{"date":x.strftime("%Y-%m-%d"),"open":r.open,"high":r.high,"low":r.low,"close":r.close,"volume":r.volume} for x,r in d.iloc[-300:].iterrows()]
        for t in ["stop_sar","tp_measured","entry_breakout_day","size_vol","add_turtle"]:
            o=TC.main({"market":{"bars":bars}},{"tool":t,"capital":100000})
            if "error" in o: cnt["报错"].append((s,day,t,str(o)[:80])); continue
            x=o["算出来的"]; zh=o["中文"]; lo=d.low.to_numpy(); hi=d.high.to_numpy(); c=d.close.to_numpy(); v=d.volume.to_numpy()
            if t=="stop_sar" and x.get("状态")=="看涨":
                if x["明天的 SAR"]>lo[-1]+1e-6: cnt["SAR越过当天低点"].append((s,day,x["明天的 SAR"],round(lo[-1],2)))
                elif x["明天的 SAR"]>min(lo[-1],lo[-2])+1e-6: cnt["SAR越过前两天低点"].append((s,day,x["明天的 SAR"],round(min(lo[-1],lo[-2]),2)))
            if t=="tp_measured":
                top_prev=hi[-41:-1].max()
                if c[-1]>top_prev and "要等真的收盘突破" in zh: cnt["量出目标_收盘已破箱顶却说要等"].append((s,day,round(c[-1],2),round(top_prev,2)))
            if t=="entry_breakout_day":
                v50=v[-51:-1].mean()
                if ("收盘已经突破" in zh) and v[-1]<1.5*v50: cnt["突破当天_没放量也说突破了"].append((s,day,round(v[-1]/v50,2)))
            if t=="size_vol":
                n=x.get("一份的股数") or 0
                if n*c[-1]>100000: cnt["按波动_超过本金"].append((s,day,n,round(n*c[-1]/1000)))
            if t=="add_turtle":
                n=x["四份"][0]["股数"]
                if n*c[-1]>100000: cnt["海龟一份_超过本金"].append((s,day,n,round(n*c[-1]/1000)))
for k,v in cnt.items():
    print(f"== {k}: {len(v)} 次"); [print("  ",e) for e in v[:4]]
