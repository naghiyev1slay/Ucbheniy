'use strict';
// Учебный писатель: 06-settings. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- настройки ----------
function parseParams(t) {
  if (/ПАРАМЕТРЫ НЕ НАЙДЕНЫ/i.test(t)) return null;
  const m = t.match(/===\s*ПАРАМЕТРЫ\s*===([\s\S]*?)(?:===\s*ИСТОЧНИКИ|$)/);
  if (!m || !/источник:\s*\S+/i.test(m[1])) return null;  // без ссылки на документ вуза параметры не применяем
  const b = m[1], f = {}, g = re => { const x = b.match(re); return x ? x[1].trim().replace(',', '.') : null; };
  const font = g(/шрифт:\s*([^\n(]+)/i); if (font) f.font = font.replace(/[«»"]/g, '').trim();
  const size = g(/кегль:\s*([\d.,]+)/i); if (size) f.size = size;
  const sp = g(/интервал:\s*([\d.,]+)/i); if (sp) f.spacing = sp;
  let ind = g(/отступ:\s*([\d.,]+)/i); if (ind) { if (+ind > 5) ind = String(+ind / 10); f.indent = ind; }
  const pol = b.match(/поля:\s*([\d.,]+)[\s,;]+([\d.,]+)[\s,;]+([\d.,]+)[\s,;]+([\d.,]+)/i);
  if (pol) [f.left, f.right, f.top, f.bottom] = pol.slice(1).map(x => { const v = +x.replace(',', '.'); return String(v < 6 ? v * 10 : v); });
  return f;
}
const PROV = {
  anthropic: { name: 'Anthropic напрямую', ph: 'sk-ant-...', hint: 'Ключ вида sk-ant-... из console.anthropic.com. Расход оплачивается с баланса твоего аккаунта Anthropic.' },
  octava: { name: 'OctavApi', ph: 'ключ из раздела «Ключи» в кабинете OctavApi', hint: 'OctavApi (octavapi.shop): один ключ, оплата в рублях, баланс в токенах. Адрес и формат приложение подставит само, ID модели найдёт кнопка «Проверить ключ».' },
  custom: { name: 'Другой шлюз', ph: 'ключ шлюза', hint: 'Любой посредник с адресом в формате Anthropic или OpenAI: впиши адрес и формат в блоке «Сеть».' },
};
async function renderSettings() {
  S.P = null;
  await refreshFoot();
  const s = S.settings, u = s.usage, pr = s.profile, F = s.format;
  const opts = sel => s.models.map(m => `<option value="${m.id}" ${m.id === sel ? 'selected' : ''}>${esc(m.label)}</option>`).join('');
  const S_ = s.code || {};
  main().innerHTML = `<div class="page set-page"><datalist id="model-ids">${s.models.map(m => `<option value="${m.id}">${esc(m.label)}</option>`).join('')}
    ${(s.gateway_models || []).map(x => `<option value="${x}">шлюз: ${x}</option>`).join('')}</datalist>
    <div class="set-head"><div><h1>Настройки</h1><div class="small muted">Всё хранится только на этом компьютере</div></div>
      <div class="set-search"><input class="in" id="set-q" placeholder="Найти настройку: шрифт, ключ, тема..." autocomplete="off" spellcheck="false" aria-label="Поиск по настройкам">${ic('search', 16)}<kbd>/</kbd>
        <div class="set-results" id="set-res" hidden role="listbox"></div></div>
      <div class="set-states">${s.has_key ? `<span class="badge ok" data-go="ai">${ic('check', 12)}Ключ подключён</span>` : `<span class="badge warn" data-go="ai">${ic('key', 12)}Нет ключа</span>`}
        <span class="badge ${(s.backup || {}).enabled ? 'ok' : ''}" data-go="app">${ic('archive', 12)}${(s.backup || {}).enabled ? 'Автокопии' : 'Автокопии выкл.'}</span></div></div>
    <div class="set-layout">
    <nav class="set-tabs" id="set-tabs" aria-label="Категории настроек">${SET_CATS.map(([id, icon, name]) => `<button class="set-tab" data-st="${id}">${ic(icon)}<span>${name}</span>${id === 'ai' && !s.has_key ? '<i class="dotw"></i>' : ''}</button>`).join('')}</nav>
    <div class="set-body" id="set-body">

    <section class="set-sec" data-sec="general">
      <div class="sec-title"><h2>Основные</h2><p>Как приложение к тебе обращается, что показывает и куда сохраняет.</p></div>
      ${s.onedrive ? `<div class="note warn">Приложение лежит в папке OneDrive (${esc(s.app_dir)}). OneDrive иногда блокирует файлы во время синхронизации, а файл настроек с ключом уедет в облако. Лучше перенести папку приложения, например в C:\\UchebnyPisatel.</div>` : ''}
      <div id="persona-app"></div>
      <div id="notify-card"></div>
      <div class="card" data-sk="папка готовые работы сохранение файлы word экспорт"><div class="card-h"><div><h2>Файлы</h2></div></div>
        ${srow('Папка с готовыми работами', 'Сюда сохраняются Word-файлы и код лабораторных', `<button class="btn" id="open-exports">${ic('folder')}Открыть</button>`)}</div>
    </section>

    <section class="set-sec" data-sec="look">
      <div class="sec-title"><h2>Внешний вид</h2><p>Тема, стекло и размер интерфейса. Всё применяется сразу.</p></div>
      ${lookCard()}
    </section>

    <section class="set-sec" data-sec="study">
      <div class="sec-title"><h2>Учёба и оформление</h2><p>Требования вуза, параметры Word и что подставлять в новые работы.</p></div>
      <a class="set-link" href="#/mydata" style="margin-bottom:14px"><span class="ci">${ic('user')}</span><div><b>Профиль студента и образцы</b><span>ФИО, группа, вуз и образцы титульников живут в «Моих данных»</span></div></a>
    <div class="card" style="display:none">
      <div class="card-h"><div><h2>${ic('user')} Профиль студента</h2><p>Подставляется в титульные листы и помогает Claude искать требования и методички твоего вуза.</p></div><span class="saved" id="prof-saved"></span></div>
      <div class="grid g2" id="prof">
        <label class="f" style="grid-column:1/-1"><span>Министерство <em>первая строка шапки, если её требуют</em></span><input class="in" data-p="ministry" value="${esc(pr.ministry || '')}" placeholder="Например: Министерство науки и высшего образования Российской Федерации"></label>
        <label class="f" style="grid-column:1/-1"><span>Вуз <em>полное название, можно в несколько строк, как на титульнике</em></span>
          <textarea class="ta" rows="2" style="min-height:64px" data-p="university" placeholder="Например: ФГБОУ ВО «Кубанский государственный технологический университет» (КубГТУ)">${esc(pr.university)}</textarea></label>
        <label class="f"><span>Факультет или институт</span><input class="in" data-p="faculty" value="${esc(pr.faculty)}" placeholder="Например: Институт компьютерных систем"></label>
        <label class="f"><span>Направление или специальность</span><input class="in" data-p="specialty" value="${esc(pr.specialty)}" placeholder="Например: 09.03.04 Программная инженерия"></label>
        <label class="f"><span>Кафедра</span><input class="in" data-p="department" value="${esc(pr.department)}" placeholder="Например: информационных систем и программирования"></label>
        <label class="f"><span>Курс</span><input class="in" data-p="course" value="${esc(pr.course || '')}" placeholder="Например: 2"></label>
        <label class="f"><span>ФИО на титульнике</span><input class="in" data-p="student" value="${esc(pr.student)}" placeholder="Например: Иванов И.И."></label>
        <label class="f"><span>Группа</span><input class="in" data-p="group" value="${esc(pr.group)}" placeholder="Например: 25-КБ-ПР1"></label>
        <label class="f"><span>Как подписать</span><select class="in" data-p="gender"><option value="" ${pr.gender !== 'f' ? 'selected' : ''}>Выполнил: студент</option><option value="f" ${pr.gender === 'f' ? 'selected' : ''}>Выполнила: студентка</option></select></label>
        <label class="f"><span>Руководитель по умолчанию <em>подставится в новые работы</em></span><input class="in" data-p="supervisor" value="${esc(pr.supervisor || '')}" placeholder="Например: доцент Петров П.П."></label>
        <label class="f"><span>Город</span><input class="in" data-p="city" value="${esc(pr.city)}" placeholder="Например: Краснодар"></label>
        <label class="f"><span>Город и год внизу титульника</span><select class="in" data-p="city_comma"><option value="" ${!pr.city_comma ? 'selected' : ''}>«Уфа 2026» (ГОСТ 7.32)</option><option value="1" ${pr.city_comma ? 'selected' : ''}>«Уфа, 2026» (если так в образце вуза)</option></select></label>
      </div>
    </div>
    <div class="card" data-sk="требования вуза кафедры методичка гост стандарт поиск">
      <div class="card-h"><div><h2>${ic('globe')} Требования вуза к оформлению</h2><p>Claude найдёт стандарт оформления твоего вуза в интернете. Параметры Word подставятся сами, а требования будут учитываться при написании.</p></div></div>
      <label class="f"><span>Ссылка на страницу кафедры или PDF <em>необязательно</em></span><input class="in" id="req-url" placeholder="Например: https://kubstu.ru/... /metod.pdf"></label>
      <div class="row wrap" style="margin-top:10px"><button class="btn primary" id="req-go">${ic('globe')}Найти требования моего вуза</button>
        <span class="small muted">Несколько поисковых запросов, дороже обычного.</span></div>
      <details class="disc" ${s.requirements ? '' : 'open'}><summary>Найденные требования <span>${s.requirements ? 'можно править вручную' : 'пока пусто'}</span></summary><div class="disc-b">
        <textarea class="ta" id="req" style="min-height:200px" placeholder="Здесь появятся требования. Можно вставить их и вручную, например из методички кафедры.">${esc(s.requirements)}</textarea></div></details>
    </div>
    <div class="card" data-sk="шрифт кегль размер шрифта интервал межстрочный отступ абзац поля маркеры списки word docx оформление гост times new roman">
      <div class="card-h"><div><h2>${ic('type')} Параметры Word</h2><p>Шрифт, интервалы и поля для всех собираемых .docx.</p></div><span class="saved" id="fmt-saved"></span></div>
      <div class="grid" style="grid-template-columns:2fr repeat(3,1fr);gap:12px" id="fmt">
        <label class="f"><span>Шрифт</span><input class="in" data-f="font" value="${esc(F.font)}"></label>
        <label class="f"><span>Кегль</span><input class="in" data-f="size" value="${esc(F.size)}"></label>
        <label class="f"><span>Интервал</span><input class="in" data-f="spacing" value="${esc(F.spacing)}"></label>
        <label class="f"><span>Отступ, см</span><input class="in" data-f="indent" value="${esc(F.indent)}"></label>
      </div>
      <div class="grid g4" style="gap:12px;margin-top:12px">
        ${[['left', 'Поле слева, мм'], ['right', 'Справа, мм'], ['top', 'Сверху, мм'], ['bottom', 'Снизу, мм']].map(([k, l]) => `<label class="f"><span>${l}</span><input class="in" data-f="${k}" value="${esc(F[k])}"></label>`).join('')}
      </div>
      <label class="f" style="margin-top:12px;max-width:340px"><span>Маркеры списков</span><select class="in" data-f="bullets">
        ${[['dash', '– тире'], ['dot', '• точка'], ['letter', 'а) б) в) буквы'], ['num', '1) 2) 3) цифры']].map(([v, t]) => `<option value="${v}" ${(F.bullets || 'dash') === v ? 'selected' : ''}>${t}</option>`).join('')}</select></label>
      <div class="row wrap" style="margin-top:14px"><button class="btn" id="fmt-reset">${ic('refresh', 15)}По ГОСТ 7.32</button>
        <button class="btn" id="fmt-sample" data-btip="Требований вуза нет в открытом доступе? Загрузи работу, которую уже приняли на твоей кафедре: шрифт, кегль, интервал, отступ, поля и маркеры возьмутся из неё">${ic('upload', 15)}Взять из принятой работы</button>
        <input type="file" id="fmt-sample-file" accept=".docx" hidden></div>
      <div id="fmt-sample-res"></div>
    </div>
    <div id="persona-card"></div>
    </section>

    <section class="set-sec" data-sec="text">
      <div class="sec-title"><h2>Текст и стиль</h2><p>Стоп-слова, замены и материалы для редактуры. Твой стиль письма живёт в «Базе знаний».</p></div>
      ${filterCard(s)}
      <div id="skillmat-card"></div>
      <a class="set-link" href="#/knowledge" style="margin-top:14px"><span class="ci">${ic('library')}</span><div><b>Мышечная память и мой стиль</b><span>Правила из замечаний преподавателей и описание твоей манеры письма</span></div></a>
    </section>

    <section class="set-sec" data-sec="ai">
      <div class="sec-title"><h2>Claude и AI</h2><p>Подключение, модель и другие сервисы.</p></div>
    <div class="card" data-sk="ключ api key anthropic octavapi шлюз посредник провайдер подключение токен">
      <div class="card-h"><div><h2>${ic('key')} Откуда берётся Claude</h2><p>${PROV[s.provider || 'anthropic'].hint}</p></div>
        ${s.has_key ? `<span class="badge ok">${ic('check', 13)}ключ ${esc(s.key_hint)}</span>` : '<span class="badge warn">ключ не указан</span>'}</div>
      <div class="seg" id="prov" style="margin-bottom:14px">${Object.entries(PROV).map(([k, v]) => `<label><input type="radio" name="prov" value="${k}" ${(s.provider || 'anthropic') === k ? 'checked' : ''}>${v.name}</label>`).join('')}</div>
      <div class="row"><input class="in" type="password" id="key" placeholder="${s.has_key ? 'Вставь новый ключ, чтобы заменить' : PROV[s.provider || 'anthropic'].ph}" autocomplete="off">
        <button class="btn ghost" id="key-eye" title="Показать">${ic('eye')}</button><button class="btn primary" id="key-save">Сохранить</button></div>
      ${s.key_lost ? '<div class="note warn" style="margin-top:10px">Ключ из настроек не расшифровался: похоже, папку программы перенесли на другой компьютер или в другую учётную запись Windows. Введи ключ заново, работы и настройки на месте.</div>' : ''}
      ${s.has_key && s.key_storage ? `<div class="small muted" style="margin-top:6px">Ключ хранится ${esc(s.key_storage)}. В резервные копии и лог он не попадает.</div>` : ''}
      ${s.env_key_hint ? `<div class="note" style="margin-top:10px">На компьютере есть ключ в переменной окружения ANTHROPIC_API_KEY (${esc(s.env_key_hint)}). Сам он не используется: возможно, он чужой или рабочий. <button class="btn sm" id="key-env">Использовать его</button></div>` : ''}
      <div class="row wrap" style="margin-top:12px">${s.provider !== 'anthropic' ? `<button class="btn" id="prov-check" data-btip="Запрашивает список моделей: токены не списываются. Заодно находит ID Claude Opus 5.5 на этом ключе.">${ic('check')}Проверить ключ (бесплатно)</button>` : ''}
        <button class="btn" id="key-test" data-btip="Короткий запрос к модели: спишет несколько токенов">${ic('sparkles')}Проверить ответ модели</button>
        ${s.has_key ? `<button class="btn ghost danger" id="key-rm">Удалить ключ</button>` : ''}<span id="key-msg" class="small"></span></div>
      ${s.provider === 'octava' ? `<div class="note" style="margin-top:12px;display:block">Вставляй API-ключ из раздела «Ключи» в кабинете OctavApi, а не промокод: промокод активируется только в кабинете. Адрес подставлен сам: ${esc(s.base_url)} (формат Anthropic, для Claude-моделей). Баланс OctavApi считается в токенах: чтобы приложение показывало остаток, включи ниже в «Расход» пункт «Ключ от посредника с пакетом токенов».</div>` : ''}
    </div>
    <div class="card" id="models-card" data-sk="модель opus claude id модели"><div class="card-h"><div><h2>Модель</h2><p>${s.provider === 'octava' && (s.routing || {}).on ? 'Основная модель <b>Claude Opus 5.5</b>. Включён автоподбор по задаче: какие задачи идут на другие модели, видно в карточке ниже.' : 'Все задачи выполняет одна модель: <b>Claude Opus 5.5</b>. Выбор других моделей убран, чтобы качество работ не зависело от настроек.'}</p></div><span class="badge ok mono">${esc(s.model)}</span></div>
      ${s.provider !== 'anthropic' && s.api_format !== 'openai' ? `<label class="f"><span>ID модели у ${s.provider === 'octava' ? 'OctavApi' : 'шлюза'} <em>у разных шлюзов имя Opus 5.5 пишется по-разному; «Проверить ключ» найдёт его само</em></span>
        <div class="row" style="gap:6px"><input class="in mono" list="prov-models" id="prov-model" value="${esc(s.provider_model || '')}" placeholder="${esc(s.main_model)}"><datalist id="prov-models"></datalist><button class="btn sm" id="prov-model-save">Сохранить</button></div></label>` : ''}
      ${s.api_format === 'openai' ? `<label class="f"><span>Название модели на шлюзе <em>только для OpenAI-совместимого шлюза, где имя модели может отличаться</em></span><div class="row" style="gap:6px"><input class="in mono" list="model-ids" id="m1" data-mk="model" value="${esc(s.model)}"><button class="btn sm" data-mtest="m1" title="Проверить">${ic('check', 14)}</button></div></label>` : ''}
      <div class="small" id="m-msg" style="margin-top:10px"></div></div>
    ${s.provider === 'octava' ? '<div class="card" id="route-card" data-sk="автоподбор модели маршрутизация дешёвая haiku sonnet"></div>' : ''}
    <div class="card" data-sk="уникальность антиплагиат text.ru textru проверка"><div class="card-h"><div><h2>Проверка уникальности</h2><p>Ключ из кабинета text.ru. Проверка платная, текст уходит только по кнопке.</p></div></div>
      <div class="row"><input class="in mono" id="tr-key" type="password" placeholder="${s.has_textru ? 'ключ сохранён' : 'вставь ключ'}"><button class="btn" id="tr-save">Сохранить</button>${s.has_textru ? '<button class="btn ghost danger" id="tr-del">Удалить</button>' : ''}</div></div>
    </section>

    <section class="set-sec" data-sec="spend">
      <div class="sec-title"><h2>Расход и лимиты</h2><p>Сколько потрачено, месячный лимит и цены моделей.</p></div>
      <div id="spend-card" data-sk="расход деньги бюджет лимит цены курс доллара рубли посредник токены баланс"></div>
    </section>

    <section class="set-sec" data-sec="code">
      <div class="sec-title"><h2>Код и запуск</h2><p>Чем запускать программы лаб и как сохранять код.</p></div>
      <div class="card" data-sk="python питон интерпретатор путь numpy"><div class="card-h"><div><h2>${ic('terminal')} Python</h2></div><span class="badge ${s.python_used ? 'ok' : 'warn'}">${s.python_used ? 'найден' : 'не найден'}</span></div>
        <div class="small muted" style="margin:-6px 0 10px">Сейчас: <span class="mono">${esc(s.python_used || 'не найден')}</span></div>
        <div class="row"><input class="in mono" id="py-path" value="${esc(s.python_path || '')}" placeholder="C:\\Python312\\python.exe (пусто = найти самому)"><button class="btn" id="py-save">Сохранить</button></div></div>
      <div class="card" data-sk="c# csharp dotnet .net visual studio sln csproj листинги картинки подсветка"><div class="card-h"><div><h2>${ic('code')} C# и листинги</h2></div><span class="badge ${s.dotnet && s.dotnet.length ? 'ok' : 'warn'}">${s.dotnet && s.dotnet.length ? '.NET ' + esc(s.dotnet[0]) : '.NET не найден'}</span></div>
        ${s.dotnet && s.dotnet.length ? '' : '<div class="note warn" style="margin-bottom:10px">Скачай .NET SDK 8 с dotnet.microsoft.com, чтобы запускать C# и снимать окна WinForms и WPF.</div>'}
        ${srow('Проект Visual Studio', 'Код на C# сохранять готовым проектом (.sln и .csproj)', sw('code-vs', S_.vs_project !== false))}
        ${srow('Листинги картинками', 'В Word с подсветкой, как в Visual Studio', sw('code-img', !!S_.listing_images))}</div>
      <div class="card" data-sk="запуск кода защита безопасность песочница интернет файлы"><div class="card-h"><div><h2>${ic('shield')} Запуск кода</h2><p>Программы лаб запускаются на этом компьютере. Память, процессы и время ограничены.</p></div></div>
        ${srow('Защитный режим для Python', 'Программа не выходит в интернет, не запускает другие программы и не трогает чужие файлы', sw('code-guard', S_.guard !== false))}
        ${S_.run_ack ? srow('Предупреждение перед запуском', 'Сейчас выключено', '<button class="btn sm" id="code-ack-reset">Снова предупреждать</button>') : ''}</div>
    </section>

    <section class="set-sec" data-sec="app">
      <div class="sec-title"><h2>Данные и обновления</h2><p>Резервные копии, перенос на другой компьютер, новая версия.</p></div>
      <div class="set-links" style="margin-bottom:14px">
        <a class="set-link" href="#/archive/backups"><span class="ci">${ic('archive')}</span><div><b>Резервные копии</b><span>${(s.backup || {}).enabled ? 'Автокопии включены' : 'Автокопии выключены'}</span></div></a>
        <a class="set-link" href="#/archive/trash"><span class="ci">${ic('trash')}</span><div><b>Корзина</b><span>Удалённое хранится 30 дней</span></div></a></div>
      <div id="transfer-card" data-sk="перенос экспорт импорт настройки файл другой компьютер"></div>
      <div id="update-card" data-sk="обновление версия архив новая версия"></div>
    </section>

    <section class="set-sec" data-sec="adv">
      <div class="sec-title"><h2>Дополнительно</h2><p>Редкие параметры. Обычно их не трогают.</p></div>
    <div class="card" data-sk="сеть прокси proxy vpn base url адрес шлюз формат api openai">
      <div class="card-h"><div><h2>Сеть</h2><p>${s.provider === 'custom' ? 'Адрес и формат своего шлюза.' : 'Прокси нужен, только если без него нет доступа.'}</p></div></div>
      ${s.provider === 'custom' ? `<label class="f" style="margin-bottom:14px"><span>Формат API</span>
        <div class="seg" id="api-format"><label><input type="radio" name="apif" value="anthropic" ${s.api_format !== 'openai' ? 'checked' : ''}>Anthropic (Claude, Claude Code)</label>
          <label><input type="radio" name="apif" value="openai" ${s.api_format === 'openai' ? 'checked' : ''}>OpenAI-совместимый шлюз</label></div></label>
      <p class="small muted" style="margin:-6px 0 14px">Есть адрес для Claude Code (ANTHROPIC_BASE_URL)? Выбирай Anthropic. Только для OpenAI-клиентов? Выбирай OpenAI.</p>` : ''}
      <div class="grid ${s.provider === 'custom' ? 'g2' : ''}">
        <label class="f"><span>Прокси</span><input class="in" id="proxy" value="${esc(s.proxy)}" placeholder="http://user:pass@host:port"></label>
        ${s.provider === 'custom' ? `<label class="f"><span>Base URL API</span><input class="in" id="base" value="${esc(s.base_url)}" placeholder="https://..."></label>` : ''}</div>
      <button class="btn" id="net-save" style="margin-top:14px">Сохранить</button>
    </div>
    <div class="card" data-sk="схемы рисунки диаграммы лимиты повторы потолок"><div class="card-h"><div><h2>Схемы и рисунки: лимиты</h2><p>Качество схем держится на проверке геометрии и одной перерисовке, а не на лишних токенах. Перед запуском видна оценка расхода.</p></div></div>
      <div class="grid g4" style="gap:10px">
        <label class="f"><span>Повторов при ошибке</span><select class="in" data-fg="retries">${[0, 1, 2, 3].map(n => `<option ${+((s.figures || {}).retries ?? 2) === n ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
        <label class="f"><span>Схем за один запуск</span><input class="in" type="number" min="1" max="50" data-fg="max_run" value="${(s.figures || {}).max_run ?? 12}"></label>
        <label class="f"><span>Схем в презентацию за раз</span><input class="in" type="number" min="1" max="30" data-fg="slides_max" value="${(s.figures || {}).slides_max ?? 6}"></label>
        <label class="f"><span>Потолок за запуск, $ <em>0 = без потолка</em></span><input class="in" type="number" min="0" max="100" step="0.1" data-fg="budget_usd" value="${(s.figures || {}).budget_usd ?? 0}"></label></div></div>
      <div id="askills-card" data-sk="скиллы навыки academic skills эксперты маршрутизация инструкции"></div>
      <div class="set-links" style="margin-top:14px">
        <a class="set-link" href="#/prompts"><span class="ci">${ic('pen')}</span><div><b>Промпты</b><span>Тексты запросов к Claude</span></div></a>
        <a class="set-link" href="#/ailab"><span class="ci">${ic('beaker')}</span><div><b>AI-лаборатория</b><span>Сравнение моделей и промптов</span></div></a></div>
    </section>
    </div></div></div>`;
  const msg = (t, ok) => { $('#key-msg').innerHTML = `<span style="color:${ok ? 'var(--ok)' : 'var(--err)'}">${esc(t)}</span>`; };
  $('#key-eye').onclick = () => { const k = $('#key'); k.type = k.type === 'password' ? 'text' : 'password'; };
  $('#key-save').onclick = async () => {
    const k = $('#key').value.trim(); if (!k) { toast('Вставь ключ', 'warn'); return; }
    await api.put('/api/settings', { api_key: k }); toast('Ключ сохранён', 'ok');
    if (s.provider !== 'anthropic') { const r = await api.post('/api/settings/provider_models', { apply: !s.provider_model }); toast(r.message, r.ok ? 'ok' : 'warn', 6000); }
    S.setTab = 'ai'; renderSettings();
  };
  $('#key-test').onclick = async () => {
    const b = $('#key-test'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Проверяю...';
    const r = await api.post('/api/settings/test'); msg(r.message, r.ok);
    b.disabled = false; b.innerHTML = ic('check') + 'Проверить связь'; refreshFoot();
  };
  if ($('#key-env')) $('#key-env').onclick = async () => { await api.put('/api/settings', { use_env_key: true }); toast('Ключ из переменной окружения сохранён', 'ok'); renderSettings(); };
  if ($('#key-rm')) $('#key-rm').onclick = async () => {
    if (await confirmBox('Удалить ключ?', 'Ключ будет стёрт с этого компьютера.', 'Удалить', true)) { await api.put('/api/settings', { clear_key: true }); renderSettings(); }
  };
  const saveProf = debounce(async () => {
    const p = Object.fromEntries($$('[data-p]').map(x => [x.dataset.p, x.value]));
    await api.put('/api/settings', { profile: p }); $('#prof-saved').innerHTML = ic('check', 15) + 'Сохранено'; s.profile = p;
  }, 600);
  $('#prof').oninput = () => { $('#prof-saved').textContent = 'Сохраняю...'; saveProf(); };
  $('#prof').onchange = () => { $('#prof-saved').textContent = 'Сохраняю...'; saveProf(); };
  const saveFmt = debounce(async () => {
    const f = Object.fromEntries($$('[data-f]').map(x => [x.dataset.f, x.value]));
    await api.put('/api/settings', { format: f }); $('#fmt-saved').innerHTML = ic('check', 15) + 'Сохранено';
  }, 600);
  $('#fmt').parentElement.oninput = e => { if (e.target.dataset.f) { $('#fmt-saved').textContent = 'Сохраняю...'; saveFmt(); } };
  $('#fmt').parentElement.onchange = e => { if (e.target.dataset.f) { $('#fmt-saved').textContent = 'Сохраняю...'; saveFmt(); } };
  $('#fmt-sample').onclick = () => $('#fmt-sample-file').click();
  $('#fmt-sample-file').onchange = async e => {
    const f = e.target.files[0]; e.target.value = ''; if (!f) return;
    try {
      const r = await api.upload('/api/format_from_sample', f);
      const NAMES = { font: 'шрифт', size: 'кегль', spacing: 'интервал', indent: 'отступ, см', left: 'поле слева', right: 'справа', top: 'сверху', bottom: 'снизу', bullets: 'маркеры' };
      const keys = Object.keys(r.format);
      $('#fmt-sample-res').innerHTML = `<div class="note" style="display:block;margin-top:10px"><b>Из «${esc(f.name)}»:</b> ${keys.map(k => `${NAMES[k]} <b>${esc(r.format[k])}</b>`).join(', ') || 'ничего не нашлось'}
        ${r.notes.map(n => `<div class="small muted">${esc(n)}</div>`).join('')}
        ${keys.length ? '<div class="row" style="margin-top:8px"><button class="btn sm primary" id="fmt-apply">Применить</button></div>' : ''}</div>`;
      const ap = $('#fmt-apply'); if (ap) ap.onclick = () => { keys.forEach(k => { const el = $(`[data-f="${k}"]`); if (el) el.value = r.format[k]; }); saveFmt(); $('#fmt-sample-res').innerHTML = ''; toast('Оформление взято из образца', 'ok', 2500); };
    } catch (er) { toast(esc(er.message), 'err', 6000); }
  };
  $('#fmt-reset').onclick = () => {
    const d = { font: 'Times New Roman', size: 14, spacing: 1.5, indent: 1.25, left: 30, right: 15, top: 20, bottom: 20, bullets: 'dash' };
    $$('[data-f]').forEach(x => x.value = d[x.dataset.f]); saveFmt();
  };
  const saveReq = debounce(() => api.put('/api/settings', { requirements: $('#req').value }), 700);
  $('#req').oninput = saveReq;
  $('#req-go').onclick = async () => {
    if (!(s.profile.university || '').trim() && !$('[data-p="university"]').value.trim()) { toast('Сначала укажи вуз в профиле', 'warn'); $('[data-p="university"]').focus(); return; }
    await api.put('/api/settings', { profile: Object.fromEntries($$('[data-p]').map(x => [x.dataset.p, x.value])) });
    const b = $('#req-go'), ta = $('#req');
    if (ta.value.trim() && !(await confirmBox('Искать заново?', 'Текущие требования в поле будут заменены найденными.', 'Искать'))) return;
    b.disabled = true; b.innerHTML = '<span class="spin"></span>Ищу на сайте вуза...';
    try {
      const txt = await streamPost('/api/stream/search', { kind: 'search_requirements', url: ($('#req-url') || {}).value || '' }, t => { ta.value = t; ta.scrollTop = ta.scrollHeight; });
      const params = parseParams(txt);
      const clean = txt.replace(/===\s*ПАРАМЕТРЫ\s*===[\s\S]*?(?====\s*ИСТОЧНИКИ|$)/, '').trim();
      ta.value = clean;
      await api.put('/api/settings', { requirements: clean, ...(params ? { format: params } : {}) });
      if (params) { $$('[data-f]').forEach(x => { if (params[x.dataset.f] !== undefined) x.value = params[x.dataset.f]; }); toast('Требования найдены, параметры Word обновлены. Проверь их.', 'ok', 6000); }
      else toast('Требования найдены, но параметры оформления не распознаны. Проверь их вручную.', 'warn', 6000);
    } catch (e) { toast(esc(e.message), 'err', 9000); }
    finally { b.disabled = false; b.innerHTML = ic('globe') + 'Найти требования моего вуза'; refreshFoot(); }
  };
  bindModels(s);
  if ($('#route-card')) drawRouting(s);
  $$('[data-fg]').forEach(x => x.onchange = async () => { const st = await api.put('/api/settings', { figures: { [x.dataset.fg]: x.value } }); S.settings = st; x.value = st.figures[x.dataset.fg]; toast('Сохранено', 'ok', 1200); });
  $('#net-save').onclick = async () => { await api.put('/api/settings', { proxy: $('#proxy').value, ...($('#base') ? { base_url: $('#base').value } : {}) }); toast('Сохранено', 'ok'); };
  $('#prov').onchange = async e => { await api.put('/api/settings', { provider: e.target.value }); S.setTab = 'ai'; toast(`Подключение: ${PROV[e.target.value].name}`, 'ok', 2000); renderSettings(); };
  const provCheck = async (apply) => {
    const r = await api.post('/api/settings/provider_models', { apply });
    msg(r.message, r.ok);
    if (r.ok && $('#prov-models')) $('#prov-models').innerHTML = (r.claude.length ? r.claude : r.models).map(x => `<option value="${esc(x)}">`).join('');
    if (r.ok && apply && r.pick && $('#prov-model')) $('#prov-model').value = r.pick;
    return r;
  };
  if ($('#prov-check')) $('#prov-check').onclick = async () => { const b = $('#prov-check'); b.disabled = true; try { const r = await provCheck(true); if (r.ok && r.pick) { await refreshFoot(); S.setTab = 'ai'; renderSettings().then(() => msg(r.message, true)); } } finally { b.disabled = false; } };
  if ($('#prov-model-save')) $('#prov-model-save').onclick = async () => { await api.put('/api/settings', { provider_model: $('#prov-model').value.trim() }); toast('ID модели сохранён', 'ok', 1500); refreshFoot(); };
  if ($('#api-format')) $('#api-format').onchange = async e => { await api.put('/api/settings', { api_format: e.target.value }); toast(e.target.value === 'openai' ? 'Формат: OpenAI-совместимый шлюз' : 'Формат: Anthropic', 'ok', 2500); };
  $('#open-exports').onclick = () => api.post('/api/open', {});
  $('#tr-save').onclick = async () => { await api.put('/api/settings', { textru_key: $('#tr-key').value.trim() }); toast('Ключ text.ru сохранён', 'ok', 1500); renderSettings(); };
  if ($('#tr-del')) $('#tr-del').onclick = async () => { await api.put('/api/settings', { textru_key: '' }); renderSettings(); };
  $('#code-vs').onchange = e => api.put('/api/settings', { code: { vs_project: e.target.checked } });
  $('#code-img').onchange = e => api.put('/api/settings', { code: { listing_images: e.target.checked } });
  $('#code-guard').onchange = async e => {
    if (!e.target.checked && !(await confirmBox('Выключить защитный режим?', 'Программа лабы сможет выходить в интернет, запускать другие программы и читать и менять любые твои файлы. Делай это только для своего кода.', 'Выключить', true))) { e.target.checked = true; return; }
    await api.put('/api/settings', { code: { guard: e.target.checked } }); toast(e.target.checked ? 'Защитный режим включён' : 'Защитный режим выключен', e.target.checked ? 'ok' : 'warn', 2500);
  };
  if ($('#code-ack-reset')) $('#code-ack-reset').onclick = async () => { await api.put('/api/settings', { code: { run_ack: false } }); toast('Перед следующим запуском будет предупреждение', 'ok', 2000); S.setTab = 'code'; renderSettings(); };
  $('#py-save').onclick = async () => { await api.put('/api/settings', { python_path: $('#py-path').value.trim() }); toast('Сохранено', 'ok', 1500); renderSettings(); };
  bindFilter(s);
  renderSkillmat();
  const tabs = $('#set-tabs');
  const show = k => { if (!$(`.set-sec[data-sec="${k}"]`)) k = 'general'; $$('.set-sec').forEach(x => x.hidden = x.dataset.sec !== k); $$('.set-tab', tabs).forEach(b => b.classList.toggle('on', b.dataset.st === k)); try { localStorage.setItem('set_tab', k); } catch {} };
  S.setShow = show;
  tabs.onclick = e => { const b = e.target.closest('[data-st]'); if (b) { show(b.dataset.st); main().scrollTo({ top: 0 }); } };
  $('.set-states').onclick = e => { const b = e.target.closest('[data-go]'); if (b) show(b.dataset.go); };
  let first = S.setTab || ''; S.setTab = '';
  if (!first) { try { first = localStorage.getItem('set_tab') || ''; } catch {} }
  if (first === 'study' && !$('.set-sec[data-sec="study"]')) first = 'general';
  show(s.has_key ? (first || 'general') : 'ai');
  bindSettingsSearch();
  watchSettingsDescs();
  renderAskills();
  renderSpend(s); renderBackups(s); renderStyle(s); renderUpdate(); renderMemory(); bindLook(); renderNotify(s); renderTransfer(); renderPersona(s);
}

// ---------- архивы ----------
function zipState(kind) {
  const def = { mode: kind === 'labs' ? 'per_lab' : 'all', doc: true, code: true, extras: true };  // LAB-04: по архиву на лабу
  try { return Object.assign(def, JSON.parse(localStorage.getItem('zip_' + kind) || '{}')); }
  catch { return def; }
}
function zipControls(kind, z) {
  const isP = kind === 'project', isMany = kind === 'labs';
  return `<div class="seg" style="margin-bottom:12px;flex-wrap:wrap">
      ${isMany ? `<label><input type="radio" name="zmode-${kind}" value="per_lab" ${z.mode === 'per_lab' ? 'checked' : ''}>Архив на каждую лабу</label>` : ''}
      <label><input type="radio" name="zmode-${kind}" value="all" ${z.mode === 'all' ? 'checked' : ''}>Одним архивом</label>
      <label><input type="radio" name="zmode-${kind}" value="separate" ${z.mode === 'separate' ? 'checked' : ''}>${isP ? 'Программа и документы отдельно' : 'Код и отчёты отдельно'}</label></div>
    <div class="grid" style="gap:10px">
      <label class="switch"><input type="checkbox" data-z="doc" ${z.doc ? 'checked' : ''}><i></i>${isP ? 'Работа в Word' : isMany ? 'Отчёты в Word' : 'Отчёт в Word'}</label>
      ${isP ? `<label class="switch"><input type="checkbox" data-z="extras" ${z.extras ? 'checked' : ''}><i></i>Материалы к защите</label>
      <label class="switch"><input type="checkbox" data-z="slides" ${z.slides !== false ? 'checked' : ''}><i></i>Презентация (.pptx)</label>` :
      `<label class="switch"><input type="checkbox" data-z="explain" ${z.explain !== false ? 'checked' : ''}><i></i>Объяснение для Obsidian (.md)</label>`}
      <label class="switch"><input type="checkbox" data-z="code" ${z.code ? 'checked' : ''}><i></i>${isP ? 'Программа (исходный код)' : 'Код'}</label></div>`;
}
function zipCard(kind) {
  const z = zipState(kind), isP = kind === 'project';
  return `<div class="card" id="zipcard-${kind}">
    <div class="card-h" style="margin-bottom:12px"><div><h2>${ic('zip')} Скачать архивом</h2><p>${isP ? 'Работа, материалы к защите и программа' : 'Отчёт и код'} в zip, можно сразу отправить.</p></div></div>
    ${zipControls(kind, z)}
    <button class="btn primary" id="zip-go-${kind}" style="width:100%;margin-top:16px">${ic('zip')}Собрать архив</button>
    <div id="zip-res-${kind}"></div></div>`;
}
function readZip(root, kind) {
  const z = { mode: ($(`input[name="zmode-${kind}"]:checked`, root) || {}).value || 'all' };
  $$('[data-z]', root).forEach(x => z[x.dataset.z] = x.checked);
  localStorage.setItem('zip_' + kind, JSON.stringify(z));
  return z;
}
function zipRes(list) {
  return list.map(a => `<div class="zip-item"><div class="ico">${ic('zip', 20)}</div>
    <div style="flex:1;min-width:0"><b style="word-break:break-all">${esc(a.filename)}</b><div class="small muted">${a.count} ${plural(a.count, 'файл', 'файла', 'файлов')} внутри</div></div>
    <button class="btn sm" data-openfolder="${esc(a.path)}" title="Показать в папке">${ic('folder', 15)}</button>
    <a class="btn sm" href="/api/download?name=${encodeURIComponent(a.filename)}" download title="Скачать копию">${ic('download', 15)}</a></div>`).join('');
}
function bindZip(kind) {
  const card = $('#zipcard-' + kind); if (!card) return;
  card.addEventListener('change', () => readZip(card, kind));
  card.addEventListener('click', openHandler);
  $('#zip-go-' + kind).onclick = async () => {
    const z = readZip(card, kind), b = $('#zip-go-' + kind);
    if (!z.doc && !z.code && !z.extras && !z.slides && !z.explain) { toast('Отметь, что положить в архив', 'warn'); return; }
    if (kind === 'lab') {
      // комплект перед упаковкой: короткий чек-лист, красным только то, чего не хватает
      await labSaveNow();
      try {
        const k = await api.get(`/api/labs/${S.L.id}/kit`);
        if (!k.ok && !(await kitBox(k.items))) return;
      } catch {}
    }
    b.disabled = true; b.innerHTML = '<span class="spin"></span>Собираю...';
    try {
      if (kind === 'project') await saveNow(); else await labSaveNow();
      const url = kind === 'project' ? `/api/projects/${S.P.id}/export_zip` : `/api/labs/${S.L.id}/export_zip`;
      const r = await api.post(url, z);
      $('#zip-res-' + kind).innerHTML = zipRes(r.archives);
      toast(r.archives.length > 1 ? `Готово: ${r.archives.length} архива` : 'Архив готов', 'ok', 2500);
    } catch (e) { toast(esc(e.message), 'err', 6000); }
    finally { b.disabled = false; b.innerHTML = ic('zip') + 'Собрать архив'; }
  };
}
function labsZipModal(list) {
  const z = zipState('labs');
  const bg = document.createElement('div');
  bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(620px,94vw);max-height:calc(var(--vh)*90);overflow:auto">
    <div class="row"><h2>Архив из нескольких лабораторных</h2><span class="spacer"></span><button class="btn ghost sm" data-close>${ic('x', 16)}</button></div>
    <p>Отметь лабораторные. Каждая ляжет в свою папку.</p>
    <div class="row" style="margin-bottom:8px"><button class="btn sm ghost" data-all="1">Выбрать все</button><button class="btn sm ghost" data-all="0">Снять все</button></div>
    <div class="grid" style="gap:8px;margin-bottom:16px">${list.map(l => `<label class="pick"><input type="checkbox" value="${l.id}" checked>
      <span style="flex:1"><b>${esc(l.name)}</b><span class="small muted">${l.discipline ? ' · ' + esc(l.discipline) : ''}</span></span>
      <span class="small muted">${l.files ? `${l.files} ${plural(l.files, 'файл', 'файла', 'файлов')}` : 'без кода'}${l.report ? ', отчёт' : ''}</span></label>`).join('')}</div>
    ${zipControls('labs', z)}
    <button class="btn primary" id="lz-go" style="width:100%;margin-top:16px">${ic('zip')}Собрать архив</button>
    <div id="lz-res"></div></div>`;
  document.body.appendChild(bg);
  bg.addEventListener('click', async e => {
    if (e.target === bg || e.target.closest('[data-close]')) { bg.remove(); return; }
    const all = e.target.closest('[data-all]');
    if (all) { $$('.pick input', bg).forEach(x => x.checked = all.dataset.all === '1'); return; }
    if (e.target.closest('[data-openfolder]')) { openHandler(e); return; }
    if (e.target.closest('#lz-go')) {
      const ids = $$('.pick input:checked', bg).map(x => x.value);
      if (!ids.length) { toast('Отметь хотя бы одну лабораторную', 'warn'); return; }
      const zz = readZip(bg, 'labs'), b = $('#lz-go', bg);
      b.disabled = true; b.innerHTML = '<span class="spin"></span>Собираю...';
      try { const r = await api.post('/api/labs_zip', { ids, ...zz }); $('#lz-res', bg).innerHTML = zipRes(r.archives); }
      catch (er) { toast(esc(er.message), 'err', 6000); }
      finally { b.disabled = false; b.innerHTML = ic('zip') + 'Собрать архив'; }
    }
  });
}


// ---------- стиль: стоп-слова и замены ----------
const FILTER_TOGGLES = [
  ['auto_apply', 'Применять автоматически после каждой генерации'], ['fix_dashes', 'Заменять длинные и средние тире'],
  ['quotes', 'Кавычки «ёлочки» вместо "лапок"'], ['yo', 'Писать «е» вместо «ё»'], ['emoji', 'Убирать эмодзи'],
  ['markdown', 'Убирать **жирный** и # заголовки Markdown'],
];
function filterCard(s) {
  const f = s.filter;
  return `<div class="card" id="filter-card" data-sk="стоп-слова штампы замены запрещённые слова обороты стиль">
    <div class="card-h"><div><h2>${ic('wand')} Стиль: стоп-слова и замены</h2><p>Слова и обороты, которые выдают шаблонный текст. Список уходит во все промпты, а замены применяются к готовому тексту.</p></div><span class="saved" id="flt-saved"></span></div>
    <div class="grid g2">
      <label class="f"><span>Запрещённые слова и обороты <em>по одному в строке</em></span>
        <textarea class="ta mono" data-flt="banned" style="min-height:240px">${esc(f.banned)}</textarea></label>
      <label class="f"><span>Замены <em>«что => на что», пустая правая часть удаляет оборот</em></span>
        <textarea class="ta mono" data-flt="replacements" style="min-height:240px">${esc(f.replacements)}</textarea></label>
    </div>
    <label class="f" style="margin-top:14px"><span>Свои правила стиля <em>свободным текстом, добавляются в каждый запрос</em></span>
      <textarea class="ta" data-flt="rules" rows="3" placeholder="Например: не начинай абзацы со слова «Также». Не используй слово «позволяет» чаще одного раза на страницу.">${esc(f.rules)}</textarea></label>
    <div class="grid g3" style="gap:12px;margin-top:14px">${FILTER_TOGGLES.map(([k, t]) => `<label class="switch"><input type="checkbox" data-flt="${k}" ${f[k] ? 'checked' : ''}><i></i>${t}</label>`).join('')}</div>
    <div class="row wrap" style="margin-top:16px"><button class="btn" id="flt-reset">${ic('refresh', 15)}Вернуть стандартные списки</button>
      <span class="spacer"></span><span class="small muted">Проверить текст можно в «Проверка штампов»: там подсвечиваются и твои стоп-слова.</span></div>
  </div>`;
}
function bindFilter(s) {
  const card = $('#filter-card'); if (!card) return;
  const read = () => { const f = {}; $$('[data-flt]', card).forEach(x => f[x.dataset.flt] = x.type === 'checkbox' ? x.checked : x.value); return f; };
  const save = debounce(async () => { await api.put('/api/settings', { filter: read() }); $('#flt-saved').innerHTML = ic('check', 15) + 'Сохранено'; }, 700);
  card.addEventListener('input', () => { $('#flt-saved').textContent = 'Сохраняю...'; save(); });
  card.addEventListener('change', () => { $('#flt-saved').textContent = 'Сохраняю...'; save(); });
  $('#flt-reset').onclick = async () => {
    if (!(await confirmBox('Вернуть стандартные списки?', 'Твои стоп-слова и замены заменятся стандартными.', 'Вернуть'))) return;
    const d = s.filter_default;
    $('[data-flt="banned"]', card).value = d.banned; $('[data-flt="replacements"]', card).value = d.replacements; save();
  };
}

// ---------- объяснение для Obsidian ----------
function explainCard() {
  const L = S.L;
  return `<div class="card editor" id="explain-card" style="min-height:420px">
    <div class="ed-h"><div style="flex:1"><h2>🧸 Объяснение для Obsidian</h2><div class="small muted">Очень простое объяснение работы с аналогиями, схемой и вопросами преподавателя. Сохраняется как .md.</div></div>
      <div class="tools" id="ex-tools"></div></div>
    <div id="ex-orig"></div>
    <textarea class="ta body mono" id="ex" style="min-height:300px" placeholder="Нажми «Объяснить», чтобы получить шпаргалку.">${esc(L.explain || '')}</textarea>
    <div class="row"><span class="badge" id="ex-stat">${fmt(words(L.explain || ''))} слов</span><span class="spacer"></span>
      <button class="btn sm" id="ex-hist">${ic('history', 15)}История</button><button class="btn sm" id="ex-copy">${ic('copy', 15)}Копировать</button></div></div>`;
}
function bindExplain() {
  const L = S.L, ex = $('#ex'); if (!ex) return;
  const tools = () => {
    $('#ex-tools').innerHTML = S.busy === 'explain' ? `<button class="btn stop" id="ex-stop">${ic('stop')}Остановить</button>`
      : `<button class="btn primary" id="ex-go" ${S.busy ? 'disabled' : ''}>${ic('sparkles')}${(L.explain || '').trim() ? 'Объяснить заново' : 'Объяснить'}</button>`;
    const go = $('#ex-go'), stp = $('#ex-stop');
    if (stp) stp.onclick = () => S.abort && S.abort.abort();
    if (go) go.onclick = async () => {
      if (!L.files.length && !L.task.trim()) { toast('Сначала нужен код или хотя бы задание', 'warn'); return; }
      await labSaveNow();
      S.busy = 'explain'; S.abort = new AbortController(); tools();
      const old = L.explain;
      snap('lab', L.id, 'explain', old, 'до перезаписи');
      try {
        L.explain = (await streamPost('/api/stream/lab_explain', { lab_id: L.id }, t => { ex.value = t; ex.scrollTop = ex.scrollHeight; }, S.abort.signal)).trim();
        await labSaveNow();
        // LAB-07: готовый текст фиксируется оригиналом, дальше правится редакция
        try { const r = await api.post(`/api/labs/${L.id}/explain_freeze`, { text: L.explain }); L.explain_orig = r.explain_orig; } catch {}
        drawOrig(); toast('Объяснение готово. Оригинал сохранён, правки пойдут в твою редакцию', 'ok', 3500);
      } catch (e) { if (e.name !== 'AbortError') { toast(esc(e.message), 'err', 7000); L.explain = old; } else await labSaveNow(); }
      finally { S.busy = null; S.abort = null; ex.value = L.explain || ''; $('#ex-stat').textContent = `${fmt(words(L.explain || ''))} слов`; tools(); refreshFoot(); }
    };
  };
  const drawOrig = () => {
    const O = L.explain_orig || {}, box = $('#ex-orig'); if (!box) return;
    if (!O.text) { box.innerHTML = ''; return; }
    const same = (O.text || '').trim() === (L.explain || '').trim();
    box.innerHTML = `<div class="ex-orig"><span>🔒 Оригинал от ${new Date(O.at * 1000).toLocaleString('ru')} защищён от правок. Ниже ${same ? 'твоя редакция, пока совпадает с оригиналом' : '<b>твоя редакция</b>, она отличается от оригинала'}.</span>
      <span class="spacer"></span><button class="btn sm ghost" id="ex-o-view">${ic('eye', 15)}Оригинал</button>${same ? '' : `<button class="btn sm ghost" id="ex-o-back">${ic('history', 15)}Вернуть оригинал в редакцию</button>`}</div>`;
    $('#ex-o-view').onclick = () => origModal(O, L);
    if ($('#ex-o-back')) $('#ex-o-back').onclick = async () => {
      if (!(await confirmBox('Вернуть оригинал?', 'Твоя редакция уйдёт в историю версий, её можно будет восстановить.', 'Вернуть'))) return;
      snap('lab', L.id, 'explain', L.explain, 'моя редакция до возврата оригинала');
      L.explain = O.text; ex.value = O.text; await labSaveNow(); drawOrig(); $('#ex-stat').textContent = `${fmt(words(ex.value))} слов`;
    };
  };
  drawOrig();
  tools();
  let tm = null;
  ex.oninput = () => { L.explain = ex.value; labSave(); $('#ex-stat').textContent = `${fmt(words(ex.value))} слов`; clearTimeout(tm); tm = setTimeout(drawOrig, 600); };
  $('#ex-copy').onclick = () => navigator.clipboard.writeText(ex.value).then(() => toast('Скопировано', 'ok', 1500));
  $('#ex-hist').onclick = () => historyModal('lab', L.id, 'explain', 'Объяснение', L.explain, async v => { L.explain = v; ex.value = v; await labSaveNow(); });
}


// ---------- материалы из скиллов Claude для редактуры и перевода ----------
async function renderSkillmat() {
  const el = $('#skillmat-card'); if (!el) return;
  let r; try { r = await api.get('/api/skillmat'); } catch { return; }
  const key = { 'ru-editor': 'editor', 'en-ru-translator-adv': 'translator' };
  el.innerHTML = `<div class="card" data-sk="редактура перевод материалы скиллы github штампы"><div class="card-h"><div><h2>${ic('book')} Материалы для редактуры и перевода</h2>
    <p>Подробные правила и примеры из скиллов Claude <a href="${esc(r.repo)}" target="_blank">miolamio/claude-skills</a>. Файлы скачиваются с GitHub автора к тебе в папку data и в код приложения не входят: у репозитория нет лицензии на распространение. Перед запросом приложение берёт из них только подходящие куски, около 7000 знаков.</p></div></div>
    ${r.items.map(it => `<div class="row wrap skm-row" style="gap:10px;padding:10px 0;border-top:1px solid var(--line)">
      <div style="flex:1;min-width:220px"><b>${esc(it.title)}</b><div class="small muted">${esc(it.use)}</div>
        <div class="small ${it.have ? '' : 'muted'}">${it.have ? `Скачано ${esc(it.date)}, ${Math.round(it.bytes / 1024)} КБ` : 'Не скачано: работают встроенные правила'}</div></div>
      ${it.have ? `<label class="switch"><input type="checkbox" data-skm-on="${key[it.id]}" ${(r.on || {})[key[it.id]] !== false ? 'checked' : ''}><i></i>Использовать</label>` : ''}
      <button class="btn sm" data-skm-dl="${it.id}">${ic('download', 14)}${it.have ? 'Обновить' : 'Подтянуть с GitHub'}</button>
      ${it.have ? `<button class="btn sm ghost danger" data-skm-rm="${it.id}" title="Удалить файлы">${ic('trash', 14)}</button>` : ''}</div>`).join('')}
    <p class="small muted" style="margin:10px 0 0">Типографику задают твои настройки, из материалов берётся только борьба со штампами.</p></div>`;
  el.onclick = async e => {
    const dl = e.target.closest('[data-skm-dl]'), rm = e.target.closest('[data-skm-rm]');
    if (dl) { dl.disabled = true; dl.textContent = 'Скачиваю...';
      try { const x = await api.post(`/api/skillmat/${dl.dataset.skmDl}/download`, {}); toast(`Скачано файлов: ${x.files}, кусков для подбора: ${x.chunks}`, 'ok', 3000); } catch (er) { toast(er.message, 'err', 6000); }
      renderSkillmat(); }
    if (rm && await confirmBox('Удалить материалы?', 'Файлы удалятся из папки data. Вернуть их можно кнопкой «Подтянуть с GitHub».', 'Удалить', true)) { await api.del(`/api/skillmat/${rm.dataset.skmRm}`); renderSkillmat(); }
  };
  el.onchange = async e => { const k = e.target.dataset.skmOn; if (k) { await api.put('/api/settings', { skills: { [k]: e.target.checked } }); toast('Сохранено', 'ok', 1200); } };
}


// AI-01: автоподбор модели по назначению задачи (только OctavApi, по умолчанию выключен)
async function drawRouting(s) {
  const card = $('#route-card'); if (!card) return;
  const R = s.routing || {}, C = s.route_classes || {}, cat = R.catalog || [];
  const opt = (v, cur) => `<option value="${esc(v)}" ${v === cur ? 'selected' : ''}>${esc(v || 'основная модель')}</option>`;
  const sel = (k, cur) => `<select class="in mono" data-rc="${k}" ${cat.length ? '' : 'disabled'}>${['', ...cat].map(v => opt(v, cur)).join('')}</select>`;
  let rep = { events: [], stats: [] }; try { rep = await api.get('/api/routing/report'); } catch {}
  card.innerHTML = `<div class="card-h"><div><h2>Автоподбор модели по задаче</h2><p>Дорогая модель только там, где она нужна: план и аналитика, программирование. Вычитка и перевод идут через дешёвую.</p></div>
      <label class="switch"><input type="checkbox" id="rt-on" ${R.on ? 'checked' : ''} ${cat.length ? '' : 'disabled'}><i></i>Включить</label></div>
    ${cat.length ? '' : '<div class="note warn">Сначала загрузи каталог: модели и их ID берутся только из того, что реально есть на твоём ключе OctavApi.</div>'}
    <div class="route-grid">${Object.entries(C).map(([k, c]) => { const v = (R.classes || {})[k] || ''; return `<div class="route-row"><span>${esc(c.label)}${/fable|mythos/i.test(v) ? ' <span class="cost-warn">дороже Opus примерно в 2 раза</span>' : /haiku/i.test(v) ? ' <span class="small muted">дешевле Opus в десятки раз</span>' : ''}</span>${sel(k, v)}</div>`; }).join('')}
      <div class="route-row"><span><b>Резерв</b>, если модели класса нет или она не ответила</span>${sel('_fb', R.fallback || '')}</div></div>
    <div class="row wrap" style="gap:8px;margin-top:12px"><button class="btn sm" id="rt-cat">${ic('refresh')}${cat.length ? 'Обновить каталог' : 'Загрузить каталог'}</button>
      <button class="btn sm primary" id="rt-save" ${cat.length ? '' : 'disabled'}>Сохранить</button>
      <span class="small muted">${cat.length ? `Моделей в каталоге: ${cat.length}${R.catalog_at ? ', обновлён ' + new Date(R.catalog_at * 1000).toLocaleDateString('ru') : ''}` : ''}</span></div>
    <p class="small muted" style="margin-top:8px">Модель выбирается на каждый запрос целиком. Ручной выбор: внизу слева. Переходы на резерв в журнале.</p>
    ${rep.stats.length ? `<details style="margin-top:10px"><summary class="small"><b>Расход по моделям и задачам</b></summary><table class="tbl small" style="margin-top:6px"><tr><th>Модель</th><th>Задачи</th><th>Запросов</th><th>Токены вход/выход</th><th>Кэш</th><th>Средняя задержка</th><th>Повторы</th><th>$</th></tr>
      ${rep.stats.map(x => `<tr><td class="mono">${esc(x.model)}</td><td>${esc(x.label)}</td><td>${x.req}</td><td>${x.in.toLocaleString('ru')} / ${x.out.toLocaleString('ru')}</td><td>${(x.cr + x.cw).toLocaleString('ru')}</td><td>${(x.avg_ms / 1000).toFixed(1)} с</td><td>${x.retries}</td><td>${x.cost.toFixed(3)}</td></tr>`).join('')}</table></details>` : ''}
    ${rep.events.length ? `<details style="margin-top:6px"><summary class="small"><b>Журнал маршрутизатора</b> (${rep.events.length})</summary><ul class="small" style="margin:6px 0 0 18px">${rep.events.map(e => `<li>${new Date(e.t * 1000).toLocaleString('ru')}: ${esc((C[e.cls] || {}).label || e.cls)}, ${esc(e.why)}</li>`).join('')}</ul></details>` : ''}`;
  $('#rt-cat', card).onclick = async () => {
    const b = $('#rt-cat', card); b.disabled = true; b.innerHTML = '<span class="spin"></span>Загружаю...';
    try { const r = await api.post('/api/routing/catalog'); toast(esc(r.message), r.ok ? (r.missing && r.missing.length ? 'warn' : 'ok') : 'err', 7000); if (r.ok) { S.settings = await api.get('/api/settings'); drawRouting(S.settings); } }
    finally { b.disabled = false; }
  };
  const save = async () => {
    const classes = {}; $$('[data-rc]', card).forEach(x => { if (x.dataset.rc !== '_fb') classes[x.dataset.rc] = x.value; });
    const fb = $('[data-rc="_fb"]', card).value;
    const st = await api.put('/api/settings', { routing: { on: $('#rt-on', card).checked, classes, fallback: fb } });
    S.settings = st; toast(st.routing.on ? 'Автоподбор включён' : 'Автоподбор выключен: всё идёт через основную модель', 'ok', 2500); refreshFoot();
  };
  $('#rt-save', card).onclick = save;
  $('#rt-on', card).onchange = save;
}

function origModal(O, L) {
  const bg = document.createElement('div');
  bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(820px,94vw);max-height:calc(var(--vh)*90);display:flex;flex-direction:column">
    <div class="row"><h2>🔒 Оригинал объяснения</h2><span class="spacer"></span><button class="btn ghost sm" data-close>${ic('x', 16)}</button></div>
    <p class="small muted">Сохранён ${new Date(O.at * 1000).toLocaleString('ru')}, ${fmt(O.words || words(O.text))} слов. Только чтение: правки делаются в редакции.</p>
    <textarea class="ta mono" readonly style="flex:1;min-height:360px">${esc(O.text)}</textarea>
    <div class="row" style="margin-top:12px;gap:8px"><span class="spacer"></span><button class="btn sm" data-copy>${ic('copy', 15)}Копировать</button><button class="btn sm primary" data-md>${ic('download', 15)}Скачать .md</button></div></div>`;
  document.body.appendChild(bg);
  bg.addEventListener('click', e => {
    if (e.target === bg || e.target.closest('[data-close]')) bg.remove();
    if (e.target.closest('[data-copy]')) navigator.clipboard.writeText(O.text).then(() => toast('Скопировано', 'ok', 1500));
    if (e.target.closest('[data-md]')) {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([O.text], { type: 'text/markdown;charset=utf-8' }));
      a.download = `Объяснение ${(L.name || 'лабораторной').replace(/[\\/:*?"<>|]/g, '')} (оригинал).md`; a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    }
  });
}

function kitBox(items) {
  return new Promise(res => {
    const bg = document.createElement('div');
    bg.className = 'modal-bg';
    bg.innerHTML = `<div class="modal"><h2>Комплект неполный</h2>
      <ul class="kit-list">${items.map(i => `<li class="${i.ok ? 'ok' : 'bad'}">${i.ok ? '✓' : '✗'} ${esc(i.item)}${i.ok ? '' : `<span class="small">${esc(i.why)}</span>`}</li>`).join('')}</ul>
      <div class="row" style="justify-content:flex-end;gap:8px"><button class="btn" data-r="0">Вернуться</button><button class="btn primary" data-r="1">Упаковать как есть</button></div></div>`;
    bg.addEventListener('click', e => { const r = e.target.closest('[data-r]'); if (r || e.target === bg) { bg.remove(); res(!!r && r.dataset.r === '1'); } });
    document.body.appendChild(bg);
  });
}


// ---------- 2.5: поиск по настройкам ----------
// синонимы: пользователь пишет своими словами, а в подписи стоит другое
const SET_SYN = {
  'шрифт': ['кегль', 'font', 'шрифты'], 'кегль': ['шрифт', 'размер'], 'размер': ['кегль', 'масштаб', 'zoom'],
  'ключ': ['api', 'key', 'токен', 'подключение'], 'api': ['ключ'], 'тема': ['оформление', 'тёмная', 'светлая', 'цвет'], 'темная': ['тема', 'тёмная'], 'тёмная': ['тема'],
  'цвет': ['тема', 'палитра'], 'стекло': ['liquid', 'glass', 'поверхности'], 'деньги': ['расход', 'лимит', 'бюджет', 'цены'], 'бюджет': ['лимит', 'расход'],
  'цена': ['цены', 'расход'], 'рубли': ['курс', 'расход'], 'прокси': ['сеть', 'proxy'], 'vpn': ['прокси', 'сеть'], 'питон': ['python'], 'python': ['питон'],
  'сишарп': ['c#'], 'бэкап': ['резервные', 'копии'], 'копия': ['резервные', 'копии'], 'звук': ['уведомления'], 'уведомления': ['звук'], 'обновить': ['обновление', 'версия'],
  'версия': ['обновление'], 'антиплагиат': ['уникальность', 'text.ru'], 'уникальность': ['антиплагиат'], 'модель': ['opus', 'claude', 'автоподбор'],
  'штампы': ['стоп-слова', 'замены'], 'поля': ['отступ', 'поле слева'], 'интервал': ['межстрочный'], 'масштаб': ['размер интерфейса', 'zoom'],
  'панель': ['меню', 'боковую'], 'меню': ['панель'], 'имя': ['обращаться'], 'гост': ['оформление', 'требования'], 'методичка': ['требования'],
};
function settingsIndex() {
  const out = [], cats = Object.fromEntries(SET_CATS.map(c => [c[0], c]));
  const txt = el => (el ? el.textContent : '').replace(/\s+/g, ' ').trim();
  $$('.set-sec').forEach(sec => {
    const cat = cats[sec.dataset.sec]; if (!cat) return;
    $$('.card, .set-link, [data-sk]', sec).forEach(card => {
      const h = $('h2', card) || $('b', card);
      const title = h ? (ownText(h) || txt(h)) : ''; if (!title) return;
      const p = $('.card-h p, :scope > div > span', card) || $('.desc-tip', card);
      out.push({ el: card, cat, title, sub: cat[2], sk: card.dataset.sk || '', hay: normq(`${title} ${txt(p)} ${card.dataset.sk || ''} ${cat[2]} ${cat[3]}`) });
    });
    $$('label.f > span, .srow .sl, .switch, h3', sec).forEach(el => {
      const title = el.matches('.srow .sl') ? txt($('b', el)) : (ownText(el) || txt(el)); if (!title || title.length < 3) return;
      const card = el.closest('.card, [data-sk]'), ct = card ? txt($('h2', card)) : '';
      const target = el.closest('.srow, label.f, .switch') || el;
      out.push({ el: target, cat, title, sub: `${cat[2]}${ct && ct !== title ? ' · ' + ct : ''}`, hay: normq(`${title} ${txt(el)} ${ct}`) });
    });
  });
  return out;
}
function settingsFind(q) {
  const ws = normq(q).split(/\s+/).filter(Boolean); if (!ws.length) return [];
  const alts = ws.map(w => [w, ...(SET_SYN[w] || []).map(normq)]);
  const seen = new Set();
  return settingsIndex().map(x => {
    if (!alts.every(a => a.some(w => x.hay.includes(w)))) return null;
    const t = normq(x.title), sk = normq(x.sk || ''); let sc = 0;
    // карточка с этим словом в ключевых словах важнее случайного поля с ним же в подписи
    // слово как написано весит больше синонима
    alts.forEach(([w0, ...syn]) => {
      sc += t.includes(w0) ? 2 : syn.some(w => t.includes(w)) ? 1 : 0;
      if (t.startsWith(w0)) sc += 1;
      if (sk) sc += sk.includes(w0) ? 3 : syn.some(w => sk.includes(w)) ? 1.5 : 0;
    });
    return { ...x, sc: sc - x.title.length / 300 };
  }).filter(Boolean).sort((a, b) => b.sc - a.sc).filter((x, i, arr) => arr[0].sc < 1 || x.sc > 0.5).filter(x => { const k = x.cat[0] + '|' + x.title; if (seen.has(k)) return false; seen.add(k); return true; }).slice(0, 12);
}
function bindSettingsSearch() {
  const inp = $('#set-q'), box = $('#set-res'); if (!inp) return;
  let list = [], sel = 0;
  const draw = () => {
    if (!inp.value.trim()) { box.hidden = true; return; }
    box.hidden = false;
    box.innerHTML = list.length ? list.map((x, i) => `<div class="sr-item ${i === sel ? 'on' : ''}" data-ri="${i}" role="option"><span class="ci">${ic(x.cat[1])}</span><div><b>${esc(x.title)}</b><span>${esc(x.sub)}</span></div></div>`).join('')
      : `<div class="sr-empty">Ничего не нашлось. Попробуй другое слово: «шрифт», «ключ», «тема».</div>`;
  };
  const pick = x => {
    box.hidden = true; inp.blur();
    S.setShow(x.cat[0]);
    requestAnimationFrame(() => {
      const d = x.el.closest('details'); if (d) d.open = true;
      x.el.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
      x.el.classList.remove('flash'); void x.el.offsetWidth; x.el.classList.add('flash');
      const f = $('input:not([type=hidden]), select, textarea', x.el); if (f && x.el.matches('.srow, label.f')) setTimeout(() => f.focus({ preventScroll: true }), 350);
    });
  };
  inp.oninput = () => { list = settingsFind(inp.value); sel = 0; draw(); };
  inp.onfocus = () => { if (inp.value.trim()) draw(); };
  inp.onkeydown = e => {
    if (e.key === 'ArrowDown') { sel = Math.min(list.length - 1, sel + 1); draw(); e.preventDefault(); }
    if (e.key === 'ArrowUp') { sel = Math.max(0, sel - 1); draw(); e.preventDefault(); }
    if (e.key === 'Enter' && list[sel]) { e.preventDefault(); pick(list[sel]); }
    if (e.key === 'Escape') { e.preventDefault(); inp.value = ''; box.hidden = true; }
  };
  box.onmousedown = e => { const r = e.target.closest('[data-ri]'); if (r) { e.preventDefault(); pick(list[+r.dataset.ri]); } };
  inp.addEventListener('blur', () => setTimeout(() => { box.hidden = true; }, 120));
  // «/» с любого места страницы настроек ставит курсор в поиск
  const slash = e => {
    if (!document.body.contains(inp)) { document.removeEventListener('keydown', slash); return; }
    if (e.key === '/' && !e.ctrlKey && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName) && !document.activeElement.isContentEditable) { e.preventDefault(); inp.focus(); }
  };
  document.addEventListener('keydown', slash);
}
// длинные пояснения под заголовками карточек не висят постоянно: прячутся в значок «?» рядом с заголовком
function compactSettingsDescs(root) {
  $$('.set-sec .card-h > div > p, .set-sec .card > h2 + p.small', root).forEach(p => {
    if (p.dataset.cx) return; p.dataset.cx = '1';
    const t = p.textContent.replace(/\s+/g, ' ').trim();
    if (t.length < 95 || p.querySelector('a, button, input, select')) return;
    const h = p.parentElement.querySelector('h2'); if (!h) return;
    const base = (typeof HELP !== 'undefined' && HELP[ownText(h)]) || '';
    const old = h.querySelector('.help');
    if (old) old.dataset.tip = (old.dataset.tip ? old.dataset.tip + '\n\n' : '') + t;
    else h.insertAdjacentHTML('beforeend', `<span class="help keep" data-tip="${esc(base ? base + '\n\n' + t : t)}">?</span>`);
    h.dataset.hx = '1';
    p.classList.add('desc-tip'); p.hidden = true;
  });
}
function watchSettingsDescs() {
  const body = $('#set-body'); if (!body) return;
  compactSettingsDescs(body);
  const mo = new MutationObserver(() => { if (!document.body.contains(body)) return mo.disconnect(); clearTimeout(mo.t); mo.t = setTimeout(() => compactSettingsDescs(body), 30); });
  mo.observe(body, { childList: true, subtree: true });
}


// ---------- 2.3.2: Academic Skills, диагностика ----------
async function renderAskills() {
  const el = $('#askills-card'); if (!el) return;
  let d; try { d = await api.get('/api/askills'); } catch (e) { return; }
  const KIND = { coursework: 'курсовая', thesis: 'ВКР', article: 'статья', essay: 'реферат', lab: 'лаба', software: 'программа', deck: 'презентация', defense: 'защита' };
  const on = d.skills.filter(x => x.enabled).length;
  el.innerHTML = `<div class="card"><div class="card-h"><div><h2>${ic('sparkles')} Academic Skills</h2>
      <p>Экспертные инструкции, которые подклеиваются к запросам по типу работы и этапу. В запрос идут только нужные этапу, не больше 2-4. Свой навык: SKILL.md или zip с папкой навыка. Из архива берутся только текстовые файлы, скрипты не запускаются и не сохраняются. Общий выключатель в «Качество» → «Дополнительно».</p></div>
      <div class="row" style="gap:6px"><span class="badge ${d.errors.length ? 'warn' : 'ok'}">включено ${on} из ${d.skills.length}${d.errors.length ? `, ошибок ${d.errors.length}` : ''}</span>
      <button class="btn sm" id="ask-imp">${ic('upload', 14)}Добавить свой</button><input type="file" id="ask-file" accept=".md,.zip" hidden></div></div>
    ${d.errors.map(e => `<div class="note warn" style="margin-bottom:8px"><b>${esc(e.skill)}</b>: ${e.errors.map(esc).join('; ')}</div>`).join('')}
    <details class="disc"><summary>Навыки <span>${d.skills.length}</span></summary><div class="disc-b"><table class="tbl"><tr><th></th><th>Навык</th><th>Типы работ</th><th>Этапы</th><th></th></tr>
      ${d.skills.map(x => `<tr class="${x.enabled ? '' : 'muted'}"><td><label class="switch" data-btip="${x.enabled ? 'Выключить' : 'Включить'}"><input type="checkbox" data-ask-on="${esc(x.name)}" ${x.enabled ? 'checked' : ''}><i></i></label></td>
        <td>${esc(x.title)} <span class="muted small">${esc(x.version)}</span>${x.langs.length ? ` <span class="badge">${x.langs.map(esc).join(', ')}</span>` : ''}${x.warnings.length ? ` <span class="badge warn" data-btip="${esc('Описан неполно: ' + x.warnings.join('; '))}">неполный</span>` : ''}<div class="muted mono" style="font-size:11px">${esc(x.name)}</div>${x.purpose ? `<div class="small muted" style="max-width:420px">${esc(x.purpose.split('\n')[0].replace(/^[-*]\s*/, ''))}</div>` : ''}${x.limits ? `<details class="small muted"><summary>Ограничения и что нужно</summary><div style="white-space:pre-line">${esc(x.limits)}</div>${x.needs.length ? `<div>Нужно: ${x.needs.map(esc).join(', ')}</div>` : ''}</details>` : ''}</td>
        <td>${x.kinds.map(k => KIND[k] || k).join(', ')}</td><td class="small">${x.stages.join(', ')}</td>
        <td style="white-space:nowrap">${x.origin === 'user' ? `<span class="badge accent">${x.overrides ? 'свой, заменяет встроенный' : 'свой'}</span> <button class="btn sm ghost icon danger" data-ask-del="${esc(x.name)}" data-btip="Удалить свой навык">${ic('trash', 14)}</button>` : ''}</td></tr>`).join('')}</table></div></details>
    <details class="disc"><summary>Журнал маршрутизации <span>последние ${d.log.length}</span></summary><div class="disc-b">
      ${d.log.length ? d.log.map(l => `<div class="small" style="padding:4px 0;border-bottom:1px solid var(--line2)"><b>${KIND[l.kind] || esc(l.kind)}</b>, этап ${esc(l.stage)} · ${new Date(l.ts * 1000).toLocaleString('ru-RU')}<div class="muted">${l.skills.map(x => esc(x.name) + ' ' + esc(x.version)).join(', ')}</div></div>`).join('') : '<div class="small muted">Пока пусто: журнал заполнится при генерации.</div>'}
      <div class="small muted" style="margin-top:6px">В журнал пишется только тип работы, этап и выбранные навыки. Текст работы, ключи и личные данные туда не попадают.</div></div></details></div>`;
  $('#ask-imp').onclick = () => $('#ask-file').click();
  $('#ask-file').onchange = async e => {
    const f = e.target.files[0]; e.target.value = ''; if (!f) return;
    try { const r = await api.upload('/api/askills/import', f); toast(`Навык «${esc(r.title)}» добавлен${r.overrides ? ' и заменяет встроенный' : ''}${r.skipped.length ? `. Пропущено файлов: ${r.skipped.length} (не текст)` : ''}`, 'ok', 6000); renderAskills(); }
    catch (er) { toast(esc(er.message), 'err', 8000); }
  };
  el.onchange = async e => { const t = e.target.closest('[data-ask-on]'); if (!t) return; await api.put('/api/askills/' + encodeURIComponent(t.dataset.askOn), { enabled: t.checked }); renderAskills(); };
  el.onclick = async e => {
    const b = e.target.closest('[data-ask-del]'); if (!b) return;
    if (!await confirmBox('Удалить свой навык?', `Папка навыка «${b.dataset.askDel}» удалится. Если он заменял встроенный, снова заработает встроенный.`, 'Удалить', true)) return;
    try { await api.del('/api/askills/' + encodeURIComponent(b.dataset.askDel)); toast('Удалено', 'ok', 1500); renderAskills(); } catch (er) { toast(esc(er.message), 'err'); }
  };
}
