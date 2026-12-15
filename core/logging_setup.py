"""Döner günlük (rotating log) yapılandırması."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from core.paths import get_logs_dir

LOGGER_NAME = "deutschmaster"
LOG_FILE_NAME = "deutschmaster.log"
MAX_BYTES = 1_000_000
BACKUP_COUNT = 3


def configure_logging(level: int = logging.INFO) -> Path:
    """Uygulama günlüğünü kullanıcı günlük klasörüne yazacak şekilde kurar.

    Birden fazla çağrıda handler'lar tekrar eklenmez. Günlük dosyasının yolunu döner.
    """
    log_path = get_logs_dir() / LOG_FILE_NAME
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    if not any(isinstance(h, RotatingFileHandler) for h in logger.handlers):
        handler = RotatingFileHandler(
            log_path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        logger.addHandler(handler)
    return log_path
