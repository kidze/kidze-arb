import json, sys, collections
from eth_utils import keccak
from engine import PRICES
CHAIN=sys.argv[1]; OUT='raw_'+CHAIN
specs=json.load(open(f'{OUT}/specs.json'))['specs']
T_V2='0x'+keccak(text='Swap(address,uint256,uint256,uint256,uint256,address)').hex()
bypool={sp['addr'].lower():k for k,sp in enumerate(specs)}
def s256(x): return x-2**256 if x>=2**255 else x
logs=json.load(open(f'{OUT}/swap_logs.json'))
tok={}
for sp in specs: tok[sp['t0'].lower()]=(sp['n0'],sp['dec0']); tok[sp['t1'].lower()]=(sp['n1'],sp['dec1'])
tx=collections.defaultdict(list)
for lg in logs:
    k=bypool[lg['address'].lower()]; d=bytes.fromhex(lg['data'][2:])
    if lg['topics'][0]==T_V2:
        i0,i1,o0,o1=[int.from_bytes(d[j*32:j*32+32],'big') for j in range(4)]; a0=i0-o0; a1=i1-o1
    else: a0=s256(int.from_bytes(d[0:32],'big')); a1=s256(int.from_bytes(d[32:64],'big'))
    tx[lg['transactionHash']].append((k,a0,a1))
cnt=collections.Counter(); ex=[]
for h,sw in tx.items():
    if len({s[0] for s in sw})<2: continue
    flow=collections.defaultdict(float); vol=collections.defaultdict(float)
    for k,a0,a1 in sw:
        sp=specs[k]; 
        for t,a in ((sp['t0'].lower(),a0),(sp['t1'].lower(),a1)):
            n,dec=tok[t]; flow[n]-=a/10**dec*PRICES[CHAIN][n]; vol[n]+=abs(a)/10**dec*PRICES[CHAIN][n]
    gv=sum(vol.values())/2
    mn=min(flow.values()); tot=sum(flow.values())
    cls='arb-like' if (tot>0 and mn>=-0.002*gv) else ('near-zero-sum' if abs(tot)<0.01*gv and all(abs(v)<0.02*gv for v in flow.values()) else 'directional')
    cnt[cls]+=1
    if cls!='directional': ex.append((gv,tot,{k:round(v,2) for k,v in flow.items()},len(sw),h[:12]))
print(CHAIN,cnt)
for e in sorted(ex,reverse=True)[:12]: print(' vol %.0f net %.4f flows %s nswaps %d %s'%e)
