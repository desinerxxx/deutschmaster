-- DEUTSCH MASTER · 20261215100000_core_schema
-- Çekirdek tablolar, kısıtlar, indeksler ve updated_at tetikleyicileri.
-- Alan adları yerel SQLite şemasıyla (database/models/tables.py) aynıdır.
-- Erişim kuralları (RLS) sonraki migration dosyalarında tanımlanır.

-- ---------------------------------------------------------------------------
-- Ortak yardımcı: updated_at alanını her güncellemede yeniler
-- ---------------------------------------------------------------------------
create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

-- ---------------------------------------------------------------------------
-- Kullanıcı profili (auth.users ile birebir)
-- ---------------------------------------------------------------------------
create table public.profiles (
  id          uuid primary key references auth.users (id) on delete cascade,
  email       text not null check (length(email) between 3 and 320),
  username    text unique check (username is null or username ~ '^[A-Za-z0-9_]{3,30}$'),
  role        text not null default 'user' check (role in ('user', 'admin')),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- Kullanıcı ilerleme özeti (kullanıcı başına bir satır)
-- ---------------------------------------------------------------------------
create table public.user_progress (
  id                  bigint generated always as identity primary key,
  user_id             uuid not null unique references public.profiles (id) on delete cascade,
  current_level       text not null default 'A1' check (current_level in ('A1', 'A2', 'B1')),
  completed_lessons   integer not null default 0 check (completed_lessons >= 0),
  learned_words       integer not null default 0 check (learned_words >= 0),
  total_study_time    integer not null default 0 check (total_study_time >= 0),
  daily_streak        integer not null default 0 check (daily_streak >= 0),
  daily_goal_minutes  integer not null default 20 check (daily_goal_minutes between 5 and 240),
  updated_at          timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- Eğitim içeriği: dersler, gramer konuları, kelimeler, sınavlar
-- ---------------------------------------------------------------------------
create table public.lessons (
  id            bigint generated always as identity primary key,
  level         text not null check (level in ('A1', 'A2', 'B1')),
  unit_id       text not null check (unit_id ~ '^[a-z0-9_-]{1,32}$'),
  title         text not null check (length(title) between 1 and 200),
  description   text not null default '',
  content       jsonb not null default '{}'::jsonb,
  order_number  integer not null check (order_number >= 1),
  is_published  boolean not null default false,
  version       integer not null default 1 check (version >= 1),
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),
  unique (level, unit_id, order_number)
);
create index lessons_level_published_idx on public.lessons (level, is_published, order_number);

create table public.grammar_topics (
  id               bigint generated always as identity primary key,
  level            text not null check (level in ('A1', 'A2', 'B1')),
  title            text not null check (length(title) between 1 and 200),
  explanation      text not null default '',
  examples         jsonb not null default '[]'::jsonb,
  common_mistakes  jsonb not null default '[]'::jsonb,
  exercises        jsonb not null default '[]'::jsonb,
  order_number     integer not null check (order_number >= 1),
  is_published     boolean not null default false,
  version          integer not null default 1 check (version >= 1),
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  unique (level, order_number)
);
create index grammar_topics_level_published_idx on public.grammar_topics (level, is_published, order_number);

create table public.vocabulary (
  id                  bigint generated always as identity primary key,
  german_word         text not null check (length(german_word) between 1 and 120),
  turkish_meaning     text not null check (length(turkish_meaning) between 1 and 200),
  article             text check (article is null or article in ('der', 'die', 'das')),
  plural              text,
  word_type           text not null check (word_type in (
                        'Nomen', 'Verb', 'Adjektiv', 'Adverb', 'Pronomen',
                        'Präposition', 'Konjunktion', 'Ausdruck')),
  example_sentence    text not null default '',
  example_translation text not null default '',
  level               text not null check (level in ('A1', 'A2', 'B1')),
  category            text not null default 'Günlük yaşam' check (category in (
                        'Günlük yaşam', 'Aile', 'Ev', 'İş', 'Okul', 'Sağlık', 'Seyahat',
                        'Alışveriş', 'Yiyecek', 'İçecek', 'Duygular', 'Fiiller', 'Sıfatlar',
                        'Zarflar', 'Edatlar', 'Bağlaçlar', 'Resmî Almanca')),
  audio_url           text check (audio_url is null or audio_url ~ '^https://'),
  created_at          timestamptz not null default now(),
  updated_at          timestamptz not null default now(),
  unique (german_word, word_type)
);
create index vocabulary_level_category_idx on public.vocabulary (level, category);

create table public.exams (
  id            bigint generated always as identity primary key,
  level         text not null check (level in ('A1', 'A2', 'B1')),
  title         text not null check (length(title) between 1 and 200),
  description   text not null default '',
  questions     jsonb not null default '[]'::jsonb,
  passing_score integer not null default 60 check (passing_score between 0 and 100),
  is_published  boolean not null default false,
  version       integer not null default 1 check (version >= 1),
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now()
);
create index exams_level_published_idx on public.exams (level, is_published);

-- ---------------------------------------------------------------------------
-- Kullanıcı etkinlikleri
-- ---------------------------------------------------------------------------
create table public.user_lesson_progress (
  id            bigint generated always as identity primary key,
  user_id       uuid not null references public.profiles (id) on delete cascade,
  lesson_id     bigint not null references public.lessons (id) on delete cascade,
  completed_at  timestamptz not null default now(),
  unique (user_id, lesson_id)
);

create table public.user_grammar_progress (
  id                bigint generated always as identity primary key,
  user_id           uuid not null references public.profiles (id) on delete cascade,
  grammar_topic_id  bigint not null references public.grammar_topics (id) on delete cascade,
  completed_at      timestamptz not null default now(),
  unique (user_id, grammar_topic_id)
);

create table public.user_exam_results (
  id              bigint generated always as identity primary key,
  user_id         uuid not null references public.profiles (id) on delete cascade,
  exam_id         bigint not null references public.exams (id) on delete cascade,
  score           integer not null check (score between 0 and 100),
  correct_answers integer not null check (correct_answers >= 0),
  wrong_answers   integer not null check (wrong_answers >= 0),
  completed_at    timestamptz not null default now()
);
create index user_exam_results_user_idx on public.user_exam_results (user_id, completed_at desc);
create index user_exam_results_exam_idx on public.user_exam_results (exam_id);

create table public.user_vocabulary_progress (
  id                bigint generated always as identity primary key,
  user_id           uuid not null references public.profiles (id) on delete cascade,
  vocabulary_id     bigint not null references public.vocabulary (id) on delete cascade,
  repetition_level  integer not null default 0 check (repetition_level between 0 and 5),
  next_review_at    timestamptz,
  last_reviewed_at  timestamptz,
  correct_count     integer not null default 0 check (correct_count >= 0),
  wrong_count       integer not null default 0 check (wrong_count >= 0),
  unique (user_id, vocabulary_id)
);
create index user_vocabulary_progress_due_idx on public.user_vocabulary_progress (user_id, next_review_at);

create table public.study_sessions (
  id          bigint generated always as identity primary key,
  user_id     uuid not null references public.profiles (id) on delete cascade,
  study_date  date not null,
  minutes     integer not null check (minutes between 0 and 1440),
  activity    text not null check (activity in ('lesson', 'grammar', 'vocabulary', 'flashcard',
                                                'listening', 'speaking', 'reading', 'writing',
                                                'exam', 'review')),
  created_at  timestamptz not null default now()
);
create index study_sessions_user_day_idx on public.study_sessions (user_id, study_date);

-- ---------------------------------------------------------------------------
-- Program sürümleri, içerik paketleri, duyurular
-- ---------------------------------------------------------------------------
create table public.app_versions (
  id               bigint generated always as identity primary key,
  version          text not null unique check (version ~ '^[0-9]+\.[0-9]+\.[0-9]+$'),
  minimum_version  text not null check (minimum_version ~ '^[0-9]+\.[0-9]+\.[0-9]+$'),
  release_notes    text not null default '',
  download_url     text not null check (download_url ~ '^https://'),
  sha256           text not null check (sha256 ~ '^[a-f0-9]{64}$'),
  signature        text not null check (length(signature) between 20 and 4096),
  is_mandatory     boolean not null default false,
  published_at     timestamptz not null default now()
);

create table public.content_versions (
  id              bigint generated always as identity primary key,
  package_kind    text not null check (package_kind in (
                    'A1', 'A2', 'B1', 'grammar', 'vocabulary', 'listening',
                    'reading', 'writing', 'exams')),
  content_version text not null check (content_version ~ '^[0-9]+\.[0-9]+\.[0-9]+$'),
  release_notes   text not null default '',
  package_url     text not null check (package_url ~ '^https://'),
  sha256          text not null check (sha256 ~ '^[a-f0-9]{64}$'),
  published_at    timestamptz not null default now(),
  unique (package_kind, content_version)
);

create table public.announcements (
  id          bigint generated always as identity primary key,
  title       text not null check (length(title) between 1 and 200),
  message     text not null check (length(message) between 1 and 4000),
  is_active   boolean not null default false,
  created_at  timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- Yönetici işlem günlüğü (yalnızca tetikleyici ve güvenli sunucu yazar)
-- ---------------------------------------------------------------------------
create table public.admin_audit_log (
  id            bigint generated always as identity primary key,
  admin_id      uuid references public.profiles (id) on delete set null,
  action        text not null check (action in ('INSERT', 'UPDATE', 'DELETE')),
  target_table  text not null,
  target_id     text not null,
  details       jsonb not null default '{}'::jsonb,
  created_at    timestamptz not null default now()
);
create index admin_audit_log_created_idx on public.admin_audit_log (created_at desc);

-- ---------------------------------------------------------------------------
-- updated_at tetikleyicileri
-- ---------------------------------------------------------------------------
create trigger profiles_set_updated_at before update on public.profiles
  for each row execute function public.set_updated_at();
create trigger user_progress_set_updated_at before update on public.user_progress
  for each row execute function public.set_updated_at();
create trigger lessons_set_updated_at before update on public.lessons
  for each row execute function public.set_updated_at();
create trigger grammar_topics_set_updated_at before update on public.grammar_topics
  for each row execute function public.set_updated_at();
create trigger vocabulary_set_updated_at before update on public.vocabulary
  for each row execute function public.set_updated_at();
create trigger exams_set_updated_at before update on public.exams
  for each row execute function public.set_updated_at();
