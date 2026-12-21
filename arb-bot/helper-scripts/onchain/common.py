import asyncio, aiohttp, json, time, random
from eth_abi import encode, decode
from eth_utils import keccak

def sel(sig): return keccak(text=sig)[:4]
def cd(sig, types=(), vals=()):
    return sel(sig)+ (encode(list(types), list(vals)) if types else b'')

MC3='0xcA11bde05977b3631167028862bE2a173976CA11'
HOSTS={'base':['https://mainnet.base.org','https://base-rpc.publicnode.com'],
       'arbitrum':['https://arb1.arbitrum.io/rpc','https://arbitrum-one-rpc.publicnode.com']}

class Rpc:
    """Async JSON-RPC with per-host spacing (<= ~2.5 req/s/host) and 429 backoff."""
    def __init__(self, hosts, min_gap=0.42):
        self.hosts=hosts; self.min_gap=min_gap; self.last={h:0.0 for h in hosts}
        self.locks={h:asyncio.Lock() for h in hosts}; self.pause={h:0.0 for h in hosts}
        self.sess=None; self.n=0; self.n429=0; self.nerr=0; self.rr=0
    async def start(self):
        self.sess=aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25))
    async def close(self): await self.sess.close()
    async def call(self, method, params, host=None, tries=4):
        for k in range(tries):
            self.rr+=1; h = host or self.hosts[self.rr%len(self.hosts)]
            async with self.locks[h]:
                now=time.monotonic()
                wait=max(self.last[h]+self.min_gap-now, self.pause[h]-now, 0)
                if wait: await asyncio.sleep(wait)
                self.last[h]=time.monotonic()
            try:
                self.n+=1
                async with self.sess.post(h,json={'jsonrpc':'2.0','id':1,'method':method,'params':params}) as r:
                    if r.status==429:
                        self.n429+=1; self.pause[h]=time.monotonic()+2*(k+1)+random.random(); continue
                    j=await r.json(content_type=None)
                if 'error' in j:
                    self.nerr+=1
                    msg=str(j['error'])
                    if 'rate' in msg.lower() or 'limit' in msg.lower():
                        self.pause[h]=time.monotonic()+2*(k+1); continue
                    return None, j['error'], h
                return j['result'], None, h
            except Exception as e:
                self.nerr+=1; self.pause[h]=time.monotonic()+1.5
        return None, 'failed', h
    async def ethcall(self, to, data, block='latest', host=None):
        r,e,h=await self.call('eth_call',[{'to':to,'data':'0x'+data.hex()},block],host)
        return (bytes.fromhex(r[2:]) if r else None), e, h

def mc_agg(calls, allow_fail=True):
    """calls: list of (target, calldata bytes) -> calldata for Multicall3.aggregate3"""
    return cd('aggregate3((address,bool,bytes)[])',['(address,bool,bytes)[]'],[[(t,allow_fail,d) for t,d in calls]])
def mc_dec(raw):
    (res,)=decode(['(bool,bytes)[]'],raw)
    return res
BLK=cd('getBlockNumber()'); TS=cd('getCurrentBlockTimestamp()')
