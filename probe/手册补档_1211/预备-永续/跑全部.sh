#!/bin/bash
# 一次只跑一个（两个并排会爆内存）。先 2015–2021，再 2005–2014，跑过的跳过。用法：bash 跑全部.sh
cd "$(dirname "$0")"
for P in 一 二; do
  python3 跑_1211.py --list 2>/dev/null | tail -n +2 > /tmp/版本名单.txt
  while read -r n; do
    [ -f "out/成绩单_${P}_${n}.json" ] && continue
    XING_ROOT=/home/claude/stock_data timeout 3600 python3 跑_1211.py --one "$P" "$n"
  done < /tmp/版本名单.txt
done
echo ALLDONE
