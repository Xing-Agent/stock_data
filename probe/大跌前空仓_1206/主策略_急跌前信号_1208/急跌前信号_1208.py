# 急跌前有没有非K线的信号：高收益债相对国债(HYG/IEF)、小盘相对大盘(IWM/SPY)、平静期(VIX低了多久)
# 只读到 2021-12-31。下单那一刻知道什么：每个读数只用当天收盘以前的数。
import csv,os,bisect,json,statistics as st
R='/home/claude/stock_data/'
END='2021-12-31'
def load(p,col):
    d={}
    for r in csv.DictReader(open(p,encoding='utf-8-sig')):
        if r['date']<=END and r[col] not in('','.'): d[r['date']]=float(r[col])
    return d
hyg=load(R+'market_macro_1105/领先信号_1128/信用利差/HYG除以IEF_复权.csv','hyg_div_ief')
iwm=load(R+'market_ext_1105/指数ETF长历史_1120/IWM_日线.csv','adjusted_close')
spy=load(R+'market_ext_1105/指数ETF长历史_1120/SPY_日线.csv','adjusted_close')
vix=load('VIXCLS.csv','VIXCLS')
days=sorted(d for d in spy if d>='2007-06-01' and d in hyg and d in iwm and d in vix)
ix={d:i for i,d in enumerate(days)}
rs={d:iwm[d]/spy[d] for d in days}
def chg(series,i,n):
    return None if i<n else (series[days[i]]/series[days[i-n]]-1)*100
sig={}
calm=0
for i,d in enumerate(days):
    calm = calm+1 if vix[d]<15 else 0
    sig[d]={'hyg20':chg(hyg,i,20),'rs20':chg(rs,i,20),'calm':calm,'vix':vix[d]}
def pct_rank(vals,x):
    s=sorted(v for v in vals if v is not None); return round(100*bisect.bisect_left(s,x)/len(s))
H=[sig[d]['hyg20'] for d in days]; S=[sig[d]['rs20'] for d in days]
# 之后 N 天里从当天收盘最多跌多少
def fwd_dd(i,n):
    seg=[spy[days[j]] for j in range(i+1,min(i+1+n,len(days)))]
    return None if len(seg)<n else (min(seg)/spy[days[i]]-1)*100
rows=[]
for r in csv.DictReader(open(R+'probe/大跌前空仓_1206/out_案卷/案卷.csv',encoding='utf-8-sig')):
    pk=r['高点日']
    if pk<days[25] or pk>END or pk not in ix: continue
    i=ix[pk]; out={'指数':r['指数'],'高点日':pk,'跌幅pct':r['跌幅pct'],'跌了几天':r['跌了几天']}
    for lab,k in (('高点前10天',i-10),('高点那天',i),('高点后5天',i+5)):
        d=days[k]; s=sig[d]
        out[lab+'_高收益债20天变化pct']=round(s['hyg20'],2); out[lab+'_高收益债排第几分位']=pct_rank(H,s['hyg20'])
        out[lab+'_小盘比大盘20天变化pct']=round(s['rs20'],2); out[lab+'_小盘排第几分位']=pct_rank(S,s['rs20'])
    out['高点那天_VIX']=sig[pk]['vix']; out['高点那天_VIX低于15已连着几天']=sig[pk]['calm']
    rows.append(out)
os.makedirs('out',exist_ok=True)
w=csv.DictWriter(open('out/每次大跌前的读数.csv','w',newline='',encoding='utf-8-sig'),fieldnames=list(rows[0].keys()));w.writeheader();w.writerows(rows)
# 灯亮以后：两样都排在最差的 N 分位，之后 20/40 天跌过 8% 的占几成；对照：所有日子
res=[]
for q in (10,20,30):
    hq=sorted(v for v in H if v is not None)[int(len(days)*q/100)]; sq=sorted(v for v in S if v is not None)[int(len(days)*q/100)]
    for name,cond in (('高收益债走弱',lambda s:s['hyg20'] is not None and s['hyg20']<=hq),('小盘走弱',lambda s:s['rs20'] is not None and s['rs20']<=sq),('两样都走弱',lambda s:s['hyg20'] is not None and s['hyg20']<=hq and s['rs20']<=sq)):
        for seg,(a,b) in (('2007-2014',('2007-06-01','2014-12-31')),('2015-2021',('2015-01-01','2021-12-31'))):
            for n,thr in ((20,-8),(40,-8)):
                allv=[fwd_dd(i,n) for i,d in enumerate(days) if a<=d<=b]; allv=[v for v in allv if v is not None]
                litv=[fwd_dd(i,n) for i,d in enumerate(days) if a<=d<=b and cond(sig[d])]; litv=[v for v in litv if v is not None]
                # 灯是连着亮的，按「一段一段」数：两次亮之间隔 10 天以上算新的一段
                lit_days=[i for i,d in enumerate(days) if a<=d<=b and cond(sig[d])]
                ep=0;last=-99
                for i in lit_days:
                    if i-last>10: ep+=1
                    last=i
                res.append({'最差的几分位':q,'灯':name,'段':seg,'往后看几天':n,'亮灯的天数':len(litv),'亮了几段':ep,
                            '亮灯后跌过8%的占比pct':round(100*sum(v<=thr for v in litv)/len(litv),1) if litv else None,
                            '所有日子跌过8%的占比pct':round(100*sum(v<=thr for v in allv)/len(allv),1)})
w=csv.DictWriter(open('out/灯亮以后.csv','w',newline='',encoding='utf-8-sig'),fieldnames=list(res[0].keys()));w.writeheader();w.writerows(res)
# 平静期
cal=[]
for seg,(a,b) in (('2007-2014',('2007-06-01','2014-12-31')),('2015-2021',('2015-01-01','2021-12-31'))):
    for lo,hi,lab in ((0,0,'VIX不低于15'),(1,20,'低于15连着1~20天'),(21,60,'连着21~60天'),(61,9999,'连着60天以上')):
        v=[fwd_dd(i,40) for i,d in enumerate(days) if a<=d<=b and lo<=sig[d]['calm']<=hi]; v=[x for x in v if x is not None]
        cal.append({'段':seg,'平静了多久':lab,'天数':len(v),'之后40天跌过8%的占比pct':round(100*sum(x<=-8 for x in v)/len(v),1) if v else None,'之后40天最深跌幅中位pct':round(st.median(v),1) if v else None})
w=csv.DictWriter(open('out/平静期.csv','w',newline='',encoding='utf-8-sig'),fieldnames=list(cal[0].keys()));w.writeheader();w.writerows(cal)
print(len(days),days[0],days[-1],len(rows))
for r in rows: print(r['指数'],r['高点日'],r['跌幅pct'],r['跌了几天'],'| 高收益债分位 前10天/当天/后5天',r['高点前10天_高收益债排第几分位'],r['高点那天_高收益债排第几分位'],r['高点后5天_高收益债排第几分位'],'| 小盘分位',r['高点前10天_小盘排第几分位'],r['高点那天_小盘排第几分位'],r['高点后5天_小盘排第几分位'],'| VIX',r['高点那天_VIX'],'平静',r['高点那天_VIX低于15已连着几天'])
for r in res:
    if r['往后看几天']==40: print(r)
for r in cal: print(r)

# 对照：标普自己 20 天走弱亮灯（纯 K 线），看高收益债那盏灯是不是只是「已经在跌了」的另一种说法
SP=[chg(spy,i,20) for i in range(len(days))]
ctl=[]
for q in (10,20,30):
    hq=sorted(v for v in H if v is not None)[int(len(days)*q/100)]; pq=sorted(v for v in SP if v is not None)[int(len(days)*q/100)]
    for seg,(a,b) in (('2007-2014',('2007-06-01','2014-12-31')),('2015-2021',('2015-01-01','2021-12-31'))):
        def rate(f):
            v=[fwd_dd(i,40) for i,d in enumerate(days) if a<=d<=b and f(i,d)]; v=[x for x in v if x is not None]
            return (len(v), round(100*sum(x<=-8 for x in v)/len(v),1) if v else None)
        hy=lambda i,d: H[i] is not None and H[i]<=hq
        sp=lambda i,d: SP[i] is not None and SP[i]<=pq
        ctl.append({'最差的几分位':q,'段':seg,
          '标普自己走弱_天数和占比':rate(sp),'高收益债走弱_天数和占比':rate(hy),
          '高收益债弱但标普不弱_天数和占比':rate(lambda i,d:hy(i,d) and not sp(i,d)),
          '标普弱但高收益债不弱_天数和占比':rate(lambda i,d:sp(i,d) and not hy(i,d)),
          '所有日子':rate(lambda i,d:True)})
json.dump(ctl,open('out/对照_标普自己走弱.json','w'),ensure_ascii=False,indent=1)
print('--- 对照')
for r in ctl: print(r)

# 自查：上面的分位线是拿整段 2007–2021 算的，等于用了后面的数。改成「只用当天以前 3 年(756 天)的数」定分位线，再数一遍；并按「一段一段」数，列出每段之后有没有跌过 8%。
def past_q(arr,i,q,win=756):
    seg=[v for v in arr[max(0,i-win):i] if v is not None]
    return None if len(seg)<250 else sorted(seg)[int(len(seg)*q/100)]
chk=[];eps_out=[]
for q in (10,20,30):
    lit=[]
    for i,d in enumerate(days):
        hq=past_q(H,i,q); pq=past_q(SP,i,q)
        lit.append(hq is not None and H[i] is not None and SP[i] is not None and H[i]<=hq and not (SP[i]<=pq))
    for seg,(a,b) in (('2008-06~2014',('2008-06-01','2014-12-31')),('2015-2021',('2015-01-01','2021-12-31'))):
        idx=[i for i,d in enumerate(days) if a<=d<=b]
        allv=[fwd_dd(i,40) for i in idx]; allv=[x for x in allv if x is not None]
        lv=[fwd_dd(i,40) for i in idx if lit[i]]; lv=[x for x in lv if x is not None]
        eps=[];last=-99
        for i in idx:
            if lit[i]:
                if i-last>10: eps.append(i)
                last=i
        hit=0
        for e in eps:
            f=fwd_dd(e,40)
            ok=(f is not None and f<=-8); hit+=ok
            if q==20: eps_out.append({'段':seg,'亮灯第一天':days[e],'之后40天最深跌pct':None if f is None else round(f,1),'跌过8%':ok})
        chk.append({'最差的几分位':q,'段':seg,'亮灯天数':len(lv),'按天数_跌过8%占比pct':round(100*sum(x<=-8 for x in lv)/len(lv),1) if lv else None,'亮了几段':len(eps),'按段数_之后跌过8%的段数':hit,'所有日子占比pct':round(100*sum(x<=-8 for x in allv)/len(allv),1)})
json.dump({'汇总':chk,'逐段_20分位':eps_out},open('out/自查_只用过去的数定分位线.json','w'),ensure_ascii=False,indent=1)
print('--- 自查')
for r in chk: print(r)
for r in eps_out: print(r)
