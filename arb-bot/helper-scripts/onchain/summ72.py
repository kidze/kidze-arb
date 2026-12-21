import json, sys, collections, statistics
import numpy as np
CHAIN=sys.argv[1]; d=json.load(open(f'raw_{CHAIN}/realized72.json')); arbs=d['arbs']; win=d['win_s']; perday=86400/win
print(f'== {CHAIN} realized cyclic-arb-like txs in the 12 pairs / pools: window {win/3600:.1f} h, swap logs {d["n_logs"]}, txs {d["n_tx"]}, multi-pool {d["n_multi"]}, arb-like {len(arbs)} ({len(arbs)*perday:.0f}/day)')
rc=[a for a in arbs if 'gas_usd' in a]
gmed=statistics.median(a['gas_usd'] for a in rc); print(f'receipts fetched {len(rc)}; median gas+L1 per arb tx ${gmed:.4f}; median gas used {statistics.median(a["gas_used"] for a in rc):.0f}')
for a in arbs: a['net_est']=a['net'] if 'net' in a else a['gross']-gmed
g=np.array([a['gross'] for a in arbs]); n=np.array([a['net_est'] for a in arbs])
print('threshold | txs gross>th | $/day gross | txs net>th | $/day net(sum of positive nets, one winner takes all)')
for th in [0.01,0.1,1,10,100]:
    print(f'{th:>8} | {int((g>th).sum()):>6} ({(g>th).sum()*perday:.0f}/day) | ${g[g>th].sum()*perday:>9.2f} | {int((n>th).sum()):>6} ({(n>th).sum()*perday:.0f}/day) | ${n[n>th].sum()*perday:>9.2f}')
print(f'total gross ${g.sum()*perday:.2f}/day; total net of gas (all txs incl. losers) ${n.sum()*perday:.2f}/day; positive-net-only ${n[n>0].sum()*perday:.2f}/day; share of txs with net<0: {100*(n<=0).mean():.0f}%')
print('size of arb tx volume: median $%.0f p90 $%.0f'%(np.median([a['volume'] for a in arbs]),np.percentile([a['volume'] for a in arbs],90)))
print('gross percentiles: p50 %.4f p90 %.4f p99 %.3f max %.2f'%tuple(np.percentile(g,[50,90,99,100])))
byp=collections.defaultdict(lambda:[0,0.0])
for a in arbs:
    key='+'.join(a['pairs']) if len(a['pairs'])<=2 else 'multi('+str(len(a['pairs']))+')'
    byp[key][0]+=1; byp[key][1]+=max(a['net_est'],0)
print('by pair (count, positive-net $/day):',[(k,v[0],round(v[1]*perday,2)) for k,v in sorted(byp.items(),key=lambda kv:-kv[1][1])[:8]])
# winners concentration: use receipts sample (top 250 by gross are the money)
top=sorted(rc,key=lambda a:-a['gross'])
tot=sum(a['gross'] for a in top)
c=collections.Counter(); cg=collections.defaultdict(float)
for a in top: c[a['to']]+=1; cg[a['to']]+=a['gross']
print('top-250 by gross: covers %.0f%% of all gross; contracts (to): %d distinct; top5 by gross:'%(100*tot/g.sum(),len(c)),[(k[:10],c[k],round(100*v/tot)) for k,v in sorted(cg.items(),key=lambda kv:-kv[1])[:6]])
cs=sorted(cg.values(),reverse=True); print('  share of top-250 gross: top1 %.0f%% top3 %.0f%% top5 %.0f%% top10 %.0f%%'%tuple(100*sum(cs[:k])/tot for k in (1,3,5,10)))
fr=collections.Counter(a['frm'] for a in top); print('  distinct senders in top250:',len(fr),'top sender share of count %.0f%%'%(100*fr.most_common(1)[0][1]/len(top)))
pos=[a['pos'] for a in rc]; print('  tx position in block (index): median %d, share at index<=3: %.0f%%, <=10: %.0f%%'%(statistics.median(pos),100*np.mean([p<=3 for p in pos]),100*np.mean([p<=10 for p in pos])))
tp=[a['tip_usd']/a['gross'] for a in top if a['gross']>0.5]
print('  priority fee as share of gross profit (arbs with gross>$0.5): median %.0f%%, mean %.0f%%, n=%d'%(100*statistics.median(tp) if tp else -1,100*np.mean(tp) if tp else -1,len(tp)))
print('  top 10 arbs:')
for a in top[:10]: print('   blk',a['block'],'pos',a['pos'],'/',a.get('ntx'),'gross $%.2f'%a['gross'],'gas $%.3f'%a['gas_usd'],'tip $%.3f'%a['tip_usd'],'tip gwei %.4f'%a['tip_gwei'],a['pairs'],'to',a['to'][:12],'from',a['frm'][:10])
