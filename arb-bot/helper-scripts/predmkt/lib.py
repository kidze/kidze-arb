import requests, json, time, gzip, math, re, os, sys
S = requests.Session()
S.headers['User-Agent'] = 'research-readonly/1.0'
def get(url, params=None, tries=6):
    d = 1.0
    for i in range(tries):
        try:
            r = S.get(url, params=params, timeout=45)
        except Exception as e:
            time.sleep(d); d *= 2; continue
        if r.status_code == 429:
            time.sleep(d * 2); d *= 2; continue
        if r.status_code >= 500:
            time.sleep(d); d *= 2; continue
        return r
    return None
def post(url, body, tries=6):
    d = 1.0
    for i in range(tries):
        try:
            r = S.post(url, json=body, timeout=60)
        except Exception as e:
            time.sleep(d); d *= 2; continue
        if r.status_code == 429:
            time.sleep(d * 2); d *= 2; continue
        if r.status_code >= 500:
            time.sleep(d); d *= 2; continue
        return r
    return None
def jl(s):
    if s is None: return None
    if isinstance(s, str):
        try: return json.loads(s)
        except Exception: return None
    return s
def fnum(x):
    try: return float(x)
    except Exception: return None

# ---------- Polymarket ----------
GAMMA = 'https://gamma-api.polymarket.com'
CLOB = 'https://clob.polymarket.com'
def poly_events():
    evs = []; cur = None; n = 0
    while True:
        p = {'active': 'true', 'closed': 'false', 'limit': 100}
        if cur: p['after_cursor'] = cur
        r = get(GAMMA + '/events/keyset', p)
        if r is None or r.status_code != 200:
            print('gamma fail', None if r is None else (r.status_code, r.text[:200]), flush=True); break
        d = r.json(); evs += d['events']; cur = d.get('next_cursor'); n += 1
        if not cur: break
        time.sleep(0.15)
    return evs
def compact_event(e):
    ms = []
    for m in e.get('markets', []):
        ms.append({k: m.get(k) for k in ('id','question','groupItemTitle','conditionId','outcomes','clobTokenIds','endDate','acceptingOrders','enableOrderBook','closed','active','negRisk','negRiskOther','feesEnabled','feeType','feeSchedule','orderMinSize','umaResolutionStatuses','sportsMarketType','slug','resolutionSource')})
    tags = [t.get('label') for t in (e.get('tags') or [])]
    return {'id': e['id'], 'title': e.get('title'), 'slug': e.get('slug'), 'negRisk': e.get('negRisk'),
            'negRiskAugmented': e.get('negRiskAugmented'), 'endDate': e.get('endDate'), 'tags': tags,
            'showAllOutcomes': e.get('showAllOutcomes'), 'markets': ms}
def poly_books(tokens, batch=250, pause=0.25):
    out = {}
    tokens = list(tokens)
    for i in range(0, len(tokens), batch):
        chunk = tokens[i:i+batch]
        r = post(CLOB + '/books', [{'token_id': t} for t in chunk])
        if r is None or r.status_code != 200:
            print('books fail', None if r is None else (r.status_code, r.text[:200]), flush=True); continue
        for b in r.json():
            asks = sorted(((float(x['price']), float(x['size'])) for x in b.get('asks', [])))
            bids = sorted(((float(x['price']), float(x['size'])) for x in b.get('bids', [])), reverse=True)
            out[b['asset_id']] = {'a': asks[:15], 'b': bids[:5], 'ts': int(b.get('timestamp') or 0), 'mos': b.get('min_order_size'), 'tick': b.get('tick_size')}
        time.sleep(pause)
    return out

# ---------- Kalshi ----------
KAL = 'https://api.elections.kalshi.com/trade-api/v2'
KFIELDS = ('ticker','event_ticker','title','yes_sub_title','no_sub_title','close_time','expected_expiration_time','latest_expiration_time','yes_ask_dollars','yes_ask_size_fp','no_ask_dollars','no_ask_size_fp','yes_bid_dollars','no_bid_dollars','updated_time','market_type','status','strike_type')
def kalshi_markets():
    ms = []; cur = None; n = 0
    while True:
        p = {'limit': 1000, 'status': 'open', 'mve_filter': 'exclude'}
        if cur: p['cursor'] = cur
        r = get(KAL + '/markets', p)
        if r is None or r.status_code != 200:
            print('kalshi fail', None if r is None else (r.status_code, r.text[:200]), flush=True); break
        d = r.json()
        for m in d['markets']:
            ms.append({k: m.get(k) for k in KFIELDS})
        cur = d.get('cursor'); n += 1
        if not cur: break
        time.sleep(0.5)
    return ms
def kalshi_by_tickers(tickers):
    out = {}
    tickers = list(tickers)
    for i in range(0, len(tickers), 50):
        r = get(KAL + '/markets', {'tickers': ','.join(tickers[i:i+50]), 'limit': 100})
        if r is None or r.status_code != 200: continue
        for m in r.json()['markets']:
            out[m['ticker']] = {k: m.get(k) for k in KFIELDS}
        time.sleep(0.4)
    return out

# ---------- fees ----------
def poly_fee_params(m):
    if not m.get('feesEnabled'): return (0.0, 1.0)
    fs = jl(m.get('feeSchedule')) if not isinstance(m.get('feeSchedule'), dict) else m.get('feeSchedule')
    if fs: return (float(fs.get('rate', 0)), float(fs.get('exponent', 1)))
    return (0.05, 1.0)   # fees enabled but no schedule: conservative general rate
def poly_fee(params, p):
    r, ex = params
    return r * (p * (1 - p)) ** ex
def kalshi_fee(mult, p):
    return 0.07 * mult * p * (1 - p)

# ---------- basket walk ----------
def walk(legs, payout, minprofit=0.0):
    """legs: list of (asks[(p,size)...], feefn). Buy q shares of every leg; payout per share-set = payout.
    Returns dict(qty, cost, fees, profit) for all share-sets whose marginal cost < payout."""
    idx = [0]*len(legs); rem = [l[0][0][1] if l[0] else 0 for l in legs]
    if any(not l[0] for l in legs): return {'qty': 0, 'cost': 0, 'fees': 0, 'profit': 0, 'top_qty': 0, 'top_cost': 0, 'top_profit': 0, 'top_margin': None}
    qty = cost = fees = 0.0
    first = True; top = None
    while True:
        seg = min(rem)
        marg = 0.0; mf = 0.0
        for k, (asks, ff) in enumerate(legs):
            p = asks[idx[k]][0]; f = ff(p)
            marg += p + f; mf += f
        if first:
            top = {'margin': payout - marg, 'qty_top': seg, 'cost_per': marg}
            first = False
        if payout - marg <= minprofit: break
        qty += seg; cost += seg * marg; fees += seg * mf
        done = False
        for k, (asks, ff) in enumerate(legs):
            rem[k] -= seg
            if rem[k] <= 1e-9:
                idx[k] += 1
                if idx[k] >= len(asks): done = True
                else: rem[k] = asks[idx[k]][1]
        if done: break
    prof = qty * payout - cost
    return {'qty': qty, 'cost': cost, 'fees': fees, 'profit': prof,
            'top_margin': top['margin'] if top else None, 'top_size_sets': top['qty_top'] if top else 0, 'top_cost_per': top['cost_per'] if top else None}

def days_to(iso, now=None):
    if not iso: return None
    try:
        import datetime
        s = iso.replace('Z', '+00:00')
        d = datetime.datetime.fromisoformat(s)
        if d.tzinfo is None: d = d.replace(tzinfo=datetime.timezone.utc)
        t = now or datetime.datetime.now(datetime.timezone.utc)
        return (d - t).total_seconds() / 86400
    except Exception:
        return None
