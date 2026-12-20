-- 2024-01-02 ilk kapanis -> 2024-12-30 son kapanis getirisi: MSCI World (EUNL) kac numara, kac enstruman ondan fazla getirdi
with ilk as (
  select i.instrument_id, i.mnemonic, i.isin, i.instrument_type,
         (select close from prices p where p.instrument_id = i.instrument_id and p.d >= date '2024-01-02' and p.d <= date '2024-01-10' order by p.d limit 1) as f0,
         (select close from prices p where p.instrument_id = i.instrument_id and p.d <= date '2024-12-30' and p.d >= date '2024-12-20' order by p.d desc limit 1) as f1
  from instruments i where i.listed
), g as (
  select *, (f1 / f0 - 1) * 100 as getiri from ilk where f0 > 0 and f1 > 0
), m as (select getiri as msci from g where isin = 'IE00B4L5Y983')
select (select count(*) from g) as olculen,
       (select msci from m) as msci_getiri,
       (select count(*) from g, m where g.getiri > m.msci) as msciden_cok_getiren,
       (select count(*) from g, m where g.getiri > m.msci and g.instrument_type = 'CS') as bunlardan_hisse,
       (select count(*) from g, m where g.getiri > m.msci and g.instrument_type = 'CRYPTO') as bunlardan_kripto,
       (select count(*) from g where getiri > 100) as yuzde100_ustu;
