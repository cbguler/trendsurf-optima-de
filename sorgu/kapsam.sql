select i.instrument_type, count(*) as enstruman, count(*) filter (where m.ilk <= date '2024-01-02') as ilk_2024_ocak_oncesi, count(*) filter (where m.ilk <= date '2025-01-02') as ilk_2025_ocak_oncesi, min(m.ilk) as en_eski, max(m.son) as en_yeni, round(avg(m.gun)) as ort_gun
from instruments i join (select instrument_id, min(d) as ilk, max(d) as son, count(*) as gun from prices group by instrument_id) m on m.instrument_id = i.instrument_id
where i.listed group by i.instrument_type order by 2 desc;
select count(*) as listed_toplam, count(*) filter (where not listed) as listelenmeyen from instruments;
select count(*) as satir, min(d) as ilk, max(d) as son, count(distinct instrument_id) as enstruman from prices where d >= date '2023-10-01';
select count(*) as fx_satir, min(d) as ilk, max(d) as son from fx_rates;
select table_name from information_schema.tables where table_schema = 'public' order by 1;
