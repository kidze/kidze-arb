import json, collections, shutil, sys
for chain in ['arbitrum','base']:
    d=json.load(open(f'raw_{chain}/analysis_rows.json')); rows=d['rows']; bl=d['blocks']
    shutil.copy(f'raw_{chain}/top_episodes.json',f'raw_{chain}/top_episodes_net.json')
    sidx={b:i for i,b in enumerate(bl)}
    bp=collections.defaultdict(dict)
    for r in rows: bp[r['pair']][r['b']]=r
    eps=[]
    for pr,m in bp.items():
        cur=None
        for b in bl:
            r=m.get(b)
            if r and r['gross']>0:
                if cur and sidx[b]==cur['li']+1:
                    cur['li']=sidx[b]; cur['b1']=b
                    if r['gross']>cur['max']: cur.update(max=r['gross'],A=r['A'],B=r['B'],bmax=b,size=r['size'],net=r['net'])
                else:
                    if cur: eps.append(cur)
                    cur=dict(pair=pr,b0=b,b1=b,li=sidx[b],max=r['gross'],A=r['A'],B=r['B'],bmax=b,S=r['S'],size=r['size'],net=r['net'])
            else:
                if cur: eps.append(cur); cur=None
        if cur: eps.append(cur)
    eps.sort(key=lambda e:-e['max'])
    json.dump(eps[:60],open(f'raw_{chain}/top_episodes.json','w'),indent=1)
    print(chain,len(eps),[ (e['pair'],round(e['max'],4),e['b1']-e['b0']+1) for e in eps[:10]])
