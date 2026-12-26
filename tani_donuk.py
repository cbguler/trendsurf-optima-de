import os,collections,datetime as dt,psycopg2,fiyat_yukle as F,yahoo_ohlc as Y
from concurrent.futures import ThreadPoolExecutor
c=psycopg2.connect(os.environ["NEON_DB_URL"],connect_timeout=30); c.set_session(readonly=True); k=c.cursor()
k.execute("""with s as (select i.instrument_id,i.mnemonic,i.name,i.instrument_type tur,ps.symbol,x.* from instruments i join price_status ps using(instrument_id) cross join lateral
 (select count(*) n,min(close) a,max(close) b,coalesce(sum(volume),0) v,max(d) son,count(*) filter (where coalesce(volume,0)=0) sifir,count(distinct close) fark from (select d,close,volume from prices p where p.instrument_id=i.instrument_id order by d desc limit 20) q) x
 where i.listed and i.instrument_type not in ('CRYPTO','FX')) select * from s where n>=10 and (fark=1 or v=0)""")
L=k.fetchall(); print("toplam aday",len(L)); print("20 gun ayni kapanis VE hacim 0:",collections.Counter(r[3] for r in L if r[11]==1 and r[8]==0)); print("ayni kapanis, hacim var:",collections.Counter(r[3] for r in L if r[11]==1 and r[8]>0)); print("hacim 0, kapanis degisiyor:",collections.Counter(r[3] for r in L if r[11]>1 and r[8]==0))
k.execute("select max(d) from prices p join instruments i using(instrument_id) where i.instrument_type='CS'"); print("son",k.fetchone()[0])
def bak(r):
    try:
        s=F._oturum(); j=s.get(Y.CHART.format(sym=r[4]),params={"range":"1mo","interval":"1h"},timeout=(10,40)).json(); m=j["chart"]["result"][0]["meta"]; q=j["chart"]["result"][0]["indicators"]["quote"][0]; cl=[x for x in (q.get("close") or []) if x]; v=sum(x or 0 for x in (q.get("volume") or []))
        return r,m.get("regularMarketPrice"),dt.datetime.fromtimestamp(m.get("regularMarketTime",0)).date(),len(cl),len(set(cl)),v,(cl or [None])[-1]
    except Exception as e: return r,None,type(e).__name__,0,0,0,None
D=[r for r in L if r[11]==1 and r[8]==0]
with ThreadPoolExecutor(4) as ex: S=list(ex.map(bak,D[:900]))
canli=[x for x in S if x[4]>1 and x[5]>0]; print("donmus gorunen",len(S),"saatlikte GERCEK islem var",len(canli),"piyasa fiyati %1+ farkli",sum(1 for x in S if x[1] and abs(x[1]/float(x[0][6])-1)>.01))
print(collections.Counter(x[0][3] for x in canli))
for x in sorted(canli,key=lambda x:-abs((x[1] or 0)/float(x[0][6])-1))[:70]:
    r=x[0]; k.execute("select max(d) from prices where instrument_id=%s and (close<>%s or coalesce(volume,0)>0)",(r[0],r[6])); print(r[1],r[2][:28],r[3],"db",r[6],"piyasa",x[1],x[2],"saatlik bar",x[3],"hacim",x[5],"son gercek gun",k.fetchone()[0])
for t in ("BBZA",): k.execute("select d,close,volume from prices p join instruments i using(instrument_id) where mnemonic=%s and (close<>33.4 or volume>0) order by d desc limit 4",(t,)); print(t,k.fetchall()); 
