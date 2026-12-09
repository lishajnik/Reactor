# Reactor — Tested environment

## Operating system
PRETTY_NAME="Kali GNU/Linux Rolling"
NAME="Kali GNU/Linux"
VERSION_ID="2026.2"
VERSION="2026.2"
VERSION_CODENAME=kali-rolling
ID=kali
ID_LIKE=debian
HOME_URL="https://www.kali.org/"
SUPPORT_URL="https://forums.kali.org/"
BUG_REPORT_URL="https://bugs.kali.org/"
ANSI_COLOR="1;31"

## Python
Python 3.14.7

## Chromium
Chromium 148.0.7778.178 built on Debian GNU/Linux forky/sid

## Node.js
v24.15.0

## Playwright
1.55.0+ds

## Bubblewrap
bubblewrap 0.11.2

## User namespaces
kernel.unprivileged_userns_clone = 1

## Playwright compatibility

The project uses playwright_compat.py and a local
playwright-core 1.55.0 driver to resolve compatibility
issues with the Kali Linux system packages.

## Automated tests

232 passed in 12.76s

Run all tests:

    python3 -m pytest -q

## Security configuration

- Chromium sandbox enabled.
- JavaScript disabled during investigation.
- Service workers blocked.
- File downloads disabled.
- HTTP redirects validated before following.
- Maximum 10 registered page requests.
- Investigation timeout: 90 seconds.
- Maximum HTML response size: 5 MiB.
- Maximum 5 redirects per fetch.
- Offline HTML rendering.
- Local test targets only.

## Known limitations

- Public website investigation is not enabled.
- Chromium isolation inside Bubblewrap passed the diagnostic test.
- External resources are blocked during offline rendering.
- Production proxy integration is not implemented.
- Server integration is pending.

## Автономное отображение ресурсов

Реализована поддержка предварительно подготовленных CSS
и растровых изображений внутри изолированного Chromium.

Поддерживаемые форматы:
- CSS;
- PNG;
- JPEG;
- WebP;
- GIF.

Ограничения:
- не более 20 ресурсов;
- не более 2 МиБ на один ресурс;
- не более 10 МиБ суммарно;
- JavaScript и SVG запрещены;
- неизвестные сетевые запросы блокируются;
- Chromium не имеет прямого доступа к сети.

## Управление временем исследования

Родительский процесс передаёт оставшийся бюджет
времени изолированному обработчику.

Проверено принудительное завершение основной
и обычных дочерних групп процессов Linux.

При установленном тайм-ауте 2 секунды
фактическое время составило 2.004 секунды.

## Результаты тестирования

- 344 автоматических теста успешно пройдены.
- Визуально подтверждено отображение CSS и PNG.
- Подтверждена обратная совместимость.

## Текущие ограничения

- Автоматическое получение внешних ресурсов не реализовано.
- Поддерживаются заранее подготовленные ресурсы.
- Проверка MIME-типа не гарантирует корректность файла.
- Завершение процессов, создающих независимые сессии,
  требует дополнительной проверки.
- Абсолютный лимит всей цепочки требует дополнительной проверки.

## Интеграция исследовательского модуля с GUI

Реализовано:
- запуск локального изолированного исследования из интерфейса;
- получение состояния исследования через API;
- отображение ошибок и собранных признаков;
- галерея скриншотов desktop, mobile, viewport и HTML-форм;
- отображение текста страницы без исполнения HTML;
- ограничение параллельных исследований;
- локализация категорий запрашиваемых данных;
- обязательная ручная проверка результатов.

Исследовательский API работает независимо от отправки жалоб.

Текущие ограничения:
- через GUI доступны только локальные тестовые страницы;
- автоматический вызов внешней LLM отключён;
- состояние исследования хранится в оперативной памяти;
- автоматическое получение внешних ресурсов не реализовано.

Визуально подтверждена работа интерфейса и галереи.

## Экспорт доказательств исследования

Реализовано:
- чтение сохранённых результатов исследования;
- экспорт investigation.json и текста страницы;
- экспорт локальных скриншотов;
- формирование manifest.json с SHA-256;
- интеграция с bundle.py;
- проверка соответствия исходного URL;
- исключение посторонних файлов;
- сохранение исходных результатов без изменений;
- обратная совместимость существующих ZIP-архивов.

Проверки проводятся на локальных тестовых страницах.

Ограничения:
- автоматическая привязка исследования к карточке
  дела пока не реализована;
- экспорт не подключён к отправке жалоб;
- отсутствующие скриншоты пропускаются;
- контрольные суммы подтверждают целостность,
  но не подлинность содержимого доказательств.

## Привязка исследования к карточке дела

Реализовано:
- сохранение идентификатора исследования в case.json;
- проверка существования карточки дела;
- проверка соответствия исходного URL;
- проверка завершённости исследования;
- сохранение времени сбора и версии модели;
- включение связанных доказательств в ZIP;
- сохранение существующих статусов жалоб.

Привязка не создаёт новые карточки дел
и не инициирует отправку жалоб.

Текущие ограничения:
- поддерживается локальный тестовый стенд;
- автоматическая привязка через GUI не реализована;
- конкурентное изменение карточек требует проверки.

Результаты тестирования:
- 404 passed;
- casefile selftest OK;
- bundle selftest OK.
