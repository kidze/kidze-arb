import json, collections, statistics, numpy as np, sys
for chain in ['arbitrum','base']:
    d=json.load(open(f'raw_{chain}/analysis_rows.json')); rows=d['rows']; bl=d['blocks']
    sp=json.load(open(f'raw_{chain}/specs.json'))
    # duration
    # use block count/time from run: 62.0 min sampled, coverage ~43%
    dur=62.0*60; perday=86400/dur
    g=np.array([r['gross'] for r in rows])
    print(f'== {chain}: (block,pair) cells with positive gross edge: {len(rows)}  (sampled blocks {len(bl)})')
    for th in [0.0005,0.001,0.003,0.01,0.03,0.1,1]:
        print(f'  gross>{th}: cells {int((g>th).sum())}')
    sidx={b:i for i,b in enumerate(bl)}
    bp=collections.defaultdict(dict)
    for r in rows: bp[r['pair']][r['b']]=r
    eps=[]
    for pr,m in bp.items():
        cur=None
        for b in bl:
            r=m.get(b)
            if r and r['gross']>0:
                if cur and sidx[b]==cur['li']+1: cur['li']=sidx[b]; cur['b1']=b; cur['mx']=max(cur['mx'],r['gross']); cur['n']+=1
                else:
                    if cur: eps.append(cur)
                    cur=dict(pair=pr,b0=b,b1=b,li=sidx[b],mx=r['gross'],n=1)
            else:
                if cur: eps.append(cur); cur=None
        if cur: eps.append(cur)
    print('  episodes (pair-level runs of consecutive sampled blocks with gross>0):',len(eps),'median length (sampled blocks)',statistics.median(e['n'] for e in eps),'p90',np.percentile([e['n'] for e in eps],90),'max',max(e['n'] for e in eps))
    gm=np.array([e['mx'] for e in eps])
    for th in [0.001,0.003,0.01,0.03,0.1,1,10]: print(f'   episodes with max gross>{th}: {int((gm>th).sum())}')
    print('  sum of max gross over episodes, zero gas, per day: $%.2f (observed in ~%.0f%% of blocks -> if sampling-coverage scaled: $%.2f)'%(gm.sum()*perday,100*len(bl)/ (bl[-1]-bl[0]+1), gm.sum()*perday/ (len(bl)/(bl[-1]-bl[0]+1))))
    byp=collections.defaultdict(float)
    for e in eps: byp[e['pair']]+=e['mx']*perday
    print('  by pair $/day gross zero-gas:',{k:round(v,2) for k,v in sorted(byp.items(),key=lambda kv:-kv[1])})
    print('  gas assumption median', statistics.median(r['gas'] for r in rows))
    top=sorted(rows,key=lambda r:-r['gross'])[:8]
    for r in top: print('   top gross', r['pair'], r['b'], round(r['gross'],4),'size',round(r['size']),'cross',r['crossed'],'net',round(r['net'],4))
