import sys,json,os; sys.path.insert(0,sys.argv[1])
import sim,grid,numpy as np,pandas as pd
p=grid.load(); coef={int(k):v for k,v in json.load(open(sim.DATA/'cost.json')).items()}
pd.set_option('display.width',220)
for ven in ((3,4),(2,3,4)):
    r=sim.run(p,sim.Cfg(venues=ven,look=6,enter=.4,exit=0.0,hold=3.0,k=12),coef); s=sim.stats(r); t=r['trades']
    print('\n###',[sim.VEN[v] for v in ven],{k:round(float(v),2) for k,v in s.items()})
    t['t_in']=pd.to_datetime(t.t_in,unit='ms'); t['t_out']=pd.to_datetime(t.t_out,unit='ms')
    print(t.why.value_counts().to_dict(), '| pnl by reason', t.groupby('why').pnl.sum().round(0).to_dict())
    print(t.sort_values('pnl').head(12)[['coin','long','short','t_in','t_out','usd','funding','gap','pnl','why','spread_in']].round(2).to_string())
    for x in t.sort_values('pnl').head(3).itertuples():
        i=list(p['coins']).index(x.coin); a,b=sim.VEN.index(x.long),sim.VEN.index(x.short); k=np.searchsorted(p['T'],int(x.t_out.timestamp()*1000)); 
        print(x.coin, 'bars around the exit [time, close long venue, close short venue, low long, high short, day volume M$ long/short, funding long/short %]')
        for m in range(max(0,k-5),min(len(p['T']),k+2)): print('   ',pd.to_datetime(p['T'][m],unit='ms'),*(f"{v:.5g}" for v in (p['C'][m,i,a],p['C'][m,i,b],p['L'][m,i,a],p['H'][m,i,b],p['LIQ'][m,i,a]/1e6,p['LIQ'][m,i,b]/1e6,p['F'][m,i,a]*100,p['F'][m,i,b]*100)))
