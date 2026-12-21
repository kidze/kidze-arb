from lib import *
AX={"old":AX_OLD,"new":AX_NEW}[sys.argv[2]]
g=pd.read_parquet(sys.argv[1]); g["venues"]=[tuple(v) for v in g.venues]; ks=list(AX)
pd.set_option("display.width",250); pd.set_option("display.max_columns",50)
b=g[g.variant=="base"].reset_index(drop=True); ch=grid.choose(b,AX); print(len(b),"never liq",(b.liq==0).sum(),"candidates",len(ch)); print(ch[ks+["cagr","dd","near_median","near_worst","near_n","trades","trims","fund","gap","fees","slip","gross"]].head(5).round(2).to_string())
c0=ch.iloc[0]
rows=[]
for v,h in g.groupby("variant",sort=False):
    h=h.reset_index(drop=True); c=grid.choose(h,AX); s=h[np.logical_and.reduce([h[k]==c0[k] for k in ks])].iloc[0]; d=h.cagr-b.cagr
    rows.append(dict(variant=v,chosen_base=s.cagr,dd=s.dd,liq=s.liq,trades=s.trades,d_med=d.median(),d_min=d.min(),d_max=d.max(),med=h.cagr.median(),n_safe=(h.liq==0).sum(),n_cand=len(c),own_pick=c.iloc[0].cagr if len(c) else np.nan,own_near=c.iloc[0].near_median if len(c) else np.nan,own=str([round(float(c.iloc[0][k]),2) for k in ks]) if len(c) else ""))
print(pd.DataFrame(rows).round(2).to_string())
