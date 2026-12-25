# 策略库每一条，都要能从「他怎么说 → 我们用哪套做法」那张表里走得到；走不到就报错。
import re,os,sys
D='probe/解耦_1221/skills/xing-backtesting/references'
ids={re.sub(r'_.*','',f[:-3]) for f in os.listdir(D+'/entries')}
m=set(re.findall(r'[基技状模套配融]-\d+',open(D+'/say_to_method.md',encoding='utf-8').read()))
import os as _o   # V0.30.29 起目录文件不进包，改查每条策略的正文在不在
ix={m.group(0) for d_ in ('entries','steps') for x in _o.listdir(D+'/'+d_) for m in [re.match(r'[基技状模套配融]-\d+',x)] if m}
print('策略库',len(ids),'条；对照表走得到',len(ids&m),'；目录走得到',len(ids&ix))
print('对照表漏的',sorted(ids-m),'目录漏的',sorted(ids-ix),'写错编号的',sorted(m-ids)); sys.exit(bool((ids-m)|(ids-ix)|(m-ids)))
