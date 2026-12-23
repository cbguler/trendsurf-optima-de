select i.mnemonic, i.instrument_type, p.d, p.close, p.volume from prices p join instruments i using (instrument_id)
where p.d >= date '2026-12-15' and i.mnemonic in ('XDWU', 'UEFF', 'XIFE', 'SJJ') order by 1, 3
