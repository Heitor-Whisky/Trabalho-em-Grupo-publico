import polars as pl, math, json
ROOT=r"C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
CH=ROOT+"/data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{}.parquet"
# id, ticker, entry, exit, events [(ex_date, D per share pre-event, share_ratio)]
cases=[
 ("E04-01","BRAP3","2014-04-01","2014-06-30",[("2014-04-29",0.330422717+0.419240612,1.0)],0.11221590998971576,0.06158775925283955),
 ("E04-02","BRAP3","2020-10-01","2021-01-04",[("2020-11-12",1.038798995+0.782471970,1.0)],0.5975960684503356,0.5307397057689387),
 ("E04-03","CSNA3","2013-10-01","2014-01-02",[("2013-11-14",0.27435405+0.06858851,1.0)],0.5908092410279722,0.5356817686476285),
 ("E04-04","VLID3","2025-01-02","2025-03-31",[("2025-03-14",1.57550924,1.0)],0.16310138321567247,0.10541871219018462),
 ("E04-04b","VLID3","2025-01-02","2025-03-31",[("2025-03-14",0.39387731,1.0)],0.16310138321567247,0.10541871219018462),
 ("E04-05","TPIS3","2023-04-03","2023-06-30",[("2023-04-28",0.0458966269653469,0.25)],0.24513338803182516,0.2991066843737409),
 ("E04-06","LEVE3","2014-04-01","2014-06-30",[("2014-04-24",0.6984873955+0.1253789352,1.0)],-0.024477922938749175,0.0072202799461358325),
 ("E04-07","CYRE3","2015-04-01","2015-06-30",[("2015-04-29",0.414990696,1.0)],-0.2807307637405707,-0.2584090229572359),
 ("E04-08","GRND3","2017-04-03","2017-06-30",[("2017-04-13",0.432306667+0.061832683,1.0),("2017-05-03",0.099763077+0.229714663,1.0)],0.15081337148184382,0.17275327906215954),
 ("E04-09","HBOR3","2026-01-02","2026-03-31",[("2026-01-06",0.13188276162,1.0)],-0.04820637556744811,-0.0015912510311368866),
]
out=[]
for cid,tk,en,ex,evs,ry,rb in cases:
    yrs=sorted({int(en[:4]),int(ex[:4])})
    df=pl.concat([pl.scan_parquet(CH.format(y)).filter((pl.col('ticker')==tk)&(pl.col('market_type_code')=='010')).select(['date','ticker','bdi_code','close_raw','close_per_unit','quote_factor','quantity','trades_count','share_spec','dist_number','low']).collect() for y in yrs]).sort('date')
    df=df.with_columns(pl.col('date').cast(pl.Utf8))
    w=df.filter((pl.col('date')>=en.replace('-',''))|(pl.col('date')>=en))
    d={r['date'][:10] if '-' in r['date'] else r['date'][:4]+'-'+r['date'][4:6]+'-'+r['date'][6:8]:r for r in df.iter_rows(named=True)}
    dates=sorted(d)
    if en not in d or ex not in d: print(cid,'missing endpoint',en in d, ex in d); continue
    pe=d[en]['close_per_unit']; px=d[ex]['close_per_unit']
    fac=1.0; det=[]
    nshares=1.0
    for exd,D,ratio in evs:
        i=dates.index(exd); prev=dates[i-1]; pp=d[prev]['close_per_unit']
        f=1/(1-D/pp)
        fac*=f; nshares*=ratio
        det.append(dict(ex=exd,prev=prev,prev_close=pp,D=D,frac=D/pp,ex_close=d[exd]['close_per_unit'],ex_spec=d[exd]['share_spec'],prev_spec=d[prev]['share_spec'],dist_prev=d[prev]['dist_number'],dist_ex=d[exd]['dist_number']))
    R=px*nshares/pe*fac-1
    Radd=None
    out.append(dict(id=cid,ticker=tk,entry=en,exit=ex,p_entry=pe,p_exit=px,vol_entry=d[en]['quantity'],vol_exit=d[ex]['quantity'],bdi_entry=d[en]['bdi_code'],bdi_exit=d[ex]['bdi_code'],ret_indep=R,ret_b3=rb,ret_yahoo=ry,diff_pp_vs_b3=(R-rb)*100,events=det))
for o in out:
    print(o['id'],o['ticker'],o['entry'],o['exit'],'Pe',o['p_entry'],'Px',o['p_exit'],'vol',o['vol_entry'],o['vol_exit'],'bdi',o['bdi_entry'],o['bdi_exit'],'| indep %.4f%% | B3 %.4f%% | Yahoo %.4f%% | dif %.5f pp'%(o['ret_indep']*100,o['ret_b3']*100,o['ret_yahoo']*100,o['diff_pp_vs_b3']))
    for e in o['events']: print('    ',e)
json.dump(out,open('recalc_out.json','w'),indent=1,default=str)
