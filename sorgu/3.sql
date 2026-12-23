-- yoklama icin ornek semboller
select instrument_type, string_agg(mnemonic, ',' order by h) as kodlar from (
  select i.instrument_type, i.mnemonic, md5(i.instrument_id::text) h, row_number() over (partition by i.instrument_type order by md5(i.instrument_id::text)) n
  from instruments i join price_status s using (instrument_id) where s.status = 'ok' and s.last_date >= date '2026-12-21' and i.instrument_type not in ('CRYPTO', 'FX')) x
where n <= 40 group by 1
