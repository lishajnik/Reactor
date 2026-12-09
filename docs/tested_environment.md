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
