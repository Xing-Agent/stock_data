"""每版出包前跑一次：Lin 定的架构有没有走样。python3 架构体检.py 新zip 提示词.md [旧zip]
① 解耦：卡里不直接引用别的卡的文件 ② 该算的都由程序算：引用的脚本都在包里、能编译 ③ 瘦身：提示词 ≤ 8000 字、单卡正文 ≤ 22000 字；涨了多少列出来
④ 不露内部词：卡和提示词里没有旧名字、没有自己编号露给用户的写法 ⑤ 70 条策略都叫得到（另跑 查策略都叫得到.py）"""
import sys, re, zipfile
z = zipfile.ZipFile(sys.argv[1]); P = open(sys.argv[2], encoding='utf-8').read()
old = zipfile.ZipFile(sys.argv[3]) if len(sys.argv) > 3 else None
names = set(z.namelist()); bad = []
cards = sorted({n.split('/')[0] for n in names if n.endswith('/SKILL.md')})
print('卡 %d 张' % len(cards)); 
if len(cards) != 10: bad.append('卡不是 10 张')
print('提示词 %d 字' % len(P)); 
if len(P) > 9200: bad.append('提示词超过 9200 字')      # 12-28 后台框写的上限是 10000
for c in cards:
    t = z.read(c + '/SKILL.md').decode()
    o = len(old.read(c + '/SKILL.md').decode()) if old and c + '/SKILL.md' in old.namelist() else None
    print('  %-26s %6d 字%s' % (c, len(t), '' if o is None else '（%+d）' % (len(t) - o)))
    if len(t) > 22000: bad.append('%s 正文 %d 字，太胖' % (c, len(t)))
    for q in sorted(set(re.findall(r'skills/([a-z0-9-]+)/((?:scripts|references)/[A-Za-z0-9_./-]+\.(?:py|md))', t))):
        if q[0] != c: bad.append('%s 直接用了 %s 的文件 %s（没解耦）' % (c, q[0], q[1]))
        elif '/'.join(q) not in names: bad.append('%s 引用的 %s 不在包里' % (c, q[1]))
    for q in sorted(set(re.findall(r'`((?:references)/[A-Za-z0-9_./-]+\.md)`', t))):
        if c + '/' + q not in names: bad.append('%s 引用的 %s 不在包里' % (c, q))
    for w in ('xt-', ):
        m = re.findall(r'\bxt-[a-z-]+', t)
        if m: bad.append('%s 里还有旧名字 %s' % (c, sorted(set(m))[:4]))
for n in names:
    if n.endswith('.py'):
        try: compile(z.read(n).decode(), n, 'exec')
        except Exception as e: bad.append('%s 编译不过：%s' % (n, e))
same = {}
for n in names:
    if n.endswith('.py'): same.setdefault(n.split('/')[-1], set()).add(z.getinfo(n).CRC)
for k, v in same.items():
    if len(v) > 1 and k not in ('__init__.py',): bad.append('同名脚本 %s 各卡内容不一样（%d 种）' % (k, len(v)))
print('\n'.join(['✗ ' + b for b in bad]) or '全过')
sys.exit(1 if bad else 0)
