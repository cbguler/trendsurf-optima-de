-- gun ici tablo: yila gore satir (enstruman-yil) ve toplam gun sayisi
select yil, count(*) as satir, sum(cardinality(gun)) as gun_sayisi from prices_intraday group by 1 order by 1;
-- listeli enstrumanlar: bugunku 20 gunluk ortalama ciro (EUR) sinifina gore enstruman ve fiyat satiri
with n as (select instrument_id, count(*) as satir from prices group by 1),
s as (select i.instrument_id, i.instrument_type as tur, n.satir,
        (select avg(case when i.instrument_type = 'CRYPTO' then volume else close * volume end) from (select close, volume from prices where instrument_id = i.instrument_id order by d desc limit 20) z) as ciro
      from instruments i join n using (instrument_id) where i.listed)
select case when ciro is null then '0 yok' when ciro < 100 then '1 <100' when ciro < 1000 then '2 <1.000' when ciro < 2000 then '3 <2.000' when ciro < 10000 then '4 <10.000' when ciro < 100000 then '5 <100.000' else '6 >=100.000' end as ciro_sinifi,
       count(*) as enstruman, sum(satir) as satir, round(100.0 * sum(satir) / (select sum(satir) from n), 1) as satir_yuzde
from s group by 1 order by 1;
-- ayni siniflar enstruman turune gore
with n as (select instrument_id, count(*) as satir from prices group by 1),
s as (select i.instrument_id, i.instrument_type as tur, n.satir,
        (select avg(case when i.instrument_type = 'CRYPTO' then volume else close * volume end) from (select close, volume from prices where instrument_id = i.instrument_id order by d desc limit 20) z) as ciro
      from instruments i join n using (instrument_id) where i.listed)
select tur, case when ciro is null or ciro < 2000 then 'ciro <2.000 (yuklenmeyen)' else 'ciro >=2.000' end as sinif, count(*) as enstruman, sum(satir) as satir
from s group by 1, 2 order by 1, 2;
