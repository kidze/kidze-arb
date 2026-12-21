import json, re
from lib import *
PLACE = re.compile(r'\b(person|candidate|option|team|company|player|country|party|movie|album|song|coin|token)\s+[a-z]{1,2}\b', re.I)
def tok_ids(m):
    t = jl(m.get('clobTokenIds')) or []
    return t if len(t) == 2 else None
def mkt_ok(m):
    return bool(m.get('acceptingOrders') and m.get('enableOrderBook') and not m.get('closed') and tok_ids(m))
def ladder(books, t):
    b = books.get(t)
    if not b or not b['a']: return None
    return b['a']
def eval_event(e, books, now=None):
    out = []
    evdays = days_to(e.get('endDate'), now)
    # ---- A ----
    for m in e['markets']:
        if not mkt_ok(m): continue
        t0, t1 = tok_ids(m)
        a0, a1 = ladder(books, t0), ladder(books, t1)
        if not a0 or not a1: continue
        fp = poly_fee_params(m)
        ff = lambda p, fp=fp: poly_fee(fp, p)
        w = walk([(a0, ff), (a1, ff)], 1.0)
        mdays = days_to(m.get('endDate'), now)
        out.append(mk('A', e, [m], w, fp, [t0, t1], books, mdays, 1.0))
    # ---- B ----
    if e.get('negRisk'):
        ms = [m for m in e['markets']]
        tradable = [m for m in ms if mkt_ok(m)]
        if len(tradable) >= 2:
            notrade = [m for m in ms if not mkt_ok(m) and not m.get('closed')]
            has_other = any(m.get('negRiskOther') or (m.get('groupItemTitle') or '').strip().lower() in ('other', 'others', 'none of the above', 'no one', 'nobody', 'someone else', 'another') for m in ms)
            placeholder = any(PLACE.search((m.get('groupItemTitle') or '') + ' ' + (m.get('question') or '')) for m in ms)
            exh = {'has_other': has_other, 'placeholder': placeholder, 'untradable_open_markets': len(notrade), 'augmented': bool(e.get('negRiskAugmented')), 'n_total': len(ms), 'n_tradable': len(tradable)}
            # YES basket
            legs = []; toks = []; ok = True
            for m in tradable:
                t0, t1 = tok_ids(m); a = ladder(books, t0)
                if not a: ok = False; break
                fp = poly_fee_params(m)
                legs.append((a, (lambda p, fp=fp: poly_fee(fp, p)))); toks.append(t0)
            if ok:
                w = walk(legs, 1.0)
                mdays = max([days_to(m.get('endDate'), now) or evdays or 0 for m in tradable])
                c = mk('B_YES', e, tradable, w, None, toks, books, mdays, 1.0); c['exh'] = exh; out.append(c)
            # NO basket (subset with positive term)
            sel = []
            for m in tradable:
                t0, t1 = tok_ids(m); a = ladder(books, t1)
                if not a: continue
                fp = poly_fee_params(m)
                term = 1 - a[0][0] - poly_fee(fp, a[0][0])
                if term > 0: sel.append((m, t1, a, fp))
            if len(sel) >= 2:
                legs = [(a, (lambda p, fp=fp: poly_fee(fp, p))) for (m, t, a, fp) in sel]
                w = walk(legs, len(sel) - 1.0)
                # sum-of-terms margin at top
                mdays = max([days_to(m.get('endDate'), now) or evdays or 0 for (m, *_r) in sel])
                c = mk('B_NO', e, [s[0] for s in sel], w, None, [s[1] for s in sel], books, mdays, len(sel) - 1.0); c['exh'] = exh; out.append(c)
    return out
def mk(kind, e, ms, w, fp, toks, books, days, payout):
    tss = [books[t]['ts'] for t in toks if t in books and books[t]['ts']]
    cost = w['cost']; prof = w['profit']
    net = prof / cost if cost > 0 else None
    d = max(days if days is not None else 30, 1.0)
    c = {'kind': kind, 'key': '%s|%s|%s' % (kind, e['id'], ms[0]['id'] if kind == 'A' else '*'),
         'event_id': e['id'], 'event': e['title'], 'slug': e['slug'], 'tags': e['tags'][:4],
         'market': ms[0].get('question') if kind == 'A' else None, 'market_id': ms[0]['id'] if kind == 'A' else None,
         'n_legs': len(toks), 'top_margin_per_set': w.get('top_margin'), 'top_cost_per_set': w.get('top_cost_per'), 'top_sets': w.get('top_size_sets'),
         'qty': w['qty'], 'cost': cost, 'profit': prof, 'fees': w['fees'], 'net_pct': net, 'days': days, 'ann_simple': (net * 365 / d) if net is not None else None,
         'ts_min': min(tss) if tss else None, 'ts_max': max(tss) if tss else None, 'tokens': toks,
         'min_order': max([float(m.get('orderMinSize') or 5) for m in ms]), 'fee_rates': sorted({poly_fee_params(m)[0] for m in ms}), 'payout': payout}
    return c
def poly_scan(events, books):
    out = []
    for e in events:
        out += eval_event(e, books)
    return out
