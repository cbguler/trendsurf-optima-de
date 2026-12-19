select column_name, data_type from information_schema.columns where table_name = 'prices' order by ordinal_position;
select column_name, data_type from information_schema.columns where table_name = 'corporate_actions' order by ordinal_position;
select kind, count(*) as adet, min(d) as ilk, max(d) as son from corporate_actions group by 1 order by 2 desc;
select * from corporate_actions where kind <> 'dividend' order by d desc limit 12;
