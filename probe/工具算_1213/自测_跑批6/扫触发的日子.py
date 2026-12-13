import sys, json
sys.path.insert(0, "/home/claude/stock_data/probe/工具算_1213"); sys.path.insert(0,"/home/claude/stock_data/probe/工具算_1213/自测_跑批6")
from 假数据30组_和取数 import load
import tool_calc as T
want={"entry_vol_dryup":"今天算触发","entry_pocket_pivot":"今天算口袋支点","trim_far_200":"照这个办法该减","add_pullback_50":"今天缩量（不到 50 日均量）"}
found={}
for sym in ["MSFT","CROX","AMD","HD","NVDA","TSLA","AAPL"]:
    bars=load(sym,"2021-12-31"); dates=[b["date"][:10] for b in bars if "2020-06-01"<=b["date"][:10]<="2021-12-31"]
    for d in dates[::1]:
        for k,flag in want.items():
            if k in found: continue
            prm={"tool":k,"as_of":d,"capital":50000}
            if k=="add_pullback_50":
                i=dates.index(d)
                if i<40: continue
                prm.update(entry_date=dates[i-35], entry=[b for b in bars if b["date"][:10]==dates[i-35]][0]["close"], stop=None)
                prm["stop"]=prm["entry"]*1.01
            r=T.main({"market":{"bars":bars}},prm); a=r.get("算出来的") or {}
            ok = a.get(flag) is True if k!="add_pullback_50" else ("加的那部分止损（50 日线下一个 ATR）" in a and a.get("今天碰到 50 日线（1% 以内）") and a.get("今天收在线上") and a.get(flag) and "收盘加，加的那部分止损放 50 日线下面一个 ATR，$" in r["中文"] and "照这个办法今天收盘加" in r["中文"])
            if ok: found[k]=(sym,d,r["中文"])
    if len(found)==len(want): break
for k,v in found.items(): print(k, v[0], v[1]); print(v[2]); print()
print("没找到:", [k for k in want if k not in found])
