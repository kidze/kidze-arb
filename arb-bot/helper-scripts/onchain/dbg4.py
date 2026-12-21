import json, os, collections
from engine import *
CHAIN='arbitrum'; OUT='raw_arbitrum'
specs=json.load(open(f'{OUT}/specs.json'))['specs']
tm=json.load(open(f'{OUT}/tickmap_start.json')); pre={a:([t for t,n,g in v],[n for t,n,g in v]) for a,v in tm.items()}
cur=[None]*len(specs); n=0; found=0
ks=[k for k,sp in enumerate(specs) if sp['pair']=='WETH/USDC']
t0=specs[ks[0]]['t0'].lower(); t1=specs[ks[0]]['t1'].lower()
for line in open(f'{OUT}/states_h0.jsonl'):
    r=json.loads(line)
    for k,v in r['d'].items(): cur[int(k)]=v
    pools=[make_pool(specs[k],cur[k],None,pre.get(specs[k]['addr'])) for k in ks]
    for i,P in enumerate(pools):
        for j,Q in enumerate(pools):
            if i==j: continue
            for S,Sp in ((t0,t1),(t1,t0)):
                rr=prefilter(P,Q,S,Sp)
                if rr>1:
                    found+=1
                    if found<=6:
                        info={}; t,pr=optimise(P,Q,S,Sp,info); cf=closed_form(P,Q,S,Sp)
                        print('block',r['b'],specs[ks[i]]['kind'],specs[ks[i]]['tier'],'->',specs[ks[j]]['kind'],specs[ks[j]]['tier'],'S',S[-4:],'edge bps',(rr-1)*1e4,'opt t',t,'profit',pr,'closed form',cf,info, 'fees',P.fee,Q.fee)
                        for fr in (1e-3,1e-2,0.1,1,10):
                            tt=cf[0]*fr; print('   t=cf*',fr,'exact profit',exact_profit(P,Q,S,Sp,tt),'inrange', )
print('found',found)
