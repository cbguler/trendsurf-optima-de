"""skor_hesapla.yedek_gereksiz: yedek (schedule) calisma yalniz skorlar yeni yazilmissa atlanir. Yerel veritabani: TEST_DSN; hicbir sey kalici yazilmaz."""
import os
import sys

import psycopg2

import skor_hesapla as H

conn = psycopg2.connect(os.environ["TEST_DSN"]); cur = conn.cursor()
sonuc = []


def ok(kosul, ad):
    sonuc.append(bool(kosul)); print("TAMAM " if kosul else "HATA  ", ad)


cur.execute("update scores set hesaplandi = now() - interval '6 hours'")
ok(H.yedek_gereksiz(cur, "schedule"), "6 saat once yazilmis: yedek atlanir")
ok(not H.yedek_gereksiz(cur, "workflow_dispatch"), "cron-job.org / elle calistirma hic atlanmaz")
cur.execute("update scores set hesaplandi = now() - interval '20 hours'")
ok(not H.yedek_gereksiz(cur, "schedule"), "dunku skor: sabah calismasi olmamis, yedek calisir")
cur.execute("delete from scores")
ok(not H.yedek_gereksiz(cur, "schedule"), "bos tablo: yedek calisir")
conn.rollback(); conn.close()
print(f"{sum(sonuc)}/{len(sonuc)} TAMAM"); sys.exit(0 if all(sonuc) else 1)
