# Реестр open-source компонентов

Собирается командой `python tools/licenses.py --docs`. Источник правды: `third_party_licenses.json` (пакеты из uv.lock) и `docs/oss_candidates.json` (проекты, рассмотренные для «Учебных инструментов»).

> Автоматическая классификация лицензий помогает, но не заменяет юридическую проверку. Спорное помечено LEGAL_REVIEW.

## Важно: лицензия самого приложения

В репозитории нет файла LICENSE самого приложения: по умолчанию это значит «все права защищены», и другие не могут законно использовать код. Для публикации .exe и кода на GitHub стоит выбрать лицензию. Это решение владельца, не программы. Все пакеты поставки сейчас разрешительные (MIT, BSD, Apache, PSF) или слабый копилефт (MPL у certifi), они совместимы с любой разумной лицензией приложения. Компоненты под AGPL и GPL в поставку не входят.

## Кандидаты для «Учебных инструментов»

| Проект | Лицензия (по файлу) | Коммит | Проверено | Как используется | Решение |
|---|---|---|---|---|---|
| [Stanford STORM](https://github.com/stanford-oval/storm) | MIT ([LICENSE](https://raw.githubusercontent.com/stanford-oval/storm/fb951af7744dab086e34962e9bc6fe878e145f83/LICENSE)) | `fb951af774` | 2026-12-11 | reference_only: не подключён | **GO** лицензия позволяет, но не берём |
| [GROBID](https://github.com/grobidOrg/grobid) | Apache-2.0 ([LICENSE](https://raw.githubusercontent.com/grobidOrg/grobid/38c8d39f7170ab803fa5f2eb59299d0b338bf30a/LICENSE)) | `38c8d39f71` | 2026-12-11 | service: адаптер к серверу GROBID по адресу из настроек | **CONDITIONAL** подключён как внешний сервис |
| [Semantic Scholar API](https://github.com/allenai/semantic-scholar (API)) | API License Agreement ([условия API](https://raw.githubusercontent.com/allenai/semantic-scholar (API)/—/условия API)) | `—` | 2026-12-11 | API: поиск публикаций в «Исследованиях» | **CONDITIONAL** подключён |
| [Zotero](https://github.com/zotero/zotero) | AGPL-3.0 ([COPYING](https://raw.githubusercontent.com/zotero/zotero/f6c78ad89f9d87261561525e4917e520d27a86d0/COPYING)) | `f6c78ad89f` | 2026-12-11 | reference_only: совместимость по формату: импорт и экспорт RIS и BibTeX | **NO-GO** код не берём, форматы да |
| [JupyterLab](https://github.com/jupyterlab/jupyterlab) | BSD-3-Clause ([LICENSE](https://raw.githubusercontent.com/jupyterlab/jupyterlab/41543c91171f64b2181b6c5a1fab2cdeac4a0c7d/LICENSE)) | `41543c9117` | 2026-12-11 | service: необязательный внешний инструмент: экспорт лабы в .ipynb и открытие в JupyterLab, если он установлен | **GO** подключён как внешний |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | AGPL-3.0 или коммерческая (Artifex) ([COPYING](https://raw.githubusercontent.com/pymupdf/PyMuPDF/37037e3c11434ad47d1ed185d66ce4483e09144b/COPYING)) | `37037e3c11` | 2026-12-11 | reference_only: не подключён, вместо него pypdf (BSD-3-Clause) | **NO-GO** не берём |
| [Anki](https://github.com/ankitects/anki) | AGPL-3.0-or-later (части BSD-3, MIT, Apache-2.0, CC BY 4.0) ([LICENSE](https://raw.githubusercontent.com/ankitects/anki/e382ff72d5a0bdaf530f08a24ae397772d7f3d7f/LICENSE)) | `e382ff72d5` | 2026-12-11 | reference_only: совместимость по формату: экспорт карточек в текстовый файл для импорта в Anki | **NO-GO** код не берём, формат да |
| [Moodle](https://github.com/moodle/moodle) | GPL-3.0 ([COPYING.txt](https://raw.githubusercontent.com/moodle/moodle/f9d73c4aefc3c3b0b47f422a9148673476a76976/COPYING.txt)) | `f9d73c4aef` | 2026-12-11 | reference_only: не подключён | **NO-GO** не берём |
| [Mermaid](https://github.com/mermaid-js/mermaid) | MIT ([LICENSE](https://raw.githubusercontent.com/mermaid-js/mermaid/63a2130830cc3e3028b2aa75decd04964d93fb2c/LICENSE)) | `63a2130830` | 2026-12-11 | embedded: static/vendor/mermaid.tiny.js (npm @mermaid-js/tiny 12.4.1, сборка без elkjs), схемы из текста в «Учебных инструментах» | **GO** подключён, файл лицензии рядом |
| [draw.io](https://github.com/jgraph/drawio) | Apache-2.0 ([LICENSE](https://raw.githubusercontent.com/jgraph/drawio/9d42d1cbb3b3043971f8fbebf5b2e932db154897/LICENSE)) | `9d42d1cbb3` | 2026-12-11 | reference_only: не подключён | **GO** лицензия позволяет, отложено |
| [Plotly](https://github.com/plotly/plotly.py) | MIT ([LICENSE.txt](https://raw.githubusercontent.com/plotly/plotly.py/2b5fddb50775aa0140ccf641964fb2903b4b078b/LICENSE.txt)) | `2b5fddb507` | 2026-12-11 | reference_only: не подключён, графики строит matplotlib | **GO** лицензия позволяет, не нужен |
| [Overleaf](https://github.com/overleaf/overleaf) | AGPL-3.0 ([LICENSE](https://raw.githubusercontent.com/overleaf/overleaf/e039ad26c5bf5422eb57b89fc7e57c75055e631d/LICENSE)) | `e039ad26c5` | 2026-12-11 | reference_only: не подключён | **NO-GO** не берём |
| [Pandoc](https://github.com/jgm/pandoc) | GPL-2.0-or-later ([COPYING.md](https://raw.githubusercontent.com/jgm/pandoc/e115735cb489052ea1df41c5c8820874cf03cfe3/COPYING.md)) | `e115735cb4` | 2026-12-11 | service: необязательная внешняя программа: импорт .odt, .tex, .epub, .md, .rtf в библиотеку материалов, если Pandoc установлен | **CONDITIONAL** подключён как внешний |
| [miolamio/claude-skills (ru-editor, en-ru-translator-adv)](https://github.com/miolamio/claude-skills) | NOASSERTION ([нет (LICENSE, LICENSE.md, LICENSE.txt, COPYING: 404)](https://github.com/miolamio/claude-skills/tree/5487b3463a2b696720193eda101e6eb7bcb01c42)) | `5487b3463a` | 2026-12-11 | runtime_download: по кнопке в «Настройках» файлы .md скачиваются с GitHub автора в data/skills на компьютере пользователя | **LEGAL_REVIEW** в поставку не включать; оставлено только скачивание пользователем для себя |

### NO-GO и LEGAL_REVIEW

- **Zotero** (AGPL-3.0): AGPL: встраивание кода потребовало бы открыть всё приложение под AGPL. Обмен библиографией через открытые форматы RIS и BibTeX лицензию Zotero не затрагивает.
- **PyMuPDF** (AGPL-3.0 или коммерческая (Artifex)): AGPL при поставке в .exe распространяется на всё приложение. Текст и номера страниц PDF извлекает pypdf, он уже в зависимостях.
- **Anki** (AGPL-3.0-or-later (части BSD-3, MIT, Apache-2.0, CC BY 4.0)): Интервальное повторение написано своё (алгоритм SM-2 описан публично, код Anki не используется). Экспорт в текстовый формат с табуляцией лицензию Anki не затрагивает.
- **Moodle** (GPL-3.0): Серверная LMS, в настольное приложение её встраивать незачем. Возможная интеграция в будущем только через веб-сервисы вуза с согласия пользователя.
- **Overleaf** (AGPL-3.0): Сервер совместного редактирования LaTeX, AGPL. Для LaTeX есть экспорт через Pandoc, если он установлен.
- **miolamio/claude-skills (ru-editor, en-ru-translator-adv)** (NOASSERTION): Отсутствие лицензии не даёт права распространять. Файлы не копируются в код, сборку и резервные копии не включаются в релиз. Если автор добавит лицензию, решение пересмотреть.

## Пакеты Python (uv.lock)

| Пакет | Версия | Лицензия | Поставка | Статус |
|---|---|---|---|---|
| annotated-doc | 0.0.7 | MIT | runtime | GO |
| annotated-types | 0.8.0 | MIT | runtime | GO |
| anthropic | 2.18.0 | Apache Software License | runtime | GO |
| anyio | 4.16.0 | MIT | runtime | GO |
| certifi | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0) | runtime | CONDITIONAL |
| click | 8.5.1 | BSD-3-Clause | runtime | GO |
| contourpy | 1.4.0 | BSD-3-Clause | runtime | GO |
| cycler | 0.12.1 | BSD License | runtime | GO |
| docstring-parser | 0.18.0 | MIT License | runtime | GO |
| et-xmlfile | 2.0.0 | MIT License | runtime | GO |
| fastapi | 0.165.2 | MIT | runtime | GO |
| fonttools | 4.69.1 | MIT | runtime | GO |
| h11 | 0.16.0 | MIT License | runtime | GO |
| httpcore | 1.0.9 | BSD-3-Clause | runtime | GO |
| httpcore2 | 2.18.1 | BSD-3-Clause | runtime | GO |
| httpx | 0.29.0 | BSD-3-Clause | runtime | GO |
| httpx2 | 2.18.1 | BSD-3-Clause | runtime | GO |
| httpx2-jsfetch | 1.0 | BSD-3-Clause | runtime | GO |
| idna | 3.21 | BSD-3-Clause | runtime | GO |
| jiter | 0.19.0 | MIT | runtime | GO |
| kiwisolver | 1.5.1 | BSD License | runtime | GO |
| lxml | 6.2.1 | BSD-3-Clause | runtime | GO |
| matplotlib | 3.11.2 | Python Software Foundation License | runtime | GO |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | runtime | GO |
| openpyxl | 3.1.5 | MIT License | runtime | GO |
| opentelemetry-api | 1.46.1 | Apache-2.0 | runtime | GO |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | runtime | GO |
| pillow | 13.0.0 | MIT-CMU | runtime | GO |
| pydantic | 2.14.4 | MIT | runtime | GO |
| pydantic-core | 2.50.5 | MIT | runtime | GO |
| pygments | 2.21.0 | BSD-2-Clause | runtime | GO |
| pyparsing | 3.3.3 | MIT | runtime | GO |
| pypdf | 6.21.4 | BSD-3-Clause | runtime | GO |
| python-dateutil | 4.0.0 | BSD-3-Clause | runtime | GO |
| python-docx | 1.2.0 | MIT License | runtime | GO |
| python-multipart | 0.0.34 | Apache-2.0 | runtime | GO |
| python-pptx | 1.0.2 | MIT License | runtime | GO |
| pywin32 | 312 | Python Software Foundation License | runtime | GO |
| sniffio | 1.3.1 | Apache Software License; MIT License | runtime | GO |
| starlette | 1.7.0 | BSD-3-Clause | runtime | GO |
| truststore | 0.10.5 | MIT | runtime | GO |
| typing-extensions | 4.16.0 | PSF-2.0 | runtime | GO |
| typing-inspection | 0.4.5 | MIT | runtime | GO |
| tzdata | 2026.6 | Apache-2.0 | runtime | GO |
| uvicorn | 0.56.0 | BSD-3-Clause | runtime | GO |
| xlsxwriter | 3.3.5 | BSD-2-Clause | runtime | GO |
| bottle | 0.13.5 | MIT License | optional | GO |
| cffi | 2.1.1 | MIT-0 | optional | GO |
| clr-loader | 0.3.1 | MIT | optional | GO |
| pillow-heif | 1.9.0 | BSD-3-Clause | optional | GO |
| proxy-tools | 0.1.0 | MIT License | optional | GO |
| pycparser | 3.12 | BSD-3-Clause | optional | GO |
| pyobjc-core | 13.1 | MIT | optional | GO |
| pyobjc-framework-cocoa | 13.1 | MIT | optional | GO |
| pyobjc-framework-quartz | 13.1 | MIT | optional | GO |
| pyobjc-framework-security | 13.1 | MIT | optional | GO |
| pyobjc-framework-uniformtypeidentifiers | 13.1 | MIT | optional | GO |
| pyobjc-framework-webkit | 13.1 | MIT | optional | GO |
| pythonnet | 3.2.1 | MIT | optional | GO |
| pywebview | 6.2.1 | BSD License | optional | GO |
| qtpy | 2.4.3 | MIT License | optional | GO |
| altgraph | 0.17.5 | MIT License | dev | GO |
| colorama | 0.4.6 | BSD License | dev | GO |
| iniconfig | 2.3.1 | MIT | dev | GO |
| macholib | 1.16.4 | MIT License | dev | GO |
| pefile | 2024.8.26 | MIT | dev | GO |
| pluggy | 1.7.0 | MIT License | dev | GO |
| pyflakes | 4.1.0 | MIT License | dev | GO |
| pyinstaller | 6.22.3 | GPL-2.0-or-later WITH Bootloader-exception | dev | CONDITIONAL |
| pyinstaller-hooks-contrib | 2026.10 | GPL-2.0-or-later (хуки сборки) AND Apache-2.0 (runtime-хуки) | dev | CONDITIONAL |
| pytest | 9.2.0 | MIT | dev | GO |
| pywin32-ctypes | 0.2.3 | BSD-3-Clause | dev | GO |
| setuptools | 84.2.1 | MIT | dev | GO |

## Как обновлять

1. После `uv lock`: `python tools/licenses.py --refresh` (нужен интернет, читает PyPI).
2. Просмотри новые строки со статусами CONDITIONAL, NO-GO, UNKNOWN, LEGAL_REVIEW. Исключение оформляется полем `approved` (кто и когда разрешил) в third_party_licenses.json.
3. `python tools/licenses.py --docs` пересобирает этот файл и SBOM `docs/sbom.cdx.json`.
4. CI запускает `python tools/licenses.py --check` и падает на незарегистрированных или запрещённых пакетах.
