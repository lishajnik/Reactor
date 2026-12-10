"""Безопасное локальное сохранение доказательств."""

import os
import tempfile

from pathlib import Path


def atomic_write_text(path, text):
    """Атомарная запись UTF-8 с правами 0600."""

    path = Path(path)

    fd, temporary = tempfile.mkstemp(
        prefix=".evidence-",
        dir=path.parent,
    )

    try:
        with os.fdopen(
            fd, "w", encoding="utf-8"
        ) as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())

        os.replace(temporary, path)

    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
