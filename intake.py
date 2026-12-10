"""Turn a pasted scam message into reportable targets.

You get the SMS, you copy the whole thing, you paste it here. This pulls the URLs
out - including the obfuscated ones - works out which brand is being spoofed from
the wording rather than the domain, expands shortened links, and drops anything you
have already reported.
"""
import re
import urllib.parse

import reactor as fs

# Scam texts mangle links to dodge filters: hxxps, [.], (dot), spaces.
DEOBF = [
    (re.compile(r"\bh(?:xx|XX)(ps?)\b", re.I), r"htt\1"),
    # (.) [.] {.} and the spelled-out (dot) [dot] {dot}, spaces around them eaten
    (re.compile(r"\s*[\(\[\{]\s*\.\s*[\)\]\}]\s*"), "."),
    (re.compile(r"\s*[\(\[\{]\s*dot\s*[\)\]\}]\s*", re.I), "."),
    (re.compile(r"\s+dot\s+", re.I), "."),
    (re.compile(r"\[\s*:\s*\]"), ":"),
    (re.compile(r"\bhttps?\s*:\s*/\s*/", re.I), lambda m: m.group(0).replace(" ", "")),
]

URL_RE = re.compile(r"""(?xi)
    \b(?:https?://)?                      # optional scheme
    (?:[a-zа-яё0-9](?:[a-zа-яё0-9-]{0,61}[a-zа-яё0-9])?\.)+   # labels
    (?:com|net|org|top|xyz|icu|cyou|shop|store|online|site|club|live|vip|cc|co|io|me|
       info|biz|link|click|fun|life|world|today|app|dev|pro|asia|sg|my|hk|tw|cn|id|ph|
       th|vn|in|uk|ru|tk|ml|ga|cf|gq|buzz|rest|autos|bond|cfd|sbs|lol|mom|quest|kz|by|sa|ae|qa|su|xn--p1ai|рф|рус|бел)
    \b(?:/[^\s<>"'()\[\]]*)?              # optional path
""")

SHORTENERS = {
    "bit.ly", "t.co", "tinyurl.com", "is.gd", "goo.gl", "ow.ly", "buff.ly", "cutt.ly",
    "rb.gy", "rebrand.ly", "shorturl.at", "s.id", "lnkd.in", "t.ly", "tiny.cc", "v.gd",
    "shorte.st", "bl.ink", "trib.al", "u.to", "clck.ru", "qr.ae", "wa.link", "chl.li",
}

# Words a spoofed message uses, mapped to the brand whose abuse desk should hear about it.
from brand import BRAND_ID, BRAND_KEYWORDS, has_brand_hints

BRAND_HINTS = {
    BRAND_ID: list(BRAND_KEYWORDS),
}

# Phrases that mark the message as a scam - shown back so you can paste them into a report.
LURES = [
    (
        r"verif(y|ication)|подтверд|верифиц|подтвержден",
        "Требование подтверждения"
    ),
    (
        r"suspend|deactivat|blocked|locked|заблокир|блокиров|приостанов",
        "Угроза блокировки аккаунта"
    ),
    (
        r"unusual (login|activity)|new device|logged in from|"
        r"подозрительн\w* вход|новое устройство|необычн\w* активност",
        "Поддельное предупреждение безопасности"
    ),
    (
        r"within \d+ ?(hours?|hrs?|minutes?|mins?)|immediately|urgent|"
        r"срочно|немедленно|только сегодня|последний шанс|"
        r"в течение \d+",
        "Искусственная срочность"
    ),
    (
        r"click (the )?link|tap (the )?link|follow the link|"
        r"перейд\w* по ссылке|нажмите на ссылку",
        "Побуждение перейти по ссылке"
    ),
    (
        r"one[- ]?time|otp|code|password|pin|"
        r"\bкод\w*|\bпарол\w*|пин-код|cvv|cvc",
        "Запрос кода или пароля"
    ),
    (
        r"prize|reward|refund|claim|won|"
        r"приз|розыгрыш|подарок|выиграл|выигрыш|"
        r"возврат|бьюти-бокс|бонус",
        "Приманка в виде предложения"
    ),
    (
        r"deliver|parcel|package|customs|shipping|"
        r"доставк|посылк|курьер|отправлени",
        "Поддельная доставка"
    ),
    (
        r"bank card|credit card|номер карты|"
        r"банковск\w* карт|срок действия",
        "Запрос банковских данных"
    ),
    (
        r"распродаж|скидк|акци[яию]|"
        r"sale|discount",
        "Приманка в виде акции"
    ),
    (
        r"опрос|анкет|survey",
        "Предложение пройти опрос"
    ),
]


def deobfuscate(text):
    out = text or ""
    for pat, rep in DEOBF:
        out = pat.sub(rep, out)
    return out


def extract_urls(text):
    clean = deobfuscate(text or "")
    seen, out = set(), []
    for m in URL_RE.finditer(clean):
        raw = m.group(0).rstrip(".,;:)]}’\"'")
        url = raw if raw.lower().startswith(("http://", "https://")) else "https://" + raw
        host = (urllib.parse.urlparse(url).hostname or "").lower()
        if not host or host in seen:
            continue
        # an email address is not a link
        start = m.start()
        if start and clean[start - 1] == "@":
            continue
        seen.add(host)
        out.append(url)
    return out


def guess_brand(text, url=""):
    if has_brand_hints(text, url):
        return BRAND_ID
    return None


def lures(text):
    low = (text or "").lower()
    return [label for pat, label in LURES if re.search(pat, low)]


def is_shortener(url):
    return (urllib.parse.urlparse(url).hostname or "").lower().lstrip("www.") in SHORTENERS


def expand(url, allow_touch=True):
    """Follow a shortener to its real destination.

    Only runs for known shortener hosts, so an ordinary phishing link is never
    fetched here. Returns (final_url, note)."""
    if not is_shortener(url):
        return url, ""
    if not allow_touch:
        return url, 'Сокращённая ссылка — раскрытие пропущено'
    st, _ = fs.http(url, method="HEAD")
    # fs.http follows redirects; on failure fall back to the original
    try:
        req = __import__("urllib.request", fromlist=["request"]).Request(
            url, headers={"User-Agent": fs.UA}, method="HEAD")
        with __import__("urllib.request", fromlist=["request"]).urlopen(req, timeout=20) as r:
            final = r.geturl()
        return final, (f"expanded from {urllib.parse.urlparse(url).hostname}"
                       if final != url else 'Сервис сокращения не выполнил перенаправление')
    except Exception as e:
        return url, f"could not expand ({type(e).__name__})"


def parse(text, known_hosts=(), allow_touch=True):
    """The whole intake step: text in, reportable targets out."""
    urls = extract_urls(text)
    hint = lures(text)
    out = []
    for u in urls:
        final, note = expand(u, allow_touch)
        host = (urllib.parse.urlparse(final).hostname or "").lower()
        out.append({
            "url": final, "host": host,
            "domain": fs.registrable_domain(host) if host else "",
            "original": u if final != u else None,
            "brand": BRAND_ID,
            "brand_match": has_brand_hints(text, final),
            "brand_warning": (
                ""
                if has_brand_hints(text, final)
                else "Нет явных признаков бренда. Требуется проверка специалистом."
            ),
            "note": note,
            "already_reported": host in set(known_hosts),
        })
    return {"targets": out, "lures": hint,
            "summary": (f"Найдено ссылок: {len(out)}" + (f", признаков мошенничества: {len(hint)}" if hint else ""))}


def selftest():
    sms = ("GoldApple Security: Unusual login detected. Your account will be suspended "
           "within 24 hours. Verify now: hxxps://goldapple-verify[.]top/auth?id=99 "
           "Do not share your OTP code.")
    got = extract_urls(sms)
    assert got == ["https://goldapple-verify.top/auth?id=99"], got
    assert guess_brand(sms) == BRAND_ID
    L = lures(sms)
    for expect in ('Угроза блокировки аккаунта', 'Поддельное предупреждение безопасности',
                   'Искусственная срочность', 'Требование подтверждения'):
        assert expect in L, (expect, L)

    # brand comes from the wording, because the domain is deliberately meaningless
    tg = "Золотое Яблоко: confirm your number at https://xk28fj.icu/login"
    assert guess_brand(tg) == BRAND_ID
    assert extract_urls(tg) == ["https://xk28fj.icu/login"]

    # obfuscation styles
    for variant in ("go to evil (dot) com now", "go to evil[dot]com now",
                    "go to evil dot com now", "go to evil[.]com now"):
        assert extract_urls(variant) == ["https://evil.com"], variant
    assert deobfuscate("hxxp://a") == "http://a" and deobfuscate("hxxps://a") == "https://a"
    assert extract_urls("hxxp://bad{.}xyz/a") == ["http://bad.xyz/a"]
    # an email address must not be mistaken for a link
    assert extract_urls("mail me at someone@gmail.com") == []
    # duplicates on the same host collapse
    assert len(extract_urls("a.top/1 and a.top/2")) == 1

    assert is_shortener("https://bit.ly/abc") and not is_shortener("https://evil.top/x")
    # a plain phishing link is never fetched during expansion
    assert expand("https://evil.top/x", allow_touch=True) == ("https://evil.top/x", "")

    p = parse(sms, known_hosts=["goldapple-verify.top"], allow_touch=False)
    assert p["targets"][0]["already_reported"] is True
    assert p["targets"][0]["brand"] == BRAND_ID
    assert p["targets"][0]["domain"] == "goldapple-verify.top"
    print("intake selftest OK")


if __name__ == "__main__":
    selftest()
