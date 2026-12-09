import pytest

from investigation_limits import (
    InvestigationLimits,
    InvestigationLimitError,
)


def test_default_limits():
    limits = InvestigationLimits()

    assert limits.max_pages == 10
    assert limits.max_seconds == 90
    assert limits.pages_visited == 0


def test_page_limit():
    limits = InvestigationLimits()

    for _ in range(10):
        limits.register_page()

    assert limits.pages_visited == 10

    with pytest.raises(InvestigationLimitError):
        limits.register_page()

    assert limits.pages_visited == 10


def test_custom_page_limit():
    limits = InvestigationLimits(max_pages=2)

    limits.register_page()
    limits.register_page()

    with pytest.raises(InvestigationLimitError):
        limits.register_page()


def test_time_limit():
    current = [100.0]

    limits = InvestigationLimits(
        clock=lambda: current[0]
    )

    current[0] = 189.0

    assert limits.remaining_ms() == 1000

    current[0] = 190.0

    with pytest.raises(InvestigationLimitError):
        limits.check_time()


def test_operation_timeout():
    limits = InvestigationLimits(
        clock=lambda: 100.0
    )

    assert limits.remaining_ms(5000) == 5000


def test_page_after_timeout():
    current = [100.0]

    limits = InvestigationLimits(
        clock=lambda: current[0]
    )

    current[0] = 191.0

    with pytest.raises(InvestigationLimitError):
        limits.register_page()

    assert limits.pages_visited == 0


def test_snapshot():
    current = [100.0]

    limits = InvestigationLimits(
        clock=lambda: current[0]
    )

    limits.register_page()
    current[0] = 102.5

    result = limits.snapshot()

    assert result["pages_visited"] == 1
    assert result["max_pages"] == 10
    assert result["max_seconds"] == 90
    assert result["elapsed_seconds"] == 2.5


@pytest.mark.parametrize("pages", [0, -1, 11, 100])
def test_invalid_page_limit(pages):
    with pytest.raises(ValueError):
        InvestigationLimits(max_pages=pages)


@pytest.mark.parametrize("seconds", [0, -1, 91, 120])
def test_invalid_time_limit(seconds):
    with pytest.raises(ValueError):
        InvestigationLimits(max_seconds=seconds)
