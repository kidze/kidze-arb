import json,gzip,sys
from lib import *
i=int(sys.argv[1])
c=json.load(gzip.open('snap%02d_cands.json.gz'%i,'rt'))
pos=[x for x in c if x['qty']>0]
print(len(pos))
import collections
print(collections.Counter(x['kind'] for x in pos))
for x in sorted(pos,key=lambda x:-x['profit'])[:40]:
    ex=x.get('exh') or {}
    print(x['kind'],'|',x['event'][:50],'|',(x['market'] or '')[:35],'| legs',x['n_legs'],'| m/set %.4f'%x['top_margin_per_set'],'| qty %.0f cost $%.0f prof $%.1f net %.2f%% days %.0f ann %.0f%%'%(x['qty'],x['cost'],x['profit'],100*x['net_pct'],x['days'] or -1,100*x['ann_simple']),'|',x['tags'][:2],'|',{k:v for k,v in ex.items() if k in('has_other','placeholder','untradable_open_markets','augmented')} )
