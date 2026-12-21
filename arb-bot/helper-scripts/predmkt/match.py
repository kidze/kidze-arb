import json, gzip, re, math, collections, sys
from lib import *
STOP = set('will the be a an of in on by to at for and or is are this that if as with from than any not no yes win wins won vs v who what which when before after during end ends date price market resolve resolves than more less over under above below between per 2026 2027 up down'.split())
def toks(s):
    s = (s or '').lower()
    return [w for w in re.findall(r"[a-z0-9\.]+", s) if w not in STOP and len(w) > 1]
def lg(n): return json.load(gzip.open(n, 'rt', encoding='utf-8'))
def build(snap):
    ev = lg('snap%02d_poly_events.json.gz' % snap); km = lg('snap%02d_kalshi.json.gz' % snap)['markets']
    ke = {x['event_ticker']: x for x in lg('kalshi_events.json.gz')}
    P = []
    for e in ev:
        for m in e['markets']:
            if not (m.get('acceptingOrders') and m.get('enableOrderBook') and not m.get('closed')): continue
            tk = jl(m.get('clobTokenIds')) or []
            if len(tk) != 2: continue
            d = ' '.join([m.get('question') or '', m.get('groupItemTitle') or '', e['title'] or ''])
            P.append({'pid': m['id'], 'ev': e, 'm': m, 'tk': tk, 'doc': toks(d), 'out': jl(m.get('outcomes'))})
    K = []
    for k in km:
        if not (fnum(k['yes_ask_dollars']) or fnum(k['no_ask_dollars'])): continue
        et = ke.get(k['event_ticker'], {})
        d = ' '.join([k['title'] or '', k['yes_sub_title'] or '', et.get('title') or '', et.get('sub_title') or ''])
        K.append({'k': k, 'doc': toks(d), 'evt': et.get('title')})
    return P, K
def pairs(P, K, thr=0.55, maxdf=400):
    df = collections.Counter()
    for x in P: df.update(set(x['doc']))
    for x in K: df.update(set(x['doc']))
    N = len(P) + len(K)
    idf = {w: math.log(N / c) for w, c in df.items()}
    inv = collections.defaultdict(list)
    for j, x in enumerate(K):
        for w in set(x['doc']): inv[w].append(j)
    wk = [sum(idf[w] for w in set(x['doc'])) for x in K]
    out = []
    for x in P:
        ws = set(x['doc']); wp = sum(idf[w] for w in ws)
        if wp <= 0: continue
        acc = collections.defaultdict(float); cnt = collections.Counter()
        for w in ws:
            lst = inv.get(w)
            if not lst or len(lst) > maxdf: continue
            for j in lst: acc[j] += idf[w]; cnt[j] += 1
        best = sorted(((s / math.sqrt(wp * wk[j]), j) for j, s in acc.items() if cnt[j] >= 2 and wk[j] > 0), reverse=True)[:3]
        for sc, j in best:
            if sc >= thr: out.append((x, K[j], sc))
    return out
