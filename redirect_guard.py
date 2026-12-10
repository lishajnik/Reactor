"""Контроль перенаправлений исследуемого ресурса."""

from urllib.parse import urljoin, urlsplit, urldefrag

from network_guard import UnsafeURLError, parse_network_url


MAX_REDIRECTS = 5


class RedirectGuard:

    def __init__(self, validator, max_redirects=MAX_REDIRECTS):
        if not 0 <= max_redirects <= MAX_REDIRECTS:
            raise ValueError("Недопустимый лимит редиректов")

        self.validator = validator
        self.max_redirects = max_redirects
        self.history = []
        self.visited = set()

    def start(self, url):
        self.validator(url)

        url, _ = urldefrag(url)

        self.history.clear()
        self.visited = {url}

        return url

    def follow(self, current_url, location):
        if len(self.history) >= self.max_redirects:
            raise UnsafeURLError(
                "Превышен лимит перенаправлений"
            )

        if not isinstance(location, str) or not location.strip():
            raise UnsafeURLError(
                "Отсутствует адрес перенаправления"
            )

        if "\\" in location or any(
            ord(c) <= 32 or ord(c) == 127
            for c in location
        ):
            raise UnsafeURLError(
                "Недопустимые символы в адресе"
            )

        target = urljoin(current_url, location)
        target, _ = urldefrag(target)

        parsed = urlsplit(target)

        if parsed.scheme not in ("http", "https"):
            raise UnsafeURLError(
                "Запрещённая схема перенаправления"
            )

        self.validator(target)

        if target in self.visited:
            raise UnsafeURLError(
                "Обнаружен цикл перенаправлений"
            )

        self.visited.add(target)

        self.history.append({
            "from": current_url,
            "to": target,
        })

        return target
