import json, gzip, time, os, sys, traceback, datetime
from lib import *
from evalp import *
OUT = os.path.dirname(os.path.abspath(__file__))
N = int(sys.argv[1]) if len(sys.argv) > 1 else 8
CYCLE = float(sys.argv[2]) if len(sys.argv) > 2 else 660
def wgz(name, obj):
    with gzip.open(os.path.join(OUT, name), 'wt', encoding='utf-8') as f: json.dump(obj, f)
def log(*a):
    s = datetime.datetime.now(datetime.timezone.utc).strftime('%H:%M:%S') + ' ' + ' '.join(str(x) for x in a)
    print(s, flush=True)
t_start = time.time()
for i in range(1, N + 1):
    cyc0 = time.time()
    try:
        log('SNAP', i, 'start')
        t0 = time.time(); evs = poly_events(); cev = [compact_event(e) for e in evs]; del evs
        log('events', len(cev), round(time.time() - t0))
        toks = []
        for e in cev:
            for m in e['markets']:
                if m.get('acceptingOrders') and m.get('enableOrderBook') and not m.get('closed'):
                    toks += jl(m.get('clobTokenIds')) or []
        t1 = time.time(); books = poly_books(toks, batch=500, pause=0.15)
        log('books', len(toks), len(books), round(time.time() - t1))
        t2 = time.time(); km = kalshi_markets(); log('kalshi', len(km), round(time.time() - t2))
        wall = time.time()
        wgz('snap%02d_poly_events.json.gz' % i, cev)
        wgz('snap%02d_poly_books.json.gz' % i, books)
        wgz('snap%02d_kalshi.json.gz' % i, {'t_fetch_end': time.time(), 'markets': km})
        json.dump({'i': i, 't_events': t0, 't_books_start': t1, 't_kalshi_start': t2, 't_end': time.time()}, open(os.path.join(OUT, 'snap%02d_meta.json' % i), 'w'))
        if i == 1:
            ke = []; cur = None
            while True:
                p = {'limit': 200, 'status': 'open'}
                if cur: p['cursor'] = cur
                r = get(KAL + '/events', p)
                if r is None or r.status_code != 200: log('kalshi events fail', None if r is None else r.status_code); break
                d = r.json(); ke += [{k: x.get(k) for k in ('event_ticker', 'series_ticker', 'title', 'sub_title', 'category')} for x in d['events']]
                cur = d.get('cursor')
                if not cur: break
                time.sleep(0.5)
            wgz('kalshi_events.json.gz', ke); log('kalshi events', len(ke))
        cands = poly_scan(cev, books)
        keep = [c for c in cands if (c['top_margin_per_set'] or -1) > -0.02]
        wgz('snap%02d_cands.json.gz' % i, keep)
        pos = [c for c in cands if c['qty'] > 0]
        log('cands total', len(cands), 'kept', len(keep), 'positive', len(pos), [ (c['kind'], round(c['net_pct'] or 0, 4), round(c['cost'], 1)) for c in sorted(pos, key=lambda c: -c['profit'])[:6]])
        # micro-poll watchlist: events with positive candidates
        evmap = {e['id']: e for e in cev}
        watch_ev = []
        seen = set()
        for c in sorted(pos, key=lambda c: -(c['net_pct'] or 0)):
            if c['event_id'] not in seen and len(watch_ev) < 40:
                seen.add(c['event_id']); watch_ev.append(evmap[c['event_id']])
        watch_keys = {c['key'] for c in pos if c['event_id'] in seen}
        wtoks = [t for e in watch_ev for m in e['markets'] for t in (jl(m.get('clobTokenIds')) or [])][:2500]
        del cands, keep, books
        with open(os.path.join(OUT, 'micropoll.jsonl'), 'a') as f:
            polls = 0
            while watch_ev and time.time() - cyc0 < CYCLE - 40 and polls < 40:
                time.sleep(20)
                tt = time.time(); b2 = poly_books(wtoks, batch=500, pause=0.1)
                c2 = {}
                for e in watch_ev:
                    for c in eval_event(e, b2): c2[c['key']] = c
                for k in watch_keys:
                    c = c2.get(k)
                    f.write(json.dumps({'snap': i, 't': tt, 'key': k, 'qty': c['qty'] if c else None, 'margin': c['top_margin_per_set'] if c else None, 'net': c['net_pct'] if c else None, 'cost': c['cost'] if c else None, 'ts_min': c['ts_min'] if c else None, 'ts_max': c['ts_max'] if c else None}) + '\n')
                f.flush(); polls += 1
            log('micropolls', polls, 'watch events', len(watch_ev))
    except Exception:
        log('ERROR', traceback.format_exc())
    left = CYCLE - (time.time() - cyc0)
    if i < N and left > 0:
        log('sleep', round(left)); time.sleep(left)
log('DONE total min', round((time.time() - t_start) / 60, 1))
