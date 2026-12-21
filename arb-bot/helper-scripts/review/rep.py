from lib import *
import final
# the report function on a stand-in test window INSIDE 2025 (second half), to see that it works and what it measures
p=grid.load(); c=json.load(open("subset.json"))[0]; mid=int(pd.Timestamp("2025-07-01").timestamp()*1000)
r=final.report(p,{**c,"venues":[2,3,4]},AX_NEW,coef,mid,grid.DEV1,mid); print("window starts",pd.to_datetime(r["base"]["T"][0],unit="ms"),"first entry",pd.to_datetime(r["trades"].t_in.min(),unit="ms"))
# who carries the costs of the one-bar transfer, and how often a closed coin comes straight back
full=sim.run(p,sim.Cfg(venues=(2,3,4),**c),coef); t=full["trades"].sort_values("t_in"); x=t.merge(t,on=["coin","long","short"],suffixes=("","2")); x=x[(x.t_in2>=x.t_out)&(x.t_in2<=x.t_out+6*14400000)]
print("trades",len(t),"reopened on the same pair within a day",x.drop_duplicates(["coin","long","short","t_in"]).shape[0],"median days",((t.t_out-t.t_in)/8.64e7).median())
