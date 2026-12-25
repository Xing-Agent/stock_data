def series(seed, drift, n=420, p0=100.0):
    r = random.Random(seed); d = datetime.date(2019,1,2); out=[]; p=p0
    while len(out)<n:
        if d.weekday()<5:
            ret = drift + r.gauss(0,0.018) + 0.01*math.sin(len(out)/17.0)
            o=p; c=max(1,p*(1+ret)); h=max(o,c)*(1+abs(r.gauss(0,0.006))); l=min(o,c)*(1-abs(r.gauss(0,0.006)))
            out.append({"date":d.isoformat(),"open":round(o,2),"high":round(h,2),"low":round(l,2),"close":round(c,2),"volume":2e6}); p=c
        d+=datetime.timedelta(days=1)
    return out
def m5(daily, last=60):
    out=[]
    for b in daily[-last:]:
        o,c,h,l=b["open"],b["close"],b["high"],b["low"]
        for i in range(78):
            t=i/77; px=o+(c-o)*t
            hh=px*1.001; ll=px*0.999
            if i==20: hh=h
            if i==50: ll=l
            out.append({"date":"%sT%02d:%02d:00"%(b["date"],9+(30+5*i)//60,(30+5*i)%60),"open":round(px,2),"high":round(max(hh,px),2),"low":round(min(ll,px),2),"close":round(px,2),"volume":1e4})
    return out

try:
    if 'K' in globals() and hasattr(K,'main') and not hasattr(K,'_w'):
        K._w=K.main
        def _flat(d,p=None,_m=K._w):
            r=_m(d,p); q=dict(p or {}); q['_raw']=1
            if any(str(k).startswith('追问才看') for k in r): r=_m(d,q)
            return r
        K.main=_flat
except Exception: pass
