"""股票卡 / 策略卡样例图。属性数值是示意，只看样子。"""
import sys
CSS = '''
*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;background:#0e1116;font-family:"Noto Sans CJK SC",sans-serif;color:#e8eaed;padding:36px}
.card{background:linear-gradient(180deg,#171c24,#12161d);border:1px solid #2a3240;border-radius:28px;padding:40px 44px 36px}
.tag{display:inline-block;font-size:22px;color:#f0b35a;border:1px solid #6b5326;border-radius:8px;padding:2px 12px;margin-bottom:18px}
.head{display:flex;align-items:center;gap:26px;padding-bottom:28px;border-bottom:1px solid #2a3240}
.mono{width:132px;height:132px;border-radius:26px;background:linear-gradient(135deg,#2b6cb0,#2c9c8f);display:flex;align-items:center;justify-content:center;font-size:40px;font-weight:900;letter-spacing:1px}
.mono.s{background:linear-gradient(135deg,#8a5cc7,#c7567a);font-size:34px;text-align:center;line-height:1.15}
.name{font-size:50px;font-weight:900}.sub{font-size:26px;color:#9aa4b2;margin-top:6px}
.px{margin-left:auto;text-align:right}.px b{font-size:44px}.px div{font-size:22px;color:#9aa4b2;margin-top:4px}
h3{font-size:30px;font-weight:900;margin:30px 0 6px;display:flex;align-items:baseline;gap:14px}
h3 span{font-size:21px;font-weight:400;color:#7f8a99}
.legend{font-size:20px;color:#7f8a99;margin-bottom:8px}
.legend i{display:inline-block;vertical-align:middle;margin:0 6px 0 16px}
.row{display:grid;grid-template-columns:150px 80px 1fr;align-items:center;gap:16px;padding:11px 0}
.row .k{font-size:28px;font-weight:700}.row .v{font-size:32px;font-weight:900;text-align:right}
.bar{position:relative;height:24px;background:#222a36;border-radius:12px}
.fill{position:absolute;left:0;top:0;bottom:0;border-radius:12px}
.rng{position:absolute;top:-6px;height:36px;border-left:3px solid #cfd6df;border-right:3px solid #cfd6df;border-radius:3px;opacity:.55}
.peer{position:absolute;top:-9px;width:0;height:0;border-left:9px solid transparent;border-right:9px solid transparent;border-top:13px solid #f0b35a;transform:translateX(-9px)}
.seg{display:flex;gap:8px}.seg span{flex:1;text-align:center;font-size:24px;padding:6px 0;border-radius:10px;background:#222a36;color:#6f7a89}.seg span.on{color:#fff;font-weight:900}.seg span.dn{background:linear-gradient(90deg,#9b2c2c,#e86a6a)}
.note{grid-column:3;font-size:22px;color:#9aa4b2;margin-top:-4px}
.c1{background:linear-gradient(90deg,#2c9c8f,#4fd1c5)}.c2{background:linear-gradient(90deg,#2b6cb0,#63b3ed)}.c3{background:linear-gradient(90deg,#b7791f,#f6ad55)}.c4{background:linear-gradient(90deg,#9b2c2c,#fc8181)}
.line{font-size:27px;padding:9px 0 9px 34px;position:relative;line-height:1.45}
.line:before{content:"";position:absolute;left:6px;top:22px;width:12px;height:12px;border-radius:3px;background:#f0b35a;transform:rotate(45deg)}
.line em{font-style:normal;color:#f6ad55;font-weight:700}
.play{display:grid;grid-template-columns:1fr auto;gap:8px 16px;align-items:center;padding:14px 0;border-top:1px dashed #2a3240}
.play:first-of-type{border-top:0}
.play .t{font-size:28px;font-weight:700}.play .d{font-size:23px;color:#9aa4b2;grid-column:1/3}
.chip{font-size:22px;font-weight:700;border-radius:999px;padding:4px 16px}
.ok{background:#16382f;color:#5fe3b5}.wait{background:#3a2f14;color:#f6c667}.no{background:#3a1c1c;color:#fc9a9a}
.src{font-size:20px;color:#7f8a99;border:1px solid #39424f;border-radius:6px;padding:0 8px;margin-left:10px;font-weight:400}
.src.y{color:#5fe3b5;border-color:#1f5a48}
.foot{margin-top:26px;padding-top:20px;border-top:1px solid #2a3240;font-size:21px;color:#7f8a99;line-height:1.6}
.foot b{color:#cfd6df}
'''
def bar(k, v, cls, note, rng=None, peer=None):
    extra = ''
    if rng: extra += f'<div class="rng" style="left:{rng[0]}%;width:{rng[1]-rng[0]}%"></div>'
    if peer is not None: extra += f'<div class="peer" style="left:{peer}%"></div>'
    return f'<div class="row"><div class="k">{k}</div><div class="v">{v}</div><div class="bar"><div class="fill {cls}" style="width:{v}%"></div>{extra}</div><div class="note">{note}</div></div>'
LEG = '<div class="legend">数值 = 在全部股票里排第几（0~100）<i style="width:26px;height:20px;border-left:3px solid #cfd6df;border-right:3px solid #cfd6df;opacity:.55"></i>它自己三年里的最低到最高<i style="border-left:8px solid transparent;border-right:8px solid transparent;border-top:12px solid #f0b35a"></i>同行业中位数</div>'
stock = f'''<div class="card"><div class="tag">样例 · 属性数值是示意，只看样子</div>
<div class="head"><div class="mono">NVDA</div><div><div class="name">英伟达</div><div class="sub">NVDA · 半导体 · 大票</div></div>
<div class="px"><b>$151.72</b><div>数据到 2026-12-02 收盘</div></div></div>
<h3>公司怎么样 <span>基本面 · 一个季度变一次</span></h3>{LEG}
{bar('盈利',96,'c1','净利率 55%，一百块收入赚 55 块 · 比 96% 的公司强',(60,98),62)}
{bar('增长',93,'c1','最近 12 个月营收同比 +60% 左右',(35,99),48)}
{bar('现金',95,'c2','赚到的利润基本都变成了真金白银（自由现金流）',(55,97),58)}
{bar('稳健',88,'c2','负债少，手里的现金比债多',(70,92),60)}
<h3>股价怎么走 <span>技术面 · 每天在变</span></h3>
<div class="row"><div class="k">趋势</div><div class="v"></div><div class="seg"><span class="on dn">下跌</span><span>震荡</span><span>上涨</span></div><div class="note">收盘在 20 日线、50 日线下方，20 日线在往下走 · 现在全部股票里 27% 在下跌、35% 震荡、38% 在上涨 · 半导体同行多数在震荡</div></div>
{bar('强弱',62,'c1','这半年比 62% 的票强 · 自己三年里最高到过 97',(18,97),55)}
{bar('波动',78,'c3','平时一天晃 3.4%，比多数票大',(55,90),60)}
{bar('成交',99,'c1','最好买卖的那一档；最近量比平时小',None,70)}
<h3>现在在高位还是低位 <span>和它自己的过去比 · 条越满越靠近自己的最高</span></h3>
{bar('价格',41,'c2','一年里的中段 · 离一年高点 18%',(0,100),None)}
{bar('估值',58,'c3','和它自己过去五年比，中间偏高',(0,100),None)}
<h3>特性 <span>它自己特别的地方</span></h3>
<div class="line">财报第二天平均晃 <em>7%</em>，方向一半一半</div>
<div class="line">历史上有过 <em>3 个大顶</em>，之后都跌了一半以上；最深一次跌了 85%</div>
<div class="line">跟着半导体板块走：板块（SMH）转弱时，它很少独自走强</div>
<h3>适合的打法 <span>条件满不满足，直接显示</span></h3>
<div class="play"><div class="t">突破后等回踩做多<span class="src y">试过</span></div><div class="chip no">现在不适用</div><div class="d">它要求日线在上涨。现在是下跌，等重新站上 20 日线、50 日线再看。</div></div>
<div class="play"><div class="t">只做最强的前 20%<span class="src y">试过</span></div><div class="chip wait">还差一条</div><div class="d">强弱要到 80 以上，现在 62。</div></div>
<div class="play"><div class="t">财报前 3 个交易日不开新单<span class="src">经验</span></div><div class="chip ok">条件满足</div><div class="d">离下次财报还有 50 多个交易日，不受影响。</div></div>
<div class="play"><div class="t">个股不做空，要空用板块 ETF<span class="src">经验</span></div><div class="chip ok">一直适用</div><div class="d">想做空这一类，用 SOXX 或 SMH 出计划。</div></div>
<div class="foot"><b>这张卡没有总分。</b>每条属性各说各的，买不买由你自己判断。<br>每个数都能点开：怎么算的、数据到哪一天。<b>「试过」</b>= 我们拿过去的数据试过并站得住；<b>「经验」</b>= 行内常见做法，没有统计。</div></div>'''
strat = f'''<div class="card"><div class="tag">样例 · 策略卡（每条下面的文字是实际试出来的；条的长短是示意）</div>
<div class="head"><div class="mono s">等<br>回踩</div><div><div class="name">突破后等回踩</div><div class="sub">做多 · 波段 · 一笔平均拿 20 天</div></div>
<div class="px"><b>试过</b><div>2005–2021 · 两段 · 含退市的票</div></div></div>
<h3>底子 <span>这条策略长期的样子</span></h3>
{bar('赢面',48,'c2','十笔里赚不到五笔')}
{bar('赚亏比',58,'c1','利润因子 1.17：总共赚的是总共亏的 1.17 倍')}
{bar('回撤',85,'c4','最深亏过 −47%（2008 年那段）；大涨那几年最深 −33%')}
{bar('出手',70,'c3','十只票的账户一年做 110 笔左右')}
<h3>状态 <span>现在的行情适不适合它</span></h3>
<div class="play"><div class="t">大盘在上涨时用</div><div class="chip wait">现在：大盘震荡</div><div class="d">它在大熊市里亏得深。2005–2014（含 2008 年）每年赚 6% 左右，2015–2021（大涨）每年赚 13% 左右。</div></div>
<h3>特性 <span>它的脾气</span></h3>
<div class="line">赢面不到一半，靠的是<em>赚的那几笔比亏的大</em></div>
<div class="line">连亏好几笔是常事，要扛得住</div>
<div class="line">加上「只做最强的前 20%」，两段都更好（每年 17%、13% 左右）</div>
<div class="line">小一点的票上赚得多，但小票买卖的磨损也大</div>
<h3>怎么做 <span>规矩是定死的</span></h3>
<div class="line">突破箱体以后不追，挂单等它回踩</div>
<div class="line">涨到 <em>1.5 倍风险</em>先平一半，剩下的止损挪到成本</div>
<div class="line">最多拿 120 个交易日</div>
<h3>现在哪些票满足它的条件 <span>点开就是一排股票卡</span></h3>
<div class="play"><div class="t">等待区已经到了</div><div class="chip ok">3 只</div><div class="d"></div></div>
<div class="play"><div class="t">突破了，还在等回踩</div><div class="chip wait">11 只</div><div class="d">（这两行的只数是示意）</div></div>
<div class="foot"><b>成绩怎么读：</b>这是拿 2005–2021 年的数据试的，不代表以后。只有两段时间；大涨那几年的成绩会偏好看。<br>每个数都能点开：怎么算的、哪一段时间、多少笔。</div></div>'''
for name, body in (("stock", stock), ("strategy", strat)):
    open(f"{name}.html", "w", encoding="utf-8").write(f'<!doctype html><meta charset="utf-8"><style>{CSS}</style><body>{body}</body>')
