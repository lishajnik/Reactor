"""Адаптация доказательств Reactor для LLM-анализатора."""

from llm_analyzer import analyze_investigation


def adapt_forms(result):
    adapted = []

    for form in result.get("forms", []):
        if "inputs" in form and "fields" not in form:
            adapted.append({
                "inputs": list(form.get("inputs", [])),
                "labels": list(form.get("labels", [])),
                "buttons": list(form.get("buttons", [])),
            })
            continue

        inputs = []
        labels = []

        for field in form.get("fields", []):
            inputs.append({
                "type": field.get("type", ""),
                "name": field.get("name", ""),
                "placeholder": field.get("placeholder", ""),
                "category": field.get("category", ""),
                "autocomplete": field.get("autocomplete", ""),
            })

            label = (
                field.get("label")
                or field.get("aria_label")
                or field.get("placeholder")
            )

            if label:
                labels.append(str(label))

        adapted.append({
            "inputs": inputs,
            "labels": labels,
            "buttons": [],
        })

    standalone = result.get("standalone_fields", [])

    if standalone:
        adapted.append({
            "inputs": [
                {
                    "type": field.get("type", ""),
                    "name": field.get("name", ""),
                    "placeholder": field.get("placeholder", ""),
                    "category": field.get("category", ""),
                    "autocomplete": field.get("autocomplete", ""),
                }
                for field in standalone
            ],
            "labels": [
                str(field.get("label"))
                for field in standalone
                if field.get("label")
            ],
            "buttons": [],
        })

    return adapted


def analyze_evidence(
    result,
    output_dir=None,
    config=None,
):
    prepared = dict(result)

    prepared["forms"] = adapt_forms(result)

    analysis = analyze_investigation(
        prepared,
        output_dir=output_dir,
        config=config,
    )

    allowed = (
        "scam_type",
        "description",
        "description_ru",
        "description_en",
        "model_version",
        "llm_mode",
        "llm_warning",
    )

    response = {
        key: analysis[key]
        for key in allowed
        if key in analysis
    }

    # Результат должен проверяться оператором,
    # даже если LLM успешно сформировала описание.
    response["requires_review"] = True

    return response
