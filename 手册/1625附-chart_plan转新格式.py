ROLE=dict(entry_zone='entry',entry='entry',stop='stop',protect='stop',exit='stop',target='target',reduce='target',cost='cost',strength='reference',breakout='reference')
NAME=dict(entry_zone='等待区',entry='等的价位',stop='止损',target='第一目标',cost='成本',protect='保护线',exit='第二道保护线',reduce='先卖一部分',breakout='突破位',strength='站上转强')
TITLE=dict(pullback='等回踩',bounce='逆势单，仓位减半',by_plan='照计划买的',holding='早就拿着',none='现在没有合适的位置',breakout='突破')
def conv(cp,ds='market'):
    if not cp or cp['kind']=='short': return None
    A=[]
    def add(l,role,name):
        d=l.get('text','')
        if l.get('shares') and not l.get('shares_assumed'): d+='（%g）'%l['shares']
        a=dict(role=role,label=name,description=d,basis=l.get('basis'))
        if l.get('price_high') and l['price_high']!=l['price']: a.update(type='zone',low=l['price'],high=l['price_high'])
        else: a.update(type='line',price=l['price'])
        A.append(a)
    for p in cp['plans']:
        for l in p['lines']:
            n=NAME[l['type']]
            if l['type']=='stop' and cp['kind'] in('pullback','bounce'): n='止损（暂定）'
            add(l,ROLE[l['type']],n)
    for l in cp.get('watch',[]): add(l,'reference','站上转强')
    for k,n in(('support','支撑'),('resistance','压力')):
        for x in cp.get(k,[]): A.append(dict(type='line',price=x,role=k,label=n))
    c=dict(v=1,dataset=ds,kind='plan',title=TITLE[cp['kind']],annotations=A)
    if cp.get('short_data'): c['note']='这次拿到的行情比平时少几天，价位可能略有出入'
    return c
