-- son islem gunlerinde tur basina fiyati olan enstruman sayisi
select p.d, i.instrument_type, count(*) as adet, count(*) filter (where coalesce(p.volume, 0) = 0) as hacimsiz
from prices p join instruments i using (instrument_id)
where p.d >= date '2026-12-14' and i.instrument_type not in ('CRYPTO', 'FX') group by 1, 2 order by 2, 1
