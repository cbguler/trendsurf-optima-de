-- veritabani boyutu ve tablo boyutlari (MB), olu/canli satir
select s.relname, pg_total_relation_size(s.relid)/1048576 as toplam_mb, pg_relation_size(s.relid)/1048576 as tablo_mb, pg_indexes_size(s.relid)/1048576 as indeks_mb, s.n_live_tup, s.n_dead_tup
from pg_stat_user_tables s order by 2 desc limit 8;
select pg_database_size(current_database())/1048576 as veritabani_mb;
-- yila gore fiyat satiri ve enstruman sayisi
select extract(year from d)::int as yil, count(*) as satir, count(distinct instrument_id) as enstruman from prices where d >= date '2016-01-01' group by 1 order by 1;
