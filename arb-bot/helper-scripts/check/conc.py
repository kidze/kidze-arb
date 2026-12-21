import pandas as pd, numpy as np
b=pd.read_parquet(r"<data folder>\check\detail_after_rule9.parquet")
b['hold']=b.exit_time-b.t
pd.set_option('display.width',250)
for y,g in b.groupby('year'):
    print(y,'fills',len(g),'usd<100:',(g.usd<100).sum(),'single trade in window:',(g.ntr==1).sum(),'first trade<$50:',(g.first_usd<50).sum(),'hold>600s:',(g.hold>600).sum(),'usd==2000:',(g.usd>=2000).sum(),'median usd',g.usd.median())
    print(' dollars by coin-day top:'); print((g.assign(dol=g.result*g.usd).groupby(['day','coin']).dol.sum().sort_values(ascending=False).head(6)).round(1).to_string())
    print(' distinct coin-days with fills',g.groupby(['day','coin']).ngroups,'distinct coins',g.coin.nunique())
    top=g.assign(dol=g.result*g.usd).sort_values('dol',ascending=False)
    print(' gross',top.dol.sum().round(1),'top5 share',(top.dol.head(5).sum()/top.dol.sum()).round(3),'gross w/o fills usd<100:',top[top.usd>=100].dol.sum().round(1))
    print(' hold>600 rows:'); print(g[g.hold>600][['day','coin','side','usd','result','hold']].to_string())
# fills during same-second bursts: how many fills within the same coin-day clustered
b['dol']=b.result*b.usd
print(b.groupby('year').apply(lambda g: pd.Series({'sum_dol_ex_best_coinday':g.dol.sum()-g.groupby(['day','coin']).dol.sum().max()})))
