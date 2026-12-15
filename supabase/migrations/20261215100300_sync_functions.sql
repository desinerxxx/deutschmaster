-- DEUTSCH MASTER · 20261215100300_sync_functions
-- Eşitleme: tek çağrıda toplu gönderim (sync_push) ve tam durum çekme (sync_pull).
--
-- Her iki fonksiyon SECURITY INVOKER çalışır: auth.uid() ile yalnızca çağıran kullanıcının
-- verisi okunur/yazılır, RLS politikaları yine uygulanır. Kimlik kontrolü ayrıca yapılır.
--
-- Çakışma kuralları (istemcideki sync_service.py ile aynıdır):
--   * Ayarlar: settings_updated_at daha yeni olan kazanır.
--   * Tamamlamalar, çalışma kayıtları, sınav sonuçları: birleşim; client_id/doğal anahtar
--     ile tekrar eklenmez (idempotent).
--   * Kelime ilerlemesi: last_reviewed_at daha yeni olan kazanır.

-- ---------------------------------------------------------------------------
-- Eşitleme için ek alanlar
-- ---------------------------------------------------------------------------
alter table public.user_progress
  add column if not exists settings_updated_at timestamptz not null default '-infinity'::timestamptz;

alter table public.study_sessions add column if not exists client_id uuid unique;
alter table public.user_exam_results add column if not exists client_id uuid unique;

-- ---------------------------------------------------------------------------
-- Gönderim: p = { settings, lesson_completions, grammar_completions, study_sessions,
--                 exam_results, vocabulary_progress }
-- ---------------------------------------------------------------------------
create or replace function public.sync_push(p jsonb)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  s jsonb := p -> 'settings';
  n_lessons integer := 0;
  n_grammar integer := 0;
  n_sessions integer := 0;
  n_exams integer := 0;
  n_vocab integer := 0;
  streak integer := 0;
  d date := current_date;
begin
  if uid is null then
    raise exception 'Senkronizasyon için oturum gerekli' using errcode = '42501';
  end if;

  -- Ayarlar: son yazan kazanır
  if s is not null and jsonb_typeof(s) = 'object' and (s ->> 'updated_at') is not null then
    update public.user_progress up set
      current_level = s ->> 'current_level',
      daily_goal_minutes = (s ->> 'daily_goal_minutes')::integer,
      settings_updated_at = (s ->> 'updated_at')::timestamptz
    where up.user_id = uid
      and (s ->> 'updated_at')::timestamptz > up.settings_updated_at;
  end if;

  -- Ders tamamlama (birleşim)
  insert into public.user_lesson_progress (user_id, lesson_id, completed_at)
  select uid, l.id, (x ->> 'completed_at')::timestamptz
  from jsonb_array_elements(coalesce(p -> 'lesson_completions', '[]'::jsonb)) x
  join public.lessons l
    on l.level = x ->> 'level'
   and l.unit_id = x ->> 'unit_id'
   and l.order_number = (x ->> 'order_number')::integer
  on conflict (user_id, lesson_id) do nothing;
  get diagnostics n_lessons = row_count;

  -- Gramer tamamlama (birleşim)
  insert into public.user_grammar_progress (user_id, grammar_topic_id, completed_at)
  select uid, g.id, (x ->> 'completed_at')::timestamptz
  from jsonb_array_elements(coalesce(p -> 'grammar_completions', '[]'::jsonb)) x
  join public.grammar_topics g
    on g.level = x ->> 'level'
   and g.order_number = (x ->> 'order_number')::integer
  on conflict (user_id, grammar_topic_id) do nothing;
  get diagnostics n_grammar = row_count;

  -- Çalışma kayıtları (client_id ile idempotent)
  insert into public.study_sessions (user_id, client_id, study_date, minutes, activity, created_at)
  select uid,
         (x ->> 'client_id')::uuid,
         (x ->> 'study_date')::date,
         (x ->> 'minutes')::integer,
         x ->> 'activity',
         (x ->> 'created_at')::timestamptz
  from jsonb_array_elements(coalesce(p -> 'study_sessions', '[]'::jsonb)) x
  on conflict (client_id) do nothing;
  get diagnostics n_sessions = row_count;

  -- Sınav sonuçları (client_id ile idempotent)
  insert into public.user_exam_results
    (user_id, exam_id, client_id, score, correct_answers, wrong_answers, completed_at)
  select uid, e.id,
         (x ->> 'client_id')::uuid,
         (x ->> 'score')::integer,
         (x ->> 'correct_answers')::integer,
         (x ->> 'wrong_answers')::integer,
         (x ->> 'completed_at')::timestamptz
  from jsonb_array_elements(coalesce(p -> 'exam_results', '[]'::jsonb)) x
  join public.exams e
    on e.level = x ->> 'level'
   and e.title = x ->> 'exam_title'
  on conflict (client_id) do nothing;
  get diagnostics n_exams = row_count;

  -- Kelime ilerlemesi: aynı kelime için en yeni kayıt alınır; yalnızca daha yeni olan yazılır
  insert into public.user_vocabulary_progress
    (user_id, vocabulary_id, repetition_level, next_review_at, last_reviewed_at, correct_count, wrong_count)
  select distinct on (v.id)
         uid, v.id,
         (x ->> 'repetition_level')::integer,
         (x ->> 'next_review_at')::timestamptz,
         (x ->> 'last_reviewed_at')::timestamptz,
         (x ->> 'correct_count')::integer,
         (x ->> 'wrong_count')::integer
  from jsonb_array_elements(coalesce(p -> 'vocabulary_progress', '[]'::jsonb)) x
  join public.vocabulary v
    on v.german_word = x ->> 'german_word'
   and v.word_type = x ->> 'word_type'
  order by v.id, (x ->> 'last_reviewed_at')::timestamptz desc nulls last
  on conflict (user_id, vocabulary_id) do update set
    repetition_level = excluded.repetition_level,
    next_review_at = excluded.next_review_at,
    last_reviewed_at = excluded.last_reviewed_at,
    correct_count = excluded.correct_count,
    wrong_count = excluded.wrong_count
  where excluded.last_reviewed_at > public.user_vocabulary_progress.last_reviewed_at;
  get diagnostics n_vocab = row_count;

  -- Özet sayaçlar (önbellek alanları; kaynak alt tablolardır)
  update public.user_progress up set
    completed_lessons = (select count(*) from public.user_lesson_progress ulp where ulp.user_id = uid),
    learned_words = (select count(*) from public.user_vocabulary_progress uvp
                     where uvp.user_id = uid and uvp.repetition_level >= 3),
    total_study_time = (select coalesce(sum(ss.minutes), 0) from public.study_sessions ss
                        where ss.user_id = uid)
  where up.user_id = uid;

  -- Seri: bugün (ya da dün) ile başlayıp geriye doğru kesintisiz çalışılan gün sayısı
  if not exists (select 1 from public.study_sessions ss
                 where ss.user_id = uid and ss.study_date = d and ss.minutes > 0) then
    d := d - 1;
  end if;
  loop
    exit when not exists (select 1 from public.study_sessions ss
                          where ss.user_id = uid and ss.study_date = d and ss.minutes > 0);
    streak := streak + 1;
    d := d - 1;
  end loop;
  update public.user_progress set daily_streak = streak where user_id = uid;

  return jsonb_build_object(
    'lesson_completions', n_lessons,
    'grammar_completions', n_grammar,
    'study_sessions', n_sessions,
    'exam_results', n_exams,
    'vocabulary_progress', n_vocab,
    'daily_streak', streak
  );
end;
$$;

-- ---------------------------------------------------------------------------
-- Çekme: yalnızca çağıran kullanıcının satırları (admin bile başkasının verisini almaz)
-- ---------------------------------------------------------------------------
create or replace function public.sync_pull()
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  result jsonb;
begin
  if uid is null then
    raise exception 'Senkronizasyon için oturum gerekli' using errcode = '42501';
  end if;

  select jsonb_build_object(
    'settings', (
      select jsonb_build_object(
        'current_level', up.current_level,
        'daily_goal_minutes', up.daily_goal_minutes,
        'updated_at', up.settings_updated_at)
      from public.user_progress up where up.user_id = uid),
    'lesson_completions', coalesce((
      select jsonb_agg(jsonb_build_object(
        'level', l.level, 'unit_id', l.unit_id, 'order_number', l.order_number,
        'completed_at', ulp.completed_at))
      from public.user_lesson_progress ulp
      join public.lessons l on l.id = ulp.lesson_id
      where ulp.user_id = uid), '[]'::jsonb),
    'grammar_completions', coalesce((
      select jsonb_agg(jsonb_build_object(
        'level', g.level, 'order_number', g.order_number, 'completed_at', ugp.completed_at))
      from public.user_grammar_progress ugp
      join public.grammar_topics g on g.id = ugp.grammar_topic_id
      where ugp.user_id = uid), '[]'::jsonb),
    'study_sessions', coalesce((
      select jsonb_agg(jsonb_build_object(
        'client_id', ss.client_id, 'study_date', ss.study_date, 'minutes', ss.minutes,
        'activity', ss.activity, 'created_at', ss.created_at))
      from public.study_sessions ss
      where ss.user_id = uid and ss.client_id is not null), '[]'::jsonb),
    'exam_results', coalesce((
      select jsonb_agg(jsonb_build_object(
        'client_id', r.client_id, 'level', e.level, 'exam_title', e.title, 'score', r.score,
        'correct_answers', r.correct_answers, 'wrong_answers', r.wrong_answers,
        'completed_at', r.completed_at))
      from public.user_exam_results r
      join public.exams e on e.id = r.exam_id
      where r.user_id = uid and r.client_id is not null), '[]'::jsonb),
    'vocabulary_progress', coalesce((
      select jsonb_agg(jsonb_build_object(
        'german_word', v.german_word, 'word_type', v.word_type,
        'repetition_level', uvp.repetition_level, 'next_review_at', uvp.next_review_at,
        'last_reviewed_at', uvp.last_reviewed_at, 'correct_count', uvp.correct_count,
        'wrong_count', uvp.wrong_count))
      from public.user_vocabulary_progress uvp
      join public.vocabulary v on v.id = uvp.vocabulary_id
      where uvp.user_id = uid), '[]'::jsonb)
  ) into result;

  return result;
end;
$$;

revoke execute on function public.sync_push(jsonb) from public, anon;
revoke execute on function public.sync_pull() from public, anon;
grant execute on function public.sync_push(jsonb) to authenticated;
grant execute on function public.sync_pull() to authenticated;
