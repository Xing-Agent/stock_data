#!/bin/bash
# 出一版技能包。用法：bash 出包.sh V0.30.N   （在仓库根目录跑；只打包，不提交）
# 原来放在临时目录，12-27 被清掉过一次，所以搬进仓库。
set -e
V=$1; cd "$(git rev-parse --show-toplevel)"
C=probe/卡瘦身_1218; H=probe/解耦_1221/shared
cat probe/关键位脚本_1203/key_levels.py $C/瘦版脚本补丁_key_levels.py > $H/key_levels.py
cat $H/key_levels.py $C/共用脚本_1222/ml_tail.py > $H/multi_levels.py
cp $C/共用脚本_1222/calc_valuation.py $H/calc_valuation.py
python3 $C/共用脚本_1222/打包估值.py $H/valuation_run.py
for f in $C/xt-*/scripts/*.py; do b=$(basename $f); if [ -f $H/$b ]; then cp $H/$b $f; fi; done
for f in $H/*.py; do python3 -m py_compile $f; done; rm -rf $H/__pycache__
python3 probe/解耦_1221/工具/合卡.py | tail -1
rm -f probe/解耦_1221/导入包/*.zip probe/解耦_1221/XING_Skills_$V.zip
cd probe/解耦_1221/skills; find . -name __pycache__ -prune -exec rm -rf {} +
for d in */; do n=${d%/}; zip -qr ../导入包/$n.zip $n; done
zip -qr ../XING_Skills_$V.zip *
ls | wc -l
