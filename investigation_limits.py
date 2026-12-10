"""Ограничения исследовательского процесса Reactor."""

from time import monotonic


MAX_PAGES = 10
MAX_SECONDS = 90


class InvestigationLimitError(RuntimeError):
    """Превышено ограничение исследования."""


class InvestigationLimits:

    def __init__(
        self,
        max_pages=MAX_PAGES,
        max_seconds=MAX_SECONDS,
        clock=monotonic,
    ):
        if not 1 <= max_pages <= MAX_PAGES:
            raise ValueError("Недопустимый лимит страниц")

        if not 0 < max_seconds <= MAX_SECONDS:
            raise ValueError("Недопустимый лимит времени")

        self.max_pages = max_pages
        self.max_seconds = max_seconds
        self.pages_visited = 0

        self.clock = clock
        self.started_at = clock()
        self.deadline = self.started_at + max_seconds

    def check_time(self):
        if self.clock() >= self.deadline:
            raise InvestigationLimitError(
                "Исчерпан лимит времени исследования"
            )

    def remaining_ms(self, operation_limit=15000):
        self.check_time()

        remaining = int(
            (self.deadline - self.clock()) * 1000
        )

        return max(
            1,
            min(operation_limit, remaining)
        )

    def register_page(self):
        self.check_time()

        if self.pages_visited >= self.max_pages:
            raise InvestigationLimitError(
                "Достигнут лимит исследуемых страниц"
            )

        self.pages_visited += 1

    def snapshot(self):
        return {
            "pages_visited": self.pages_visited,
            "max_pages": self.max_pages,
            "max_seconds": self.max_seconds,
            "elapsed_seconds": round(
                self.clock() - self.started_at, 3
            ),
        }
