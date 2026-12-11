#!/bin/bash
# 等前一轮跑完，再把缺的补齐（被内存杀掉的再试，最多三轮）
cd "$(dirname "$0")"
while kill -0 3665 2>/dev/null; do sleep 20; done
for k in 1 2 3; do bash 跑全部.sh; done
echo 补跑完
