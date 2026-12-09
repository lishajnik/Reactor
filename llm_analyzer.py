"""Модуль классификации мошеннических схем и генерации описаний через LLM (задачи 5.0, 5.4, 5.5)."""

from __future__ import annotations

import base64
import json
import os
import re
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any


SCAM_TYPES: tuple[str, ...] = (
    "Мошеннический розыгрыш",
    "Фейковый магазин или распродажа",
    "Сбор банковских данных",
    "Кража учётных данных",
    "Доставка, возврат или опрос с оплатой",
    "Другая мошенническая схема",
)

SCAM_TYPE_EN: dict[str, str] = {
    "Мошеннический розыгрыш": "fraudulent giveaway",
    "Фейковый магазин или распродажа": "fake online store or sale",
    "Сбор банковских данных": "bank card data harvesting",
    "Кража учётных данных": "credential phishing",
    "Доставка, возврат или опрос с оплатой": "delivery, refund, or paid survey scam",
    "Другая мошенническая схема": "other fraudulent scheme",
}

SCAM_TYPE_ALIASES: dict[str, str] = {
    "розыгрыш": "Мошеннический розыгрыш",
    "мошеннический розыгрыш": "Мошеннический розыгрыш",
    "фейковый магазин": "Фейковый магазин или распродажа",
    "фейковый магазин или распродажа": "Фейковый магазин или распродажа",
    "сбор банковских данных": "Сбор банковских данных",
    "кража учётных данных": "Кража учётных данных",
    "кража учетных данных": "Кража учётных данных",
    "доставка, возврат или опрос": "Доставка, возврат или опрос с оплатой",
    "доставка, возврат или опрос с оплатой": "Доставка, возврат или опрос с оплатой",
    "другое": "Другая мошенническая схема",
    "другая мошенническая схема": "Другая мошенническая схема",
}

FALLBACK_WARNING_RU = "LLM недоступна. Описание требует проверки."
FALLBACK_WARNING_EN = "LLM is unavailable. Description requires manual review."

SYSTEM_PROMPT = """Ты — аналитик по информационной безопасности и защите бренда «Золотое Яблоко» (goldapple.ru).
Твоя задача — проанализировать переданные факты о подозрительной веб-странице (URL, заголовок, видимый текст, поля форм и скриншоты, если переданы) и подготовить структурированное описание для жалобы регистратору, хостинг-провайдеру и регуляторам.

СТРОГИЕ ПРАВИЛА:
1. Используй ТОЛЬКО факты, явно присутствующие во входных данных. ЗАПРЕЩЕНО домысливать, выдумывать ненайденные поля форм, суммы, редиректы, платёжные системы, контакты или действия, которых нет в переданных данных.
2. Классифицируй ресурс РОВНО в один из 6 типов (поле scam_type должно буквально совпадать с одной из строк):
   - "Мошеннический розыгрыш" — обещание приза, подарка, бьюти-бокса, выигрыша, участия в акции/розыгрыше.
   - "Фейковый магазин или распродажа" — поддельный каталог товаров, скидки, распродажа, корзина/оформление заказа от имени бренда.
   - "Сбор банковских данных" — явные поля ввода реквизитов карты (номер карты, срок действия, CVV/CVC). При наличии полей карты ВСЕГДА выбирай этот тип, даже если на странице упоминается доставка или подарок.
   - "Кража учётных данных" — имитация входа в личный кабинет, поля логина/телефона/email и пароля или кода подтверждения, угрозы блокировки аккаунта.
   - "Доставка, возврат или опрос с оплатой" — предложение оплатить доставку, оформить возврат средств или пройти опрос за вознаграждение без явных полей банковской карты на странице.
   - "Другая мошенническая схема" — любая иная подозрительная активность, не подходящая под категории выше.
3. Поле description_ru: строго от 3 до 6 законченных предложений на русском языке в деловом стиле. Укажи: использование бренда (если есть в данных), что именно размещено на странице, какие действия или данные запрашиваются у пользователя, и почему ресурс классифицирован указанным образом.
4. Поле description_en: строго от 3 до 6 законченных предложений на английском языке — точный смысловой эквивалент description_ru для иностранных регистраторов и хостеров. Бренд указывай как "Golden Apple (Золотое Яблоко)".
5. Не упоминай служебные фразы вроде "на основе предоставленного JSON" и не добавляй Markdown-разметку внутри текстовых полей.
6. Верни ТОЛЬКО валидный JSON-объект без пояснений до или после него:
{
  "scam_type": "<один из 6 типов>",
  "description_ru": "<3-6 предложений на русском>",
  "description_en": "<3-6 предложений на английском>"
}"""


class _FormExtractor(HTMLParser):
    """Извлекает поля ввода, подписи и кнопки из HTML без выполнения JS."""

    def __init__(self) -> None:
        super().__init__()
        self.inputs: list[dict[str, str]] = []
        self.labels: list[str] = []
        self.buttons: list[str] = []
        self._capture_tag: str | None = None
        self._buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag_l == "input":
            self.inputs.append({
                "type": attr_map.get("type", "text") or "text",
                "name": attr_map.get("name", ""),
                "placeholder": attr_map.get("placeholder", ""),
            })
        elif tag_l in ("label", "button"):
            self._capture_tag = tag_l
            self._buffer = []

    def handle_data(self, data: str) -> None:
        if self._capture_tag:
            self._buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if self._capture_tag == tag_l:
            text = " ".join("".join(self._buffer).split())
            if text:
                if tag_l == "label":
                    self.labels.append(text)
                elif tag_l == "button":
                    self.buttons.append(text)
            self._capture_tag = None
            self._buffer = []


def extract_forms_from_html(html: str) -> list[dict[str, Any]]:
    """Возвращает список признаков форм, полей, подписей и кнопок из HTML."""
    if not html:
        return []
    parser = _FormExtractor()
    parser.feed(html)
    if not (parser.inputs or parser.labels or parser.buttons):
        return []
    return [{
        "inputs": parser.inputs,
        "labels": parser.labels,
        "buttons": parser.buttons,
    }]


def load_llm_config(
    config: dict[str, Any] | None = None,
    config_path: str | Path = "config.json",
) -> dict[str, Any]:
    """Загружает настройки LLM из словаря, локального config.json или переменных окружения."""
    data: dict[str, Any] = {}
    if config is not None:
        data = dict(config)
    else:
        path = Path(config_path)
        if not path.is_file():
            path = Path(__file__).resolve().parent / "config.json"
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = {}

    return {
        "provider": str(
            data.get("llm_provider")
            or os.getenv("REACTOR_LLM_PROVIDER", "sandbase")
        ).strip(),
        "base_url": str(
            data.get("llm_api_url")
            or data.get("llm_base_url")
            or os.getenv("REACTOR_LLM_BASE_URL", "[https://api.sandbase.ai/v1](https://api.sandbase.ai/v1)")
        ).strip(),
        "api_key": str(
            data.get("llm_api_key")
            or os.getenv("REACTOR_LLM_API_KEY", "")
        ).strip(),
        "model": str(
            data.get("llm_model")
            or os.getenv("REACTOR_LLM_MODEL", "deepseek/deepseek-v4.1-flash:free")
        ).strip(),
        "timeout": int(
            data.get("llm_timeout")
            or os.getenv("REACTOR_LLM_TIMEOUT", "45")
        ),
        "vision": str(data.get("llm_vision", "off")).strip().lower()
        in ("on", "true", "1", "yes"),
    }


def sanitize_error(message: str, api_key: str = "") -> str:
    """Удаляет API-ключ и Bearer-токены из сообщений об ошибках (SEC-16)."""
    cleaned = str(message)
    if api_key:
        cleaned = cleaned.replace(api_key, "***")
    cleaned = re.sub(r"(Bearer\s+)[^\s\"']+", r"\1***", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(sk-[A-Za-z0-9_\-]{6,})", "***", cleaned)
    return cleaned


def normalize_scam_type(raw: str) -> str:
    """Приводит тип схемы к одному из 6 канонических значений контракта."""
    if not raw:
        return "Другая мошенническая схема"
    text = " ".join(str(raw).strip().split())
    if text in SCAM_TYPES:
        return text
    low = text.lower().replace("ё", "е")
    for alias, canonical in SCAM_TYPE_ALIASES.items():
        if alias.replace("ё", "е") == low:
            return canonical
    for canonical in SCAM_TYPES:
        if canonical.lower().replace("ё", "е") in low:
            return canonical
    return "Другая мошенническая схема"


def count_sentences(text: str) -> int:
    """Подсчитывает количество законченных предложений в тексте."""
    if not text or not text.strip():
        return 0
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p.strip()]
    return len(parts)


def classify_by_rules(
    title: str = "",
    text: str = "",
    forms: list[dict[str, Any]] | None = None,
) -> str:
    """Эвристическая классификация по признакам страницы для режима заготовки (задача 5.5)."""
    forms = forms or []
    form_chunks: list[str] = []
    has_password_input = False

    for form in forms:
        for inp in form.get("inputs", []):
            itype = str(inp.get("type", "")).lower()
            if itype == "password":
                has_password_input = True
            form_chunks.append(str(inp.get("name", "")))
            form_chunks.append(str(inp.get("placeholder", "")))
        form_chunks.extend(str(x) for x in form.get("labels", []))
        form_chunks.extend(str(x) for x in form.get("buttons", []))

    combined = f"{title}\n{text}\n" + "\n".join(form_chunks)
    low = combined.lower().replace("ё", "е")

    # Приоритет 1: Сбор банковских данных (явные поля карты)
    card_hits = sum(
        1
        for kw in (
            "cvv",
            "cvc",
            "номер банковской карты",
            "номер карты",
            "срок действия",
            "мм/гг",
            "mm/yy",
            "0000 0000",
            "card number",
        )
        if kw in low
    )
    if card_hits >= 2 or ("cvv" in low and ("карт" in low or "оплат" in low)):
        return "Сбор банковских данных"

    # Приоритет 2: Кража учётных данных
    login_hits = sum(
        1
        for kw in (
            "личный кабинет",
            "пароль",
            "учетную запись",
            "учетная запись",
            "войти",
            "авторизац",
            "вход в аккаунт",
            "код из смс",
            "подтвердите данные",
        )
        if kw in low
    )
    if has_password_input or login_hits >= 2:
        return "Кража учётных данных"

    # Приоритет 3: Мошеннический розыгрыш
    giveaway_hits = sum(
        1
        for kw in (
            "розыгрыш",
            "выиграли",
            "бьюти-бокс",
            "подарочный набор",
            "получить подарок",
            "приз",
            "поздравляем",
            "бесплатный набор",
        )
        if kw in low
    )
    if giveaway_hits >= 2:
        return "Мошеннический розыгрыш"

    # Приоритет 4: Доставка, возврат или опрос с оплатой
    delivery_hits = sum(
        1
        for kw in (
            "оплата доставки",
            "оплатить доставку",
            "доставка подарка",
            "возврат средств",
            "оформить возврат",
            "пройдите опрос",
            "вознаграждение за опрос",
        )
        if kw in low
    )
    if delivery_hits >= 1:
        return "Доставка, возврат или опрос с оплатой"

    # Приоритет 5: Фейковый магазин или распродажа
    shop_hits = sum(
        1
        for kw in (
            "распродажа",
            "скидк",
            "каталог",
            "в корзину",
            "оформить заказ",
            "интернет-магазин",
            "ликвидация",
            "суперцена",
        )
        if kw in low
    )
    if shop_hits >= 2:
        return "Фейковый магазин или распродажа"

    return "Другая мошенническая схема"


def build_user_prompt(
    url: str,
    title: str,
    text: str,
    forms: list[dict[str, Any]] | None = None,
    final_url: str = "",
) -> str:
    """Формирует пользовательский промпт строго из собранных данных ресурса."""
    payload = {
        "url": url,
        "final_url": final_url or url,
        "title": title or "",
        "visible_text": (text or "")[:6000],
        "forms": forms or [],
    }
    return (
        "Проанализируй собранные данные подозрительной страницы и верни JSON строго по формату.\n"
        "Собранные данные (JSON):\n"
        f"{json.dumps(payload, ensure_ascii=False, indent=2)}"
    )


def build_fallback_analysis(
    url: str,
    title: str = "",
    text: str = "",
    forms: list[dict[str, Any]] | None = None,
    reason: str = "",
) -> dict[str, Any]:
    """Режим заготовки без LLM (задача 5.5): описание по шаблону с пометкой «требует проверки»."""
    forms = forms or []
    scam_type = classify_by_rules(title=title, text=text, forms=forms)
    scam_en = SCAM_TYPE_EN[scam_type]

    low = f"{title}\n{text}".lower().replace("ё", "е")
    mentions_brand = any(
        kw in low for kw in ("золотое яблоко", "goldapple", "gold apple")
    )

    labels: list[str] = []
    buttons: list[str] = []
    for form in forms:
        labels.extend(form.get("labels", []))
        buttons.extend(form.get("buttons", []))

    if mentions_brand:
        s1_ru = f"На исследуемой странице {url} обнаружено упоминание бренда «Золотое Яблоко»."
        s1_en = f"The investigated page at {url} references the Golden Apple (Золотое Яблоко) brand."
    else:
        s1_ru = f"Проведён автоматический сбор данных по адресу {url}."
        s1_en = f"Automated data collection was performed for the page at {url}."

    if title:
        s2_ru = f"Заголовок страницы — «{title}», по найденным признакам ресурс предварительно отнесён к категории «{scam_type}»."
        s2_en = f'The page title is "{title}", and based on extracted indicators the resource is preliminarily classified as {scam_en}.'
    else:
        s2_ru = f"По найденным признакам текста ресурс предварительно отнесён к категории «{scam_type}»."
        s2_en = f"Based on extracted text indicators, the resource is preliminarily classified as {scam_en}."

    if labels:
        shown_labels = ", ".join(labels[:4])
        s3_ru = f"На странице зафиксированы поля формы: {shown_labels}."
        s3_en = f"The page contains form input labels including: {shown_labels}."
    elif buttons:
        shown_buttons = ", ".join(buttons[:3])
        s3_ru = f"На странице обнаружены элементы взаимодействия с пользователем, включая кнопку «{shown_buttons}»."
        s3_en = f'The page contains interactive elements including a button labeled "{shown_buttons}".'
    else:
        snippet = " ".join((text or "").split())[:140]
        if snippet:
            s3_ru = f"В видимом тексте страницы присутствует фрагмент: «{snippet}»."
            s3_en = f'The visible page text includes the excerpt: "{snippet}".'
        else:
            s3_ru = "Текстовое содержимое страницы ограничено или отсутствует."
            s3_en = "The visible textual content of the page is limited or empty."

    s4_ru = f"Режим заготовки без LLM: {FALLBACK_WARNING_RU}"
    s4_en = f"Template mode without LLM: {FALLBACK_WARNING_EN}"

    description_ru = f"{s1_ru} {s2_ru} {s3_ru} {s4_ru}"
    description_en = f"{s1_en} {s2_en} {s3_en} {s4_en}"

    return {
        "scam_type": scam_type,
        "description": description_ru,
        "description_ru": description_ru,
        "description_en": description_en,
        "model_version": "",
        "requires_review": True,
        "llm_mode": "fallback",
        "llm_warning": reason or FALLBACK_WARNING_RU,
    }


def _build_chat_url(base_url: str) -> str:
    url = base_url.rstrip("/")
    if url.endswith("/chat/completions"):
        return url
    return f"{url}/chat/completions"


def _encode_screenshots(
    screenshots: list[dict[str, Any]] | None,
    output_dir: str | Path | None,
    max_images: int = 2,
) -> list[dict[str, Any]]:
    if not screenshots or not output_dir:
        return []
    base = Path(output_dir)
    parts: list[dict[str, Any]] = []
    for item in screenshots[:max_images]:
        rel = item.get("path")
        if not rel:
            continue
        img_path = base / rel
        if img_path.is_file():
            encoded = base64.b64encode(img_path.read_bytes()).decode("ascii")
            parts.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{encoded}"},
            })
    return parts


def _extract_json_object(content: str) -> dict[str, Any]:
    """Извлекает JSON-объект из ответа модели (поддерживает Markdown-блоки ```json)."""
    text = (content or "").strip()
    if not text:
        raise ValueError("Пустой ответ от LLM")

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    fenced = re.search(
        r"```(?:json)?\s*(\{.*?\})\s*```",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if fenced:
        parsed = json.loads(fenced.group(1))
        if isinstance(parsed, dict):
            return parsed

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        parsed = json.loads(text[start : end + 1])
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("Не удалось извлечь JSON из ответа LLM")


def _request_chat_completion(
    endpoint: str,
    api_key: str,
    payload: dict[str, Any],
    timeout: int,
) -> dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "Reactor-Investigate/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw)


def analyze_investigation(
    result: dict[str, Any],
    output_dir: str | Path | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Анализирует собранные данные через OpenAI-совместимую LLM или переключается в режим заготовки."""
    url = str(result.get("url", ""))
    final_url = str(result.get("final_url") or url)
    title = str(result.get("title", ""))
    text = str(result.get("text", ""))
    forms = result.get("forms") or []
    screenshots = result.get("screenshots") or []

    cfg = load_llm_config(config=config)
    api_key = cfg["api_key"]
    base_url = cfg["base_url"]
    model = cfg["model"]

    if not api_key or not base_url or not model:
        return build_fallback_analysis(
            url=url,
            title=title,
            text=text,
            forms=forms,
            reason="API-ключ LLM не настроен. Использован режим заготовки.",
        )

    endpoint = _build_chat_url(base_url)
    user_text = build_user_prompt(
        url=url,
        title=title,
        text=text,
        forms=forms,
        final_url=final_url,
    )

    image_parts = _encode_screenshots(screenshots, output_dir) if cfg["vision"] else []
    if image_parts:
        user_content: Any = [{"type": "text", "text": user_text}, *image_parts]
    else:
        user_content = user_text

    payload: dict[str, Any] = {
        "model": model,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
    }

    try:
        try:
            response_data = _request_chat_completion(
                endpoint=endpoint,
                api_key=api_key,
                payload=payload,
                timeout=cfg["timeout"],
            )
        except urllib.error.HTTPError as exc:
            # Если выбранная модель/шлюз не принимает изображения, повторяем текстовый запрос
            if image_parts and exc.code in (400, 415, 422):
                payload["messages"][1]["content"] = user_text
                response_data = _request_chat_completion(
                    endpoint=endpoint,
                    api_key=api_key,
                    payload=payload,
                    timeout=cfg["timeout"],
                )
            else:
                raise

        choices = response_data.get("choices") or []
        if not choices:
            raise ValueError("Ответ LLM не содержит choices")

        message_content = choices[0].get("message", {}).get("content", "")
        parsed = _extract_json_object(message_content)

        scam_type = normalize_scam_type(parsed.get("scam_type", ""))
        desc_ru = " ".join(str(parsed.get("description_ru", "")).split())
        desc_en = " ".join(str(parsed.get("description_en", "")).split())

        if not desc_ru or not desc_en:
            raise ValueError("LLM вернула пустое описание на одном из языков")

        ru_cnt = count_sentences(desc_ru)
        en_cnt = count_sentences(desc_en)
        requires_review = not (3 <= ru_cnt <= 6 and 3 <= en_cnt <= 6)

        model_version = str(response_data.get("model") or model).strip()

        return {
            "scam_type": scam_type,
            "description": desc_ru,
            "description_ru": desc_ru,
            "description_en": desc_en,
            "model_version": model_version,
            "requires_review": requires_review,
            "llm_mode": "llm",
            "llm_warning": (
                "Количество предложений вне диапазона 3–6, рекомендуется проверка."
                if requires_review
                else ""
            ),
        }

    except Exception as exc:
        safe_msg = sanitize_error(str(exc), api_key=api_key)
        return build_fallback_analysis(
            url=url,
            title=title,
            text=text,
            forms=forms,
            reason=f"{FALLBACK_WARNING_RU} ({safe_msg})",
        )
