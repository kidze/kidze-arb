import json,gzip,sys,time
from match import *
from evalp import *
def subtoks(s): return set(toks(s))
def c_flags(snap, thr=0.7, P=None, K=None, books=None, pr=None):
    if P is None: P,K=build(snap)
    if books is None: books=lg('snap%02d_poly_books.json.gz'%snap)
    if pr is None: pr=pairs(P,K,thr=thr)
    out=[]
    for x,k,sc in pr:
        if sc<thr: continue
        m=x['m']; fp=poly_fee_params(m); o=x['out'] or []
        if len(o)!=2: continue
        ya=fnum(k['k']['yes_ask_dollars']); na=fnum(k['k']['no_ask_dollars'])
        combos=[]
        if o[0]=='Yes' and o[1]=='No':
            combos=[(0,'no','YesNo'),(1,'yes','YesNo')]
        elif o[0] in('Over','Under') or o[0] in ('Up','Down'):
            continue
        else:
            ks=subtoks(k['k']['yes_sub_title'] or k['k']['title'])
            for oi in (0,1):
                ot=subtoks(o[oi])
                if ot and ks and len(ot&ks)/min(len(ot),len(ks))>=0.6:
                    combos=[(oi,'no','team'),(1-oi,'yes','team')]; break
        for oi,side,typ in combos:
            b=books.get(x['tk'][oi])
            if not b or not b['a']: continue
            pa=b['a'][0][0]; ka=ya if side=='yes' else na
            if not ka: continue
            s=pa+poly_fee(fp,pa)+ka
            out.append({'s':s,'sc':sc,'typ':typ,'pid':x['pid'],'poly_q':x['m']['question'],'poly_ev':x['ev']['title'],'poly_out':o[oi],'poly_tok':x['tk'][oi],'pa':pa,'pa_size':b['a'][0][1],'ktick':k['k']['ticker'],'ktitle':k['k']['title'],'kevt':k['evt'],'side':side,'ka':ka,'k_size':fnum(k['k']['yes_ask_size_fp'] if side=='yes' else k['k']['no_ask_size_fp']),'pend':x['m'].get('endDate'),'kexp':k['k']['expected_expiration_time'],'kclose':k['k']['close_time'],'tags':x['ev']['tags'][:3], 'fp':fp[0]})
    return out
if __name__=='__main__':
    snap=int(sys.argv[1]); o=c_flags(snap)
    print(len(o),'combos evaluated')
    neg=[z for z in o if z['s']<1.0]
    print('sum<1.0:',len(neg))
    near=sorted(o,key=lambda z:z['s'])[:25]
    for z in near: print('%.3f sc%.2f %s'%(z['s'],z['sc'],z['typ']),'| P:',z['poly_q'][:60],'[',z['poly_out'],']%.3f'%z['pa'],'|| K:',z['ktitle'][:45],z['side'],'%.2f'%z['ka'],'|',(z['kevt'] or '')[:30])
