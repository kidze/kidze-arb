import numpy as np, pandas as pd, sim
Dir=r"<data folder>\tardis\wt"
b=pd.read_parquet(r"<data folder>\check\detail_after_rule9.parquet").sort_values('result').reset_index(drop=True)
sel=pd.concat([b.head(10),b.tail(10)])
pd.set_option('display.width',250)
for _,r in sel.iterrows():
    hl=np.load(f"{Dir}/hl/{r.day}_{r.coin}.npy"); ref=np.load(f"{Dir}/ref/{r.day}_{r.coin}.npy")
    t0=sim.day_epoch(r.day); R=r.Rfill
    ht=hl[:,0]; rt=ref[:,0]
    def hlp(t): return hl[max(np.searchsorted(ht,t,'right')-1,0),1]
    def rfp(t): return ref[max(np.searchsorted(rt,t,'right')-1,0),1]*R
    t=r.t
    m=(ht>=t-1)&(ht<t+1)
    seg=hl[m]
    fairs=rfp(t-0.1)
    # HL price move: before (30s) vs fill-trade, and after 30s
    print(f"\n== {r.day} {r.coin} side {r.side:+d} res {r.result:+.4f} usd {r.usd:.0f} (first trade ${r.first_usd:.1f}, {r.ntr} trades in window) t={t-t0:.3f}s into day, hold {r.exit_time-t:.1f}s")
    print(f" order {r.price:.6g}  fair(REF*R) {fairs:.6g} ; HL last 60s before: {hlp(t-60):.6g}, 5s before {hlp(t-5):.6g}, 0.1s before {hlp(t-0.01):.6g}; HL exit avg {r.hl_exit:.6g}; REF*R 60s before {rfp(t-60):.6g} 5s before {rfp(t-5):.6g} at fill {rfp(t):.6g} +10s {rfp(t+10):.6g} ; hedge px {r.ref_hedge*R:.6g} exit {r.ref_exit*R:.6g}")
    print(" HL trades +-1s of fill (dt, px, usd, side):",[(round(x[0]-t,3),x[1],round(x[1]*x[2],1),int(x[3])) for x in seg[:12]])
    # number of HL trades & ref trades in +-60s
    print(" counts +-60s: HL",int(((ht>=t-60)&(ht<t+60)).sum()),"REF",int(((rt>=t-60)&(rt<t+60)).sum()),"; prev HL trade gap before first fill trade (s):",round(t-ht[max(np.searchsorted(ht,t,'left')-1,0)],2))
