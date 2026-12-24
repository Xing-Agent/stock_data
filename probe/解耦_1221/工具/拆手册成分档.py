# 把《787》《789》（可直接给用户看的对外版：七步、三种做法、两段成绩）按条拆开，放进策略回测卡 references/steps/<编号>.md；再接上《786》《788》12-15 的补测。
import re,glob,os,shutil
R='/home/claude/stock_data/手册/'; O='/home/claude/stock_data/probe/卡瘦身_1218/xt-strategy-catalog/references/steps'
g=lambda x:open(glob.glob(R+x)[0],encoding='utf-8').read()
def secs(t): return {m[1].strip():m[2].strip().rstrip('-').strip() for m in re.finditer(r'^### (.+?)\n(.*?)(?=^### |^## |\Z)',t,re.S|re.M)}
A=secs(g('787-手册-1*')); B=secs(g('789-手册-1*')); I=g('786-手册-1*')+'\n'+g('788-手册-1*')
add={}
for m in re.finditer(r'^### ((?:技|基|融)-\d+)[^\n]*\n(.*?)(?=^### |^## |\Z)',I,re.S|re.M):
    k=re.search(r'12-15 并入这一轮补测（《1047》）：\*\*(.*)',m[2])
    if k and m[1] not in add: add[m[1]]=re.sub(r'\s*两段：2005–2014（十年.*$','',k[1]).strip()
tech=list(A); ids={n:'技-%d'%(i+1) for i,n in enumerate(tech)}
key={'格雷厄姆':'基-1','施洛斯':'基-2','F 分数':'基-3','神奇公式':'基-4','德雷曼':'基-5','收购者':'基-6','早期巴菲特':'基-7','茨威格':'基-8','回购筛选':'基-12','特里':'基-16','价值 + 动量':'基-20','回调类':'融-1','突破类':'融-2','大波段':'融-3'}
for n in B: ids[n]=next(v for k,v in key.items() if n.startswith(k))
shutil.rmtree(O,ignore_errors=True); os.makedirs(O); bad=[]
for n,t in {**A,**B}.items():
    i=ids[n]; t='\n'.join(l for l in t.split('\n') if '黄灯' not in l and '2009–2025' not in l)
    t=t.replace('**拿过去的数据试过的成绩**','**拿过去的数据试过的成绩（只到 2021 年）**')
    s='# %s\n\n%s\n'%(n,t)
    if i in add: 
        a=re.sub(r'《\d+[^》]*》|`[^`]*`','',add[i]); a=re.sub(r'要不要改由主-策略定。|没改，','',a)
        s+='\n**后来又补测了（和上面不一样时，以这一段为准）：** '+a+'\n'
    if re.search(r'(?<!\d)202[2-5](?!\d)',s): bad.append((i,re.findall(r'.{15}202[2-5].{15}',s)[:2]))
    open(f'{O}/{i}.md','w',encoding='utf-8').write(s)
open(O+'/默认做法.md','w',encoding='utf-8').write('''# 我们自己最常用的一套（拿过去的数据试过，2005～2014、2015～2021 两段都管用）

1. **只做最近半年涨得最好的那两成股票。**
2. **突破以后不追，等它跌回来再买。** 前面涨得猛，就早一点等；涨得一般，就等深一点；跌回去超过六成（0.618）就不等了。
3. **赚到 1.5 倍风险先卖一半，** 剩下的把止损挪到买入价；最多拿 120 个交易日。

每笔最多亏本金的 1%（用户说了自己的数就按他的算；短线计划里默认更小，每笔 0.5%）。中间最深亏过四成多。**用户问每年赚多少：说「还在用更严的成交办法重新核，先不报数」。**
''')
print(len(os.listdir(O)),'份；带补测',sum(v in add for v in ids.values()),'；出现封存年份',bad)
