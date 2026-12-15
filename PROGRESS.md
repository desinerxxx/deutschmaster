# PROGRESS – DEUTSCH MASTER geliştirme durumu

Bu dosya, geliştirmenin nerede kaldığını ve bir sonraki adımı kaydeder. Her aşama bitiminde güncellenir.

**Son güncelleme:** 2026-12-15 · **Geçerli sürüm:** 0.18.0

## Aşama durumu

| # | Aşama | Durum |
|---|---|---|
| 1 | Proje mimarisi ve klasör yapısı | ✅ Tamamlandı (12 test geçti, `main.py` çalıştı) |
| 2 | PySide6 arayüzü ve dashboard | ✅ Tamamlandı (28 test geçti, duman testi OK; ekran görüntüsü kontrol edildi) |
| 3 | SQLite veritabanı | ✅ Tamamlandı (51 test geçti, duman testi OK, yedek/geri yükleme döngüsü test edildi) |
| 4 | Supabase veritabanı ve migration dosyaları | ✅ Tamamlandı (yerel PostgreSQL'de 19 RLS/şema testi geçti; **uzak projeye uygulanmadı**) |
| 5 | Kullanıcı sistemi ve senkronizasyon | ✅ Tamamlandı (106 test geçti, duman testi OK; sunucu fonksiyonları yerel PostgreSQL'de test edildi; **canlı Supabase'e bağlanılmadı**) |
| 6 | A1 eğitim içeriği ve gramer sistemi | ✅ Tamamlandı (128 test geçti, duman testi OK; 12 ders ve 8 gramer konusu içe aktarıldı; ekran görüntüsü yapıldı, font kontrolü Windows'ta bekliyor) |
| 7 | A2 eğitim içeriği | ✅ Tamamlandı (133 test geçti, duman testi OK; 12 ders ve 8 gramer konusu içe aktarıldı; font kontrolü Windows'ta bekliyor) |
| 8 | B1 eğitim içeriği | ✅ Tamamlandı (135 test geçti, duman testi OK; 12 ders ve 8 gramer konusu içe aktarıldı; font kontrolü Windows'ta bekliyor) |
| 9 | Kelime ve flashcard sistemi | ✅ Tamamlandı (159 test geçti, duman testi OK; A1, A2, B1 için 24'er kelime; Windows'ta görsel kontrol bekliyor) |
| 10 | Dinleme ve konuşma modülleri | ✅ Tamamlandı (174 test geçti, duman testi OK; 35 ders diyaloğu sesle okunuyor; Almanca ses bu makinede yok, Windows'ta ses paketi eklendikten sonra kontrol edilmeli) |
| 11 | Okuma ve yazma modülleri | ✅ Tamamlandı (202 test geçti, duman testi OK; her seviyede 2 okuma metni, 3 yazma görevi, 6 çeviri cümlesi) |
| 12 | Sınav ve istatistik sistemi | ✅ Tamamlandı (218 test geçti, duman testi OK; her seviyede 10 soruluk sınav; Başarılar ekranı sonradan gerçek verilerle eklendi) |
| 13 | Yönetici paneli | ✅ Tamamlandı (242 test geçti, SQL testleri gerçek PostgreSQL'de geçti, duman testi OK; canlı Supabase'de doğrulanmadı) |
| 14 | İçerik güncelleme sistemi | ✅ Tamamlandı (267 test geçti, duman testi OK; canlı sunucuda denetlenmedi) |
| 15 | GitHub ve GitHub Actions (`.github/workflows/`) | ✅ Tamamlandı (276 test geçti; depo bağlantısı kurulmadı, iş akışları yerelde doğrulanmadı) |
| 16 | Otomatik EXE güncelleme sistemi | ✅ Tamamlandı (imza anahtarı üretildi, 0.18.0 yayında; zorunlu güncelleme kapısı açılışta çalışıyor) |
| 17 | Testler | ✅ Tamamlandı (304 test geçti; uçtan uca içerik ve uygulama güncellemesi akışları eklendi) |
| 18 | Windows EXE ve Setup (`installer/`) | ✅ Tamamlandı (316 test geçti; EXE ve kurulum dosyası derlendi, sessiz kurulum/kaldırma ve imza doğrulandı; kod imzalama sertifikası YOK) |

## Tamamlama turu (sonradan eklenenler)

- Başarılar ekranı: `core/achievements.py` (saf hesaplama, 7 başarı), `database/sqlite/achievement_stats.py` (gerçek kayıtlardan okuma), `ui/achievements/achievements_page.py`.
- Güncellemeler sayfası: `ui/updates/updates_page.py`. Uygulama ve içerik güncelleme kartları artık yalnızca burada (Ayarlar'dan kaldırıldı).
- Zorunlu güncelleme kapısı: `ui/updates/mandatory_gate.py`. Açılışta arka planda denetler; zorunlu sürüm varsa pencereyi kilitler, "Şimdi güncelle" ya da "Kapat" sunar. Ağ yoksa uygulama çevrimdışı açılır.
- İçerik paketleri: `tools/build_content_package.py` ile üretildi; `content-1.0.0` sürümü GitHub Release olarak yayında; Supabase `content_versions` tablosuna A1, A2, B1 için 1.0.0 satırları eklendi (SHA-256 değerleri eşleşiyor).
- Yer tutucu (`PendingPage`) sayfası artık hiçbir menü öğesinde kullanılmıyor.
- Sürüm 0.18.0 hâlâ geçerli; bu değişiklikler bir sonraki sürümde (0.19.0) EXE ve kurulum dosyası olarak yayınlanacak.

**Bilinen sınırlar (tamamlama turu):**
- İçerik paketleri sürüm 1.0.0; EXE içindeki paket de 1.0.0 olduğu için istemci bu paketi indirmez (yalnızca daha yeni sürüm indirilir).
- Dersler, kelimeler ve sınavlar canlı Supabase tablolarına yüklenmedi; içerik şimdilik yerel paketlerden okunuyor.
- Canlı kayıt/giriş akışı bu makinede uçtan uca denenmedi.

## Aşama 1'de oluşturulanlar

- Klasör iskeleti: `config/`, `core/`, `database/` (`sqlite/`, `models/`), `ui/` (12 alt ekran klasörü), `updater/`, `admin/`, `tests/`, `supabase/` (`migrations/`, `functions/`), `content/` (A1, A2, B1), `assets/`, `installer/`.
- Çalışan kod: `config/settings.py`, `core/paths.py`, `core/version.py`, `core/logging_setup.py`, `main.py`.
- Testler: `tests/test_core.py` (12 test, hepsi geçiyor).
- Belgeler ve yapılandırma: `README.md`, `CHANGELOG.md`, `VERSION` (0.1.0), `requirements.txt`, `requirements-dev.txt`, `.env.example`, `.gitignore`.

## Aşama 2'de oluşturulanlar

- `ui/main_window.py`: sol menü, sayfa yığını, fade animasyonu, tema yönetimi.
- `ui/theme.py`: koyu/açık palet ve QSS üretimi. `ui/navigation.py`: 20 menü öğesi ve her birinin etkinleşeceği aşama.
- `ui/dashboard/`: dashboard sayfası ve `DashboardDataProvider` arayüzü. Şu an `EmptyDashboardProvider` (sıfır değerler).
- `ui/pending_page.py`: henüz geliştirilmemiş bölümler için açık durum sayfası.
- `ui/settings/settings_page.py`: tema seçimi, sürüm, veri klasörü.
- `ui/widgets.py`: kart, etiket ve haftalık çubuk grafik.
- `core/ui_preferences.py`: tema tercihinin JSON olarak saklanması (atomik yazma).
- Testler: `tests/test_ui.py` (16 test) + `tests/test_core.py` (12 test).

**Bilinen sınırlar (Aşama 2):**
- Dashboard değerleri henüz gerçek veriden gelmiyor (Aşama 3).
- Ana Sayfa ve Ayarlar dışındaki 18 bölüm yalnızca durum sayfası gösteriyor; işlevleri ilgili aşamalarda gelecek.
- Günlük hedef (20 dk) sabit; değiştirilebilir hale Aşama 3'te gelecek.
- Pencere küçüldüğünde kartlar kaydırmadan sıkışır; sol menü 20 öğe nedeniyle yüksekliğe göre kayabilir.
- Ekran görüntüleri yalnızca offscreen modda alındı ve bu ortamda font yüklenmediği için metinler kutu olarak göründü. Gerçek Windows'ta Segoe UI ile görünüm ayrıca kontrol edilmeli.

## Aşama 3'te oluşturulanlar

- `database/models/`: `base.py` (taban sınıf, UTC zaman) ve `tables.py` (11 tablo). Tablo ve alan adları Aşama 4'teki Supabase şemasıyla aynı tutuldu.
- `database/sqlite/engine.py`: engine (PRAGMA ayarları), `initialize_schema` (tekrar çağrılabilir), oturum fabrikası. Şema sürümü `schema_meta` tablosunda (şu an `1`).
- `database/sqlite/repository.py`: `ProgressRepository`. Tüm iş kuralları burada. Dashboard'ın `snapshot()` arayüzünü de uygular, bu yüzden ayrı bir sağlayıcı sınıfına gerek kalmadı.
- `database/sqlite/backup.py`: `create_backup`, `validate_backup`, `list_backups`, `stage_restore`, `apply_pending_restore`.
- `core/dashboard_data.py`: dashboard veri modeli (UI'dan bağımsız).
- Testler: `tests/test_database.py` (23 test). Toplam 51 test.

**Kurallar ve kararlar:**
- Öğrenilmiş kelime: tekrar seviyesi ≥ 3. Tekrar aralığı: 0, 1, 3, 7, 14, 30 gün (seviye 0–5). Bu basit bir başlangıçtır; Aşama 9'da aralıklı tekrar algoritması ayrıca ele alınacak.
- Genel öğrenme yüzdesi = tamamlanan yayımlanmış dersler / tüm yayımlanmış dersler. Ders içeriği Aşama 6'ya kadar olmadığı için şu an %0.
- Çalışma günü yerel takvim gününe göre kaydedilir. Seri, bugün çalışılmadıysa dünden sayılır.
- Geri yükleme bir sonraki açılışta uygulanır: Windows açık dosyanın üzerine yazmaya izin vermediği için. Uygulamadan önce güvenlik yedeği alınır.
- Misafir profili tek satırdır (`user_progress.id = 1`). Hesap bağlanınca `user_id` ile ayrılacak (Aşama 5).

**Bilinen sınırlar (Aşama 3):**
- Ders, gramer ve sınav içerikleri henüz yok; tablolar boş. Bu nedenle dashboard'da "tamamlanan ders" ve "son gramer" bölümleri boş görünür.
- Kullanıcı arayüzünde ders tamamlama, kelime çalışma ve sınav çözme ekranları henüz yok; bu kayıt metodları Aşama 6–12'de arayüze bağlanacak.
- Şema sürüm geçişi (migration) mekanizması henüz yok; sürüm 1 tek şema.

## Aşama 4'te oluşturulanlar

- `supabase/migrations/`: üç sıralı migration (şema, profil/yönetici, RLS ve denetim). Ayrıntı `supabase/migrations/README.md` içinde.
- `supabase/config.toml`: yalnızca yerel ayarlar.
- `tests/test_supabase_migrations.py` ve `tests/fixtures/supabase_auth_stub.sql`: migration'lar gömülü PostgreSQL'de sıfırdan çalışır; rol değiştirilerek RLS doğrulanır.
- Toplam test sayısı: 70 (12 çekirdek, 16 arayüz, 23 veritabanı, 19 Supabase).
- Negatif kontrol: bir politika bilerek zayıflatıldığında test düştü.

**Şema kararları:**
- Yerel SQLite şemasındaki tablo ve alan adları korundu. Sunucu tarafı için şu eklemeler yapıldı: `profiles`, `user_lesson_progress`, `user_grammar_progress`, `study_sessions`, `admin_audit_log`, `content_versions.package_kind`, `app_versions.signature` (zorunlu) ve `published_at` ile yayım zamanlaması.
- Rol değişikliği yalnızca yönetici veya servis rolüyle mümkün (tetikleyici ile).
- Yönetici içerik yazmaları RLS ile yetkilendirilir ve otomatik günlüğe yazılır. Yönetici paneli (Aşama 13) bu yetkiyle çalışacak; ayrıca Edge Functions ile sunucu tarafı işlemler de planlanıyor.
- `user_progress` sayaçları (completed_lessons vb.) önbellek alanlarıdır; asıl kaynak alt tablolardır.

**Henüz yapılmadı (dış girdi gerekiyor):**
- Migration'ların gerçek Supabase projesine uygulanması. Bu, proje referansı ve sizin onayınızla yapılacak. Komutlar `supabase/migrations/README.md` içinde.
- Supabase Auth e-posta ayarları ve şifre sıfırlama şablonları (Aşama 5).
- Tarayıcı üzerinden Supabase Dashboard'da RLS görsel kontrolü: test sonuçları yerel PostgreSQL'den geliyor.

## Aşama 5'te oluşturulanlar

- `core/supabase_client.py`: Auth ve RPC çağrıları (httpx), Türkçe hata mesajları. Yalnızca publishable anahtar.
- `core/session_store.py`: yenileme jetonu için keyring deposu (bellek içi uygulama testlerde).
- `core/account_service.py`: kayıt, giriş, çıkış, şifre sıfırlama, otomatik jeton yenileme, açılışta geri yükleme.
- `core/sync_remote.py`: `sync_push` / `sync_pull` çağrıları için adaptör.
- `database/sqlite/outbox.py` ve `sync_outbox` tablosu: değişiklik kuyruğu. `repository.py` her değişikliği aynı işlemde kuyruğa yazar.
- `database/sqlite/sync_service.py`: sahiplik, anlık görüntü, gönderim, birleştirme.
- `supabase/migrations/20261215100300_sync_functions.sql`: `sync_push`, `sync_pull`, yeni alanlar.
- `ui/profile/profile_page.py`, `ui/background.py`: profil ekranı ve arka plan işlemleri.
- Testler: `tests/test_account_sync.py` (29 test), `tests/test_sync_sql.py` (7 test).

**Çakışma kuralları:**
- Ayarlar: son yazan kazanır (`settings_updated_at`; `updated_at` tetikleyici tarafından her güncellemede değiştiği için ayrı alan).
- Tamamlamalar, çalışma kayıtları, sınavlar: birleşim; `client_id` veya doğal anahtar ile tekrar eklenmez.
- Kelime ilerlemesi: `last_reviewed_at` daha yeni olan kazanır.
- Eşleme doğal anahtarlarla yapılır (ders: seviye+ünite+sıra; sınav: seviye+başlık; kelime: almanca+tür), çünkü yerel ve sunucu kimlikleri farklıdır.

**Bilinen sınırlar (Aşama 5):**
- Canlı Supabase bağlantısı yok (proje URL'si ve publishable anahtar verilmedi). Migration'lar uzak projeye uygulanmadı.
- Sunucudaki içerik yerelde yoksa kayıt atlanır ve sayısı bildirilir. Bu, içerik aşamalarında (6–8) çözülecek.
- Windows Credential Manager ile gerçek keyring kaydı bu ortamda sınanmadı.

## Aşama 6'da oluşturulanlar

- `content/A1/lessons.json`: 4 ünite, 12 ders. `content/A1/grammar.json`: 8 gramer konusu. 36 + 24 alıştırma.
- `database/sqlite/content_importer.py`: paket doğrulama ve idempotent aktarım. Hatalı paket hiçbir şey yazmaz.
- `database/sqlite/content_repository.py`: yayımlanmış içerik okumaları, tamamlanma durumu, önceki/sonraki, ilerleme özeti.
- `ui/learning/`: `learn_page.py` (Almanca Öğren), `lessons_page.py` (A1), `grammar_page.py` (Gramer Merkezi), `two_pane_page.py` (ortak liste/ayrıntı), `exercise_set.py` (alıştırmalar), `rendering.py` (kaçışlı HTML).
- Testler: `tests/test_content.py` (16), `tests/test_learning_ui.py` (6). Toplam 128.

**Kararlar:**
- Tamamlama, tüm alıştırmalar doğru yanıtlanana kadar açılmaz. Kural arayüzde uygulanır.
- Ünite sırası paketteki `unit_order` ile belirlenir; ders kimliği yerine `seviye + ünite + sıra` kullanıldığı için eşitleme ile uyumludur.
- İçerik metinleri kaçışlanarak gösterilir; paket içindeki metin HTML olarak yorumlanmaz.
- Paket her açılışta yeniden aktarılır (paket, içeriğin tek kaynağıdır). Kullanıcı ilerlemesi etkilenmez.

**Bilinen sınırlar (Aşama 6):**
- A2 ve B1 içerikleri yok (Aşama 7–8); bu seviyeler "Almanca Öğren" ekranında yalnızca açılış aşamasını gösteriyor.
- Gramer ve ders ekranlarındaki metinler offscreen testte kutu olarak görünüyor; gerçek Windows'ta font kontrolü gerekiyor.
- Sınavlar ve kelime alıştırmaları henüz yok (Aşama 9 ve 12).

## Aşama 7'de oluşturulanlar

- `content/A2/lessons.json`: 4 ünite (Perfekt, modal fiiller, sağlık, karşılaştırma ve konaklama), 12 ders. `content/A2/grammar.json`: 8 gramer konusu. 36 + 24 alıştırma.
- `database/sqlite/content_repository.py`: `levels_with_content()`.
- `ui/learning/grammar_page.py`: Gramer Merkezi seviye seçicili (`GrammarHostPage`).
- `ui/learning/learn_page.py`: A1 ve A2 kartları; B1 için açılış aşaması gösterilir.
- Testler: A2 paket doğrulaması, seviye ayrımı, seviye seçici, A2 ders ekranı. Toplam 133.

**Bilinen sınırlar (Aşama 7):**
- Gramer ve ders metinleri Almanca ve Türkçe içerik olarak yazıldı; içerik doğruluğu bir Almanca öğretmeni tarafından gözden geçirilmeli.
- B1 içerikleri yok (Aşama 8).

## Aşama 8'de oluşturulanlar

- `content/B1/lessons.json`: 4 ünite (iş ve kariyer, toplum ve çevre, görüş ve seyahat, gelecek ve yazışma), 12 ders. `content/B1/grammar.json`: 8 gramer konusu. 36 + 24 alıştırma.
- `ui/learning/learn_page.py`: A1, A2 ve B1 kartları; açılış aşaması kartı kaldırıldı.
- `ui/main_window.py`, `ui/navigation.py`: B1 Seviyesi etkin.
- Testler: B1 paket doğrulaması, üç seviyenin listelenmesi, B1 ders ekranı. Toplam 135.

**Bilinen sınırlar (Aşama 8):**
- B1 metinleri Almanca ve Türkçe olarak yazıldı; içerik doğruluğu bir Almanca öğretmeni tarafından gözden geçirilmeli.
- Kelime listesi ve aralıklı tekrar Aşama 9'da eklenecek; kelime alıştırmaları henüz yok.

## Alınan mimari kararlar

- Python 3.12 geliştirme sürümü (`README.md` içinde 3.11+ yazılı).
- Kullanıcı verisi `%LOCALAPPDATA%\DeutschMaster` altında; kurulum klasöründe veri tutulmaz.
- Supabase'e yalnızca publishable anahtar istemciye verilir. Gizli anahtarlar koda, EXE'ye veya repoya konmaz. Bunu `tests/test_core.py` içindeki `.env.example` kontrolü de doğrular.
- `.github/workflows/` klasörü Aşama 15'te oluşturulacak; şimdi boş bırakıldı.
- Kodlar `ui/` ve `database/` gibi modüllere ayrıldı. Tek dosyada toplanmadı.

## Bekleyen dış girdiler (uydurulmadı)

Bu bilgiler henüz verilmedi, bu yüzden hiçbiri kodda yer almıyor:

- Supabase proje URL'si ve publishable anahtarı (Aşama 4-5)
- GitHub repository adı ve erişimi (Aşama 15)
- Kod imzalama sertifikası (opsiyonel, Aşama 16-18)

Bu girdiler gelmeden Supabase bağlantısı kurulduğu iddia edilmeyecek.

## Sonraki adım

**Sonraki adım:** Sürüm 0.18.0 kurulum dosyasını GitHub Release olarak yayınlamak ve `app_versions` tablosuna imzalı satırı eklemek (ikisi de dış eylem; onay gerekir). Kod imzalama sertifikası (Windows SmartScreen uyarısını kaldırmak için) ayrıca alınmalı.

## Aşama 18'de oluşturulanlar

- `DeutschMaster.spec`: PyInstaller tarifi (onedir). İçerik, VERSION ve varlıklar pakete girer; tests, supabase ve `.env` girmez.
- `installer/DeutschMaster.iss`: Inno Setup betiği. Kullanıcı klasörüne kurulur (yönetici yetkisi gerekmez), `CloseApplications=yes`, sessiz kurulum desteği. Sürüm `/DMyAppVersion` ile verilir.
- `config/settings.py`: EXE çalışırken ortam değişkeni yoksa herkese açık publishable proje bilgisi kullanılır. Geliştirmede bu varsayılan yoktur; ortam değişkenleri okunur. (Önceki `.env` dosyası uygulama tarafından okunmuyordu; artık EXE bu bilgiyi kendisi taşıyor.)
- `config/update_keys.py`: Ed25519 açık anahtarı tanımlandı (`BKC3nXk/...`). Aşama 16'da None olan alan artık dolu.
- `tools/sign_release.py`: anahtar üretme (`generate-key`) ve kurulum dosyasını imzalama (`sign`). Sürüm VERSION dosyasıyla eşleşmezse reddeder.
- Özel anahtar: `C:\Users\User\.deutschmaster\update_signing_private.key` (depo dışında). **Yedekleyin**; kaybolursa yeni anahtarla güncelleme dağıtılamaz.
- `tests/test_release_build.py` (12 test).

**Doğrulananlar:** EXE duman testi (çıkış kodu 0), kurulum dosyasının sessiz kurulumu/kaldırması, kurulan sürümün 0.18.0 olması, imzanın açık anahtarla doğrulanması.

**Bilinen sınırlar (Aşama 18):**
- Kod imzalama sertifikası yok: Windows SmartScreen uyarısı çıkabilir.
- Kurulum dosyası ve EXE depoya girmez (`dist/`, `installer/Output/` git dışı); GitHub Release olarak ayrıca yüklenmeli.
- Dağıtım dosyaları henüz Supabase'e (`app_versions`) eklenmedi; bu, yayınlama onayı gerektirir.
- Açılışta zorunlu güncelleme engeli yok (Aşama 16'dan beri).

## Aşama 17'de eklenenler

- `tests/test_e2e_flows.py` (6 test): gerçek servis katmanlarıyla uçtan uca akışlar.
  - İçerik: denetim → indirme → SHA-256 → kurulum → veritabanına yükleme → tekrar denetimde boş sonuç.
  - İçerik: oturum yoksa denetim hiçbir istek göndermez.
  - Uygulama: imzalı sürüm → denetim → indirme → doğrulama → sessiz kurulum; yanlış anahtarla dosya diske yazılmaz.
  - Pencere: yeni servisler Ayarlar'a bağlanır; servis yoksa kartlar devre dışı kalır.
- Hesap ve eşitleme için mevcut 29 test (`test_account_sync.py`) yeterli bulundu; yeni test eklenmedi.

**Bilinen sınırlar (Aşama 17):**
- Gerçek Supabase sunucusuna karşı çalışan uçtan uca test yok; ağ taklit edilir. Canlı doğrulama, içerik yüklendikten ve bir kullanıcı kaydedildikten sonra yapılmalı.
- GitHub CI'da PostgreSQL tabanlı SQL testleri yönetici hesabında atlanıyor; bu testler yalnızca yerelde çalışıyor.

## Aşama 16'da oluşturulanlar

- `core/update_signature.py`: Ed25519 imza doğrulaması. İmzalanan mesaj `"<sürüm>|<sha256>"`; sürüm ya da içerik değişirse doğrulama başarısız olur.
- `config/update_keys.py`: açık anahtar alanı. Değer **None**; anahtar üretilene kadar güncelleme hiçbir koşulda kurulmaz. Özel anahtar depoya ve uygulamaya girmez.
- `updater/update_service.py` (`AppUpdateService`): `app_versions` tablosundan daha yeni sürümü seçer (düşürme yok), zorunlu güncellemeyi (`is_mandatory` ya da `minimum_version`) işaretler, https indirir, SHA-256 ve imzayı doğrular, dosyayı yalnızca her iki kontrolden sonra kullanıcı klasörüne yazar. Kurulum sessiz modda (`/VERYSILENT`) başlatılır.
- `ui/settings/app_update_card.py`: Ayarlar'da denetle ve indir-kur kartı; kurulum başlayınca uygulama kapanır.
- `requirements.txt`: `cryptography>=42`.
- Testler: `tests/test_app_update.py` (20), `tests/test_app_update_card.py` (2).

**Bilinen sınırlar (Aşama 16):**
- İmza anahtar çifti henüz üretilmedi. Üretilip açık anahtar `config/update_keys.py` içine yazılınca etkinleşir; özel anahtar geliştiricide kalmalı.
- Zorunlu güncelleme şu an yalnızca Ayarlar'da bildirilir; açılışta engelleyen bir pencere yok.
- Kurulum dosyası henüz yok (Inno Setup, Aşama 18). Gerçek kurulum akışı o aşamada denenecek.
- `release-check.yml` EXE üretmiyor; imzalı kurulum dosyası üretimi Aşama 18'de.

## Aşama 15'te oluşturulanlar

- `.github/workflows/ci.yml`: push ve pull request'te pytest + duman testi (windows-latest, Python 3.12). `permissions: contents: read`, sır kullanılmaz.
- `.github/workflows/release-check.yml`: `v*` etiketinde `VERSION` ile etiket eşleşmesi, testler ve duman testi. EXE üretmez.
- `.github/dependabot.yml`: pip ve github-actions için haftalık güncelleme.
- `tests/test_repo_hygiene.py` (9 test): depoda `sb_secret_` veya JWT biçimli değer olmadığını, uygulama kodunda `service_role` geçmediğini, `.gitignore` kurallarını, `.env.example` değerlerinin boş olduğunu ve iş akışı izinlerinin `contents: read` olduğunu denetler.
- `requirements-dev.txt`: `pyyaml` (yalnızca testler için).
- README durum satırı güncellendi.

**Bilinen sınırlar (Aşama 15):**
- GitHub deposu bağlanmadı; depo adı ve erişimi verilmedi. Workflow'lar henüz GitHub'da hiç çalışmadı.
- Actions sürümleri (`actions/checkout@v4`, `setup-python@v5`) etiketle sabitlendi, commit SHA ile değil.
- `.github` iş akışları yalnızca yapısal testlerle doğrulandı; gerçek çalıştırma depo bağlandıktan sonra görülür.

## Aşama 14'te oluşturulanlar

- Her seviye paketi `content/<LEVEL>/CONTENT_VERSION` dosyasında semver sürüm taşır (A1, A2, B1: 1.0.0).
- `core/content_paths.py`: yüklenecek klasörü seçer. İndirilen sürüm, paketlenmiş sürümden **kesinlikle yeniyse** o kullanılır; aksi halde paketlenmiş içerik. Yeni uygulama sürümü eski indirilen içeriği geçersiz kılar.
- `core/content_updates.py`: `ContentUpdateService.check()` yalnızca oturum açmış kullanıcının belirteciyle `content_versions` tablosunu okur (anonim rol bu tabloyu okuyamaz). `install()` sırayla: https kontrolü, SHA-256 doğrulaması, güvenli zip açma (yol bileşeni, dizin, tekrar, beklenmeyen dosya ve boyut kontrolü), CONTENT_VERSION eşleşmesi, içerik doğrulaması ve içe aktarma. Her adım başarılı olana kadar hedef klasöre dokunulmaz; içe aktarma tek işlemdir.
- `ui/settings/content_update_card.py`: Ayarlar'da "Güncellemeleri denetle" ve "Güncellemeleri yükle". Ağ işlemleri arka planda çalışır.
- `main.py` açılışta `resolve_level_dir()` ile doğru klasörü içe aktarır.
- Testler: `tests/test_content_updates.py` (23), `tests/test_content_update_card.py` (2).

**Bilinen sınırlar (Aşama 14):**
- Sunucuda `content_versions` satırları şu an yalnızca Supabase panelinden veya SQL ile eklenebiliyor. Yönetici panelinde paket yükleme arayüzü yok.
- SHA-256 değeri ile paket aynı sunucudan geliyor; sunucu ele geçirilirse bu korunmaz. Uygulama güncellemeleri için dijital imza Aşama 16'da.
- Paketlerin EXE içinde taşınması Aşama 18'de (PyInstaller) ele alınacak.
- Canlı Supabase bağlantısı yok; denetim ve yükleme gerçek sunucuda denenmedi.

## Aşama 13'te oluşturulanlar

- `supabase/migrations/20261215100400_admin_panel.sql`: profil rolü değişiklikleri denetim günlüğüne yazılır (eski rol, yeni rol, işlemi yapan yönetici). Kullanıcının kendi adını/e-postasını değiştirmesi günlüğe girmez.
- Sunucu yetkisi (önceki migration'lar): `is_admin()`, rol yükseltme engeli (`guard_profile_role`), yönetici yazma politikaları, denetim tetikleyicileri.
- `core/supabase_client.py`: `table()` ile PostgREST tablo isteği (oturum belirteciyle, RLS uygulanır).
- `core/admin_service.py`: duyuru oluşturma/yayınlama, kullanıcı rolü değiştirme, denetim günlüğü. Yetkisiz güncellemeler sunucuda hata vermeden 0 satır etkilediği için bu sayı kontrol edilir ve hata olarak gösterilir. Kendi yönetici yetkini kaldırmaya izin verilmez.
- `ui/admin/admin_dialog.py`: Duyurular, Kullanıcılar, Denetim günlüğü sekmeleri. İşlemler arka planda çalışır.
- `ui/profile/profile_page.py`: "Yönetici paneli" düğmesi yalnızca sunucu yönetici rolü döndürürse görünür. Bu yalnızca arayüz kolaylığıdır; yetki sunucudadır.
- Menüye yeni öğe eklenmedi (belirtimdeki menü sırası korundu); panel Profil'den açılır.
- Testler: `tests/test_admin_panel_sql.py` (7 test, gerçek PostgreSQL), `tests/test_admin_panel.py` (17 test, sahte HTTP ve pencere).

**Bilinen sınırlar (Aşama 13):**
- Yeni migration'ın canlı Supabase projesine uygulanması gerekiyor. Proje erişimi olmadığı için yapılmadı.
- Yönetici hesabı canlıda oluşturulmadı; ilk yönetici rolü sunucu tarafında (service role) atanmalı.
- Yönetici panelinde içerik (ders/kelime) yükleme yok; bu Aşama 14'te ele alınacak.

## Aşama 12'de oluşturulanlar

- `content/<seviye>/exams.json`: her seviyede 10 soruluk bir sınav (geçme puanı 60). İçe aktarıcı `exams` tablosuna yazar; sorular `Exam.questions` içinde tutulur.
- `database/sqlite/content_repository.py`: `exams(level)`.
- `database/sqlite/statistics.py`: `build_statistics` seviye bazlı ilerleme (dersler, gramer, öğrenilen kelime), çalışma süresi (toplam, son 7 gün, çalışılan gün) ve sınav denemelerini (ortalama, en yüksek, geçti/kaldı) hesaplar. Salt okuma.
- `ui/exams/exam_page.py`: sınav çözümü. Tüm sorular cevaplanmadan sonuç verilmez; sonuç `record_exam_result` ile kaydedilir ve eşitleme kuyruğuna girer.
- `ui/statistics/statistics_page.py`: özet, seviye tablosu ve sınav geçmişi.
- `ProgressRepository.session_factory`: istatistik sorgularının kullandığı salt okuma erişimi.
- Gezinme: Sınavlar ve İstatistikler etkin. Başarılar bekleyen olarak kaldı (bu aşamanın kapsamında değil).
- Testler: `tests/test_exams.py` (16 test); bekleyen aşama kontrolü Başarılar (Aşama 12) üzerinden yapılıyor.

**Bilinen sınırlar (Aşama 12):**
- Her seviyede yalnızca bir sınav var; sorular öğretmen tarafından gözden geçirilmeli.
- Başarılar ekranı yapılmadı; Aşama 12 kapsamı dışında kaldığı için bekliyor.
- Sınav sonuçları yalnızca yerel olarak kaydedilir; sunucuya eşitleme Supabase bağlanınca doğrulanabilir.

## Aşama 11'de oluşturulanlar

- `content/<seviye>/practice.json`: okuma (metin + 3 soru), yazma (görev, kelime aralığı, zorunlu kalıplar, örnek cevap), çeviri (Türkçe cümle + kabul edilen Almanca cevaplar). Veritabanına yeni tablo eklenmedi; ilerleme kaydı yok.
- `core/practice.py`: paketi yükler ve doğrular (eksik alan, yanlış seçenek dizini, min/max ters, örnek cevabın kendi kuralını geçmemesi, yinelenen kimlik). Yazma kontrolü kelime sayısı ve tam kelime olarak zorunlu kalıpları denetler; çeviri kontrolü büyük/küçük harf ve noktalamayı yok sayar.
- `ui/practice/practice_pages.py`: Okuma (metin seçimi, sorular, açıklamalı sonuç), Yazma (kontrol, örnek cevap), Çeviri (Enter ile kontrol, sonraki cümle, doğru/toplam sayacı).
- Gezinme: Okuma, Yazma, Çeviri etkin.
- Testler: `tests/test_practice.py` (28 test); `tests/test_ui.py` bekleyen aşama kontrolü artık Sınavlar (Aşama 12) üzerinden yapılıyor.

**Bilinen sınırlar (Aşama 11):**
- Yazma dilbilgisini değerlendirmez; yalnızca uzunluk ve kalıpları denetler. Dilbilgisi geri bildirimi için dil modeli veya öğretmen değerlendirmesi gerekir; bu bilgiler henüz verilmedi.
- Alıştırma sonuçları kaydedilmiyor; istatistik ve sınavlar Aşama 12'de ele alınacak.
- Metinler ve cümleler Almanca öğretmeni tarafından gözden geçirilmeli.

## Aşama 10'da oluşturulanlar

- `database/sqlite/content_repository.py`: `dialogues(level)` ders JSON'larındaki `dialogue` bölümlerini okur (yeni veritabanı tablosu yok).
- `core/speech.py`: `SpeechService`, PySide6 `QTextToSpeech` ile çalışır (Windows'ta WinRT, yoksa SAPI). Almanca ses yoksa `available` False olur ve `unavailable_reason` Windows'ta Almanca sesin nasıl ekleneceğini anlatır. Motor dışarıdan verilebildiği için testlerde sahte motor kullanılır.
- `ui/speaking/listen_speak_page.py`: "Dinleme" ve "Konuşma" menü öğeleri aynı ekranı açar; başlık ve açıklama moda göre değişir. Satır satır dinleme, tüm diyaloğu dinleme, çeviriyi göster/gizle, önceki/sonraki satır.
- Testler: `tests/test_speaking.py` (15 test); `tests/test_ui.py` içinde bekleyen aşama kontrolü artık Okuma (Aşama 11) üzerinden yapılıyor.

**Bilinen sınırlar (Aşama 10):**
- Konuşma değerlendirilmiyor: mikrofon kaydı ve telaffuz puanlaması yok. Kullanıcı tekrarı kendisi kontrol eder. Otomatik değerlendirme için bir konuşma tanıma servisi ve anahtarı gerekir; bu bilgiler henüz verilmedi, uydurulmadı.
- Bu makinede yalnızca Türkçe ses (Microsoft Tolga) var; Almanca ses yok. Almanca ses paketi Windows'ta eklenince ekran otomatik çalışır.
- Dinleme için ses dosyası yok; metin motorla okunuyor.

## Aşama 9'da oluşturulanlar

- `content/A1/vocabulary.json`, `content/A2/vocabulary.json`, `content/B1/vocabulary.json`: seviye başına 24 kelime (isim, fiil, sıfat, zarf, deyim). Her isimde `article` (der/die/das) zorunlu; diğer türlerde boş.
- `database/sqlite/content_importer.py`: `vocabulary.json` okunur ve doğrulanır; kelime tekilliği (Almanca + tür) ve seviye eşleşmesi kontrol edilir. İçe aktarma idempotenttir.
- `database/sqlite/content_repository.py`: `words`, `word_summary`, `due_words`, `due_count`, `study_deck` (önce tekrar zamanı gelenler, sonra yeniler).
- Tekrar mantığı `ProgressRepository.record_vocabulary_answer` içinde (Aşama 3'ten beri); her cevap eşitleme kuyruğuna girer.
- `ui/vocabulary/`: `vocabulary_page.py` (Kelime Öğren: seviye, arama, durum, örnek cümle), `flashcard_widget.py` (tek kart akışı), `flashcard_page.py` (20 kelimelik set), `review_page.py` (Günlük Tekrar, en fazla 50 kelime).
- Gezinme: Kelime Öğren, Flashcard ve Günlük Tekrar artık etkin (`ui/navigation.py`, `ui/main_window.py`).
- Testler: `tests/test_vocabulary.py` (24 test): gerçek paketler, doğrulama hataları, durum geçişleri, tekrar sırası, arama, flashcard akışı, sayfa kurulumu.

**Bilinen sınırlar (Aşama 9):**
- Kelime içerikleri Almanca öğretmeni tarafından gözden geçirilmeli.
- Aralıklı tekrar aralıkları basittir (0, 1, 3, 7, 14, 30 gün); daha gelişmiş bir algoritma gerekirse ayrıca ele alınabilir.
- Kelime alıştırmaları (çoktan seçmeli kelime testi) Aşama 12'deki sınavlarla birlikte ele alınacak.
