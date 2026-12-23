S=SPY,QQQ,AAPL,MSFT,NVDA,TSLA,AMZN,META,AMD,JPM; D=/home/claude/stock_data/market_ext_期权_1212
for b in 1 1.5 2; do python 跑真数据.py --数据 $D --标的 $S --资金 1000000 --价差档 "表×$b" --出 out_真_10只_表×${b}_100万 > log_表×${b}.txt 2>&1; done
echo ALLDONE > 价差表跑完.txt
