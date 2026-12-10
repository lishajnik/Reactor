from copy import deepcopy
from unittest.mock import Mock

import llm_bridge as bridge


def test_adapt_extended_forms():
    result = {
        "forms": [{
            "fields": [{
                "type": "password",
                "name": "password",
                "label": "Пароль",
                "category": "password",
            }]
        }]
    }

    adapted = bridge.adapt_forms(result)

    assert adapted[0]["inputs"][0]["type"] == "password"
    assert adapted[0]["labels"] == ["Пароль"]


def test_adapt_standalone_fields():
    result = {
        "standalone_fields": [{
            "type": "text",
            "name": "card_number",
            "placeholder": "Номер карты",
        }]
    }

    adapted = bridge.adapt_forms(result)

    assert adapted[0]["inputs"][0]["name"] == "card_number"


def test_original_evidence_unchanged():
    result = {
        "forms": [{
            "fields": [{
                "name": "phone",
                "type": "tel",
            }]
        }]
    }

    original = deepcopy(result)

    bridge.adapt_forms(result)

    assert result == original


def test_analyze_evidence(monkeypatch):
    analyzer = Mock(return_value={
        "scam_type": "Мошеннический розыгрыш",
        "description": "Тестовое описание",
        "description_ru": "Тестовое описание",
        "description_en": "Test description",
        "model_version": "test-model",
        "requires_review": False,
        "llm_mode": "llm",
        "llm_warning": "",
    })

    monkeypatch.setattr(
        bridge,
        "analyze_investigation",
        analyzer,
    )

    result = bridge.analyze_evidence({
        "url": "https://example.invalid/",
        "forms": [],
    })

    analyzer.assert_called_once()

    assert result["llm_mode"] == "llm"
    assert result["requires_review"] is True


def test_empty_forms():
    assert bridge.adapt_forms({}) == []


def test_legacy_form_format():
    form = {
        "inputs": [{"name": "password"}],
        "labels": ["Пароль"],
        "buttons": ["Войти"],
    }

    assert bridge.adapt_forms({
        "forms": [form]
    }) == [form]
