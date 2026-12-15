# supabase/

- `config.toml`: yalnızca yerel geliştirme ayarları. Uzak proje bilgisi ve gizli anahtar içermez.
- `migrations/`: şema ve güvenlik kuralları (sıralı SQL dosyaları, bkz. `migrations/README.md`).
- `functions/`: Edge Functions. Yönetici işlemleri (Aşama 13) ve içerik sürüm kontrolü (Aşama 14) burada olacak.

Gizli (service_role / secret) anahtarlar bu klasöre ve repoya KONMAZ.