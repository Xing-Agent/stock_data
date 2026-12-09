import re,glob,collections
D='手册/参考-Lin交易系统/'
files={'v1':glob.glob(D+'Gemini-v1-全文-*.md')[0],'v2':glob.glob(D+'Gemini-v2-全文-*.md')[0],'v3':glob.glob(D+'Gemini-v3-全文-*.md')[0]}
cats={
 '读现价/最新价':r'现价|现报|最新价',
 '读收线倒计时':r'收线还有|距本根|距离本根|收线只剩|距离收线',
 '读时间戳/时区':r'美东|美西|北京时间|\d{1,2}:\d{2}（',
 '认品种和周期':r'1H|4H|15m|15分钟|日线|周线|月线|1小时|4小时',
 '布林带读数':r'布林|MB:|UB:|LB:|上轨|下轨|中轨',
 '斐波那契各档':r'Fib|斐波|0\.382|0\.618|0\.236|0\.786',
 '均线读数(MA/EMA)':r'EMA|MA\d|均线',
 'KDJ/RSI/MACD读数':r'KDJ|RSI|MACD|K: ?\d',
 '成交量/放量缩量':r'放量|缩量|成交量|量能',
 '图上指标标签(云带/趋势标签/背离标签)':r'云带|“向下趋势”|“向上趋势”|“背离”|标签',
 '图上支撑阻力线(Support/Resistance)':r'Support|Resist|阻力线|支撑线',
 '前高前低/平台/颈线':r'颈线|前高|前低|平台',
 '趋势线/通道':r'趋势线|通道',
 '形态名':r'双顶|双底|头肩|楔形|三角|旗形|杯柄|SFP|扫损|弹簧|Spring|吞没|十字星|上影线|下影线',
 '大小周期叠看':r'大周期|小周期|多周期|共振',
 '多张图对比':r'图 ?1|图 ?2|两张图|这两张',
 '读用户自己画的线/标注':r'你画的|你标的|你图上|图上那条|你自己画',
 '看不清/估的提示':r'看不清|看不太清|模糊|估计在|大约在',
}
tot=collections.Counter(); n_img=0; ex={}
for k,f in files.items():
    s=open(f,encoding='utf-8').read()
    parts=re.split(r'^######## 第(\d+)轮 · (Lin（图(\d+)张）|Gemini)\s*$',s,flags=re.M)
    # parts: pre, num, who, img, text, ...
    i=1; img_of={}
    while i<len(parts):
        num,who,img,txt=parts[i],parts[i+1],parts[i+2],parts[i+3]; i+=4
        if who.startswith('Lin'): img_of[num]=int(img or 0)
        elif img_of.get(num,0)>0:
            n_img+=1
            for c,p in cats.items():
                m=re.search(p,txt)
                if m:
                    tot[c]+=1
                    if c not in ex or len(ex[c])<1: ex.setdefault(c,[]).append(f"{k}第{num}轮：…{txt[max(0,m.start()-30):m.end()+40]}…")
print('带图的轮数',n_img)
for c,v in tot.most_common(): print(f"{c}\t{v}\t{v/n_img:.0%}\t{ex[c][0][:110]}")
