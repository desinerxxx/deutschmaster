-- DEUTSCH MASTER · 20261215100200_rls_and_audit
-- Satır düzeyi güvenlik (RLS), tablo yetkileri ve yönetici işlem günlüğü.
--
-- Kurallar:
--  * Kullanıcı yalnızca kendi ilerleme verisini görür ve değiştirir.
--  * Ders, gramer, kelime ve sınav içeriği herkese (anonim dahil) okunabilir;
--    yalnızca yayımlanmış kayıtlar gösterilir.
--  * İçerik yazma işlemleri yalnızca sunucu tarafında doğrulanan yöneticiye açıktır.
--  * Yönetici yazma işlemleri otomatik olarak admin_audit_log'a kaydedilir.

-- ---------------------------------------------------------------------------
-- RLS etkinleştir
-- ---------------------------------------------------------------------------
alter table public.profiles                 enable row level security;
alter table public.user_progress            enable row level security;
alter table public.lessons                  enable row level security;
alter table public.grammar_topics           enable row level security;
alter table public.vocabulary               enable row level security;
alter table public.exams                    enable row level security;
alter table public.user_lesson_progress     enable row level security;
alter table public.user_grammar_progress    enable row level security;
alter table public.user_exam_results        enable row level security;
alter table public.user_vocabulary_progress enable row level security;
alter table public.study_sessions           enable row level security;
alter table public.app_versions             enable row level security;
alter table public.content_versions         enable row level security;
alter table public.announcements            enable row level security;
alter table public.admin_audit_log          enable row level security;

-- ---------------------------------------------------------------------------
-- Tablo yetkileri: anonim kullanıcıya kullanıcı verisi hiç açılmaz
-- ---------------------------------------------------------------------------
revoke all on public.profiles                 from anon;
revoke all on public.user_progress            from anon;
revoke all on public.user_lesson_progress     from anon;
revoke all on public.user_grammar_progress    from anon;
revoke all on public.user_exam_results        from anon;
revoke all on public.user_vocabulary_progress from anon;
revoke all on public.study_sessions           from anon;
revoke all on public.admin_audit_log          from anon;
revoke all on public.lessons                  from anon;
revoke all on public.grammar_topics           from anon;
revoke all on public.vocabulary               from anon;
revoke all on public.exams                    from anon;
revoke all on public.app_versions             from anon;
revoke all on public.content_versions         from anon;
revoke all on public.announcements            from anon;

grant select on public.lessons, public.grammar_topics, public.vocabulary, public.exams,
                public.app_versions, public.content_versions, public.announcements
  to anon;

-- Kimlik doğrulanmış kullanıcılar: RLS yalnızca izin verilen satırları açar
grant select, update on public.profiles to authenticated;
grant select, insert, update, delete on
  public.user_progress, public.user_lesson_progress, public.user_grammar_progress,
  public.user_exam_results, public.user_vocabulary_progress, public.study_sessions
  to authenticated;
grant select on public.admin_audit_log to authenticated;
grant select on
  public.lessons, public.grammar_topics, public.vocabulary, public.exams,
  public.app_versions, public.content_versions, public.announcements
  to authenticated;
grant insert, update, delete on
  public.lessons, public.grammar_topics, public.vocabulary, public.exams,
  public.app_versions, public.content_versions, public.announcements
  to authenticated;
grant usage, select on all sequences in schema public to authenticated;

-- ---------------------------------------------------------------------------
-- profiles
-- ---------------------------------------------------------------------------
create policy profiles_select_own_or_admin on public.profiles
  for select to authenticated
  using (id = auth.uid() or public.is_admin());

create policy profiles_update_own on public.profiles
  for update to authenticated
  using (id = auth.uid())
  with check (id = auth.uid());

-- ---------------------------------------------------------------------------
-- Kullanıcıya ait tablolar: yalnızca kendi satırları; yönetici yalnızca okur
-- ---------------------------------------------------------------------------
create policy user_progress_own on public.user_progress
  for all to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid());
create policy user_progress_admin_read on public.user_progress
  for select to authenticated
  using (public.is_admin());

create policy user_lesson_progress_own on public.user_lesson_progress
  for all to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid());
create policy user_lesson_progress_admin_read on public.user_lesson_progress
  for select to authenticated
  using (public.is_admin());

create policy user_grammar_progress_own on public.user_grammar_progress
  for all to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid());
create policy user_grammar_progress_admin_read on public.user_grammar_progress
  for select to authenticated
  using (public.is_admin());

create policy user_exam_results_own on public.user_exam_results
  for all to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid());
create policy user_exam_results_admin_read on public.user_exam_results
  for select to authenticated
  using (public.is_admin());

create policy user_vocabulary_progress_own on public.user_vocabulary_progress
  for all to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid());
create policy user_vocabulary_progress_admin_read on public.user_vocabulary_progress
  for select to authenticated
  using (public.is_admin());

create policy study_sessions_own on public.study_sessions
  for all to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid());
create policy study_sessions_admin_read on public.study_sessions
  for select to authenticated
  using (public.is_admin());

-- ---------------------------------------------------------------------------
-- İçerik: herkes yayımlananları okur; yazma yalnızca yönetici
-- ---------------------------------------------------------------------------
create policy lessons_read_published on public.lessons
  for select to anon, authenticated
  using (is_published or public.is_admin());
create policy lessons_admin_write on public.lessons
  for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy grammar_topics_read_published on public.grammar_topics
  for select to anon, authenticated
  using (is_published or public.is_admin());
create policy grammar_topics_admin_write on public.grammar_topics
  for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy exams_read_published on public.exams
  for select to anon, authenticated
  using (is_published or public.is_admin());
create policy exams_admin_write on public.exams
  for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy vocabulary_read_all on public.vocabulary
  for select to anon, authenticated
  using (true);
create policy vocabulary_admin_write on public.vocabulary
  for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

-- Sürümler: yayım tarihi gelmişse herkes görür
create policy app_versions_read_released on public.app_versions
  for select to anon, authenticated
  using (published_at <= now() or public.is_admin());
create policy app_versions_admin_write on public.app_versions
  for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy content_versions_read_released on public.content_versions
  for select to anon, authenticated
  using (published_at <= now() or public.is_admin());
create policy content_versions_admin_write on public.content_versions
  for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy announcements_read_active on public.announcements
  for select to anon, authenticated
  using (is_active or public.is_admin());
create policy announcements_admin_write on public.announcements
  for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

-- ---------------------------------------------------------------------------
-- Yönetici günlüğü: yalnızca yönetici okur; yazmayı yalnızca tetikleyici yapar
-- ---------------------------------------------------------------------------
create policy admin_audit_log_admin_read on public.admin_audit_log
  for select to authenticated
  using (public.is_admin());

create or replace function public.log_admin_change()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  row_id text;
begin
  if TG_OP = 'DELETE' then
    row_id := coalesce((to_jsonb(old) ->> 'id'), '');
  else
    row_id := coalesce((to_jsonb(new) ->> 'id'), '');
  end if;

  insert into public.admin_audit_log (admin_id, action, target_table, target_id, details)
  values (
    auth.uid(),
    TG_OP,
    TG_TABLE_NAME,
    row_id,
    case when TG_OP = 'DELETE' then '{}'::jsonb else jsonb_build_object('new', to_jsonb(new)) end
  );

  if TG_OP = 'DELETE' then
    return old;
  end if;
  return new;
end;
$$;

create trigger lessons_audit after insert or update or delete on public.lessons
  for each row execute function public.log_admin_change();
create trigger grammar_topics_audit after insert or update or delete on public.grammar_topics
  for each row execute function public.log_admin_change();
create trigger vocabulary_audit after insert or update or delete on public.vocabulary
  for each row execute function public.log_admin_change();
create trigger exams_audit after insert or update or delete on public.exams
  for each row execute function public.log_admin_change();
create trigger app_versions_audit after insert or update or delete on public.app_versions
  for each row execute function public.log_admin_change();
create trigger content_versions_audit after insert or update or delete on public.content_versions
  for each row execute function public.log_admin_change();
create trigger announcements_audit after insert or update or delete on public.announcements
  for each row execute function public.log_admin_change();
