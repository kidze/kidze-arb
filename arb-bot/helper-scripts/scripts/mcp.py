import sys,json,urllib.request
def call(name,args):
    b=json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":name,"arguments":args}}).encode()
    r=urllib.request.Request('https://arb.sh/mcp',b,{'Content-Type':'application/json','Accept':'application/json, text/event-stream','User-Agent':'curl/8'})
    t=urllib.request.urlopen(r,timeout=40).read().decode()
    if t.lstrip().startswith(('event','data')): t=[l[5:] for l in t.splitlines() if l.startswith('data:')][0]
    x=json.loads(t); return x.get('result',x)
if __name__=='__main__':
    for a in sys.argv[1:]:
        n,_,j=a.partition('=')
        r=call(n,json.loads(j or '{}')); print('#####',a)
        for c in r.get('content',[]) if isinstance(r,dict) else []: print(c.get('text','')[:3800])
        if not (isinstance(r,dict) and r.get('content')): print(json.dumps(r)[:800])
