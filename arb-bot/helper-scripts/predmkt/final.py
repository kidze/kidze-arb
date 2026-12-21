import json,gzip,sys,os,glob,collections,datetime,re
from lib import *
from match import lg
import cmatch
nsnap=len(glob.glob('snap*_cands.json.gz'))
meta={i:json.load(open('snap%02d_meta.json'%i)) for i in range(1,nsnap+1)}
def strict(c):
    if c['kind']=='A' or c['kind']=='B_NO': return True
    e=c['exh']
    return e['untradable_open_markets']==0 and not e['placeholder'] and e['has_other']
res={}
for i in range(1,nsnap+1):
    cs=lg('snap%02d_cands.json.gz'%i)
    pos=[c for c in cs if c['qty']>0 and (c['net_pct'] or 0)>0]
    for c in pos: c['strict']=strict(c)
    res[i]=pos
# per snapshot table
print('snap  A  B_NO  B_YES_strict  B_YES_loose')
for i in res:
    p=res[i]
    print(i, sum(c['kind']=='A' for c in p), sum(c['kind']=='B_NO' for c in p), sum(c['kind']=='B_YES' and c['strict'] for c in p), sum(c['kind']=='B_YES' and not c['strict'] for c in p))
json.dump(res,open('final_pos.json','w'))
