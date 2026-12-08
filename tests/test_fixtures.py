from pathlib import Path

import pytest


FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.mark.parametrize("filename, expected", [
    ("giveaway.html", "бьюти-бокс"),
    ("card.html", "CVV"),
    ("login.html", "Личный кабинет"),
])
def test_fixture(filename, expected):
    path = FIXTURES / filename

    assert path.is_file()

    html = path.read_text(encoding="utf-8")

    assert expected.lower() in html.lower()
    assert "Золотое Яблоко" in html
    assert "</html>" in html
    assert "disabled" in html
