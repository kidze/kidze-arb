from lib import *
p=grid.load(); print({k:v.shape for k,v in p.items() if hasattr(v,'shape')}, pd.to_datetime(p["T"][[0,-1]],unit="ms"))
for j in range(5): print(sim.VEN[j], int(np.isfinite(p["C"][:,:,j]).any(0).sum()), int(np.isfinite(p["C"][:,:,j]).sum()), int(np.isfinite(p["F"][:,:,j]).sum()))
t=time.time()
for c in (dict(look=6,enter=.4,exit=0.,hold=3.,k=16,lev=.6,trim=1.5), dict(look=18,enter=.4,exit=0.,hold=3.,k=8,lev=1.,trim=2.), dict(look=6,enter=.2,exit=.1,hold=3.,k=16,lev=1.,trim=9e9)):
    r=sim.run(p,sim.Cfg(venues=(2,3,4),**c),coef); s=sim.stats(r); print(c,{k:round(float(v),2) for k,v in s.items()}); print(r["trades"].why.value_counts().to_dict()); print(round(time.time()-t,1))
g=pd.read_parquet(sim.DATA/"grid_1_1797763203.parquet"); print(g.shape, g.columns.tolist()); print(g.venues.iloc[0])
