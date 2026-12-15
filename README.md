# DEUTSCH MASTER

Sıfırdan başlayıp A1, A2 ve B1 seviyelerini tamamlamanızı sağlayan Windows masaüstü Almanca eğitim platformu.
Eğitim açıklamaları Türkçedir; Almanca örnekler, diyaloglar ve metinler Türkçe çevirileriyle birlikte sunulur.

> **Durum:** Aşama 1–18 tamamlandı; geçerli sürüm 0.19.0. Sürüm yayınları GitHub Releases üzerinde yapılır (`v0.18.0`, `v0.19.0`). Kod imzalama sertifikası yok (Windows SmartScreen uyarısı çıkabilir). Supabase projesi, migration'lar ve yönetici rolü canlıdır. Eğitim içeriği ve konuşma tanıma henüz eksiktir; ayrıntı için [PROGRESS.md](PROGRESS.md).

## Derleme ve yayın

Yerel derleme (sürüm numarası `VERSION` dosyasından gelir):

```powershell
python -m PyInstaller --noconfirm --clean DeutschMaster.spec
& "C:\Users\User\AppData\Local\Programs\Inno Setup 6\ISCC.exe" "/DMyAppVersion=0.19.0" installer\DeutschMaster.iss
python tools\sign_release.py sign installer\Output\DeutschMaster-Setup-0.19.0.exe 0.19.0 $env:USERPROFILE\.deutschmaster\update_signing_private.key
```

Özel anahtar depoda, CI'da veya EXE içinde bulunmaz; yedeğini güvenli bir yerde tutun. İmzalama yalnızca yerelde yapılır. Etiket ile derlenen kurulum dosyası CI'da da üretilir, ancak imzasızdır (bkz. aşağıda).

## GitHub ve CI

- `.github/workflows/ci.yml`: her push ve pull request'te testleri ve duman testini çalıştırır (Windows, Python 3.12). Sır kullanmaz, yalnızca `contents: read` izni vardır.
- `.github/workflows/release-check.yml`: `v*` etiketinde `VERSION` dosyasını etiketle karşılaştırır, testleri ve duman testini çalıştırır.
- `.github/workflows/build-release.yml`: `v*` etiketinde EXE ve kurulum dosyasını derler, SHA-256 değerini yazar ve dosyaları yapıcı (artifact) olarak yükler. Sır kullanmaz, imzalamaz, GitHub Release oluşturmaz; yayın her zaman elle yapılır.
- `.github/dependabot.yml`: pip ve GitHub Actions bağımlılıklarını haftalık denetler.
- Sürüm etiketini `VERSION` dosyasıyla aynı tutun (örn. `v0.19.0`).

## Teknolojiler

- Python 3.11+, PySide6 (arayüz), SQLAlchemy + SQLite (yerel veri)
- Supabase (PostgreSQL, Auth, Storage, Edge Functions, RLS) — merkezi veri ve içerik
- GitHub, GitHub Releases, GitHub Actions — sürüm yönetimi ve EXE üretimi
- PyInstaller (EXE) ve Inno Setup (Setup) — Windows dağıtımı

## Klasör yapısı

| Klasör | İçerik |
|---|---|
| `config/` | Genel sabitler ve ortam değişkenlerinden yapılandırma okuma |
| `core/` | Veri yolları, sürüm okuma, günlük (log) altyapısı |
| `database/` | Yerel SQLite katmanı (`sqlite/`) ve modeller (`models/`) |
| `supabase/` | Migration dosyaları, Edge Functions |
| `ui/` | PySide6 ekranları: dashboard, dersler, gramer, kelime, dinleme, konuşma, okuma, yazma, sınavlar, istatistik, ayarlar, yönetici |
| `content/` | A1, A2, B1 ders paketleri (JSON) |
| `assets/` | İkon, görsel ve ses dosyaları |
| `updater/` | Güncelleme denetleyicisi ve yardımcı programı |
| `admin/` | Yönetici paneli arka uç işlemleri |
| `installer/` | Inno Setup betikleri |
| `tests/` | Otomatik testler |

## Geliştirme ortamı kurulumu

Windows PowerShell'de proje klasöründe:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

Uygulamayı çalıştırmak:

```powershell
python main.py
```

Testleri çalıştırmak:

```powershell
python -m pytest
```

## Yapılandırma ve güvenlik

- Supabase bağlantısı için `.env.example` dosyasını `.env` olarak kopyalayıp değerleri girin. `.env` dosyası `.gitignore` ile repoya gönderilmez.
- Uygulamaya yalnızca **publishable (istemci) anahtar** konur. Gizli (secret / service) anahtarlar kaynak koduna, EXE'ye veya GitHub'a konmaz.
- Kullanıcı verileri kurulum klasörüne değil `%LOCALAPPDATA%\DeutschMaster` klasörüne yazılır.
- Uygulama normal kullanıcı yetkileriyle çalışır; yönetici izni gerektirmez.

## Sürümler

Değişiklikler için [CHANGELOG.md](CHANGELOG.md), geçerli sürüm için [VERSION](VERSION) dosyasına bakın.
