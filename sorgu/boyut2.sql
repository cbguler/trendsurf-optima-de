-- tablo boyutlari (MB): toplam, tablo, indeks, olu/canli satir
select s.relname, pg_total_relation_size(s.relid)/1048576 as toplam_mb, pg_relation_size(s.relid)/1048576 as tablo_mb, pg_indexes_size(s.relid)/1048576 as indeks_mb, s.n_live_tup, s.n_dead_tup
from pg_stat_user_tables s order by 2 desc limit 25;
select pg_database_size(current_database())/1048576 as veritabani_mb;
-- en buyuk indeksler (MB)
select relname as tablo, indexrelname as indeks, pg_relation_size(indexrelid)/1048576 as mb from pg_stat_user_indexes order by pg_relation_size(indexrelid) desc limit 12;
-- yila gore fiyat satiri ve enstruman sayisi
select extract(year from d)::int as yil, count(*) as satir, count(distinct instrument_id) as enstruman from prices group by 1 order by 1;
-- yila gore gun ici satir
select extract(year from d)::int as yil, count(*) as satir from prices_intraday group by 1 order by 1;
-- fiyat satirlari enstruman turune gore (satir ve enstruman)
select i.instrument_type, count(*) as satir, count(distinct p.instrument_id) as enstruman from prices p join instruments i using (instrument_id) group by 1 order by 2 desc;
-- son fiyati 1 yildan eski enstrumanlar (olu/delist adayi) ve satir sayilari
select count(*) as enstruman, sum(n) as satir from (select instrument_id, max(d) as son, count(*) as n from prices group by 1) z where son < current_date - 365;
-- listelenmemis (listed=false) enstrumanlarin fiyat satiri
select i.listed, count(distinct p.instrument_id) as enstruman, count(*) as satir from prices p join instruments i using (instrument_id) group by 1;
