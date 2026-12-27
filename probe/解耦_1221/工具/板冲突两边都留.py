import glob,re
b=glob.glob('手册/任务板*.md')[0]; t=open(b,encoding='utf-8').read()
t=re.sub(r'(?m)^(<<<<<<<|=======|>>>>>>>)( .*)?\n','\n',t); open(b,'w',encoding='utf-8').write(t); print('剩',len(re.findall(r'(?m)^(<<<<<<<|>>>>>>>)',t)))
