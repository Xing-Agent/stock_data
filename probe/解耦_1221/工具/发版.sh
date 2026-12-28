#!/bin/bash
# 出包 + 检查 + 放进发布夹 + 提交推送。用法：bash 发版.sh V0.30.N "这版改了什么"   （任务板另外写）
set -e
V=$1; M=$2; cd "$(git rev-parse --show-toplevel)"; T=probe/解耦_1221/工具; P=probe/解耦_1221/默认助手补充提示词_v1.md; W=$(mktemp -d)
head -3 $P | grep -q "$V" || { echo "提示词第一行版本号不是 $V"; exit 1; }
python3 -c "import sys;n=len(open('$P',encoding='utf-8').read().strip());print('提示词字数',n);sys.exit(n>9200)"
bash $T/出包.sh $V; Z=probe/解耦_1221/XING_Skills_$V.zip
python3 $T/架构体检.py $Z $P > $W/a || true; tail -1 $W/a; if grep -q ✗ $W/a; then grep ✗ $W/a; exit 1; fi
timeout 118 python3 $T/自相矛盾体检.py 15 > $W/z || { grep ❌ $W/z; exit 1; }; tail -1 $W/z
python3 -I $T/各种调法都能转文字.py probe/解耦_1221/skills | tail -1
[ -f $T/新旧对照.py ] && timeout 170 python3 $T/新旧对照.py | tail -12
F=probe/解耦_1221/发布/$V; mkdir -p $F; (cd probe/解耦_1221/导入包 && zip -qr "$W/c.zip" *.zip)
cp $Z $F/; cp "$W/c.zip" "$F/运营用-10张单卡-$V.zip"; cp $P "$F/附加提示词 $V.md"
git add -A 手册 probe; git add -f $F; git commit -qm "$V：$M

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01PTknSvAbRQ4wJXda75Pg9H"
git pull -q --rebase; git push -q origin HEAD:main; git fetch -q; git status -sb | head -2
