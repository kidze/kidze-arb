import sys,numpy as np,pandas as pd
WT=sys.argv[1]; f=pd.read_parquet(f'{WT}/fills_2026.parquet').sort_values('t'); n=0
for r in f.itertuples():
    H=np.load(f'{WT}/hl/{r.day}_{r.coin}.npy');R=np.load(f'{WT}/ref/{r.day}_{r.coin}.npy');t=H[:,0]
    s=(t>=r.t-.0005)&(t<=r.t+.0005); a=H[s]; b=H[t<r.t-.0005][-1]; dd=-r.side*np.diff(a[:,1]); u=(a[:,1]*a[:,2]).sum()
    w=(t>=r.t-.0005)&(t<r.t+1); e=H[(t>r.t+1)&(t<r.t+10)]; own=e[e[:,3]==-r.side]
    print(f'{r.day[2:]} {r.coin:8s} {r.side:+d} last {b[1]:.5g} ({r.t-b[0]:.1f}s ago) instant: {s.sum():3d} trades {len(np.unique(a[:,1])):3d} prices ${u:9.0f} {a[0,1]:.5g}->{a[-1,1]:.5g} first vs last {-r.side*(a[0,1]/b[1]-1)*-1:+.2%} steps wrong way {(dd<0).sum()} biggest step {np.abs(np.diff(a[:,1])/a[:-1,1]).max() if len(a)>1 else 0:.2%} | instants in 1s {len(np.unique(t[w]))} | 1-10s later own-side $ {(own[:,1]*own[:,2]).sum():.0f}')
