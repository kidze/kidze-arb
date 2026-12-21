from lib import *
g=pd.concat([pd.read_parquet(f) for f in sys.argv[1:]]).reset_index(drop=True); nn=json.load(open("subset.json")); n=len(nn); near=len(nn)-61 if len(nn)>61 else 12
b=g[g.variant=="base"].cagr.values[:n]; bl=g[g.variant=="base"].liq.values[:n]; safe=bl==0
print("base chosen",round(b[0],2)); rows=[]
for v,h in g.groupby("variant",sort=False):
    h=h.iloc[:n]; d=h.cagr.values-b; rows.append(dict(variant=v,chosen=h.cagr.iloc[0],dd=h.dd.iloc[0],liq=h.liq.iloc[0],d_chosen=d[0],d_median_all=np.median(d),d_median_safe=np.median(d[safe]),liquidated=int((h.liq>0).sum()),newly_liq=int(((h.liq.values>0)&safe).sum()),no_longer=int(((h.liq.values==0)&~safe).sum())))
print("safe settings in subset",safe.sum(),"of",n); pd.set_option("display.width",220); print(pd.DataFrame(rows).round(2).to_string())
