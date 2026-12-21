import requests, json, time, sys
out={}
for net in ['base','arbitrum']:
    rows=[]
    for p in (1,2,3):
        r=requests.get(f'https://api.geckoterminal.com/api/v2/networks/{net}/pools',params={'page':p,'sort':'h24_volume_usd_desc'},timeout=20)
        if r.status_code!=200: print(net,p,r.status_code); time.sleep(5); continue
        for d in r.json()['data']:
            a=d['attributes']; rel=d['relationships']
            rows.append(dict(addr=a['address'],name=a['name'],fee=a.get('pool_fee_percentage'),dex=rel['dex']['data']['id'],vol=float(a['volume_usd']['h24'] or 0),tvl=float(a['reserve_in_usd'] or 0),
              t0=rel['base_token']['data']['id'].split('_')[1],t1=rel['quote_token']['data']['id'].split('_')[1]))
        time.sleep(3)
    out[net]=rows
json.dump(out,open('gt_top.json','w'),indent=1)
for net,rows in out.items():
    print(net)
    for r in rows[:45]: print(f"  {r['name']:28s} {r['dex']:24s} fee={r['fee']} vol24=${r['vol']/1e6:.1f}M tvl=${r['tvl']/1e6:.2f}M {r['addr'][:10]}")
