import asyncio, json, sys, time, os, random
from reader import *
from engine import *
from verify_lib import quote
ARBSYS='0x0000000000000000000000000000000000000064'
NODEIF='0x00000000000000000000000000000000000000C8'
GPO='0x420000000000000000000000000000000000000F'
CHAIN=sys.argv[1]; DUR=float(sys.argv[2]); INTERVAL=float(sys.argv[3]); OUT='raw_'+CHAIN
os.makedirs(OUT,exist_ok=True)
log=open(f'{OUT}/run.log','a',buffering=1)
def L(*a):
    s=time.strftime('%H:%M:%S ')+' '.join(str(x) for x in a); log.write(s+'\n')
DUMMY=bytes(random.Random(7).randrange(256) for _ in range(300))
async def main():
    rpc=Rpc(HOSTS[CHAIN],min_gap=0.42); await rpc.start()
    specs=await build_specs(rpc,CHAIN)
    calls=[];idx=[]
    if CHAIN=='arbitrum': calls.append((ARBSYS,cd('arbBlockNumber()')))
    else: calls.append((MC3,BLK))
    calls.append((MC3,TS))
    for sp in specs:
        c=calls_for(sp); idx.append((len(calls),len(c))); calls+=c
    payload=mc_agg(calls)
    # first sample + tick snapshot
    raw,e,h=await rpc.ethcall(MC3,payload); res=mc_dec(raw)
    st0={}
    for sp,(i,n) in zip(specs,idx):
        s=parse(sp,res[i:i+n]); st0[sp['addr']]=s
    specs=[sp for sp in specs if st0[sp['addr']] is not None]
    tm=await tick_snapshot(rpc,specs,{a:s[1] for a,s in st0.items() if s})
    json.dump(dict(specs=specs,start=time.time(),interval=INTERVAL),open(f'{OUT}/specs.json','w'))
    json.dump(tm,open(f'{OUT}/tickmap_start.json','w'))
    L('specs',len(specs),'tick snapshot ok; pools with ticks',sum(1 for v in tm.values() if v))
    # live engine structures
    pre={a:([t for t,n,g in v],[n for t,n,g in v]) for a,v in tm.items()}
    bypair={}
    for k,sp in enumerate(specs): bypair.setdefault(sp['pair'],[]).append(k)
    # recompute idx for filtered specs
    calls=[];idx=[]
    if CHAIN=='arbitrum': calls.append((ARBSYS,cd('arbBlockNumber()')))
    else: calls.append((MC3,BLK))
    calls.append((MC3,TS))
    for sp in specs:
        c=calls_for(sp); idx.append((len(calls),len(c))); calls+=c
    payload=mc_agg(calls)
    files=[open(f'{OUT}/states_h{k}.jsonl','a',buffering=1<<16) for k in range(len(HOSTS[CHAIN]))]
    last_state=[[None]*len(specs) for _ in files]; last_block=[0]*len(files)
    cur_state=[None]*len(specs)   # newest-block states for live engine
    best_seen={'block':0}; stats=dict(samples=0,stale=0,fail=0,live_pos=0,live_checks=0)
    gasf=open(f'{OUT}/gas.jsonl','a',buffering=1)
    qf=open(f'{OUT}/live_quoter_checks.jsonl','a',buffering=1)
    last_check=[0.0]; ethusd=PRICES[CHAIN]['WETH']
    gas_now={'gp':None,'l1':None}
    async def sample(hk):
        t_send=time.time()
        raw,e,h=await rpc.ethcall(MC3,payload,'latest',HOSTS[CHAIN][hk])
        t_rcv=time.time()
        if raw is None: stats['fail']+=1; return
        try: res=mc_dec(raw)
        except Exception: stats['fail']+=1; return
        blk=u256(res[0][1][:32]); ts=u256(res[1][1][:32])
        if blk<=last_block[hk]: stats['stale']+=1; return
        last_block[hk]=blk; stats['samples']+=1
        row={}; sts=[]
        for k,(sp,(i,n)) in enumerate(zip(specs,idx)):
            s=parse(sp,res[i:i+n]); sts.append(s)
            if s!=last_state[hk][k]: row[k]=s; last_state[hk][k]=s
        files[hk].write(json.dumps(dict(b=blk,ts=ts,w=round(t_rcv,3),ws=round(t_send,3),d=row))+'\n')
        # live engine (only on newest block)
        if blk>best_seen['block']:
            best_seen['block']=blk
            pools=[make_pool(sp,s,None,pre.get(sp['addr'])) if s else None for sp,s in zip(specs,sts)]
            top=None
            for pr,ks in bypair.items():
                if len(ks)<2: continue
                ps=[pools[k] for k in ks]
                if any(p is None for p in ps): continue
                for c in best_for_pair(CHAIN,[specs[k] for k in ks],ps,None):
                    if top is None or c['gross_usd']>top[0]['gross_usd']: top=(c,pr,ks)
            if top and top[0]['gross_usd']>0.05 and gas_now['gp']:
                gcost=gas_usd(CHAIN,gas_now['gp'],gas_now['l1'] or 0); stats['live_pos']+=1
                c,pr,ks=top
                if top[0]['gross_usd']-gcost>0.05 and time.time()-last_check[0]>20 and stats['live_checks']<40:
                    last_check[0]=time.time(); stats['live_checks']+=1
                    asyncio.create_task(live_check(c,pr,ks,pools,sts,blk,HOSTS[CHAIN][hk],gcost))
    async def live_check(c,pr,ks,pools,sts,blk,host,gcost):
        try:
            a=specs[ks[c['i']]]; b=specs[ks[c['j']]]; P=pools[ks[c['i']]]; Q=pools[ks[c['j']]]
            nm={a['n0']:a['t0'],a['n1']:a['t1']}; S=nm[c['S']]; Sp=nm[c['Sp']]
            t=int(c['t_raw']); bh=hex(blk)
            q1,e1=await quote(rpc,CHAIN,a,S,Sp,t,bh,host)
            q2=None
            if q1: q2,e2=await quote(rpc,CHAIN,b,Sp,S,q1,bh,host)
            dec=a['dec0'] if a['n0']==c['S'] else a['dec1']
            P.extrap=False;Q.extrap=False
            f1=P.swap(S.lower(),t); f2=Q.swap(Sp.lower(),f1)
            rec=dict(block=blk,pair=pr,A=f"{a['kind']}:{a['tier']}",B=f"{b['kind']}:{b['tier']}",start=c['S'],size_usd=c['size_usd'],gross_formula=c['gross_usd'],gas_usd=gcost,
                     q1=q1,q2=q2,f1=f1,f2=f2,quoter_gross_usd=((q2-t)/10**dec*PRICES[CHAIN][c['S']]) if q2 else None,hi=c.get('gross_hi_usd'),crossed=c['crossed'],mapend=c['mapend'])
            qf.write(json.dumps(rec)+'\n'); L('LIVE CHECK',rec)
        except Exception as ex: L('live_check error',repr(ex))
    async def gas_loop():
        while time.time()<deadline:
            try:
                r,_,_=await rpc.call('eth_gasPrice',[],HOSTS[CHAIN][0]); gp=int(r,16) if r else None
                if CHAIN=='base':
                    raw,e,_=await rpc.ethcall(GPO,cd('getL1Fee(bytes)',['bytes'],[DUMMY]),'latest',HOSTS[CHAIN][1]); l1=u256(raw[:32]) if raw else None
                else:
                    raw,e,_=await rpc.ethcall(NODEIF,cd('gasEstimateL1Component(address,bool,bytes)',['address','bool','bytes'],['0x2f5e87c9312fa29aed5c179e456625d79015299c',False,DUMMY]),'latest',HOSTS[CHAIN][1])
                    l1=(u256(raw[:32])*u256(raw[32:64])) if raw else None
                    if raw: gasf.write(json.dumps(dict(extra=[u256(raw[:32]),u256(raw[32:64]),u256(raw[64:96])]))+'\n')
                gas_now['gp']=gp; gas_now['l1']=l1
                gasf.write(json.dumps(dict(w=round(time.time(),1),gp=gp,l1=l1))+'\n')
            except Exception as ex: L('gas err',repr(ex))
            await asyncio.sleep(20)
    deadline=time.time()+DUR
    tasks=[asyncio.create_task(gas_loop())]
    k=0; nxt=time.time(); lastlog=0
    while time.time()<deadline:
        tasks.append(asyncio.create_task(sample(k%len(files)))); k+=1
        nxt+=INTERVAL; await asyncio.sleep(max(0,nxt-time.time()))
        if time.time()-lastlog>60:
            lastlog=time.time(); L('stats',stats,'req',rpc.n,'429',rpc.n429,'err',rpc.nerr,'last_block',best_seen['block'])
        tasks=[t for t in tasks if not t.done()]
    await asyncio.sleep(8)
    L('FINAL stats',stats,'req',rpc.n,'429',rpc.n429,'err',rpc.nerr)
    # end snapshot of tick map
    try:
        cur={sp['addr']:last_state[0][k][1] for k,sp in enumerate(specs) if last_state[0][k]}
        tm2=await tick_snapshot(rpc,specs,cur); json.dump(tm2,open(f'{OUT}/tickmap_end.json','w')); L('end tickmap saved')
    except Exception as ex: L('end snapshot err',repr(ex))
    for f in files+[gasf,qf]: f.close()
    await rpc.close(); L('DONE')
asyncio.run(main())
