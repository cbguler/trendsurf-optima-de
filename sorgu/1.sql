-- veri_denetim olcegi: eksik gun ve enstruman sayisi (salt okunur)
with gt as (select p.d, count(*) a from prices p join instruments i using (instrument_id) where p.d >= current_date - 45 and i.instrument_type not in ('CRYPTO', 'FX') group by 1),
g as (select d from gt where a >= 0.5 * (select max(a) from gt)),
e as (select i.instrument_type tur, s.instrument_id, g.d from price_status s join instruments i using (instrument_id) cross join g
  where s.status = 'ok' and i.listed and i.instrument_type not in ('CRYPTO', 'FX') and g.d between s.first_date and s.last_date and not exists (select 1 from prices p where p.instrument_id = s.instrument_id and p.d = g.d))
select tur, count(*) as eksik_gun, count(distinct instrument_id) as enstruman, count(*) filter (where d = date '2026-12-18') as eksik_18, count(*) filter (where d = date '2026-12-21') as eksik_21, (select count(*) from g) as islem_gunu from e group by 1
