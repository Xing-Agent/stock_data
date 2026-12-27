exec(open('/home/claude/stock_data/probe/新测试1_补丁_1228/对照测试.py').read().split("same=diff=0")[0])
W=('下跌行情里问能不能买','做空条件单')
o=n=t=0
for seed in range(40):
    r=random.Random(seed);b=[];p=420.
    for i in range(260):
        dr=.001 if i<190 else (-.0075 if i<235 else (.004 if i<246 else (-.004 if i<254 else .002)))
        c=p*(1+dr+r.gauss(0,.012));b.append(dict(date='',open=p,high=max(p,c)*1.006,low=min(p,c)*.994,close=c,volume=2e6));p=c
    b=shift(b)
    d=lambda:{"market":{"symbol":"TSM","bars":[dict(x) for x in b]},"intraday":{"bars":g['m5']([dict(x) for x in b])}}
    q={"symbol":"TSM","need":"buy","horizon":"long","lang":"zh","capital":100000}
    a=ko.main(d(),dict(q));c=kn.main(d(),dict(q));A=json.dumps(a,ensure_ascii=False);C=json.dumps(c,ensure_ascii=False)
    t+=1;o+=any(w in A for w in W);n+=any(w in C for w in W)
    assert list(a.values())[0]==list(c.values())[0]
print('问长期、又在下跌的',t,'只：旧版夹着短线或做空那份',o,'只，新版',n,'只')
