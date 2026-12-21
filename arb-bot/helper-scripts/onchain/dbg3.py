import json, os, collections
from engine import *
CHAIN='arbitrum'; OUT='raw_arbitrum'
specs=json.load(open(f'{OUT}/specs.json'))['specs']
tm=json.load(open(f'{OUT}/tickmap_start.json')); pre={a:([t for t,n,g in v],[n for t,n,g in v]) for a,v in tm.items()}
cur=[None]*len(specs); n=0
for line in open(f'{OUT}/states_h0.jsonl'):
    r=json.loads(line)
    for k,v in r['d'].items(): cur[int(k)]=v
    n+=1
    if n==1500: break
ks=[k for k,sp in enumerate(specs) if sp['pair']=='WETH/USDC']
pools=[make_pool(specs[k],cur[k],None,pre.get(specs[k]['addr'])) for k in ks]
for k,p in zip(ks,pools): print(specs[k]['kind'],specs[k]['tier'],'fee',p.fee if hasattr(p,'fee') else None,'L',getattr(p,'L',None),'price',p.s**2 if hasattr(p,'s') else None)
t0=specs[ks[0]]['t0'].lower(); t1=specs[ks[0]]['t1'].lower()
for i,P in enumerate(pools):
    for j,Q in enumerate(pools):
        if i==j: continue
        for S,Sp in ((t0,t1),(t1,t0)):
            r=prefilter(P,Q,S,Sp)
            if r>1:
                info={}
                t,pr=optimise(P,Q,S,Sp,info); cf=closed_form(P,Q,S,Sp)
                print(i,j,'S',S[-4:],'ratio-1 bps',(r-1)*1e4,'opt t',t,'profit',pr,'cf',cf,info)
print('--- best edge')
best=-1
for i,P in enumerate(pools):
    for j,Q in enumerate(pools):
        if i==j: continue
        for S,Sp in ((t0,t1),(t1,t0)):
            r=prefilter(P,Q,S,Sp); print(i,j,'S',S[-4:],round((r-1)*1e4,2),'bps', P.spot(S), Q.spot(Sp)) if (r-1)*1e4>-6 else None
