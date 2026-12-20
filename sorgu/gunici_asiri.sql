-- gun ici veride asiri (hatali olabilir) yuksek/dusuk degerler: kapanisa gore baz puan (100 bp = %1)
with u as (select instrument_id, yil, unnest(gun) as g, unnest(o) as o, unnest(h) as h, unnest(l) as l from prices_intraday where yil >= 2025)
select count(*) as gun, count(*) filter (where h > 1000) as h_10, count(*) filter (where h > 2000) as h_20, count(*) filter (where h > 5000) as h_50, count(*) filter (where h >= 32767) as h_tavan,
       count(*) filter (where l > 1000) as l_10, count(*) filter (where l > 2000) as l_20, count(*) filter (where l > 5000) as l_50, count(*) filter (where l >= 32767) as l_tavan,
       count(*) filter (where abs(o) > 2000) as o_20
from u;
-- en cok asiri yuksek (>%20) gunu olan enstrumanlar
with u as (select instrument_id, yil, unnest(h) as h from prices_intraday where yil >= 2025)
select i.mnemonic, i.name, i.instrument_type, count(*) as asiri_gun, max(u.h) as en_yuksek_bp
from u join instruments i on i.instrument_id = u.instrument_id where u.h > 2000 group by 1, 2, 3 order by 4 desc limit 25;
-- 2026'da en asiri 25 yuksek deger
with u as (select instrument_id, yil, unnest(gun) as g, unnest(o) as o, unnest(h) as h, unnest(l) as l from prices_intraday where yil = 2026)
select i.mnemonic, i.instrument_type, u.g as yilin_gunu, u.o, u.h, u.l
from u join instruments i on i.instrument_id = u.instrument_id order by u.h desc limit 25;
