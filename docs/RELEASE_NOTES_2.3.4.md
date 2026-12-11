# Учебный писатель 2.3.4 «Свет в конце тоннеля»

Итоговый статус: **READY WITH LIMITATIONS**. Критических нерешённых ошибок нет, все тесты, которые можно выполнить в среде
разработки, проходят. Ограничения ниже не блокируют работу, но не проверены на настоящей Windows.

## Этапы

| Этап | Что сделано | Статус |
|---|---|---|
| A. Аудит | код всех модулей, обход 414 кнопок на 41 экране, таблица функций в docs/AUDIT_2.3.4.md | готово |
| B. Критические исправления | битые резервные копии, частичное восстановление, секреты в копиях, бесконечный вывод программ | готово |
| C. Надёжность | проверка копий, план восстановления, удаление данных под подтверждением, PDF без подмены | готово |
| D. Академическое качество | покрытие проверок, карта согласованности, отчёт по источникам, проверки самостоятельности, свои навыки | готово |
| E. Документы и интерфейс | тесты DOCX, PDF и PPTX по содержимому и рендеру, все кнопки с действием | готово |
| F. Безопасность и лицензии | предел запросов, лог без ключей, bandit без высоких находок, THIRD_PARTY_NOTICES, SBOM | готово |
| G. Тестирование | unit и интеграционные тесты, 22 браузерных набора, контраст 14 тем | готово (Windows: NOT_RUN) |
| H. Релиз | версия 2.3.4, MANIFEST с SHA-256, документация пользователя и разработчика | готово |

## Исправленные ошибки (файлы и тесты)

| Ошибка | Файлы | Тест |
|---|---|---|
| Копия писалась прямо в итоговый файл, без проверки целостности | backup.py | test_backup_roundtrip_restores_real_data |
| Восстановление из повреждённой копии падало посреди записи | backup.py, server.py | test_corrupted_backup_refused_data_untouched, test_backup_api_errors |
| Ключ text.ru и пароль прокси попадали в копии | backup.py, server.py | test_backup_has_no_secrets |
| «Одна работа» могла заменить рабочую версию битым файлом | backup.py | test_restore_one_rejects_broken_item |
| Бесконечный вывод программы лабы занимал всю память | procguard.py | test_runner_output_is_capped |
| Не было предела размера запроса до чтения тела | server.py | test_request_size_limit |
| Ключ мог попасть в лог, лог рос бесконечно | logsafe.py, main.py | test_log_redacts_secrets |
| Неверные цены чтения кэша Opus 5.5 и Fable 5 | usage.py, server.py | test_prices_match_anthropic_table, test_old_wrong_prices_migrated |
| «Проблем не найдено» без учёта непроверенного | hub.py, 22-quality.js | test_quality_coverage_not_checked, e2e28 |
| Свой навык с новым именем не подключался | askills.py | test_skill_import_toggle_delete |
| При неудачной конвертации отдавался старый PDF | srv/system.py | test_pdf_export_fresh_file |
| Слайд без заметок ронял сборку .pptx | pptx_export.py | test_pptx_shapes_inside_slide |
| Ссылка https:// в источнике считалась статьёй | srcreport.py | test_source_report |
| Проверка оформления большой работы шла 4-11 с | docx_tools.py | замер: 1,2 с |
| md5 и sha1 без usedforsecurity падают на Windows с FIPS | 7 файлов | bandit: 0 высоких находок |

## Второй круг (тот же день): что было недоделано

| Что | Файлы | Тест |
|---|---|---|
| Грамотность по правилам (без словаря), уровень «к сведению» | grammar.py, qcheck.py, hub.py, 22-quality.js | test_grammar_rules, e2e29 |
| Итоговый отчёт качества файлом Word | qreport.py, hub.py | test_quality_report_file, e2e29 |
| Звено «Результаты» в карте, числа в заключении без опоры в разделах | consistency.py | test_results_link_and_new_numbers |
| Проверка доступности ссылок из списка литературы | srcreport.py, srv/sources.py | test_link_check_with_fake_network |
| Проверка пересказа, подсказки по самостоятельному анализу | plagiat.py, 17-plagiat-versions-sources.js | test_paraphrase_check, test_analysis_advice |
| 6 новых навыков, стандарт SKILL.md во всех 20, маршрутизатор: методичка, язык кода, тема раздела, бюджет контекста | academic_skills, askills.py | test_skills_standard_and_routing_2_3_4 |
| Шифрование ключей Windows DPAPI с переносом старых настроек | secretstore.py, server.py, backup.py | test_secret_store_migration |
| Перезапуск без потери, одновременные правки, файлы старых версий, экспорт всех данных | srv/projects.py, srv/labs.py, srv/decks.py | e2e29, test_concurrent_section_saves, test_old_formats_load |
| Подпись рисунка с названием, гиперссылки в DOCX, наложения в PPTX | docx_export.py | test_docx_figures_formulas_links, test_pptx_shapes_inside_slide |
| Окно не замирает при распознавании фото и разборе больших PDF | srv/models.py, srv/uploads.py, srv/labs.py, srv/system.py | test_ocr_does_not_freeze_server (ловит старый код) |
| Клавиатура: карточки, зоны загрузки, список разделов | 99-start.js | обход экранов |
| Контраст: 1271 срабатывание ниже WCAG AA → 0 во всех 14 темах | style.css | tests/contrast_all.py |
| Лицензии библиотек внутри .exe, происхождение материалов | UchebnyPisatel.spec, tools/licenses.py | licenses --check |
| Дубль чтения DOCX и PDF убран | textutils.py | весь набор тестов |

## Новое

- Отчёт по источникам в «Качестве» (srcreport.py).
- Карта согласованности: объект, предмет, гипотеза, методы, реакция на смену цели (consistency.py).
- Проверки самостоятельности без отчёта антиплагиата (plagiat.self_checks).
- Свои Academic Skills: импорт, включение, удаление (askills.py, 06-settings.js).
- «Удалить все мои данные» с обязательной резервной копией.
- THIRD_PARTY_NOTICES.md, docs/USER_GUIDE.md, docs/DEVELOPER.md, docs/AUDIT_2.3.4.md.

## Зависимости

Не добавлялись и не удалялись. uv.lock пересобран только из-за номера версии, requirements.txt совпадает с uv.lock.

## Ограничения

- Установка START.bat, сборка .exe, PDF через Word, GROBID, Pandoc и JupyterLab на Windows 10 и 11 не запускались: NOT_RUN.
- Semantic Scholar, OpenAlex, Crossref и другие каталоги вживую недоступны из среды разработки: проверено на подменённых ответах.
- Ключ API на Windows шифруется DPAPI, но сам вызов DPAPI проверен только логикой (на Linux его нет): пункт 3 и 4 чек-листа.
- Грамотность проверяется по правилам, без орфографического словаря.
- Подстрочных сносок в DOCX нет: везде ссылки [n] по ГОСТ 7.32. Методичкам, требующим сносок, это не подойдёт.
- Ручные проверки на Windows: docs/WINDOWS_CHECKLIST.md.
- Проверка требований методички и модельный разбор фактов зависят от ответа модели: результат подсказка, а не гарантия.
- miolamio/claude-skills без лицензии: LEGAL REVIEW REQUIRED, в поставку не входит.
- У приложения нет файла LICENSE: выбор лицензии за владельцем.
