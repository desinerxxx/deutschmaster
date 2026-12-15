-- DEUTSCH MASTER · 20261215100100_auth_profiles
-- Yeni kullanıcı kaydında profil ve ilerleme satırını otomatik oluşturur.
-- Yönetici yetkisi sunucu tarafında doğrulanır: rol yalnızca yönetici veya
-- servis rolü tarafından değiştirilebilir. İstemci yalnızca kendi profilini günceller.

-- ---------------------------------------------------------------------------
-- Yönetici kontrolü. RLS politikaları bu fonksiyonu kullanır.
-- security definer: profiles tablosunu RLS'e takılmadan okur.
-- ---------------------------------------------------------------------------
create or replace function public.is_admin()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.profiles p
    where p.id = auth.uid()
      and p.role = 'admin'
  );
$$;

-- ---------------------------------------------------------------------------
-- Yeni auth kullanıcısı için profil ve ilerleme satırı
-- ---------------------------------------------------------------------------
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (id, email)
  values (new.id, coalesce(new.email, ''));

  insert into public.user_progress (user_id)
  values (new.id);

  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ---------------------------------------------------------------------------
-- Rol yükseltmeyi engelle: istemci kendi rolünü değiştiremez.
-- ---------------------------------------------------------------------------
create or replace function public.guard_profile_role()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if new.role is distinct from old.role then
    if not (public.is_admin() or coalesce(auth.role(), '') = 'service_role') then
      raise exception 'Rol değişikliği için yönetici yetkisi gerekir'
        using errcode = '42501';
    end if;
  end if;
  return new;
end;
$$;

create trigger profiles_guard_role before update on public.profiles
  for each row execute function public.guard_profile_role();
