import json,time,math,datetime
from proof import *
from match import lg
out=open('proof_output.txt','w',encoding='utf-8')
def P(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); out.write(s+'\n')
def fmt(ts): return datetime.datetime.fromtimestamp(ts/1000,datetime.timezone.utc).strftime('%H:%M:%S.%f')[:-3]
ev={e['id']:e for e in lg('snap08_poly_events.json.gz')}
def poly_event_proof(eid,kind,title):
    e=ev.get(eid) or None
    P('=====',kind,title,'event',eid)
    legs=[];lines=[]
    for m in e['markets']:
        if not (m.get('acceptingOrders') and m.get('enableOrderBook') and not m.get('closed')): continue
        t0,t1=jl(m['clobTokenIds'])
        tok=t0 if kind=='B_YES' else t1
        b=book(tok)
        fp=poly_fee_params(m)
        legs.append((m,b,fp))
    P('legs fetched individually; local fetch times (UTC) and book timestamps:')
    for m,b,fp in legs:
        a=b['asks'][:3]
        P('  ',(m.get('groupItemTitle') or m['question'])[:40],'| fetched',datetime.datetime.fromtimestamp(b['loc'],datetime.timezone.utc).strftime('%H:%M:%S.%f')[:-3],'book_ts',fmt(b['ts']),'| asks',a,'| fee rate',fp[0])
    locs=[b['loc'] for m,b,fp in legs]; tss=[b['ts'] for m,b,fp in legs]
    P('  fetch span %.2fs ; book-ts span %.1fs'%(max(locs)-min(locs),(max(tss)-min(tss))/1000))
    return legs
def hand(legs,payout,kind):
    cost=0;fees=0;terms=[]
    for m,b,fp in legs:
        p,sz=b['asks'][0]; f=fp[0]*p*(1-p)
        terms.append('%.3f+%.5f'%(p,f)); cost+=p+f; fees+=f
    P('  top-of-book per set: '+' + '.join('(%s)'%t for t in terms)+' = %.5f ; payout %.3f ; margin %.5f (%.3f%%)'%(cost,payout,payout-cost,100*(payout-cost)/cost))
    P('  smallest top-level size: %.1f shares'%min(b['asks'][0][1] for m,b,fp in legs))
# 1 Test match
legs=poly_event_proof('1559175','B_NO','Test Match: South Africa vs England')
if legs: 
    sel=legs
    hand(sel,len(sel)-1.0,'B_NO')
# 2 Swiss NB
cand=[c for c in json.load(open('final_pos.json'))['8'] if 'Swiss National Bank' in c['event']][0]
legs=poly_event_proof(cand['event_id'],'B_YES',cand['event'])
hand(legs,1.0,'B_YES')
# 3 World cup final location
cand=[c for c in json.load(open('final_pos.json'))['8'] if 'World Cup 2030' in c['event']][0]
legs=poly_event_proof(cand['event_id'],'B_YES',cand['event'])
hand(legs,1.0,'B_YES')
# 4 Abbotsford (loose)
cand=[c for c in json.load(open('final_pos.json'))['8'] if 'Abbotsford' in c['event']][0]
legs=poly_event_proof(cand['event_id'],'B_YES',cand['event'])
hand(legs,1.0,'B_YES')
# C pairs
def cproof(kt,side,snap,label):
    f=[z for z in json.load(open('cflags%02d.json'%snap))['flags'] if z['ktick']==kt and z['side']==side]
    if not f: P('no flag',kt); return
    z=f[0]
    P('=====','C',label,'| Poly:',z['poly_q'],'outcome',z['poly_out'],'| Kalshi:',kt,side)
    b=book(z['poly_tok'])
    ob,tl=kbook(kt); ser=get(KAL+'/series/'+kt.split('-')[0]).json()['series']
    mult=float(ser.get('fee_multiplier',1)); ft=ser.get('fee_type')
    d=ob['orderbook_fp']
    # buying 'side' on kalshi: ask ladder = 1 - opposite bids
    opp=d['no_dollars'] if side=='yes' else d['yes_dollars']
    ladder=sorted(((round(1-float(p),4),float(s)) for p,s in opp))
    P('  Poly ask ladder',b['asks'][:4],'book_ts',fmt(b['ts']),'fetched',datetime.datetime.fromtimestamp(b['loc'],datetime.timezone.utc).strftime('%H:%M:%S.%f')[:-3])
    P('  Kalshi %s ask ladder'%side,ladder[:4],'fetched',datetime.datetime.fromtimestamp(tl,datetime.timezone.utc).strftime('%H:%M:%S.%f')[:-3],'| series fee_type',ft,'multiplier',mult)
    m=[m for e in ev.values() for m in e['markets'] if m['id']==z['pid']][0]; fp=poly_fee_params(m)
    w=walk([(b['asks'],lambda p:poly_fee(fp,p)),(ladder,lambda p:kalshi_fee(mult,p))],1.0)
    pa,ps=b['asks'][0]; ka,ks=ladder[0]
    pf=fp[0]*pa*(1-pa); kf=0.07*mult*ka*(1-ka)
    P('  hand: poly %.3f + poly fee %.5f (rate %.2f x %.3f x %.3f) + kalshi %.3f + kalshi fee %.5f (0.07 x %.3f x %.3f) = %.5f  -> margin %.5f per $1 payout'%(pa,pf,fp[0],pa,1-pa,ka,kf,ka,1-ka,pa+pf+ka+kf,1-(pa+pf+ka+kf)))
    P('  top sizes: poly %.0f, kalshi %.0f ; walk-all-profitable-levels: qty %.0f cost $%.2f profit $%.2f (%.2f%%) ; days to poly end %.0f'%(ps,ks,w['qty'],w['cost'],w['profit'],100*w['profit']/w['cost'] if w['cost'] else 0,days_to(z['pend']) or -1))
    P('  NOTE: kalshi fee is rounded UP to the cent per order; on a 100-contract order: %.2f'%(math.ceil(0.07*mult*100*ka*(1-ka)*100-1e-9)/100))
cproof('KXBTCVSGOLD-26','no',7,'Bitcoin vs Gold')
cproof('KXTOKENLAUNCH-27JAN01-ARC','no',8,'Arc token')
cproof('KXDFBPOKAL-27-FCA','no',8,'Augsburg DFB-Pokal')
cproof('KXPAHLAVIVISITA-27JUL01','yes',8,'Pahlavi visit')
out.close()
