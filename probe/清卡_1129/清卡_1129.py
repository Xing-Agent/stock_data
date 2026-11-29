# -*- coding: utf-8 -*-
"""把 skills_v2/*/SKILL.md 里给人看的修改记录和内部出处清出去（用户在产品里能看到卡的正文）。
做三件事：① 版本流水行整行挪到 手册/卡改动记录_1129/<卡>.md；② 括号里的出处（谁哪天定的、哪份文档、哪次走查）删掉；
③ 行内的版本号前缀、文档号、人名去掉。规矩的文字不动。只动 SKILL.md，不动 references/。
用法：python3 清卡_1129.py [--写]   不带 --写 只报数。"""
import io, glob, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
写 = "--写" in sys.argv
记录目录 = os.path.join(ROOT, "手册", "卡改动记录_1129")
内部词 = r"Lin|策略组|跑批|主 ?chat|主路|运营|[A-D] 组|考试|走查|实测|《\d|写规则 chat|改动单|问 ?Gemini|拍板|测试网|下一个包|留出池|独立复核|数据组|技术 20\d\d|审核结论"
流水 = re.compile(r"^> \*\*v0\.\d+[^*]*?（20\d\d-\d\d-\d\d[^）]*）[^*]*\*\*")   # 只认「> **v0.xx（日期）…**」这一种纯流水
def 清一行(l):
    o = l
    # 括号出处：反复剥最里层、含内部词或纯日期版本的括号
    for _ in range(4):
        l2 = re.sub(r"（(?:(?!（|）).)*?(?:%s)(?:(?!（|）).)*?）" % 内部词, lambda m: 留优先级(m.group(0)), l)
        l2 = re.sub(r"\((?:(?!\(|\)).)*?(?:%s)(?:(?!\(|\)).)*?\)" % 内部词, "", l2)
        if l2 == l: break
        l = l2
    l = re.sub(r"（(?:v0\.\d+|V2\.\d+(?:\.\d+)?)[^（）]{0,40}）", "", l)
    l = re.sub(r"（20\d\d-\d\d-\d\d[^（）]{0,30}）", "", l)
    # 行内版本前缀
    l = re.sub(r"\*\*(?:V2\.\d+(?:\.\d+)?|v0\.\d+)\s*[·:：]\s*", "**", l)
    l = re.sub(r"(?:V2\.\d+(?:\.\d+)?|v0\.\d+)\s*(?:改|起|加|版)?[：:·]\s*", "", l)
    l = re.sub(r"V2\.\d+(?:\.\d+)?[a-z]?\s*(?:[·:：]\s*)?", "", l)
    l = re.sub(r"\*\*[^*]{0,12}这条是 ?Lin[^*]*\*\*", "", l)
    l = re.sub(r"[（(]?★* ?Lin(?: 20\d\d-\d\d-\d\d)?(?: \d\d:\d\d)? ?(?:原话|补充|拍板|定)[)）]?[:：]?", "", l)
    l = re.sub(r"(?:照|见|按)?《\d+[^》]*》(?:第?[一二三四五六七八九十\d]+[节条])?[，、]?", "", l)
    l = l.replace("待策略组确认", "口径待确认").replace("策略组", "我们")
    l = re.sub(r"Lin\s*(?:20\d\d-)?\d\d-\d\d(?:\s*\d\d:\d\d)?\s*(?:定|同意|拍板|确认)[^，。；）]*[，；]?", "", l)
    l = re.sub(r"(?<=\S)[ \t]+([，。；）])", r"\1", l); l = re.sub(r"（\s*）|\(\s*\)", "", l)
    l = re.sub(r"—— ★* ?[A-D] 组 \d{4} 实测：", "—— ", l)
    l = re.sub(r"(?:起因：)?运营 \d{4} 实测，", "", l)
    return l
def 留优先级(s):
    m = re.search(r"压过本卡[^）]*", s)
    return "（这一条" + m.group(0) + "）" if m else ""
总 = {"卡": 0, "挪走行": 0, "改动行": 0}; 残 = []
for p in sorted(glob.glob(os.path.join(ROOT, "skills_v2", "*", "SKILL.md"))):
    名 = os.path.basename(os.path.dirname(p)); s = io.open(p, encoding="utf-8").read(); L = s.split("\n")
    out = []; 挪 = []; 改 = 0; 在头 = 0
    for i, l in enumerate(L):
        if l.strip() == "---": 在头 += 1; out.append(l); continue
        if 在头 < 2: out.append(l); continue            # frontmatter 不动
        if 流水.match(l): 挪.append(l); continue
        n = 清一行(l)
        if n != l: 改 += 1
        out.append(n)
    t = re.sub(r"\n{3,}", "\n\n", "\n".join(out))
    for m in re.finditer(r"Lin\b|跑批|主 ?chat|《\d+|运营 \d|[A-D] 组 \d", t): 残.append((名, t[max(0, m.start()-25):m.end()+25].replace("\n", " ")))
    总["卡"] += 1; 总["挪走行"] += len(挪); 总["改动行"] += 改
    if 写:
        if 挪:
            os.makedirs(记录目录, exist_ok=True)
            io.open(os.path.join(记录目录, 名 + ".md"), "w", encoding="utf-8").write("# %s · 卡里原来的修改流水（2026-11-29 从 SKILL.md 挪出来，原样）\n\n" % 名 + "\n\n".join(挪) + "\n")
        io.open(p, "w", encoding="utf-8").write(t)
    print("%-48s 挪 %3d 行 · 改 %3d 行 · %d → %d 字" % (名, len(挪), 改, len(s), len(t)))
print(总, "残留", len(残))
for r in 残[:60]: print("  残:", r)
