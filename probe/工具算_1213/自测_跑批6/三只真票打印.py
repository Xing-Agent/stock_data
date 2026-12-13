import sys, json
sys.path.insert(0, "/home/claude/stock_data/probe/工具算_1213"); sys.path.insert(0,"/home/claude/stock_data/probe/工具算_1213/自测_跑批6")
from 假数据30组_和取数 import load, mine
import tool_calc as T, csv
spy=[{"date":r["date"],"open":float(r["open"]),"high":float(r["high"]),"low":float(r["low"]),"close":float(r["close_adj"]),"volume":float(r["volume"])} for r in csv.DictReader(open("/home/claude/stock_data/market_ext_1105/指数ETF长历史_1120/SPY_日线.csv"))]
cases=[("NVDA","2021-11-22",{"entry_date":"2021-10-13","entry":211.0,"stop":212.0,"first_stop":196.0,"shares":300,"capital":100000,"earnings_date":"2021-11-17"}),
       ("AAPL","2021-07-23",{"entry_date":"2021-06-21","entry":132.3,"stop":125.0,"shares":200,"capital":50000,"earnings_date":"2021-07-27"}),
       ("CROX","2021-06-15",{"entry_date":"2021-04-27","entry":95.0,"stop":96.0,"first_stop":85.0,"shares":150,"capital":30000,"earnings_date":"2021-07-29","timing":"before_open"})]
out=[]
for sym,asof,prm in cases:
    bars=load(sym, asof)
    for k in mine:
        for held in (False,True):
            q=dict(prm if held else {"capital":prm["capital"]}, tool=k, as_of=asof)
            r=T.main({"market":{"bars":bars},"index":{"bars":spy}}, q)
            out.append(f"### {sym} · 数据到 {asof} · {T.TOOLS[k][1]} · {'已经拿着（'+prm['entry_date']+' 进，'+str(prm['entry'])+'）' if held else '还没进场'}\n\n{r.get('中文') or r}\n\n算出来的：`{json.dumps(r.get('算出来的'),ensure_ascii=False)}`\n")
open("/home/claude/stock_data/probe/工具算_1213/自测_跑批6/real.md","w").write("\n".join(out)); print(len(out))
