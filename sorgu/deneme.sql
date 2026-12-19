-- bench_rates arsivinin durumu
select series, count(*) as n, min(d) as ilk, max(d) as son, max(updated_at)::date as guncelleme from bench_rates group by series order by series;
select series, d, value from bench_rates where series = 'HICP_DE' order by d;
-- koruma denemesi (reddedilmeli)
select email from app_users limit 1;
