#!/bin/bash
# 出一份「画图新协议」的联调样包，不影响正式版。用法：bash 出画图样包.sh V0.30.N
set -e
V=$1; cd "$(git rev-parse --show-toplevel)"
F=probe/卡瘦身_1218/瘦版脚本补丁_key_levels.py
trap "sed -i 's/^_CHART_NEW = True/_CHART_NEW = False/' $F" EXIT
sed -i 's/^_CHART_NEW = False/_CHART_NEW = True/' $F
bash probe/解耦_1221/工具/出包.sh $V
mv probe/解耦_1221/XING_Skills_$V.zip /mnt/user-data/outputs/画图联调样包-$V.zip
