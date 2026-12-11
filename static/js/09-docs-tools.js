'use strict';
// Учебный писатель: 09-docs-tools. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- научная статья ----------
// ---------- ВКР: исходные данные для точной работы (правка 9) ----------
const isVkr = t => /^(Выпускная квалификационная работа|ВКР|Дипломная работа)$/.test(t || '');
function vkrCard(d) {
  const V = d.vkr || {};
  const ta = (k, label, hint, ph, rows = 3) => `<label class="f"><span>${label}${hint ? ` <em>${hint}</em>` : ''}</span><textarea class="ta" rows="${rows}" data-bind="vkr.${k}" placeholder="${ph}">${esc(V[k] || '')}</textarea></label>`;
  return `<div class="card" id="vkr-card" style="${isVkr(d.work_type) ? '' : 'display:none'}">
    <div class="card-h"><div><h2>🎓 Выпускная работа: исходные данные</h2><p>Чем больше заполнишь, тем меньше выдуманного: цифры и названия берутся только отсюда.</p></div></div>
    <div class="grid g2" style="gap:12px">
      <label class="f"><span>Уровень</span><select class="in" data-bind="vkr.degree">${['', 'бакалавриат', 'специалитет', 'магистратура', 'колледж (дипломный проект)'].map(x => `<option value="${x}" ${(V.degree || '') === x ? 'selected' : ''}>${x || 'не указан'}</option>`).join('')}</select></label>
      <div class="grid" style="gap:8px;align-content:end"><label class="switch"><input type="checkbox" data-bind="vkr.economics" ${V.economics ? 'checked' : ''}><i></i>Нужна экономическая часть</label>
        <label class="switch"><input type="checkbox" data-bind="vkr.safety" ${V.safety ? 'checked' : ''}><i></i>Нужен раздел про безопасность</label></div>
      ${ta('assignment', 'Задание на ВКР', 'перепиши с бланка: что разработать, исходные данные, перечень вопросов', 'Например: разработать информационную систему учёта абонентов для ООО ...; исходные данные: ...', 4)}
      ${ta('base', 'База исследования и исходные данные', 'организация, отдел, реальные цифры, документы', 'Например: ООО «Телеком-Юг», 12 000 абонентов, учёт сейчас ведётся в Excel, 3 оператора', 4)}
      ${ta('goal_tasks', 'Утверждённые цель и задачи', 'если уже согласованы с руководителем, формулировки не изменятся', 'Цель: ...\nЗадачи: 1) ... 2) ...')}
      ${ta('object_subject', 'Объект и предмет', '', 'Объект: ...\nПредмет: ...')}
      ${ta('methods', 'Методы и инструменты', 'языки, СУБД, методики, программы для расчётов', 'Например: C#, WinForms, SQLite, UML, метод анализа иерархий')}
      ${ta('novelty', 'Новизна или практическая значимость', '', 'Например: система сокращает время оформления абонента с 15 до 3 минут')}
      ${ta('approbation', 'Апробация', 'публикации, конференции, акт внедрения; пусто, если нет', 'Например: доклад на конференции КубГТУ 2026, статья в сборнике ...', 2)}
    </div>
    <div class="note" style="margin-top:12px">Для ВКР советую включить «Реальные источники через поиск» и проверку разделов. Список источников будет на 40-60 позиций, каждая глава закончится выводами, а заключение ответит на каждую задачу.</div></div>`;
}
function articleCard(d) {
  const A = d.article || {};
  return `<div class="card" id="article-card" style="${d.work_type === 'Научная статья' ? '' : 'display:none'}">
    <div class="card-h"><div><h2>🔬 Научная статья для РИНЦ</h2><p>Будут УДК, аннотация и ключевые слова на русском и английском, научный стиль и оформление без титульного листа.</p></div></div>
    <div class="grid g2">
      <label class="f"><span>Авторы <em>каждый с новой строки: ФИО, статус, вуз, город, e-mail</em></span>
        <textarea class="ta" rows="4" data-bind="article.authors" placeholder="Иванов И.И., студент, КубГТУ, г. Краснодар, ivanov@mail.ru&#10;Научный руководитель: Петров П.П., к.т.н., доцент">${esc(A.authors || '')}</textarea></label>
      <div class="grid" style="gap:12px">
        <label class="f"><span>Журнал или конференция</span><input class="in" data-bind="article.journal" value="${esc(A.journal || '')}" placeholder="Сборник статей международной конференции ..."></label>
        <label class="f"><span>Название статьи <em>пусто: модель предложит научное название сама</em></span><input class="in" data-bind="article.title" value="${esc(A.title || '')}" placeholder="Например: Анализ библиотеки HTMX как альтернативы React и Vue"></label>
        <label class="f"><span>Требования издания <em>шрифт, кегль, интервал, поля и отступ отсюда попадут в Word</em></span>
          <textarea class="ta" rows="3" data-bind="article.journal_req" placeholder="Вставь требования с сайта журнала">${esc(A.journal_req || '')}</textarea></label></div>
    </div></div>`;
}

// ---------- шаблоны ----------
const TPL_ICONS = { title: '🏷️', coursework: '📘', courseproject: '🛠️', lab: '🧪', article: '🔬', essay: '📄', practice: '🏢', vkr: '🎓' };
async function renderTemplates() {
  S.P = null; S.L = null; S.D = null;
  const kinds = await api.get('/api/template_kinds');
  S.tpl = S.tpl || { kind: 'coursework', extra: '', search: false, text: '' };
  const T = S.tpl;
  main().innerHTML = `<div class="page">
    <h1>Шаблоны</h1><p class="sub">Пример оформления с подсказками в [скобках], их удобно заменять своим текстом.</p>
    <div class="card"><label class="f"><span>Что нужно</span></label>
      <div class="chips" id="tpl-kinds">${kinds.map(k => `<button class="chip ${k.id === T.kind ? 'on' : ''}" data-k="${k.id}"><span class="em">${TPL_ICONS[k.id] || '📄'}</span>${esc(k.name)}</button>`).join('')}</div>
      <div class="grid" style="grid-template-columns:1fr auto;gap:14px;margin-top:16px;align-items:end">
        <label class="f"><span>Уточнения <em>необязательно</em></span><input class="in" id="tpl-extra" value="${esc(T.extra)}" placeholder="Например: по дисциплине «Технологии программирования», объём 30-35 страниц"></label>
        <label class="switch" style="margin-bottom:10px"><input type="checkbox" id="tpl-search" ${T.search ? 'checked' : ''}><i></i>Поискать образец вуза в интернете</label></div>
      <div class="note" style="margin-top:14px" id="tpl-note"></div>
      <div class="row" style="margin-top:16px"><button class="btn primary" id="tpl-go">${ic('sparkles')}Составить шаблон</button>
        <button class="btn" id="tpl-doc">${ic('download')}Скачать Word</button><span class="small muted" id="tpl-hint"></span></div>
      <div id="tpl-res"></div></div>
    <div class="card" id="tpl-ed" style="${T.text || T.kind === 'title' ? '' : 'display:none'}"><h2 style="margin-bottom:10px">Шаблон</h2>
      <textarea class="ta mono" id="tpl-text" style="min-height:420px" placeholder="Здесь появится шаблон. Его можно поправить перед скачиванием.">${esc(T.text)}</textarea></div></div>`;
  const note = () => {
    const pr = (S.settings && S.settings.profile) || {}, req = S.settings && S.settings.requirements;
    $('#tpl-note').innerHTML = T.kind === 'title'
      ? 'Титульный лист собирается сразу из профиля студента, без запроса к Claude. Пустые поля станут подсказками в [скобках].'
      : `Шаблон учтёт ${pr.university ? `вуз «${esc(pr.university.split('\n').pop())}»` : 'профиль (вуз не указан в «Настройках»)'}${req ? ' и найденные требования вуза к оформлению' : ''}. Титульный лист добавится автоматически.`;
    $('#tpl-go').style.display = T.kind === 'title' ? 'none' : '';
    $('#tpl-ed').style.display = T.text && T.kind !== 'title' ? '' : 'none';
  };
  note();
  $('#tpl-kinds').onclick = e => { const b = e.target.closest('[data-k]'); if (!b) return; T.kind = b.dataset.k; T.text = ''; $('#tpl-text').value = ''; $$('#tpl-kinds .chip').forEach(c => c.classList.toggle('on', c === b)); $('#tpl-res').innerHTML = ''; note(); };
  $('#tpl-extra').oninput = e => T.extra = e.target.value;
  $('#tpl-search').onchange = e => T.search = e.target.checked;
  $('#tpl-text').oninput = e => T.text = e.target.value;
  $('#tpl-go').onclick = async () => {
    const b = $('#tpl-go');
    if (S.busy === 'tpl') { S.abort && S.abort.abort(); return; }
    if (S.busy) return;
    S.busy = 'tpl'; S.abort = new AbortController(); b.className = 'btn stop'; b.innerHTML = ic('stop') + 'Остановить';
    $('#tpl-ed').style.display = '';
    const ta = $('#tpl-text');
    try {
      T.text = (await streamPost('/api/stream/template', { kind: T.kind, extra: T.extra, search: T.search }, t => { ta.value = t; ta.scrollTop = ta.scrollHeight; }, S.abort.signal)).trim();
      ta.value = T.text; toast('Шаблон готов. Можно поправить и скачать Word.', 'ok', 3500);
    } catch (e) { if (e.name !== 'AbortError') toast(esc(e.message), 'err', 7000); }
    finally { S.busy = null; S.abort = null; b.className = 'btn primary'; b.innerHTML = ic('sparkles') + 'Составить шаблон'; refreshFoot(); }
  };
  $('#tpl-doc').onclick = async () => {
    if (T.kind !== 'title' && !T.text.trim()) { toast('Сначала составь шаблон', 'warn'); return; }
    try { const r = await api.post('/api/template_docx', { kind: T.kind, text: T.text }); $('#tpl-res').innerHTML = `<div style="margin-top:12px">${exportRes(r, false)}</div>`; }
    catch (e) { toast(esc(e.message), 'err'); }
  };
  main().onclick = openHandler;
}

// ---------- расход и лимит ----------
const PRICE_FIELDS = [['in', 'Вход'], ['out', 'Выход'], ['cache_read', 'Из кэша'], ['cache_write', 'Запись в кэш']];
async function renderSpend(s) {
  const el = $('#spend-card'); if (!el) return;
  const u = await api.get('/api/usage'), B = s.budget, lim = +B.limit_usd || 0;
  const maxDay = Math.max(0.0001, ...u.days.map(d => d.cost));
  el.innerHTML = `<div class="card">
    <div class="card-h"><div><h2>${ic('wallet')} Расход и лимит</h2><p>Считается по токенам каждого запроса и ценам ниже. Это расход API-ключа, он не связан с лимитами подписки Claude Pro.</p></div></div>
    <div class="grid g4">${[['Сегодня', u.today], ['За месяц', u.month], ['Всего', u.total], ['Лимит на месяц', lim]].map(([l, v], i) => `<div><div class="small muted">${l}</div><div style="font-size:24px;font-weight:800">${i === 3 && !lim ? 'нет' : money(v, s)}</div></div>`).join('')}</div>
    ${u.approx_month ? `<div class="note warn" style="margin-top:10px">${u.approx_month} ${plural(u.approx_month, 'запрос', 'запроса', 'запросов')} в этом месяце ушли к модели с неизвестным тарифом: их стоимость посчитана по цене Claude Sonnet и может отличаться. Точную цену можно вписать в таблицу цен ниже.</div>` : ''}
    ${lim ? `<div class="bar" style="margin-top:12px;height:8px"><i style="width:${Math.min(100, u.month / lim * 100)}%;${u.month >= lim ? 'background:var(--err)' : ''}"></i></div>` : ''}
    ${u.days.length ? `<div style="display:flex;align-items:flex-end;gap:3px;height:70px;margin-top:16px" title="Расход по дням">${u.days.map(d => `<div title="${d.day}: ${money(d.cost, s)}" style="flex:1;background:var(--accent);opacity:.8;border-radius:3px 3px 0 0;height:${Math.max(3, d.cost / maxDay * 100)}%"></div>`).join('')}</div>
      <div class="row small muted" style="justify-content:space-between"><span>${u.days[0].day}</span><span>${u.days[u.days.length - 1].day}</span></div>` : ''}
    <div class="grid g3" style="margin-top:16px;gap:12px" id="budget">
      <label class="f"><span>Лимит на месяц, $ <em>0 = без лимита</em></span><input class="in" data-b="limit_usd" value="${esc(B.limit_usd)}"></label>
      <label class="f"><span>Курс доллара, ₽ <em>чтобы показывать в рублях</em></span><input class="in" data-b="rate_rub" value="${esc(B.rate_rub || '')}" placeholder="например 95"></label>
      <label class="switch" style="align-self:end;margin-bottom:10px"><input type="checkbox" data-b="block" ${B.block ? 'checked' : ''}><i></i>Блокировать запросы сверх лимита</label></div>
    ${u.top.length ? `<h3 style="margin-top:18px">Самые затратные</h3><div class="grid" style="gap:6px">${u.top.slice(0, 6).map(t => `<div class="row small"><span class="badge">${{ project: 'работа', lab: 'лаба', deck: 'презентация', batch: 'пакет', template: 'шаблон' }[t.key.split(':')[0]] || ''}</span><span style="flex:1">${esc(t.name || t.key)}</span><b>${money(t.cost, s)}</b></div>`).join('')}</div>` : ''}
    <div class="card" style="box-shadow:none;margin-top:16px;padding:16px" id="reseller">
      <label class="switch"><input type="checkbox" data-r="enabled" ${(s.reseller || {}).enabled ? 'checked' : ''}><i></i><b>Ключ от посредника с пакетом токенов</b></label>
      <p class="small muted" style="margin:6px 0 10px">Для ключей вида «1 000 000 токенов» с коэффициентами моделей. Кэш у таких ключей обычно не работает, поэтому всё считается как вход.</p>
      <div class="grid g4" style="gap:10px">
        <label class="f"><span>Баланс, токенов</span><input class="in" data-r="balance" value="${esc((s.reseller || {}).balance || 1000000)}"></label>
        <label class="f"><span>Считать с даты <em>когда купил ключ</em></span><input class="in" type="date" data-r="since" value="${esc((s.reseller || {}).since || '')}"></label>
        ${['sonnet', 'opus', 'fable', 'haiku'].map(k => `<label class="f"><span>Коэффициент ${k}</span><input class="in" data-rm="${k}" value="${esc(((s.reseller || {}).mult || {})[k] ?? 1)}"></label>`).join('')}
        <label class="f"><span>Множитель выхода <em>если выход дороже</em></span><input class="in" data-r="out_factor" value="${esc((s.reseller || {}).out_factor || 1)}"></label></div>
      <label class="switch" style="margin-top:12px"><input type="checkbox" data-r="economy" ${(s.reseller || {}).economy ? 'checked' : ''}><i></i>Экономия: сжимать длинные методички</label>
      <p class="small muted" style="margin:6px 0 0">С экономией Claude один раз делает выжимку методички и дальше отправляет её. Дешевле, почти без потери качества.</p>
      ${(s.reseller || {}).enabled ? `<div class="row" style="margin-top:10px"><b>Потрачено ${fmt(Math.round(u.units_used || 0))} из ${fmt(+(s.reseller.balance || 0))}</b></div>` : ''}</div>
    <details style="margin-top:16px"><summary class="small" style="cursor:pointer;font-weight:600">Цены моделей, $ за 1 млн токенов</summary>
      <table class="small" style="margin-top:10px;border-collapse:collapse;width:100%" id="prices"><tr><th style="text-align:left;padding:4px">Модель</th>${PRICE_FIELDS.map(f => `<th style="padding:4px">${f[1]}</th>`).join('')}</tr>
        ${Object.entries(s.prices).map(([m, p]) => `<tr><td style="padding:4px">${esc(m)}</td>${PRICE_FIELDS.map(([k]) => `<td style="padding:4px"><input class="in" style="padding:6px 8px" data-pm="${m}" data-pk="${k}" value="${p[k]}"></td>`).join('')}</tr>`).join('')}</table>
      <p class="small muted">Haiku 5.5: при запросе длиннее 100 тыс. токенов ставки умножаются на 5, это учтено. Веб-поиск: $0,01 за запрос.</p>
      <button class="btn sm" id="prices-reset">${ic('refresh', 14)}Вернуть стандартные цены</button></details>
  </div>`;
  const saveB = debounce(async () => {
    const b = {}; $$('[data-b]', el).forEach(x => b[x.dataset.b] = x.type === 'checkbox' ? x.checked : (parseFloat(String(x.value).replace(',', '.')) || 0));
    await api.put('/api/settings', { budget: b }); S.settings.budget = b; refreshFoot();
  }, 600);
  $('#budget').oninput = saveB;
  $('#budget').onchange = async () => {
    const b = {}; $$('[data-b]', el).forEach(x => b[x.dataset.b] = x.type === 'checkbox' ? x.checked : (parseFloat(String(x.value).replace(',', '.')) || 0));
    await api.put('/api/settings', { budget: b }); s.budget = b; S.settings.budget = b; refreshFoot(); renderSpend(s);
  };
  const saveP = debounce(async () => {
    const p = JSON.parse(JSON.stringify(s.prices));
    $$('[data-pm]', el).forEach(x => { p[x.dataset.pm][x.dataset.pk] = parseFloat(String(x.value).replace(',', '.')) || 0; });
    await api.put('/api/settings', { prices: p }); s.prices = p;
  }, 600);
  $('#prices').oninput = saveP;
  const rs = $('#reseller', el);
  const saveR = async rerender => {
    const r = { mult: {} };
    $$('[data-r]', rs).forEach(x => r[x.dataset.r] = x.type === 'checkbox' ? x.checked : x.type === 'date' ? x.value : (parseFloat(String(x.value).replace(/\s/g, '').replace(',', '.')) || 0));
    $$('[data-rm]', rs).forEach(x => r.mult[x.dataset.rm] = parseFloat(String(x.value).replace(',', '.')) || 1);
    await api.put('/api/settings', { reseller: r }); s.reseller = r; S.settings.reseller = r; refreshFoot();
    if (rerender) renderSpend(s);
  };
  rs.oninput = debounce(() => saveR(false), 600);
  rs.onchange = () => saveR(true);
  $('#prices-reset').onclick = async () => { await api.put('/api/settings', { prices: s.prices_default }); s.prices = JSON.parse(JSON.stringify(s.prices_default)); renderSpend(s); };
}

// ---------- резервные копии ----------
async function renderBackups(s) {
  const el = $('#backup-card'); if (!el) return;
  const B = s.backup, r = await api.get('/api/backups');
  const size = n => n > 1048576 ? (n / 1048576).toFixed(1) + ' МБ' : Math.max(1, Math.round(n / 1024)) + ' КБ';
  el.innerHTML = `<div class="card">
    <div class="card-h"><div><h2>${ic('archive')} Резервные копии</h2><p>Все работы, лабы, презентации, настройки и промпты копируются в папку на этом компьютере. Копия делается, только если что-то изменилось.</p></div>
      <button class="btn primary" id="bk-now">${ic('download')}Сделать копию сейчас</button></div>
    <div class="grid g4" style="gap:12px" id="bk-cfg">
      <label class="switch" style="align-self:end;margin-bottom:10px"><input type="checkbox" data-bk="enabled" ${B.enabled ? 'checked' : ''}><i></i>Автокопии</label>
      <label class="f"><span>Как часто</span><select class="in" data-bk="interval_min">${[[10, 'каждые 10 минут'], [30, 'каждые 30 минут'], [60, 'каждый час'], [180, 'каждые 3 часа'], [1440, 'раз в день']].map(([v, t]) => `<option value="${v}" ${+B.interval_min === v ? 'selected' : ''}>${t}</option>`).join('')}</select></label>
      <label class="f"><span>Сколько хранить</span><select class="in" data-bk="keep">${[10, 20, 30, 50, 100].map(v => `<option value="${v}" ${+B.keep === v ? 'selected' : ''}>${v} последних</option>`).join('')}</select></label>
      <label class="switch" style="align-self:end;margin-bottom:10px"><input type="checkbox" data-bk="include_key" ${B.include_key ? 'checked' : ''}><i></i>Включать API-ключ</label></div>
    <label class="f" style="margin-top:12px"><span>Папка для копий <em>можно указать флешку или облачную папку</em></span>
      <div class="row"><input class="in mono" data-bk="dir" value="${esc(B.dir || '')}" placeholder="${esc(s.backup_dir_default)}"><button class="btn" id="bk-open">${ic('folder')}Открыть</button></div></label>
    <h3 style="margin-top:16px">Копии ${B.last_ts ? `<span class="small muted" style="font-weight:400">последняя: ${when(B.last_ts)}</span>` : ''}</h3>
    <div class="grid" style="gap:6px;max-height:280px;overflow:auto">${r.items.length ? r.items.map(b => `<div class="row" style="padding:8px 12px;border:1px solid var(--line);border-radius:10px">
      ${ic('archive' in IC ? 'archive' : 'zip', 16)}<span style="flex:1">${when(b.time)}</span><span class="badge">${esc(b.reason || 'авто')}</span>${b.broken ? '<span class="badge warn" data-btip="Архив не открывается. Восстановить из него нельзя, текущие данные это не трогает.">повреждена</span>' : `<span class="small muted">работ и лаб: ${b.docs}</span>`}<span class="small muted">${size(b.size)}</span>
      <button class="btn sm" data-restore-one="${esc(b.name)}" title="Вернуть одну работу или лабу, остальное не трогать">${ic('file', 14)}Одну работу</button>
      <button class="btn sm" data-restore="${esc(b.name)}" ${b.broken ? 'disabled' : ''}>${ic('refresh', 14)}Всё</button></div>`).join('') : '<div class="small muted">Копий пока нет. Первая появится автоматически или по кнопке.</div>'}</div>
    <div class="row" style="gap:8px;margin-top:14px"><button class="btn sm" id="data-export" data-btip="Работы, лабы, презентации, история, библиотека и настройки без ключей одним zip-архивом">${ic('download', 14)}Экспорт всех данных</button></div>
    <details class="disc" style="margin-top:14px"><summary>Удалить все мои данные</summary><div class="disc-b">
      <p class="small">Удалит работы, лабы, презентации, историю, библиотеку материалов, колоды и свои навыки. Перед удалением приложение сделает проверенную резервную копию: без неё ничего не удалится, а из неё всё можно вернуть. Сама папка копий не трогается.</p>
      <label class="pick"><input type="checkbox" id="wipe-set">удалить и настройки с ключами API</label>
      <div class="row" style="gap:8px;margin-top:8px"><input class="in" id="wipe-word" placeholder="впиши УДАЛИТЬ" style="max-width:200px"><button class="btn stop" id="wipe-go">${ic('trash', 15)}Удалить всё</button></div></div></details>
  </div>`;
  $('#data-export').onclick = async () => {
    try { const r = await api.post('/api/data/export'); toast(`Архив готов: ${r.name}`, 'ok', 5000); api.post('/api/open', { path: r.path, folder: true }).catch(() => {}); renderBackups(s); }
    catch (er) { toast(esc(er.message), 'err', 6000); }
  };
  $('#wipe-go').onclick = async () => {
    if ($('#wipe-word').value.trim() !== 'УДАЛИТЬ') return toast('Впиши слово УДАЛИТЬ, чтобы подтвердить', 'warn');
    if (isBusy()) return toast('Сначала дождись окончания генерации или очереди.', 'warn', 5000);
    try { const r = await api.post('/api/data/wipe', { confirm: 'УДАЛИТЬ', settings: $('#wipe-set').checked }); toast(`Удалено файлов: ${r.removed}. Копия перед удалением: ${r.backup}`, 'ok', 8000); S.P = S.L = S.D = S.B = null; setTimeout(() => location.reload(), 2500); }
    catch (er) { toast(esc(er.message), 'err', 8000); }
  };
  const save = debounce(async () => {
    const b = {}; $$('[data-bk]', el).forEach(x => b[x.dataset.bk] = x.type === 'checkbox' ? x.checked : x.tagName === 'SELECT' ? +x.value : x.value.trim());
    await api.put('/api/settings', { backup: b }); Object.assign(s.backup, b);
  }, 700);
  $('#bk-cfg').onchange = save;
  $('[data-bk="dir"]', el).oninput = save;
  $('#bk-open').onclick = () => api.post('/api/open', { path: r.folder });
  $('#bk-now').onclick = async () => {
    const btn = $('#bk-now'); btn.disabled = true; btn.innerHTML = '<span class="spin"></span>Копирую...';
    try { await save(); await new Promise(res => setTimeout(res, 750)); await api.post('/api/backups/now'); toast('Резервная копия сделана', 'ok'); s.backup.last_ts = Date.now() / 1000; renderBackups(s); }
    catch (e) { toast(esc(e.message), 'err'); btn.disabled = false; }
  };
  el.onclick = async e => {
    const one = e.target.closest('[data-restore-one]');
    if (one) return restoreOneModal(one.dataset.restoreOne);
    const b = e.target.closest('[data-restore]'); if (!b) return;
    if (isBusy()) { toast('Сначала дождись окончания генерации или очереди: перезагрузка окна их остановит.', 'warn', 6000); return; }
    let plan;
    try { plan = await api.get('/api/backups/plan?name=' + encodeURIComponent(b.dataset.restore)); } catch (er) { return toast(esc(er.message), 'err'); }
    if (!plan.ok) return toast('Копию нельзя восстановить: ' + esc(plan.error) + '. Текущие данные не тронуты.', 'err', 8000);
    const list = plan.docs.slice(0, 12).map(d => `• ${d.kind === 'lab' ? 'Лаба' : 'Работа'}: ${d.name}`).join('\n') + (plan.docs.length > 12 ? `\n...и ещё ${plan.docs.length - 12}` : '');
    if (!(await confirmBox('Восстановить всё из копии?', `Копия от ${when(plan.created)} проверена, архив цел. Вернутся ${plan.count} работ и лаб${plan.settings ? ', настройки' : ''}${plan.prompts ? ', промпты' : ''}:\n${list || '(работ в копии нет)'}\n\nТекущие версии этих файлов заменятся. Работы, которых нет в копии, останутся на месте. Перед восстановлением приложение само сделает копию текущего состояния. Ключи API в копию не входят: останутся текущие.`, 'Восстановить всё', true))) return;
    try { const r = await api.post('/api/backups/restore', { name: b.dataset.restore }); toast(`Восстановлено файлов: ${r.files}. Копия до восстановления: ${esc(r.safety_copy)}. Перезагружаю...`, 'ok', 4000); S.P = S.L = S.D = S.B = null; setTimeout(() => location.reload(), 1500); }
    catch (er) { toast(esc(er.message), 'err'); }
  };
}


// ---------- история версий ----------
function snap(kind, id, field, value, label) {
  if (!id || value === undefined || value === null || value === '' || (Array.isArray(value) && !value.length)) return;
  api.post(`/api/history/${kind}/${id}`, { field, value, label }).catch(() => {});
}
function histPreview(v) {
  if (Array.isArray(v)) {
    if (v.length && v[0] && v[0].content !== undefined) return v.map(f => `=== ${f.name} ===\n${f.content}`).join('\n\n');
    if (v.length && v[0] && v[0].type !== undefined) return v.map((s, i) => `${i + 1}. [${s.type}] ${s.title}\n${(s.bullets || []).map(b => '   • ' + b).join('\n')}`).join('\n');
  }
  return String(v || '');
}
async function historyModal(kind, id, field, title, current, onRestore) {
  const r = await api.get(`/api/history/${kind}/${id}?field=${encodeURIComponent(field)}`);
  const items = r.items;
  const bg = document.createElement('div');
  bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(1000px,95vw);max-height:calc(var(--vh)*90);display:flex;flex-direction:column">
    <div class="row"><h2>${ic('history')} История: ${esc(title)}</h2><span class="spacer"></span><button class="btn ghost sm" data-close>${ic('x', 16)}</button></div>
    ${items.length ? `<div class="grid" style="grid-template-columns:280px 1fr;gap:14px;margin-top:14px;min-height:0;flex:1">
      <div class="grid" style="gap:6px;align-content:start;overflow:auto;max-height:calc(var(--vh)*62)">${items.map((it, k) => `<div class="hist-item ${k === 0 ? 'on' : ''}" data-hi="${k}">
        <div><b>${when(it.ts)}</b><div class="small muted">${esc(it.label || 'версия')}</div></div><span class="small muted">${fmt(words(histPreview(it.value)))} сл.</span></div>`).join('')}</div>
      <div style="display:flex;flex-direction:column;gap:10px;min-height:0"><pre class="hl" id="hist-prev" style="flex:1;max-height:calc(var(--vh)*56);margin:0"></pre>
        <div class="row"><label class="switch small"><input type="checkbox" id="hist-diff"><i></i>Показать отличия от текущей</label><span class="small muted" id="hist-stat"></span><span class="spacer"></span><button class="btn" id="hist-label">${ic('pen', 15)}Назвать</button><button class="btn primary" id="hist-restore">${ic('refresh')}Вернуть эту версию</button></div></div></div>`
      : `<p style="margin-top:14px">Сохранённых версий пока нет. Они появляются перед каждой перегенерацией, стилизацией, доработкой и при ручной правке раз в 10 минут.</p>`}</div>`;
  document.body.appendChild(bg);
  let sel = 0;
  const show = () => {
    const p = $('#hist-prev', bg); if (!p) return;
    const old = histPreview(items[sel].value), cur = histPreview(current);
    if ($('#hist-diff', bg).checked) {
      const d = diffText(old, cur);
      p.innerHTML = renderDiffInline(d.ops);
      $('#hist-stat', bg).innerHTML = diffBadges(d);
    } else { p.textContent = old; $('#hist-stat', bg).textContent = ''; }
    $$('.hist-item', bg).forEach((x, k) => x.classList.toggle('on', k === sel));
  };
  if (items.length) show();
  bg.addEventListener('click', async e => {
    if (e.target === bg || e.target.closest('[data-close]')) { bg.remove(); return; }
    const hi = e.target.closest('[data-hi]'); if (hi) { sel = +hi.dataset.hi; show(); return; }
    if (e.target.id === 'hist-diff') { show(); return; }
    if (e.target.closest('#hist-label')) {
      const name = prompt('Название версии', items[sel].label || ''); if (name === null) return;
      await api.post(`/api/history/${kind}/${id}/label`, { field, i: items[sel].i, label: name });
      items[sel].label = name; $$('.hist-item', bg)[sel].querySelector('.small').textContent = name || 'версия'; return;
    }
    if (e.target.closest('#hist-restore')) {
      snap(kind, id, field, current, 'до отката');
      await onRestore(JSON.parse(JSON.stringify(items[sel].value)));
      bg.remove(); toast('Версия восстановлена', 'ok', 2500);
    }
  });
}

// ---------- импорт из Word ----------
function bindImport() {
  const b = $('#imp-btn'), inp = $('#imp-file'); if (!b || !inp) return;
  b.onclick = () => inp.click();
  inp.onchange = async () => {
    const f = inp.files[0]; inp.value = ''; if (!f) return;
    const t = toast('Разбираю ' + esc(f.name) + '...', '', 60000);
    try {
      const r = await api.upload('/api/import_docx', f);
      t.remove(); toast(`Импортировано разделов: ${r.sections}, слов: ${fmt(r.words)}. Проверь план и тему.`, 'ok', 6000);
      location.hash = `#/p/${r.id}/plan`;
    } catch (e) { t.remove(); toast(esc(e.message), 'err', 8000); }
  };
}
