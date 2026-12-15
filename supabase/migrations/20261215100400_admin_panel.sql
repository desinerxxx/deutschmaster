-- DEUTSCH MASTER · 20261215100400_admin_panel
-- Yönetici paneli için sunucu tarafı: rol değişikliklerini denetim günlüğüne yazar.
-- Rol değişikliği zaten yalnızca yönetici veya servis rolü tarafından yapılabilir
-- (guard_profile_role). Bu dosya, yapılan her rol değişikliğinin kim tarafından ve
-- hangi değerden hangisine yapıldığını kaydeder. Kullanıcı kendi e-postasını ya da
-- kullanıcı adını değiştirdiğinde günlük satırı oluşmaz.

create or replace function public.log_role_change()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.admin_audit_log (admin_id, action, target_table, target_id, details)
  values (
    auth.uid(),
    'UPDATE',
    'profiles',
    new.id::text,
    jsonb_build_object('old_role', old.role, 'new_role', new.role)
  );
  return new;
end;
$$;

create trigger profiles_role_audit
  after update of role on public.profiles
  for each row
  when (old.role is distinct from new.role)
  execute function public.log_role_change();
