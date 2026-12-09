import json
import re
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from llm_analyzer import (
    SCAM_TYPES,
    SYSTEM_PROMPT,
    analyze_investigation,
    count_sentences,
    extract_forms_from_html,
    normalize_scam_type,
    sanitize_error,
)


FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _load_fixture_data(filename: str) -> dict:
    html = (FIXTURES / filename).read_text(encoding="utf-8")
    title_match = re.search(r"<title>(.*?)</title>", html, flags=re.DOTALL | re.IGNORECASE)
    title = title_match.group(1).strip() if title_match else ""
    body_part = html.split("<body>", 1)[1] if "<body>" in html else html
    text = " ".join(re.sub(r"<[^>]+>", " ", body_part).split())
    forms = extract_forms_from_html(html)
    return {
        "url": f"http://127.0.0.1:8765/{filename}",
        "title": title,
        "text": text,
        "forms": forms,
    }


def test_six_scam_types_defined():
    """TC-15: определены ровно 6 канонических типов мошеннических схем."""
    assert len(SCAM_TYPES) == 6
    assert normalize_scam_type("Розыгрыш") == "Мошеннический розыгрыш"
    assert normalize_scam_type("Фейковый магазин") == "Фейковый магазин или распродажа"
    assert normalize_scam_type("Другое") == "Другая мошенническая схема"


def test_prompt_enforces_no_hallucinations_and_all_schemes():
    """SEC-15: промпт содержит запрет домыслов и все 6 типов схем."""
    assert "ЗАПРЕЩЕНО домысливать" in SYSTEM_PROMPT
    assert "3 до 6" in SYSTEM_PROMPT
    for scheme in SCAM_TYPES:
        assert scheme in SYSTEM_PROMPT


@pytest.mark.parametrize("filename, expected_scheme", [
    ("giveaway.html", "Мошеннический розыгрыш"),
    ("card.html", "Сбор банковских данных"),
    ("login.html", "Кража учётных данных"),
])
def test_fallback_mode_on_three_fixtures(filename, expected_scheme):
    """TC-14, TC-15, TC-16, TC-17, TC-27: работа режима заготовки без ключа LLM на 3 заглушках."""
    sample = _load_fixture_data(filename)

    analysis = analyze_investigation(sample, config={"llm_api_key": ""})

    assert analysis["scam_type"] == expected_scheme
    assert analysis["requires_review"] is True
    assert analysis["model_version"] == ""
    assert "требует проверки" in analysis["description_ru"].lower()
    assert 3 <= count_sentences(analysis["description_ru"]) <= 6
    assert 3 <= count_sentences(analysis["description_en"]) <= 6


def test_llm_openai_compatible_client_success():
    """TC-16, TC-17, TC-21: успешный ответ OpenAI-совместимого API (Sandbase / DeepSeek)."""
    sample = _load_fixture_data("giveaway.html")

    mock_response = json.dumps({
        "id": "chatcmpl-test-1",
        "model": "deepseek/deepseek-v4.1-flash:free",
        "choices": [{
            "message": {
                "role": "assistant",
                "content": json.dumps({
                    "scam_type": "Мошеннический розыгрыш",
                    "description_ru": (
                        "На исследуемой странице используется название бренда «Золотое Яблоко» и сообщается о выигрыше бьюти-бокса. "
                        "Посетителю предлагается получить подарочный набор за 99 рублей в рамках розыгрыша. "
                        "На странице указано ограничение по времени и размещена кнопка «Получить подарок». "
                        "Ресурс имеет признаки мошеннического розыгрыша."
                    ),
                    "description_en": (
                        "The investigated webpage uses the Golden Apple (Золотое Яблоко) brand and claims the visitor won a beauty box. "
                        "It offers a gift set for 99 rubles as part of a giveaway. "
                        "The page contains an urgency notice and a button to claim the gift. "
                        "The resource exhibits indicators of a fraudulent giveaway."
                    ),
                }, ensure_ascii=False),
            }
        }],
    }).encode("utf-8")

    cm = MagicMock()
    cm.__enter__.return_value.read.return_value = mock_response
    cm.__exit__.return_value = False

    with patch("urllib.request.urlopen", return_value=cm) as mocked_open:
        analysis = analyze_investigation(
            sample,
            config={
                "llm_api_url": "https://api.sandbase.ai/v1",
                "llm_api_key": "sk-test-sandbase-key-99999",
                "llm_model": "deepseek/deepseek-v4.1-flash:free",
            },
        )

    assert mocked_open.called
    req_obj = mocked_open.call_args[0][0]
    assert req_obj.full_url == "https://api.sandbase.ai/v1/chat/completions"

    assert analysis["scam_type"] == "Мошеннический розыгрыш"
    assert analysis["model_version"] == "deepseek/deepseek-v4.1-flash:free"
    assert analysis["requires_review"] is False
    assert 3 <= count_sentences(analysis["description_ru"]) <= 6
    assert 3 <= count_sentences(analysis["description_en"]) <= 6


def test_llm_error_falls_back_and_hides_api_key():
    """TC-27, SEC-16: при сбое API включается заготовка, а ключ не попадает в ошибки."""
    sample = _load_fixture_data("card.html")
    secret = "sk-super-secret-key-123456789"

    with patch(
        "urllib.request.urlopen",
        side_effect=RuntimeError(f"HTTP 401 Unauthorized for Bearer {secret}"),
    ):
        analysis = analyze_investigation(
            sample,
            config={
                "llm_api_url": "https://api.sandbase.ai/v1",
                "llm_api_key": secret,
                "llm_model": "deepseek/deepseek-v4.1-flash:free",
            },
        )

    assert analysis["requires_review"] is True
    assert analysis["scam_type"] == "Сбор банковских данных"
    assert secret not in json.dumps(analysis, ensure_ascii=False)
    assert secret not in sanitize_error(f"Error with {secret}", api_key=secret)
