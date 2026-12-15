"""Yerel ↔ sunucu eşitlemesi.

Akış: önce kuyruktaki değişiklikler gönderilir (başarılıysa kuyruktan silinir), sonra
sunucu durumu çekilip yerele birleştirilir.

Çakışma kuralları (sunucu fonksiyonlarıyla aynıdır):
  * Ayarlar (seviye, günlük hedef): son yazan kazanır (settings_updated_at).
  * Ders / gramer tamamlama, sınav sonucu, çalışma kaydı: birleşim (kümeye ekleme).
    Aynı kayıt iki kez gelirse tekrar eklenmez.
  * Kelime ilerlemesi: son tekrar zamanı daha yeni olan kazanır.

Hesap sahipliği: Bir cihazdaki yerel veri ilk giriş yapan hesaba bağlanır. Başka bir
hesap aynı cihazda giriş yaparsa eşitleme reddedilir; veriler karışmaz.
"""

from __future__ import annotations

import datetime as dt
import logging
from dataclasses import dataclass
from typing import Any, Protocol

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from config.settings import LEVELS
from database.models.base import utcnow
from database.models.tables import (
    Exam,
    Lesson,
    GrammarTopic,
    SchemaMeta,
    StudySession,
    UserExamResult,
    UserGrammarProgress,
    UserLessonProgress,
    UserProgress,
    UserVocabularyProgress,
    Vocabulary,
    SyncOutbox,
)
from database.sqlite import outbox

log = logging.getLogger("deutschmaster.sync")
OWNER_KEY = "owner_user_id"
LAST_SYNC_KEY = "last_sync_at"
GOAL_RANGE = (5, 240)


class OwnerMismatchError(Exception):
    """Bu cihazdaki yerel veri başka bir hesaba ait."""


class RemoteSync(Protocol):
    def push(self, payload: dict[str, Any]) -> Any: ...
    def pull(self) -> dict[str, Any]: ...


@dataclass(frozen=True)
class SyncResult:
    pushed: int
    pulled: int
    skipped_content: int


def parse_timestamp(value: Any) -> dt.datetime | None:
    """Sunucu zamanını UTC, zaman dilimsiz datetime'a çevirir. Boş ya da -infinity ise None."""
    if not value:
        return None
    text = str(value)
    if text.startswith("-infinity") or text.startswith("infinity"):
        return None
    parsed = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return parsed


class SyncService:
    def __init__(self, session_factory: sessionmaker[Session]):
        self._sessions = session_factory

    # ---- durum ----------------------------------------------------------
    def owner_id(self) -> str | None:
        with self._sessions() as session:
            meta = session.get(SchemaMeta, OWNER_KEY)
            return meta.value if meta else None

    def pending_count(self) -> int:
        with self._sessions() as session:
            return len(session.scalars(select(SyncOutbox.id)).all())

    def last_sync_at(self) -> str | None:
        with self._sessions() as session:
            meta = session.get(SchemaMeta, LAST_SYNC_KEY)
            return meta.value if meta else None

    # ---- sahiplik -------------------------------------------------------
    def claim(self, user_id: str) -> bool:
        """Yerel veriyi kullanıcıya bağlar. Sahipsizse True döner ve tüm yerel veri kuyruğa alınır.

        Sahip zaten bu kullanıcıysa hiçbir şey yapmaz. Başka bir kullanıcıysa OwnerMismatchError.
        """
        with self._sessions.begin() as session:
            meta = session.get(SchemaMeta, OWNER_KEY)
            if meta is None:
                session.add(SchemaMeta(key=OWNER_KEY, value=user_id))
                # Anlık görüntü tüm yerel veriyi kapsar; önceki kuyruk kayıtları tekrar edilmesin.
                session.execute(delete(SyncOutbox))
                self._snapshot_local(session)
                return True
            if meta.value != user_id:
                raise OwnerMismatchError(
                    "Bu cihazdaki yerel ilerleme başka bir hesaba ait. Eşitleme yapılmadı."
                )
            return False

    # ---- eşitleme -------------------------------------------------------
    def sync(self, remote: RemoteSync, user_id: str) -> SyncResult:
        self.claim(user_id)  # sahipsizse bağlar; başka hesapsa hata verir
        pushed = self._push(remote)
        data = remote.pull()
        pulled, skipped = self._apply_remote(data)
        with self._sessions.begin() as session:
            meta = session.get(SchemaMeta, LAST_SYNC_KEY)
            stamp = utcnow().isoformat()
            if meta is None:
                session.add(SchemaMeta(key=LAST_SYNC_KEY, value=stamp))
            else:
                meta.value = stamp
        if skipped:
            log.info("%d içerik kaydı bu sürümde yerelde bulunamadı; atlandı.", skipped)
        return SyncResult(pushed=pushed, pulled=pulled, skipped_content=skipped)

    def _push(self, remote: RemoteSync) -> int:
        with self._sessions() as session:
            items = outbox.pending_items(session)
        if not items:
            return 0
        remote.push(outbox.build_push_payload(items))  # hata olursa kuyruk korunur
        ids = [item_id for item_id, _kind, _data in items]
        with self._sessions.begin() as session:
            session.execute(delete(SyncOutbox).where(SyncOutbox.id.in_(ids)))
        return len(ids)

    # ---- anlık görüntü ------------------------------------------------------
    def _snapshot_local(self, session: Session) -> None:
        """Mevcut tüm yerel ilerlemeyi kuyruğa alır (ilk bağlamada)."""
        progress = session.get(UserProgress, 1)
        if progress.settings_updated_at is not None:
            outbox.enqueue_settings(session, outbox.settings_payload(
                progress.current_level, progress.daily_goal_minutes, progress.settings_updated_at))

        for done, lesson in session.execute(
            select(UserLessonProgress, Lesson).join(Lesson, Lesson.id == UserLessonProgress.lesson_id)
        ).all():
            outbox.enqueue(session, outbox.KIND_LESSON, outbox.lesson_payload(
                lesson.level, lesson.unit_id, lesson.order_number, done.completed_at))

        for done, topic in session.execute(
            select(UserGrammarProgress, GrammarTopic)
            .join(GrammarTopic, GrammarTopic.id == UserGrammarProgress.grammar_topic_id)
        ).all():
            outbox.enqueue(session, outbox.KIND_GRAMMAR, outbox.grammar_payload(
                topic.level, topic.order_number, done.completed_at))

        for row in session.scalars(select(StudySession)).all():
            outbox.enqueue(session, outbox.KIND_SESSION, outbox.session_payload(
                row.client_id, row.study_date, row.minutes, row.activity, row.created_at))

        for result, exam in session.execute(
            select(UserExamResult, Exam).join(Exam, Exam.id == UserExamResult.exam_id)
        ).all():
            outbox.enqueue(session, outbox.KIND_EXAM, outbox.exam_payload(
                result.client_id, exam.level, exam.title, result.score,
                result.correct_answers, result.wrong_answers, result.completed_at))

        for progress_row, word in session.execute(
            select(UserVocabularyProgress, Vocabulary)
            .join(Vocabulary, Vocabulary.id == UserVocabularyProgress.vocabulary_id)
        ).all():
            outbox.enqueue(session, outbox.KIND_VOCAB, outbox.vocab_payload(
                word.german_word, word.word_type, progress_row.repetition_level,
                progress_row.next_review_at, progress_row.last_reviewed_at,
                progress_row.correct_count, progress_row.wrong_count))

    # ---- sunucudan birleştirme ----------------------------------------------
    def _apply_remote(self, data: dict[str, Any]) -> tuple[int, int]:
        """Sunucu durumunu yerele uygular. (uygulanan değişiklik sayısı, atlanan içerik sayısı)."""
        pulled = 0
        skipped = 0
        with self._sessions.begin() as session:
            pulled += self._apply_settings(session, data.get("settings"))

            for item in data.get("lesson_completions", []):
                lesson = session.scalar(select(Lesson).where(
                    Lesson.level == item["level"], Lesson.unit_id == item["unit_id"],
                    Lesson.order_number == item["order_number"]))
                if lesson is None:
                    skipped += 1
                    continue
                exists = session.scalar(select(UserLessonProgress.id).where(
                    UserLessonProgress.lesson_id == lesson.id))
                if exists is None:
                    session.add(UserLessonProgress(
                        lesson_id=lesson.id,
                        completed_at=parse_timestamp(item.get("completed_at")) or utcnow()))
                    pulled += 1

            for item in data.get("grammar_completions", []):
                topic = session.scalar(select(GrammarTopic).where(
                    GrammarTopic.level == item["level"],
                    GrammarTopic.order_number == item["order_number"]))
                if topic is None:
                    skipped += 1
                    continue
                exists = session.scalar(select(UserGrammarProgress.id).where(
                    UserGrammarProgress.grammar_topic_id == topic.id))
                if exists is None:
                    session.add(UserGrammarProgress(
                        grammar_topic_id=topic.id,
                        completed_at=parse_timestamp(item.get("completed_at")) or utcnow()))
                    pulled += 1

            for item in data.get("study_sessions", []):
                if session.scalar(select(StudySession.id).where(
                        StudySession.client_id == item["client_id"])) is None:
                    session.add(StudySession(
                        client_id=item["client_id"],
                        study_date=dt.date.fromisoformat(item["study_date"]),
                        minutes=int(item["minutes"]),
                        activity=item["activity"],
                        created_at=parse_timestamp(item.get("created_at")) or utcnow(),
                    ))
                    pulled += 1

            for item in data.get("exam_results", []):
                exam = session.scalar(select(Exam).where(
                    Exam.level == item["level"], Exam.title == item["exam_title"]))
                if exam is None:
                    skipped += 1
                    continue
                if session.scalar(select(UserExamResult.id).where(
                        UserExamResult.client_id == item["client_id"])) is None:
                    session.add(UserExamResult(
                        exam_id=exam.id,
                        client_id=item["client_id"],
                        score=int(item["score"]),
                        correct_answers=int(item["correct_answers"]),
                        wrong_answers=int(item["wrong_answers"]),
                        completed_at=parse_timestamp(item.get("completed_at")) or utcnow(),
                    ))
                    pulled += 1

            for item in data.get("vocabulary_progress", []):
                word = session.scalar(select(Vocabulary).where(
                    Vocabulary.german_word == item["german_word"],
                    Vocabulary.word_type == item["word_type"]))
                if word is None:
                    skipped += 1
                    continue
                remote_last = parse_timestamp(item.get("last_reviewed_at"))
                local = session.scalar(select(UserVocabularyProgress).where(
                    UserVocabularyProgress.vocabulary_id == word.id))
                if local is None:
                    local = UserVocabularyProgress(vocabulary_id=word.id)
                    session.add(local)
                elif local.last_reviewed_at is not None and (
                        remote_last is None or remote_last <= local.last_reviewed_at):
                    continue  # yerel kayıt daha yeni ya da eşit
                local.repetition_level = int(item["repetition_level"])
                local.next_review_at = parse_timestamp(item.get("next_review_at"))
                local.last_reviewed_at = remote_last
                local.correct_count = int(item["correct_count"])
                local.wrong_count = int(item["wrong_count"])
                pulled += 1
        return pulled, skipped

    @staticmethod
    def _apply_settings(session: Session, settings: dict[str, Any] | None) -> int:
        if not settings:
            return 0
        remote_at = parse_timestamp(settings.get("updated_at"))
        if remote_at is None:
            return 0
        progress = session.get(UserProgress, 1)
        if progress.settings_updated_at is not None and remote_at <= progress.settings_updated_at:
            return 0
        level = settings.get("current_level")
        goal = settings.get("daily_goal_minutes")
        if level in LEVELS:
            progress.current_level = level
        if isinstance(goal, int) and GOAL_RANGE[0] <= goal <= GOAL_RANGE[1]:
            progress.daily_goal_minutes = goal
        progress.settings_updated_at = remote_at
        return 1
