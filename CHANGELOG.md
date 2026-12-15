# Değişiklik Günlüğü

Bu dosya [Keep a Changelog](https://keepachangelog.com/tr/1.1.0/) biçimini izler ve sürümler [Anlamsal Sürümleme](https://semver.org/lang/tr/) kurallarına uyar.

## [Unreleased]

### Eklendi
- `.github/workflows/build-release.yml`: `v*` etiketinde EXE ve kurulum dosyası derlenir, SHA-256 yazılır, yapıcı olarak yüklenir (imzasız, yayın yapmaz).

### Düzeltildi
- README sürüm ve durum bilgisi güncel hâle getirildi; yayın adımları GitHub Releases ile uyumlu.

## [0.19.0] - 2026-12-15

### Eklendi
- Başarılar ekranı: 7 başarı, gerçek ders, gramer, kelime, sınav, seri ve çalışma süresi kayıtlarına göre hesaplanır (`core/achievements.py`, `database/sqlite/achievement_stats.py`).
- Güncellemeler sayfası: uygulama ve içerik güncellemeleri tek yerde.
- Zorunlu güncelleme kapısı: açılışta zorunlu sürüm varsa pencere kilitlenir; "Şimdi güncelle" ya da "Kapat" sunulur (`ui/updates/mandatory_gate.py`).
- `tools/build_content_package.py`: seviye içerik paketi (zip) ve SHA-256 üretir.
- İçerik paketleri 1.0.0 (A1, A2, B1) `content-1.0.0` sürümünde yayınlandı.

### Değişti
- Ayarlar'daki güncelleme kartları Güncellemeler sayfasına taşındı.
- Tüm menü bölümleri gerçek işlevlere bağlandı; yer tutucu sayfa kalmadı.

## [0.18.0] - 2026-12-15

### Eklendi
- PyInstaller tarifi (`DeutschMaster.spec`, onedir) ve Inno Setup kurulum betiği (`installer/DeutschMaster.iss`, kullanıcı klasörüne kurulum, sessiz mod).
- `tools/sign_release.py`: Ed25519 anahtar üretme ve kurulum dosyası imzalama.
- Güncelleme açık anahtarı tanımlandı (`config/update_keys.py`).
- EXE çalışırken Supabase bilgileri için herkese açık publishable varsayılanı (ortam değişkeni öncelikli).
- Testler: `tests/test_release_build.py` (12) (toplam 316 test).

### Düzeltildi
- `tools/sign_release.py` tools/ klasöründen çalıştırıldığında proje paketlerini bulamıyordu.

## [0.17.0] - 2026-12-15

### Eklendi
- `tests/test_e2e_flows.py` (6 test): içerik denetimi-indirme-kurulum zinciri, imzalı uygulama güncellemesi zinciri, Ayarlar'ın yeni servislere bağlanması (toplam 304 test).

## [0.16.0] - 2026-12-15

### Eklendi
- Uygulama (EXE) güncelleme altyapısı: `app_versions` denetimi, https indirme, SHA-256 ve Ed25519 imza doğrulaması, sessiz kurulum başlatma.
- `core/update_signature.py`, `updater/update_service.py`, Ayarlar'da "Uygulama güncellemesi" kartı.
- Zorunlu güncelleme işareti (`is_mandatory` ya da `minimum_version`).
- Testler: `tests/test_app_update.py` (20), `tests/test_app_update_card.py` (2).

### Not
- Açık anahtar henüz tanımlı değil (`config/update_keys.py`); anahtar yokken güncelleme kurulmaz.

## [0.15.0] - 2026-12-15

### Eklendi
- GitHub Actions: `ci.yml` (push ve pull request'te test ve duman testi) ve `release-check.yml` (`v*` etiketinde sürüm eşleşmesi ve test). İzinler yalnızca okuma; sır kullanılmaz.
- Dependabot: pip ve GitHub Actions için haftalık güncelleme.
- `tests/test_repo_hygiene.py`: sır sızıntısı, service_role kullanımı, `.gitignore` ve iş akışı güvenliği denetimi (toplam 276 test).
- `requirements-dev.txt`: `pyyaml` (yalnızca testler).

## [0.14.0] - 2026-12-15

### Eklendi
- İçerik güncelleme sistemi: her seviye paketi sürüm taşır (`CONTENT_VERSION`); indirilen içerik paketlenmiş içerikten kesinlikle yeniyse onu kullanılır.
- `core/content_updates.py`: sunucudan sürüm denetimi (oturum belirteciyle) ve yükleme; yükleme https, SHA-256, güvenli zip açma, sürüm ve içerik doğrulamasından geçmeden hedef klasöre dokunmaz.
- Ayarlar'da "İçerik güncellemesi" kartı.
- Testler: `tests/test_content_updates.py` (23), `tests/test_content_update_card.py` (2) (toplam 267 test).

### Değişti
- Açılışta içerik klasörü `resolve_level_dir()` ile seçilir; sınav ve alıştırma paketleri de aynı kuralı izler.

## [0.13.0] - 2026-12-15

### Eklendi
- Yönetici paneli (Profil ekranından açılır, yalnızca sunucu yönetici rolünü doğrularsa görünür): duyuru oluşturma ve yayınlama/kapatma, kullanıcı rolü değiştirme, denetim günlüğü.
- Migration `20261215100400_admin_panel.sql`: rol değişiklikleri denetim günlüğüne yazılır.
- `core/admin_service.py`: yönetici işlemleri; yetkisiz güncellemeler 0 satır olarak fark edilip hata gösterilir; kendi yönetici yetkini kaldırma engellenir.
- `SupabaseClient.table()`: PostgREST tablo istekleri.
- Testler: `tests/test_admin_panel_sql.py` (7, gerçek PostgreSQL), `tests/test_admin_panel.py` (17) (toplam 242 test).

## [0.12.0] - 2026-12-15

### Eklendi
- Sınavlar: her seviyede 10 soruluk sınav (`content/<seviye>/exams.json`). Tüm sorular cevaplanmadan sonuç verilmez; sonuç kaydedilir ve eşitleme kuyruğuna girer.
- İstatistikler: seviye bazlı ilerleme, çalışma süresi, sınav ortalaması ve geçmişi (`database/sqlite/statistics.py`).
- İçe aktarıcı `exams.json` dosyasını doğrular ve yükler.
- `tests/test_exams.py`: 16 test (toplam 218 test).

### Değiştirildi
- Gezinmede Sınavlar ve İstatistikler etkinleştirildi. Başarılar bekleyen olarak kaldı.

## [0.11.0] - 2026-12-15

### Eklendi
- Okuma, Yazma ve Çeviri alıştırmaları (A1, A2, B1): her seviyede 2 okuma metni, 3 yazma görevi, 6 çeviri cümlesi (`content/<seviye>/practice.json`).
- `core/practice.py`: paket yükleme ve doğrulama; yazmada kelime aralığı ve zorunlu kalıp, çeviride kabul edilen cevap denetimi.
- `tests/test_practice.py`: 28 test (toplam 202 test).

### Değiştirildi
- Gezinmede Okuma, Yazma ve Çeviri etkinleştirildi.

## [0.10.0] - 2026-12-15

### Eklendi
- Dinleme ve Konuşma ekranı: 35 ders diyaloğu (A1, A2, B1) Almanca sesle okunur; satır satır dinleme, tüm diyaloğu dinleme, çeviriyi göster/gizle, önceki/sonraki satır.
- `core/speech.py`: Windows konuşma motoru (WinRT/SAPI) üzerinden Almanca metinden sese. Almanca ses yoksa uygulama bunu açıkça bildirir ve ses düğmelerini devre dışı bırakır.
- `tests/test_speaking.py`: 15 test (toplam 174 test).

### Değiştirildi
- Gezinmede "Dinleme" ve "Konuşma" öğeleri etkin; ikisi de aynı ekranı açar, başlık moda göre değişir.

## [0.9.0] - 2026-12-15

### Eklendi
- Kelime paketleri: `content/A1/vocabulary.json`, `content/A2/vocabulary.json`, `content/B1/vocabulary.json` (seviye başına 24 kelime; isimler için artikel zorunlu).
- İçe aktarıcı kelime dosyasını doğrular ve idempotent olarak yükler.
- Kelime Öğren ekranı: seviye filtresi, Almanca/Türkçe arama, öğrenme durumu ve örnek cümle.
- Flashcard ekranı: 20 kelimelik set; önce tekrar zamanı gelen kelimeler, sonra yeniler.
- Günlük Tekrar ekranı: bugün tekrar zamanı gelen en fazla 50 kelime.
- `tests/test_vocabulary.py`: 24 test (toplam 159 test).

### Değiştirildi
- Gezinmede Kelime Öğren, Flashcard ve Günlük Tekrar etkinleştirildi.

## [0.8.0] - 2026-12-15

### Eklendi
- B1 içerik paketi (`content/B1/`): 4 ünite, 12 ders ve 8 gramer konusu (Konjunktiv II, Relativsätze, Passiv, obwohl / damit, Futur I, Genitiv edatları, Reflexivpronomen, Konnektoren). Toplam 60 alıştırma.
- B1 Seviyesi ekranı: A1 ve A2 ile aynı yapıda.
- "Almanca Öğren" ekranında A1, A2 ve B1 kartları; Gramer Merkezi'nde üç seviye seçilebilir.
- Testler: B1 paket doğrulaması, üç seviyenin listelenmesi, B1 ders ekranı (toplam 135 test).

### Değiştirildi
- Gezinme: B1 Seviyesi artık işlevsel; tüm seviyeler (A1, A2, B1) etkin.
- "Almanca Öğren" ekranındaki açılış aşaması kartı kaldırıldı; her seviye ilerleme göstergesiyle gösteriliyor.

## [0.7.0] - 2026-12-15

### Eklendi
- A2 içerik paketi (`content/A2/`): 4 ünite, 12 ders ve 8 gramer konusu (Perfekt, modal fiiller, Dativ, Dativ edatları, Komparativ ve Superlativ, weil cümlesi, bağlaçlar). Toplam 60 alıştırma.
- A2 Seviyesi ekranı: A1 ile aynı yapıda ders listesi ve ders görünümü.
- Gramer Merkezi'ne seviye seçici: A1 ve A2 konuları ayrı listelenir.
- "Almanca Öğren" ekranında A1 ve A2 kartları.
- Testler: A2 paket doğrulaması, seviyeler arası ayrım, seviye seçici, A2 ders ekranı (toplam 133 test).

### Değiştirildi
- Gezinme: A2 Seviyesi ve Gramer Merkezi artık işlevsel; B1 hâlâ yer tutucu.
- `ContentRepository.levels_with_content()`: içerik olan seviyeleri döndürür.

## [0.6.0] - 2026-12-15

### Eklendi
- A1 içerik paketi (`content/A1/`): 4 ünite, 12 ders (metin, tablo, diyalog, ipucu, alıştırma) ve 8 gramer konusu (açıklama, örnekler, sık hatalar, alıştırma).
- İçerik doğrulayıcı ve içe aktarıcı (`database/sqlite/content_importer.py`): geçersiz paket veritabanına hiç yazılmaz; aktarım tekrarlanabilir.
- İçerik okuma katmanı (`database/sqlite/content_repository.py`): yalnızca yayımlanmış içerik, tamamlanma durumu, önceki/sonraki gezinme, ilerleme özeti.
- "Almanca Öğren" özeti (`ui/learning/learn_page.py`): seviye ilerlemesi ve bölümlere geçiş.
- A1 Seviyesi ekranı (`ui/learning/lessons_page.py`): üniteye göre ders listesi, ders görünümü, önceki/sonraki.
- Gramer Merkezi ekranı (`ui/learning/grammar_page.py`): konu listesi ve konu görünümü.
- Alıştırma seti (`ui/learning/exercise_set.py`): çoktan seçmeli sorular, anlık geri bildirim; tüm sorular doğru olmadan tamamlama açılmaz.
- Testler: `tests/test_content.py` (16 test) ve `tests/test_learning_ui.py` (6 test).

### Değiştirildi
- `main.py`: açılışta `content/` altındaki seviye paketlerini yükler; hata olursa uygulama çalışmaya devam eder.
- Menüde "Almanca Öğren", "A1 Seviyesi" ve "Gramer Merkezi" artık işlevsel; A2 ve B1 hâlâ yer tutucu.
- Ana sayfadaki ilerleme göstergeleri artık gerçek ders ve gramer verisinden beslenir.

### Bilinen sınırlar
- Offscreen testlerde bu ortamda font yüklü olmadığı için metinler kutu olarak görünür; gerçek Windows'ta görünüm ayrıca kontrol edilmeli.
- Tamamlama koşulu (tüm alıştırmalar doğru) arayüz katmanında uygulanır; depo katmanı yalnızca tamamlamayı kaydeder.

## [0.5.0] - 2026-12-15

### Eklendi
- Hesap sistemi (`core/supabase_client.py`, `core/account_service.py`): e-posta ile kayıt, giriş, çıkış ve şifre sıfırlama. Supabase Auth REST uç noktaları httpx ile çağrılır; yalnızca publishable anahtar kullanılır.
- Oturum saklama (`core/session_store.py`): yalnızca yenileme jetonu, Windows Credential Manager'da (keyring) tutulur. Erişim jetonu bellekte kalır ve süresi dolunca otomatik yenilenir.
- Yerel eşitleme kuyruğu (`sync_outbox` tablosu): ders, gramer, çalışma, sınav ve kelime değişiklikleri aynı işlemde kuyruğa yazılır. Ayar değişikliklerinde yalnızca son değer tutulur.
- Eşitleme servisi (`database/sqlite/sync_service.py`): önce gönderim (başarısızsa kuyruk korunur), sonra sunucudan çekip birleştirme. Hesap sahipliği: bir cihazdaki yerel veri ilk giriş yapan hesaba bağlanır; başka hesap reddedilir.
- Sunucu fonksiyonları (`supabase/migrations/20261215100300_sync_functions.sql`): `sync_push` (toplu gönderim, idempotent) ve `sync_pull` (yalnızca çağıranın verisi). `SECURITY INVOKER` ile RLS geçerlidir; anonim erişim kapalıdır.
- Profil ekranı (`ui/profile/profile_page.py`): misafir/hesap durumu, giriş-kayıt, şifre sıfırlama, şimdi eşitle. Ağ işlemleri arka planda çalışır (`ui/background.py`).
- Açılışta kayıtlı oturum varsa sessizce eşitleme yapılır; hata olursa uygulama misafir gibi çalışmaya devam eder.
- Testler: `tests/test_account_sync.py` (istemci, oturum, kuyruk, birleştirme kuralları, şema yükseltmesi) ve `tests/test_sync_sql.py` (sunucu fonksiyonları gerçek PostgreSQL'de).

### Değiştirildi
- Şema sürümü 2: `user_progress.settings_updated_at`, `study_sessions.client_id`, `user_exam_results.client_id` eklendi. Eski veritabanları açılışta otomatik yükseltilir.
- `main.py`: Supabase yapılandırması varsa hesap ve eşitleme bağlanır; yoksa misafir modu.
- `requirements.txt`: `keyring` eklendi; kullanılmayan `supabase` SDK'sı kaldırıldı (REST çağrıları httpx ile yapılıyor).

### Düzeltildi
- İlk hesap bağlanmasında yerel veri kuyruğa iki kez eklenmesi engellendi.

### Bilinen sınırlar
- Supabase projesi bağlı değil: canlı giriş ve eşitleme, proje URL'si ve publishable anahtar girilene kadar test edilemedi. Migration'lar uzak projeye uygulanmadı.
- Windows Credential Manager ile gerçek keyring kaydı bu ortamda ayrıca sınanmadı.

## [0.4.0] - 2026-12-15

### Eklendi
- Supabase migration'ları (`supabase/migrations/`):
  - `20261215100000_core_schema.sql`: 15 tablo (profiles, user_progress, lessons, grammar_topics, vocabulary, exams, user_exam_results, user_vocabulary_progress, ve diğerleri), kısıtlar, indeksler, `updated_at` tetikleyicileri.
  - `20261215100100_auth_profiles.sql`: `is_admin()`, yeni kullanıcı için otomatik profil ve ilerleme satırı, rol yükseltme koruması (yalnızca yönetici veya servis rolü rol değiştirebilir).
  - `20261215100200_rls_and_audit.sql`: tüm tablolarda RLS; kullanıcı yalnızca kendi verisini görür; içerik herkese okunur (yalnızca yayımlananlar); yazma yalnızca yönetici; yönetici işlemleri `admin_audit_log` tablosuna otomatik kaydedilir.
- `supabase/config.toml`: yalnızca yerel geliştirme ayarları (uzak proje bilgisi ve anahtar yok).
- `tests/test_supabase_migrations.py`: 19 test. Migration'lar gömülü bir PostgreSQL'de sıfırdan uygulanır; RLS, rol yükseltme engeli, anonim erişim ve denetim kaydı gerçek rol değiştirmeyle doğrulanır.
- `tests/fixtures/supabase_auth_stub.sql`: testler için `auth` şeması taklidi.

### Düzeltildi / Notlar
- Testlerin RLS'i gerçekten sınadığı, bir politikanın bilerek zayıflatılmasıyla doğrulandı (test düşüyor).
- Windows'ta pgserver'ın varsayılan `initdb` çağrısı çöküyor; test, kümeyi `--locale=C` ile oluşturuyor.

## [0.3.0] - 2026-12-15

### Eklendi
- SQLite şeması (SQLAlchemy 2.x): `user_progress`, `lessons`, `grammar_topics`, `vocabulary`, `exams`, `user_lesson_progress`, `user_grammar_progress`, `user_exam_results`, `user_vocabulary_progress`, `study_sessions`, `schema_meta`. Yabancı anahtarlar, benzersiz kısıtlar, CHECK kısıtları ve indeksler tanımlandı.
- Her bağlantıda `PRAGMA foreign_keys=ON`, WAL modu ve meşgul zaman aşımı.
- `ProgressRepository`: seviye ve günlük hedef (doğrulamalı), çalışma kaydı, ders/gramer tamamlama (tekrar etmez), sınav sonucu, kelime cevabı ve dashboard özeti.
- Dashboard artık gerçek veritabanı kayıtlarından besleniyor (seri, haftalık süre, tekrar sayısı, son gramer ve sınavlar).
- Yedekleme: çevrimiçi SQLite yedek API'siyle zaman damgalı yedek, bütünlük ve tablo doğrulaması, yedek listesi.
- Geri yükleme: seçilen yedek doğrulanıp bir sonraki açılışta uygulanır; uygulamadan önce mevcut veritabanının güvenlik yedeği alınır.
- Ayarlar: günlük hedef (5–240 dk), "Yedek oluştur" ve "Yedekten geri yükle" düğmeleri.
- `tests/test_database.py`: 23 test (kısıtlar, ilerleme hesapları, seri, haftalık süre, yedek/geri yükleme döngüsü, bozuk dosya reddi).

### Değiştirildi
- Dashboard veri modeli `core/dashboard_data.py` altına taşındı; veritabanı katmanı UI'a bağımlı değil.
- `main.py`: bekleyen geri yükleme → veritabanı açılışı → şema → arayüz sırası.

### Düzeltildi
- Aynı mikrosaniyede alınan iki yedeğin dosya adı çakışıp birbirinin üstüne yazması engellendi.

## [0.2.0] - 2026-12-15

### Eklendi
- PySide6 ana pencere: sol navigasyon (şartnamedeki 20 bölüm, sıra ve adlarıyla), sayfa geçişinde fade animasyonu.
- Koyu ve açık tema (QSS), sol menüden ve Ayarlar sayfasından değiştirilebilir; seçim `%LOCALAPPDATA%\DeutschMaster\preferences.json` içinde saklanır.
- Ana Sayfa (dashboard): şartnamedeki 12 bölümün tamamı (devam et, günlük hedef, seviye, yüzde, kelime, ders, süre, seri, gramer, tekrar, sınav, haftalık grafik). Değerler şu an sıfır başlangıç değeridir; Aşama 3'te SQLite'a bağlanacak.
- Ayarlar sayfası: tema seçimi, sürüm ve veri klasörü bilgisi.
- Henüz geliştirilmemiş bölümler sahte içerik göstermeden hangi aşamada etkinleşeceğini belirtir.
- `main.py --smoke-test`: pencereyi kurup kapatır (çıkış kodu 0 = başarılı).
- `tests/test_ui.py`: navigasyon sırası, tema, tercih kaydı, sahte veri olmaması, pencere gezintisi (offscreen Qt).

### Değiştirildi
- `config/settings.py`: tema sabitleri eklendi.

## [0.1.0] - 2026-12-15

### Eklendi
- Proje klasör yapısı ve Python paket iskeleti (Aşama 1).
- `config/settings.py`: uygulama sabitleri ve ortam değişkeninden Supabase yapılandırması (yalnızca publishable anahtar).
- `core/paths.py`: `%LOCALAPPDATA%\DeutschMaster` altında veri, yedek, günlük ve önbellek klasörleri.
- `core/version.py`: `VERSION` dosyasını okuma ve sürüm metnini ayrıştırma.
- `core/logging_setup.py`: döner dosya günlüğü.
- `main.py`: giriş noktası (arayüz Aşama 2'de bağlanacak).
- `tests/test_core.py`: sürüm, yol, yapılandırma ve gizli anahtar kontrolü testleri.
- `requirements.txt`, `requirements-dev.txt`, `.env.example`, `.gitignore`, `README.md`.
