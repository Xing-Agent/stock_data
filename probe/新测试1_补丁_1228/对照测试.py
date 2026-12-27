import sys,importlib.util as iu,json,datetime,random,math
R='/home/claude/stock_data/'
def load(p,n):
    s=iu.spec_from_file_location(n,p);m=iu.module_from_spec(s);s.loader.exec_module(m);return m
sys.path.insert(0,R+'probe/卡瘦身_1218/xt-ta-master/scripts')
ns={};exec(open(R+'probe/解耦_1221/工具/_假行情.py').read().split("\ntry:")[0],dict(globals()),ns)
g=dict(random=random,datetime=datetime,math=math);exec(open(R+'probe/解耦_1221/工具/_假行情.py').read().split("\ntry:")[0],g)
kn=load(R+'probe/新测试1_补丁_1228/key_levels.py','kn');ko=load(R+'probe/卡瘦身_1218/xt-ta-master/scripts/key_levels.py','ko')
def shift(b):
    d=datetime.date(2026,12,24);ds=[]
    while len(ds)<len(b):
        if d.weekday()<5: ds.append(d)
        d-=datetime.timedelta(1)
    for x,y in zip(b,reversed(ds)): x['date']=str(y)
    return b
same=diff=0;bad_old=bad_new=0
for seed in range(24):
    dr=[-.003,-.001,.0005,.002][seed%4]
    b=shift(g['series'](seed,dr,n=260)); d=lambda:{"market":{"symbol":"TSM","bars":[dict(x) for x in b]},"intraday":{"bars":g['m5']([dict(x) for x in b])},"bench":{"symbol":"SPY","bars":shift(g['series'](99,.0004,n=260))}}
    for p in ({"need":"buy","lang":"zh"},{"need":"stop","shares":100,"cost":90,"lang":"zh"},{"need":"stage","lang":"zh"},{"need":"add","shares":100,"cost":120,"lang":"zh"},{"need":"buy","horizon":"long","lang":"zh","shares":None}):
        p=dict(p,symbol="TSM");p={k:v for k,v in p.items() if v is not None}
        a=json.dumps(ko.main(d(),dict(p)),ensure_ascii=False);c=json.dumps(kn.main(d(),dict(p)),ensure_ascii=False)
        if p.get('horizon'):
            w='下跌行情里问能不能买'
            bad_old+=w in a;bad_new+=w in c
            assert list(json.loads(a).values())[0]==list(json.loads(c).values())[0]
            if seed==0: print(len(a),'->',len(c));print([k[:40] for k in json.loads(c)])
        else:
            if a==c: same+=1
            else: diff+=1
print('不带长期的：一样',same,'不一样',diff,'；长期里夹着短线那份：旧',bad_old,'新',bad_new)
# ETF
b=shift(g['series'](5,-.002,n=260))
for f in (ko,kn):
    r=f.main({"market":{"symbol":"VTI","bars":b},"intraday":{"bars":g['m5'](b)}},{"symbol":"VTI","need":"buy","lang":"zh"});print('VTI',[k[:30] for k in r],str(list(r.values())[0])[:60])
# valuation
vn=load(R+'probe/新测试1_补丁_1228/valuation_run.py','vn');vo=load(R+'probe/卡瘦身_1218/xt-master-damodaran-valuation/scripts/valuation_run.py','vo')
exec(open(R+'probe/解耦_1221/工具/_假财报.py').read(),globals())
def V(cash,n=15):
    z,_=mk(n);f=z['fin_ZZZ'];q=z['finq_ZZZ']
    if cash:
        t=[x for x in f['fields']['NetIncome'] if x['basis']=='ttm'][0]
        f['fields']['OperatingCashFlow']=[dict(t,value=str(float(t['value'])*1.3))];f['fields']['CapitalExpenditures']=[dict(t,value=str(float(t['value'])*.3))]
    return {"market":z['market_ZZZ'],"financials":f,"fin_q":q}
for n in(5,15,30):
    a=vo.main(V(1,n),{"as_of":"2026-12-24","with_plan":True});c=vn.main(V(1,n),{"as_of":"2026-12-24","with_plan":True});print('有现金流 新旧一样',a==c)
print(json.dumps(vo.main(V(0),{"as_of":"2026-12-24","with_plan":True}),ensure_ascii=False)[-200:])
print(list(vn.main(V(0),{"as_of":"2026-12-24","with_plan":True}).values())[0])
R1=lambda b,ds,v:[dict(basis=b,period_end=d,value=str(x)) for d,x in zip(ds,v)]
bars=[dict(date=str(datetime.date(2023,12,26)+datetime.timedelta(i)),open=1349.81,high=1360,low=1340,close=1349.81,volume=2e6) for i in range(1095) if (datetime.date(2023,12,26)+datetime.timedelta(i)).weekday()<5]
L={"market":{"symbol":"LLY","bars":bars},"financials":{"fields":{"Revenue":R1("annual",["2025-12-31","2024-12-31","2023-12-31","2022-12-31"],[65179e6,45043e6,34124e6,28541.4e6]),"NetIncome":R1("annual",["2025-12-31"],[20640e6])}},"balance":{"fields":{"WeightedAverageDilutedShares":R1("quarterly",["2026-09-30"],[893.4e6])}}}
for ex in({},{"eps_next":35.63,"eps_next_note":"FY2026"}):
    r=vn.main(L,dict({"as_of":"2026-12-27","with_plan":True},**ex));print('\n=====LLY',json.dumps(r,ensure_ascii=False).replace('\\n','\n')[:2300])
