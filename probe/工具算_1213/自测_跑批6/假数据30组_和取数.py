import sys, json, gzip, random, os
sys.path.insert(0, "/home/claude/stock_data/probe/工具算_1213")
import tool_calc as T
mine = ["entry_vol_dryup","entry_pocket_pivot","entry_vcp","add_new_base","add_pullback_50","add_after_breakeven","trim_far_200","trim_pre_earnings","hold_8w"]
print("loaded:", [k for k in mine if k in T.TOOLS])
def load(sym, asof='9999'):
    for root in ("market_ext_1105","exam_1042","exam_pre2016_1107"):
        for fn in ("daily.json.gz","daily.json"):
            p=f"/home/claude/stock_data/{root}/{sym}/{fn}"
            if os.path.exists(p):
                op=gzip.open if p.endswith("gz") else open
                d=[r for r in json.load(op(p,"rt"))["data"] if r.get("close")]; d.sort(key=lambda r:r["date"]); f=1.0; out=[]
                for r in reversed(d):
                    out.append({"date":r["date"],"open":float(r["open"])/f,"high":float(r["high"])/f,"low":float(r["low"])/f,"close":float(r["close"])/f,"volume":float(r["volume"])*f})
                    sc=float(r.get("split_coefficient") or 1)
                    if sc and sc!=1 and r['date'][:10]<=asof: f*=sc
                return out[::-1]
# fake
bad=0
for s in range(30):
    rnd=random.Random(s); px=50+rnd.random()*100; bars=[]
    for i in range(300):
        o=px*(1+rnd.gauss(0,0.01)); c=o*(1+rnd.gauss(0.0005,0.02)); h=max(o,c)*(1+abs(rnd.gauss(0,0.01))); l=min(o,c)*(1-abs(rnd.gauss(0,0.01)))
        bars.append({"date":"2020-%02d-%02d"%(1+i//28%12,1+i%28) if False else str(__import__('datetime').date(2019,1,1)+__import__('datetime').timedelta(days=i)),"open":o,"high":h,"low":l,"close":c,"volume":rnd.randint(100000,5000000)}); px=c
    for k in mine:
        for prm in ({}, {"entry_date":bars[-30]["date"],"entry":bars[-30]["close"],"stop":bars[-30]["close"]*1.01,"shares":300,"capital":100000,"earnings_date":"2019-10-30"}):
            r=T.main({"market":{"bars":bars}}, dict(prm, tool=k))
            txt=json.dumps(r,ensure_ascii=False)
            if "error" in r or "None" in r.get("中文","") or "nan" in r.get("中文",""): bad+=1; print(k, prm and "held", r.get("error"), r.get("原因"), r.get("中文","")[:200])
print("fake bad", bad)
