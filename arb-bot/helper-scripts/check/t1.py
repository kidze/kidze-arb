import numpy as np, sim, time
D=r"<data folder>\tardis\wt"
day,sym="2025-01-01","AI16Z"
t0=sim.day_epoch(day)
hl=np.load(f"{D}/hl/{day}_{sym}.npy"); ref=np.load(f"{D}/ref/{day}_{sym}.npy")
t=time.time(); R=sim.compute_R(hl[:,0],hl[:,1],ref[:,0],ref[:,1],t0); print(time.time()-t)
print(np.isnan(R).sum(), R[600], R[40000])
# brute
def brute(s):
    vals=[]
    for q in range(s-600,s):
        sec=t0+q
        ih=np.searchsorted(hl[:,0],sec,'right')-1; ir=np.searchsorted(ref[:,0],sec,'right')-1
        if ih>=0 and ir>=0: vals.append(hl[ih,1]/ref[ir,1])
    return np.median(vals) if len(vals)>=300 else np.nan
for s in (600,601,1000,40000,86399): print(s,R[s],brute(s))
