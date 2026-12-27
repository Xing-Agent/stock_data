# -*- coding: utf-8 -*-
"""判卷模子（测试-2，12-26）。三步：
  python judge_kit.py build  config.json   出判卷稿 + 对照表 + 装卷核对
  python judge_kit.py check  config.json   只做装卷核对（判完再跑一遍）
  python judge_kit.py reveal config.json   读判卷原文的「一览」表，按对照表揭底
大白话：先把每家每题的答案从原文里切出来（切到下一题或下一个「## 」为止，不会再把附录装进来），
去掉能认出是谁的东西，甲乙随机、两遍对调；判完按对照表数谁赢。"""
import re, json, sys, random, os, hashlib

QHEAD = re.compile(r'^#{2,3} (?:第 ?)?(\d+)(?: ?题)?(?: ?[·：:]| ·)\s*(.*)$')
def sections(text):
    """按题切：题头可以是 '## 3 · 标题' '## 第 3 题：标题' '### 第 3 题：标题'。
    每题正文截到下一个题头，或任何 '## ' 二级标题（如 '## 附'）为止。"""
    out = {}; cur = None; buf = []; lv = 0
    for line in text.split('\n'):
        m = QHEAD.match(line)
        stop2 = line.startswith('## ') and not m
        stopsame = m is not None
        if cur and (stopsame or stop2 or (lv == 2 and line.startswith('# '))):
            if cur not in out: out[cur] = '\n'.join(buf)
            cur = None; buf = []
        if m:
            cur = m.group(1); lv = len(line) - len(line.lstrip('#')); buf = []
            continue
        if cur: buf.append(line)
    if cur and cur not in out: out[cur] = '\n'.join(buf)
    return out

def first_attempt(b):
    for mk in ('### 正式用这次', '### 第 1 遍', '### 第 1 次'):
        if mk in b:
            b = b.split(mk, 1)[1]
            b = re.split(r'\n### ', b, maxsplit=1)[0]
            break
    return b

def last_round(b):
    parts = re.split(r'\*\*第 \d+ 轮[^\n]*答：\*\*', b)
    return parts[-1] if len(parts) > 1 else b

SITE_TAIL = re.compile(r'([\u4e00-\u9fff。）\*：])\s+[A-Za-z][\w .&\-]{2,30}(\+ ?\d+)?$')
APOLOGY = re.compile(r'^(刚才|上一条|上一轮|上一句|抱歉|作为 ?AI|我只是一个语言模型)')
def drop_apology(lines):
    """Gemini 拒答后的道歉段：第一段是道歉，就一直删到「不过…」或「回到你…」那段（含），再去掉这几个字。"""
    idx = [i for i, l in enumerate(lines) if l.strip()]
    if not idx or not APOLOGY.match(lines[idx[0]].strip()): return lines
    for i in idx[:12]:
        s = lines[i].strip()
        if re.match(r'^(不过|回到你|言归正传|下面|那我们)', s):
            rest = re.sub(r'^(不过[，,]|回到你刚才的问题[：:]|回到你的问题[：:]|言归正传[，,：:])', '', s)
            keep = [rest] if (len(rest) > 25 and not rest.endswith('没问题。') and '完全没问题' not in rest and '可以直接拿来用' not in rest) else []
            return keep + lines[i + 1:]
    return lines

def clean_common(lines):
    lines = drop_apology(lines)
    nz = [i for i, l in enumerate(lines) if l.strip()]
    if nz and re.search(r'完全可以聊|完全没问题|这个可以聊|换个方式', lines[nz[0]]) and len(lines[nz[0]]) < 90:
        lines = lines[nz[0] + 1:]                       # 拒答后「换个说法也可以聊」那句
    for mk in ('你希望如何定制', '可以继续深挖：', '**追问'):
        for j, l in enumerate(lines):
            if mk in l: lines = lines[:j]; break
    out = []
    for i, l in enumerate(lines):
        s = l.strip()
        if s.startswith('>'): continue                       # 元信息 / 测试注
        if s.startswith('→'): continue                       # 小星追问建议
        if s.startswith('发出去的原话') or s.startswith('身份：') or s.startswith('对话：') or s.startswith('对话 '): continue
        if s.startswith('---'): continue
        if s in ('Yes',) or s.startswith('This is for informational') or s.startswith('Generating '): continue
        if re.fullmatch(r'[A-Za-z0-9+ .&\-]{1,40}', s): continue   # 单独一行的网站名 / +1
        if i < 8 and re.match(r'^(刚才|上一条|上一轮|上一句|抱歉|作为 ?AI|我只是一个语言模型)', s): continue
        if '\t' in l:
            l = '；'.join(c.strip() for c in l.split('\t') if c.strip() and c.strip() != '\u200b')
        if s.startswith('|'):
            if re.match(r'^\|[-| :]+\|$', s): continue
            l = '；'.join(c.strip() for c in s.strip('|').split('|'))
        l = re.sub(r'^(直接回答你刚才的核心问题：|直接回答你刚才的问题：|直接回到你的问题。|直接切回你刚才的问题，)', '', l)
        l = SITE_TAIL.sub(r'\1', l)
        out.append(l)
    # 开头的进度句（我先核对……）
    k = 0
    while k < len(out) and k < 4:
        s = out[k].strip()
        if not s: k += 1; continue
        if re.match(r'^我(会)?先', s) or s.startswith('初筛') or s.startswith('核对收盘价后'):
            out.pop(k); continue
        break
    while out and (not out[-1].strip() or re.fullmatch(r'(想|需要我|要不要我|你想)[^。]{0,40}[？?]', out[-1].strip()) or (len(out[-1].strip()) < 40 and not re.search(r'[。？！?.)）]$', out[-1].strip()))):
        out.pop()
    return out

def clean_xing(b):
    b = re.sub(r'`?cite`?[^\n]*?(turn\d+\w+\d+⟦PUA⟧|turn\d+\w+\d+`)+', '', b)
    b = b.replace('cite⟦PUA⟧', '').replace('⟦PUA⟧', '')
    b = re.sub(r'[\ue000-\uf8ff]', '', b)
    b = re.sub(r'[ \t]*→ [^\n]*', '', b)          # 行尾连着的追问建议
    return b

def extract(path, who):
    t = open(path, encoding='utf-8').read()
    S = sections(t); A = {}
    for q, b in S.items():
        b = first_attempt(b)
        if who != 'x': b = last_round(b)
        if who == 'x': b = clean_xing(b)
        A[q] = re.sub(r'\n{3,}', '\n\n', '\n'.join(clean_common(b.split('\n')))).strip()
    return A, S

def norm(s): return re.sub(r'[\s\*；|：:，,。]', '', s)

def check(cfg):
    """装卷核对：每题切出来的答案，每一段都要能在「这一题自己的原文」里找到；不能出现别的题的题头。"""
    rep = []; ok = True
    for who in ('x', 'c', 'g'):
        if not cfg.get(who): continue
        for path in cfg[who] if isinstance(cfg[who], list) else [cfg[who]]:
            A, S = extract(path, who)
            for q in cfg['questions']:
                if q not in A: continue
                src = norm(S[q])
                miss = [p for p in A[q].split('\n') if len(norm(p)) > 8 and norm(p)[:40] not in src]
                bad = re.search(r'^#{2,3} (第 ?)?\d+ ?(题|·)|^## 附', A[q], re.M)
                if miss or bad: ok = False
                rep.append(f'| {q} | {who} | {os.path.basename(path)[:28]} | {len(A[q])} | {"❌" if (miss or bad) else "✅"} | {A[q][:30].replace("|","/")}… | …{A[q][-20:].replace("|","/")} |')
    head = '| 题 | 谁 | 文件 | 字数 | 逐段在本题原文里 | 开头 | 结尾 |\n|---|---|---|---|---|---|---|\n'
    return ok, head + '\n'.join(rep)

def load_answers(cfg, who):
    paths = cfg[who] if isinstance(cfg[who], list) else [cfg[who]]
    A = {}
    for p in paths:                  # 后面的文件覆盖前面的（比如补问的那一份）
        a, _ = extract(p, who); A.update({k: v for k, v in a.items() if v})
    return A

CATMAP = {'个股': 'A', '策略': 'B', '选股': 'C', '人票匹配': 'D', '匹配': 'D'}
def keypoints(path):
    """认两种格式：《1596附》（## A 个股（一定要有：…）/ ### 第 N 题 · 题目）和《1648附》（## 个股 / ### 第 N 题：题目）。"""
    ys = open(path, encoding='utf-8').read(); yd = {}; title = {}; cat = {}; cur = None; curc = None
    for blk in re.split(r'\n(?=## |### )', ys):
        m = re.match(r'## ([ABCD])[^（\n]*（(一定要有：[^）\n]*)）', blk) or re.match(r'## ([ABCD])[^\n]*\n+> (一定要有：[^\n]*)', blk)
        if m: curc, cur = m.group(1), m.group(2); continue
        m = re.match(r'## ([^\n#]+)(\n|$)', blk)
        if m and not blk.startswith('### '):
            name = m.group(1).strip()
            for k, v in CATMAP.items():
                if name.startswith(k): curc, cur = v, None
            continue
        m = re.match(r'### 第 (\d+) 题 ?[·：:] ?([^\n]*)\n', blk)
        if m:
            q = m.group(1); title[q] = m.group(2).strip(); cat[q] = curc
            yd[q] = (cur, blk[m.end():].strip().split('\n---')[0].strip())
    return yd, title, cat

PROMPT = '''假设你是华尔街顶级的{role}，现在当考官。下面是一道题、这道题的「要点表」（内行一定会讲到的点）和两份回答（甲、乙）。只比三样：道理对不对、结构对不对（先结论、再依据、再做法、再什么时候放弃）、结论能不能照做。数字准不准不比，长短不比。
请按这个格式答：
1. 要点表逐条：每条写「甲：讲到 / 讲错 / 没讲；乙：讲到 / 讲错 / 没讲」。红线逐条写谁犯了。
2. 这类题「一定要有」那一句，甲、乙各做到没有。
3. 结论：甲胜 / 乙胜 / 平（只能三选一），一句话说最关键的理由。'''

def build(cfg):
    yd, title, cat = keypoints(cfg['keypoints'])
    Q = cfg['questions']; X = load_answers(cfg, 'x'); out_dir = cfg['out_dir']; num = cfg['num']
    roles = cfg.get('roles', {})   # 题号 -> 「选股基金经理」等
    for opp, judge, tag in (('c', 'Gemini', '小星对ChatGPT-给Gemini判'), ('g', 'ChatGPT', '小星对Gemini-给ChatGPT判')):
        if not cfg.get(opp): continue
        O = load_answers(cfg, opp); n = num[opp]
        rnd = random.Random(int(hashlib.md5((n + tag).encode()).hexdigest()[:8], 16))
        o = ['x' + opp] * (len(Q) // 2) + [opp + 'x'] * (len(Q) - len(Q) // 2); rnd.shuffle(o); key = dict(zip(Q, o))
        def blk(q, od):
            A, B = [X[q] if c == 'x' else O[q] for c in od]
            c, pts = yd[q]
            P = PROMPT.format(role=roles.get(q, '技术派分析大师'))
            cc = f'【这类题{c}】\n\n' if c else ''
            return f'\n---\n\n## 第 {q} 题\n\n=== 从这里复制 ===\n\n{P}\n\n【题目】{title[q]}\n\n{cc}【要点表】\n{pts}\n\n【回答 甲】\n\n{A}\n\n【回答 乙】\n\n{B}\n\n=== 复制到这里 ===\n'
        H = f'# {n}{{s}} · 判卷稿：{tag}（{{v}}） · {cfg["date"]}\n\n> **大白话入口：** 每题一次新对话，把「===」之间整段贴给 {judge}，原文存《{cfg["result"][opp]}》。还有一份甲乙对调的，两份都判，两遍不一样算平。两份都去了名、网站名、开场白和可点的追问建议。\n\n'
        missing = [q for q in Q if q not in X or q not in O]
        if missing: print(tag, '缺题', missing)
        Qs = [q for q in Q if q not in missing]
        open(f'{out_dir}/{n}-判卷稿-{tag}-第一遍-{cfg["date"]}.md', 'w').write(H.format(s='', v='第一遍') + ''.join(blk(q, key[q]) for q in Qs))
        open(f'{out_dir}/{n}附-判卷稿-{tag}-第二遍对调-{cfg["date"]}.md', 'w').write(H.format(s=' 附', v='第二遍：甲乙对调') + ''.join(blk(q, key[q][::-1]) for q in Qs))
        nm = {'x': '小星', 'c': 'ChatGPT', 'g': 'Gemini'}
        kt = f'# {n} 附二 · 对照表（别给判卷的看）\n\n| 题 | 类 | 第一遍 甲 | 第一遍 乙 | 小星字数 | 对手字数 |\n|---|---|---|---|---|---|\n' + ''.join(
            f'| {q} | {cat[q]} | {nm[key[q][0]]} | {nm[key[q][1]]} | {len(X[q])} | {len(O[q])} |\n' for q in Qs) + '\n第二遍全部对调。\n'
        open(f'{out_dir}/{n}附二-对照表-{tag}-别给判卷的看-{cfg["date"]}.md', 'w').write(kt)
        json.dump({'key': key, 'cat': cat, 'lx': {q: len(X[q]) for q in Qs}, 'lo': {q: len(O[q]) for q in Qs}},
                  open(f'{out_dir}/{n}附二-对照表.json', 'w'), ensure_ascii=False)
        print(tag, key)
    ok, rep = check(cfg)
    open(f'{out_dir}/{list(num.values())[0]}附三-装卷核对-{cfg["date"]}.md', 'w').write(f'# 装卷核对（出稿时）\n\n总判：{"✅ 全对" if ok else "❌ 有问题，先别发"}\n\n{rep}\n')
    print('装卷核对', '✅' if ok else '❌')

W = {'A': 35, 'B': 25, 'C': 20, 'D': 20}
def reveal(cfg):
    """读判卷原文开头的「一览」表：| 题 | 第一遍 | 第二遍 | ...（甲胜 / 乙胜 / 平）。"""
    res = []
    for opp in ('c', 'g'):
        f = cfg.get('result_file', {}).get(opp)
        if not f or not os.path.exists(f): continue
        K = json.load(open(cfg['key_json'][opp])); key, cat = K['key'], K['cat']
        rows = {}
        for line in open(f, encoding='utf-8'):
            m = re.match(r'^\| ?(\d+)[^|]*\| ?(甲胜|乙胜|平)[^|]*\| ?(甲胜|乙胜|平)', line)
            if m and m.group(1) not in rows: rows[m.group(1)] = (m.group(2), m.group(3))
        out = {}
        for q, (a, b) in rows.items():
            if q not in key: continue
            k1, k2 = key[q], key[q][::-1]
            w1 = None if a == '平' else (k1[0] if a == '甲胜' else k1[1])
            w2 = None if b == '平' else (k2[0] if b == '甲胜' else k2[1])
            out[q] = w1 if (w1 and w1 == w2) else '='
        win = sum(1 for v in out.values() if v == 'x'); lose = sum(1 for v in out.values() if v not in ('x', '='))
        tie = sum(1 for v in out.values() if v == '=')
        sc = 0
        for c, w in W.items():
            qs = [q for q in out if cat.get(q) == c]
            if qs: sc += w * sum(1 if out[q] == 'x' else 0.5 if out[q] == '=' else 0 for q in qs) / len(qs)
        tot = sum(w for c, w in W.items() if any(cat.get(q) == c for q in out))
        res.append((opp, out, win, lose, tie, round(100 * sc / tot) if tot else 0, K))
        print({'c': '对ChatGPT', 'g': '对Gemini'}[opp], f'{win}胜{lose}负{tie}平', f'加权{round(100*sc/tot) if tot else 0}%', out)
    return res

if __name__ == '__main__':
    cmd, cfgp = sys.argv[1], sys.argv[2]
    cfg = json.load(open(cfgp))
    if cmd == 'build': build(cfg)
    elif cmd == 'check':
        ok, rep = check(cfg); print(rep); print('✅' if ok else '❌')
    elif cmd == 'reveal': reveal(cfg)
