# Сторонние компоненты и уведомления

Файл собирается командой `python tools/licenses.py --docs`. Авторские уведомления сторонних компонентов не удаляются:
тексты лицензий Python-пакетов поставляются вместе с пакетами (папки *.dist-info), встроенных файлов: рядом с ними в `static/vendor`.

Лицензия самого приложения: В репозитории нет файла LICENSE самого приложения: по умолчанию это значит «все права защищены», и другие не могут законно использовать код. Для публикации .exe и кода на GitHub стоит выбрать лицензию. Это решение владельца, не программы. Все пакеты поставки сейчас разрешительные (MIT, BSD, Apache, PSF) или слабый копилефт (MPL у certifi), они совместимы с любой разумной лицензией приложения. Компоненты под AGPL и GPL в поставку не входят.

## Встроено в поставку

- **Mermaid** 63a2130830cc, MIT. Источник: https://github.com/mermaid-js/mermaid. static/vendor/mermaid.tiny.js (npm @mermaid-js/tiny 12.4.1, сборка без elkjs), схемы из текста в «Учебных инструментах»

## Python-пакеты, которые ставятся вместе с приложением

| Пакет | Версия | Лицензия | Примечание |
|---|---|---|---|
| annotated-doc | 0.0.7 | MIT |  |
| annotated-types | 0.8.0 | MIT |  |
| anthropic | 2.18.0 | Apache Software License |  |
| anyio | 4.16.0 | MIT |  |
| certifi | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0) | слабый копилефт: можно использовать как отдельную библиотеку без изменения её кода, сохранив текст лицензии |
| click | 8.5.1 | BSD-3-Clause |  |
| contourpy | 1.4.0 | BSD-3-Clause |  |
| cycler | 0.12.1 | BSD License |  |
| docstring-parser | 0.18.0 | MIT License |  |
| et-xmlfile | 2.0.0 | MIT License |  |
| fastapi | 0.165.2 | MIT |  |
| fonttools | 4.69.1 | MIT |  |
| h11 | 0.16.0 | MIT License |  |
| httpcore | 1.0.9 | BSD-3-Clause |  |
| httpcore2 | 2.18.1 | BSD-3-Clause |  |
| httpx | 0.29.0 | BSD-3-Clause |  |
| httpx2 | 2.18.1 | BSD-3-Clause |  |
| httpx2-jsfetch | 1.0 | BSD-3-Clause |  |
| idna | 3.21 | BSD-3-Clause |  |
| jiter | 0.19.0 | MIT |  |
| kiwisolver | 1.5.1 | BSD License |  |
| lxml | 6.2.1 | BSD-3-Clause |  |
| matplotlib | 3.11.2 | Python Software Foundation License |  |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |  |
| openpyxl | 3.1.5 | MIT License |  |
| opentelemetry-api | 1.46.1 | Apache-2.0 |  |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |  |
| pillow | 13.0.0 | MIT-CMU |  |
| pydantic | 2.14.4 | MIT |  |
| pydantic-core | 2.50.5 | MIT |  |
| pygments | 2.21.0 | BSD-2-Clause |  |
| pyparsing | 3.3.3 | MIT |  |
| pypdf | 6.21.4 | BSD-3-Clause |  |
| python-dateutil | 4.0.0 | BSD-3-Clause |  |
| python-docx | 1.2.0 | MIT License |  |
| python-multipart | 0.0.34 | Apache-2.0 |  |
| python-pptx | 1.0.2 | MIT License |  |
| pywin32 | 312 | Python Software Foundation License |  |
| sniffio | 1.3.1 | Apache Software License; MIT License |  |
| starlette | 1.7.0 | BSD-3-Clause |  |
| truststore | 0.10.5 | MIT |  |
| typing-extensions | 4.16.0 | PSF-2.0 |  |
| typing-inspection | 0.4.5 | MIT |  |
| tzdata | 2026.6 | Apache-2.0 |  |
| uvicorn | 0.56.0 | BSD-3-Clause |  |
| xlsxwriter | 3.3.5 | BSD-2-Clause |  |
| bottle | 0.13.5 | MIT License | необязательный |
| cffi | 2.1.1 | MIT-0 | необязательный |
| clr-loader | 0.3.1 | MIT | необязательный |
| pillow-heif | 1.9.0 | BSD-3-Clause | необязательный |
| proxy-tools | 0.1.0 | MIT License | необязательный |
| pycparser | 3.12 | BSD-3-Clause | необязательный |
| pyobjc-core | 13.1 | MIT | необязательный |
| pyobjc-framework-cocoa | 13.1 | MIT | необязательный |
| pyobjc-framework-quartz | 13.1 | MIT | необязательный |
| pyobjc-framework-security | 13.1 | MIT | необязательный |
| pyobjc-framework-uniformtypeidentifiers | 13.1 | MIT | необязательный |
| pyobjc-framework-webkit | 13.1 | MIT | необязательный |
| pythonnet | 3.2.1 | MIT | необязательный |
| pywebview | 6.2.1 | BSD License | необязательный |
| qtpy | 2.4.3 | MIT License | необязательный |

## Не встроено (внешние программы и загрузки по кнопке)

- GROBID (Apache-2.0): адаптер к серверу GROBID по адресу из настроек. Статус: CONDITIONAL.
- Semantic Scholar API (API License Agreement): поиск публикаций в «Исследованиях». Статус: CONDITIONAL.
- JupyterLab (BSD-3-Clause): необязательный внешний инструмент: экспорт лабы в .ipynb и открытие в JupyterLab, если он установлен. Статус: GO.
- Pandoc (GPL-2.0-or-later): необязательная внешняя программа: импорт .odt, .tex, .epub, .md, .rtf в библиотеку материалов, если Pandoc установлен. Статус: CONDITIONAL.
- miolamio/claude-skills (ru-editor, en-ru-translator-adv) (NOASSERTION): по кнопке в «Настройках» файлы .md скачиваются с GitHub автора в data/skills на компьютере пользователя. Статус: LEGAL_REVIEW.

## Происхождение материалов проекта

| Файл | Происхождение |
|---|---|
| academic_skills/*/SKILL.md | написаны в проекте (2.3.2, 2.3.4), чужие тексты не копировались |
| prompts.json, prompts.py | промпты проекта |
| docs/badges/*.svg | собраны скриптом tools/badge.py проекта |
| icon.ico, docs/logo.png | происхождение в репозитории не записано: владельцу подтвердить, что это собственная работа |
| static/vendor/mermaid.tiny.js | @mermaid-js/tiny, MIT, лицензия и уведомления лежат рядом |
| шрифты | не входят в поставку: используются системные шрифты Windows и Linux |
| data/skills (miolamio) | не входит в поставку, скачивается пользователем, статус LEGAL_REVIEW |

## Внешние сервисы

| Сервис | Что отправляется | Условия |
|---|---|---|
| Anthropic Claude API | текст запроса к модели | условия Anthropic; ключ пользователя |
| OpenAlex | поисковый запрос | данные CC0, указывается источник |
| Crossref | название, DOI источника | метаданные открыты, вежливое использование API |
| Google Books, Open Library | название, ISBN источника | условия сервисов, только метаданные |
| КиберЛенинка | поисковый запрос | открытый доступ к метаданным статей |
| Semantic Scholar API | поисковый запрос, только после согласия | Data provided by Semantic Scholar (Allen Institute for AI), указание источника обязательно |
| text.ru | текст для проверки, только по кнопке и с ключом пользователя | условия text.ru |
