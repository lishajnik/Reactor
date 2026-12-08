import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "ui.html"

source = PATH.read_text(encoding="utf-8")

# Заголовки и подписи HTML.
labels = {
    "Recon": "Сбор информации",
    "Domain": "Домен",
    "Registered": "Дата регистрации",
    "Registrar": "Регистратор",
    "IPs": "IP-адреса",
    "Nameservers": "DNS-серверы",
    "Network": "Сеть",
    "Abuse contacts": "Контакты для жалоб",
    "Blocklist APIs": "API сервисов блокировки",
    "Service": "Сервис",
    "Result": "Результат",
    "Response": "Ответ",
    "Email complaints": "Жалобы по электронной почте",
    "To": "Получатель",
    "Who": "Организация",
    "Compose in": "Открыть в",
    "Saved copy": "Сохранённая копия",
    "Mail app": "Почтовая программа",
    "Human-only forms": "Формы для ручного заполнения",
    "Gate": "Защита",
    "Choices made": "Выбранные параметры",
    "Learned": "Сохранённые действия",
    "Check these": "Требуется проверка",
    "What you still do": "Оставшиеся действия",
    "Batch result": "Результаты пакетной обработки",
    "Link": "Ссылка",
    "Blocklists": "Сервисы блокировки",
    "Drafts": "Черновики",
    "Done — close browser": "Завершить и закрыть браузер",
    "open": "Открыть",
}

# Полные пользовательские сообщения.
phrases = {
    "This tool sends nothing. Each link opens a prefilled draft in your own mail app — you read it and press Send there.":
        "Каждая ссылка открывает подготовленный черновик письма. Проверьте его и отправьте самостоятельно.",

    "Glance down the list. <b>Submit all</b> presses Submit on every CAPTCHA-free tab. The CAPTCHA ones are yours — solve and submit them in the browser, and whatever you click there is learned for next time.":
        "Проверьте список. Кнопка <b>Отправить все</b> отправляет формы без CAPTCHA. Формы с CAPTCHA необходимо заполнить и отправить вручную. Выполненные действия сохраняются для последующего использования.",

    "No links found. Paste the raw message — forwarding sometimes strips them.":
        "Ссылки не найдены. Вставьте исходный текст сообщения: при пересылке ссылки могут удаляться.",

    "Blocklist APIs + complaint drafts for each. Vendor forms are one page at a time — use “Use as single target”.":
        "Для каждой ссылки используются сервисы блокировки и создаются черновики жалоб. Формы сервисов обрабатываются отдельно.",

    "Open all ${d.emails.length} in Gmail":
        "Открыть все (${d.emails.length}) в Gmail",

    "Open all ${d.emails.length} in my mail app":
        "Открыть все (${d.emails.length}) в почтовой программе",

    "Vendor tabs ${d.open ? '— open' : '— closed'}":
        "Формы сервисов ${d.open ? '— открыты' : '— закрыты'}",

    "Submit all (${d.ready} ready)":
        "Отправить все (готово: ${d.ready})",

    "— brand new, strong phishing signal":
        "— недавно зарегистрированный домен, требуется проверка",

    "(Cloudflare fronts it — report to Cloudflare first, they reach the real host)":
        "(Ресурс использует Cloudflare. Жалобу можно направить в службу Cloudflare.)",
}

# Сообщения JavaScript, включая всплывающие окна.
messages = {
    "Remove ": "Удалить ",
    "Nothing checked": "Не выбрано ни одной ссылки",
    "URL must start with http:// or https://":
        "URL должен начинаться с http:// или https://",

    "Send real abuse reports about ${picks.length} link(s)?":
        "Отправить реальные жалобы на ${picks.length} ресурс(ов)?",

    "Reports are permanent.":
        "Отправленные жалобы нельзя отменить из Reactor.",

    "This sends real abuse reports about:":
        "Будут отправлены реальные жалобы на ресурс:",

    "Reports are permanent and go to third parties. Continue?":
        "Жалобы будут переданы сторонним организациям. Продолжить?",

    "Press Submit on every CAPTCHA-free tab now?":
        "Отправить все формы без CAPTCHA?",

    "These are real abuse reports and cannot be recalled.":
        "Это реальные жалобы. Их нельзя отозвать через Reactor.",

    "This fetches the phishing page from YOUR IP address.":
        "Страница будет открыта с ВАШЕГО IP-адреса.",

    "Every other check avoids that. Only do it if you want to see what the page serves now.":
        "Остальные проверки не открывают страницу напрямую. Продолжайте только при необходимости.",

    "reporting…": "Обработка жалоб…",
    "looking it up…": "Сбор информации…",
    "checking registry, DNS, urlscan, VirusTotal…":
        "Проверка реестра, DNS, urlscan и VirusTotal…",
}

total = 0

for old, new in labels.items():
    pattern = r"(?<=>)" + re.escape(old) + r"(?=<)"
    source, count = re.subn(
        pattern,
        lambda m: new,
        source,
    )
    total += count

for old, new in phrases.items():
    pattern = r"\s+".join(
        re.escape(part)
        for part in old.split()
    )

    source, count = re.subn(
        pattern,
        lambda m: new,
        source,
    )
    total += count

for old, new in messages.items():
    # Только известные пользовательские фрагменты,
    # без глобального перевода технических статусов.
    if old == "Remove ":
        total += source.count("confirm('Remove ")
        source = source.replace(
            "confirm('Remove ",
            "confirm('Удалить ",
        )
        continue

    total += source.count(old)
    source = source.replace(old, new)

# Значения по умолчанию в отображаемых полях.
for old, new in [
    ("||'unknown'", "||'Неизвестно'"),
    ("||'none published'", "||'Не опубликованы'"),
    ("A concerned internet user", "Специалист по защите от цифровых рисков"),
    (">none confirmed<", ">Нет подтверждений<"),
]:
    total += source.count(old)
    source = source.replace(old, new)

PATH.write_text(source, encoding="utf-8")

print("Количество выполненных замен:", total)
print("Обновлён:", PATH)
