import json,gzip,sys,time
from match import *
t=time.time()
P,K=build(1); print(len(P),len(K),time.time()-t,flush=True)
pr=pairs(P,K); print('pairs',len(pr),time.time()-t,flush=True)
import random
random.seed(1)
for x,k,sc in random.sample(pr,25):
    print('%.2f'%sc,'|',x['m']['question'][:70],'|',x['ev']['title'][:30],'||',k['k']['title'][:60],'|',(k['evt'] or '')[:40])
