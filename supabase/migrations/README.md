# Supabase migration dosyaları

Sıra ve adlandırma: `YYYYMMDDHHMMSS_ad.sql`. Dosyalar sırayla uygulanır.

| Dosya | İçerik |
|---|---|
| `20261215100000_core_schema.sql` | Tablolar, kısıtlar, indeksler, `updated_at` tetikleyicileri |
| `20261215100100_auth_profiles.sql` | `is_admin()`, yeni kullanıcı profili, rol yükseltme koruması |
| `20261215100200_rls_and_audit.sql` | RLS politikaları, tablo yetkileri, yönetici işlem günlüğü |

Uygulamak için (geliştirici kendi makinesinde, proje referansını kendisi girer):

```powershell
supabase link --project-ref <PROJE_REF>
supabase db push
```

Yerel denemek için: `supabase start` ve ardından `supabase db reset`.
Testler (`tests/test_supabase_migrations.py`) migration'ları gömülü bir PostgreSQL'de çalıştırır; uzak projeye bağlanmaz.