# content\A1

A1 seviyesi içerik paketi. Uygulama açılışında `database/sqlite/content_importer.py` ile veritabanına aktarılır.

## Dosyalar

- `lessons.json`: 4 ünite, 12 ders. Her ders bölümler (metin, tablo, diyalog, ipucu) ve alıştırmalar içerir.
- `grammar.json`: 8 gramer konusu. Açıklama, örnekler (Almanca / Türkçe), sık yapılan hatalar ve alıştırmalar.

## Alan kuralları

- `unit_id`: küçük harf, rakam ve tire (örn. `a1-u1`). `unit_order` ünitelerin sırasını belirler.
- `order_number`: ünite içinde (dersler) veya seviye içinde (gramer) benzersiz sıra.
- Alıştırma: `question`, 2–4 `options`, `answer` (seçenek dizini, 0'dan başlar), `explanation`.
- Bölüm `type` değerleri: `text`, `table` (her satır başlık sayısı kadar hücre içermeli), `dialogue`, `tip`.
- `package_version`: paket sürümü; ilerlemeyi etkilemez.

## Kurallar

- Paket doğrulanmadan veritabanına hiçbir şey yazılmaz. Hata varsa günlüğe yazılır ve uygulama açılmaya devam eder.
- Aktarım tekrarlanabilir: aynı paket yeniden aktarıldığında kayıtlar güncellenir, çoğalmaz.
- İlerleme, ders kimliğine değil `seviye + ünite + sıra` anahtarına bağlıdır; bu sayede eşitleme sunucuda da çalışır.
- Bir ders veya konu, tüm alıştırmalar doğru yanıtlandıktan sonra tamamlanabilir.

## Sınırlar

- A2 ve B1 içerikleri Aşama 7 ve 8'de eklenecek.
- Kelime listesi Aşama 9'da, sınavlar Aşama 12'de eklenecek.
