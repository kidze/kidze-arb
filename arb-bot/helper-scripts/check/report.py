import pandas as pd, numpy as np, heapq
Dir=r"<data folder>\tardis\wt"
OUT=r"<data folder>\check"
a=pd.read_parquet(f"{OUT}/detail_raw_all.parquet")
st=pd.read_parquet(f"{OUT}/detail_stats.parquet")
print(st.drop(columns=['day','coin']).sum())
a=a.sort_values(['t','coin','side'],kind='stable').reset_index(drop=True)
a['year']=a.day.str[:4]
keep=[]
for y,g in a.groupby('year'):
    h=[]
    for idx,r in g.iterrows():
        while h and h[0]<=r.t: heapq.heappop(h)
        if len(h)<7:
            heapq.heappush(h,r.exit_time); keep.append(idx)
b=a.loc[keep].copy()
b['dollars']=b.result*b.usd
print("before rule9",a.groupby('year').size().to_dict(),"after",b.groupby('year').size().to_dict())
rows=[]
for y in ('2025','2026'):
    m=pd.read_parquet(f"{Dir}/meta_{y}.parquet")
    mm=m[(m.past>=200000)&(~m.sym.str.contains(":"))]
    S=mm.groupby('day').moves5.sum()
    days=sorted(m.day.unique())
    g=b[b.year==y]
    F=g.groupby('day').usd.sum().reindex(days).fillna(0)
    P=g.groupby('day').dollars.sum().reindex(days).fillna(0)
    S=S.reindex(days).fillna(0)
    cost=0.0005*np.maximum(0,2*S-2*F)+1
    net=P-cost
    rows.append(dict(year=y,fills=len(g),pos_share=(g.result>0).mean(),mean_res=g.result.mean(),worst=g.result.min(),best=g.result.max(),
        gross=P.sum(),costs=cost.sum(),net=net.sum(),ndays=len(days),net_per_day=net.sum()/len(days),filled_usd=F.sum(),
        days_with_fills=int((F>0).sum())))
    print(pd.DataFrame({'S':S,'F':F,'P':P,'cost':cost,'net':net}).round(2).to_string())
print(pd.DataFrame(rows).T.to_string())
out=b[['day','coin','side','t','price','usd','exit_time','result']]
out.to_parquet(f"{OUT}/fills_independent.parquet")
b.to_parquet(f"{OUT}/detail_after_rule9.parquet")
print(b.groupby('year').side.value_counts())
print(b.sort_values('result').head(10)[['day','coin','side','t','price','usd','result','first_usd','ntr','npieces','remainder','Rfill']].to_string())
print(b.sort_values('result').tail(10)[['day','coin','side','t','price','usd','result','first_usd','ntr','npieces','remainder','Rfill']].to_string())
print(b.result.describe())
