import json,gzip,sys,time
from match import *
from evalp import *
snap=int(sys.argv[1])
P,K=build(snap)
books=lg('snap%02d_poly_books.json.gz'%snap)
pr=pairs(P,K)
fl=[]
for x,k,sc in pr:
    m=x['m']; fp=poly_fee_params(m)
    ya=fnum(k['k']['yes_ask_dollars']); na=fnum(k['k']['no_ask_dollars'])
    for oi,t in enumerate(x['tk']):
        b=books.get(t)
        if not b or not b['a']: continue
        pa=b['a'][0][0]; pf=poly_fee(fp,pa)
        for side,ka in (('yes',ya),('no',na)):
            if not ka: continue
            s=pa+pf+ka
            if s<1.0: fl.append((s,sc,x,k,oi,side,pa,ka))
print(len(pr),len(fl))
fl.sort(key=lambda z:z[0])
n=0
for s,sc,x,k,oi,side,pa,ka in fl:
    if s<0.97: continue
    n+=1
print('sum in [0.97,1.0):',n)
for s,sc,x,k,oi,side,pa,ka in [f for f in fl if f[0]>=0.97][:40]:
    print('%.3f sc%.2f'%(s,sc),'| P:',x['m']['question'][:55],'[',x['out'][oi],'] %.3f'%pa,'|| K:',k['k']['title'][:45],'|',side,'%.2f'%ka,'|',(k['evt'] or '')[:25])
