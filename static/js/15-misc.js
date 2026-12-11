'use strict';
// Учебный писатель: 15-misc. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- обновление ----------
async function renderUpdate() {
  const el = $('#update-card'); if (!el) return;
  const v = await api.get('/api/version');
  el.innerHTML = `<div class="card"><div class="row"><div style="flex:1"><h2>${ic('upload')} Обновление</h2><p class="small muted" style="margin:2px 0 0">Версия ${esc(v.version)}. Пришлю новую версию, выбери архив здесь: код заменится, а работы, настройки и промпты останутся. Перед обновлением делается резервная копия.</p></div>
    <button class="btn primary" id="up-btn">${ic('upload')}Обновить из архива</button><input type="file" id="up-file" accept=".zip" hidden></div><div id="up-res"></div></div>`;
  $('#up-btn').onclick = () => $('#up-file').click();
  $('#up-file').onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    const b = $('#up-btn'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Обновляю...';
    try {
      const r = await api.upload('/api/update', f);
      $('#up-res').innerHTML = `<div class="note" style="margin-top:12px;background:var(--ok-soft);color:var(--ok)">Обновлено до версии ${esc(r.version)}, файлов: ${r.files}. ${esc(r.pip)} ${r.warning ? `<span style="color:var(--warn)">${esc(r.warning)}</span> ` : ''}<b>Закрой и снова открой приложение</b>, чтобы изменения заработали.</div>`;
    } catch (er) { toast(esc(er.message), 'err', 7000); }
    finally { b.disabled = false; b.innerHTML = ic('upload') + 'Обновить из архива'; e.target.value = ''; }
  };
}

// ---------- командная палитра Ctrl+K: разделы, действия, настройки, темы и поиск по работам ----------
const SET_CATS = [
  ['general', 'sliders', 'Основные', 'имя обращение стартовая страница подсказки уведомления звук папка'],
  ['look', 'palette', 'Внешний вид', 'тема цвет тёмная светлая стекло liquid glass размер масштаб компактный анимации'],
  ['study', 'grad', 'Учёба и оформление', 'требования вуза гост шрифт кегль интервал отступ поля маркеры умолчания тип работы объём уровень'],
  ['text', 'type', 'Текст и стиль', 'стоп-слова штампы замены редактура перевод материалы'],
  ['ai', 'sparkles', 'Claude и AI', 'ключ api anthropic octavapi шлюз модель opus автоподбор уникальность text.ru'],
  ['spend', 'wallet', 'Расход и лимиты', 'деньги бюджет лимит цены курс доллара рубли токены посредник'],
  ['code', 'code', 'Код и запуск', 'python c# dotnet visual studio листинги защитный режим запуск'],
  ['app', 'database', 'Данные и обновления', 'резервные копии перенос экспорт импорт обновление версия'],
  ['adv', 'gear', 'Дополнительно', 'прокси сеть base url схемы рисунки лимиты повторы'],
];
function paletteCommands() {
  const C = [];
  const go = h => () => { if (location.hash === h) route(); else location.hash = h; };
  NAV.forEach(([key, href, icon, label]) => C.push({ id: 'nav:' + key, sec: 'Разделы', icon, title: label, sub: 'Открыть раздел', run: go(href) }));
  Object.entries(HUBS).forEach(([hub, tabs]) => { if (tabs.length < 2) return; const nav = NAV.find(n => n[0] === hub);
    tabs.forEach(([t, n]) => C.push({ id: 'tab:' + t, sec: 'Разделы', icon: nav ? nav[2] : 'arrow', title: n, sub: nav ? nav[3] : '', run: go(t) })); });
  C.push({ id: 'act:new', sec: 'Действия', icon: 'plus', title: 'Новая работа', sub: 'Курсовая, реферат, статья', keys: 'создать курсовую', run: go('#/new') });
  C.push({ id: 'act:lab', sec: 'Действия', icon: 'flask', title: 'Новая лабораторная', keys: 'создать лабу', run: async () => { const l = await api.post('/api/labs', {}); location.hash = `#/lab/${l.id}/task`; } });
  C.push({ id: 'act:deck', sec: 'Действия', icon: 'slides', title: 'Новая презентация', keys: 'создать слайды', run: async () => { const x = await api.post('/api/decks', {}); location.hash = `#/deck/${x.id}`; } });
  C.push({ id: 'act:rewrite', sec: 'Действия', icon: 'wand', title: 'Переписать или перевести текст', run: go('#/rewrite') });
  [['research', 'search', 'Поиск публикаций', 'статьи источники doi semantic scholar openalex киберленинка'], ['library', 'library', 'Библиотека материалов', 'лекции pdf методички вопрос по материалам'],
   ['study', 'bulb', 'Карточки и тесты', 'anki повторение экзамен план объяснить тему'], ['exam', 'grad', 'Тренажёр экзамена', 'пробный экзамен вопрос ответ'],
   ['diagram', 'layers', 'Схемы из текста (Mermaid)', 'uml er блок-схема последовательность гант'], ['charts', 'activity', 'Графики по данным', 'график таблица csv'],
   ['subjects', 'folder', 'Предметы', 'дисциплины']].forEach(([id, icon, title, keys]) => C.push({ id: 'tk:' + id, sec: 'Учебные инструменты', icon, title, keys, run: go('#/toolkit/' + id) }));
  C.push({ id: 'act:quality', sec: 'Действия', icon: 'shield', title: 'Проверить работу перед сдачей', keys: 'качество антиплагиат', run: go('#/quality') });
  C.push({ id: 'act:export', sec: 'Действия', icon: 'folder', title: 'Открыть папку с готовыми работами', run: () => api.post('/api/open', {}) });
  SET_CATS.forEach(([id, icon, name, keys]) => C.push({ id: 'set:' + id, sec: 'Настройки', icon, title: name, sub: 'Настройки', keys, run: () => { S.setTab = id; go('#/settings')(); } }));
  C.push({ id: 'look:scheme', sec: 'Оформление', icon: 'moon', title: 'Переключить светлую и тёмную тему', keys: 'ночь день', run: () => toggleScheme() });
  C.push({ id: 'look:glass', sec: 'Оформление', icon: 'layers', title: 'Liquid Glass: включить или выключить', keys: 'стекло прозрачность', run: () => { setLookFlag('glass', document.documentElement.dataset.glass ? '' : '1'); toast(document.documentElement.dataset.glass ? 'Liquid Glass включён' : 'Обычные поверхности', 'ok', 1600); } });
  C.push({ id: 'look:side', sec: 'Оформление', icon: 'panelClose', title: 'Свернуть или развернуть боковую панель', keys: 'меню', run: () => toggleSide() });
  THEMES.forEach(t => C.push({ id: 'theme:' + t.id, sec: 'Оформление', icon: 'palette', title: 'Тема ' + t.name, sub: t.desc, keys: t.scheme === 'dark' ? 'тёмная' : 'светлая', run: () => setTheme(t.id) }));
  return C;
}
const normq = s => String(s || '').toLowerCase().replace(/ё/g, 'е');
function searchModal() {
  if ($('#search-modal')) return;
  const bg = document.createElement('div');
  bg.className = 'modal-bg'; bg.id = 'search-modal'; bg.style.alignItems = 'start'; bg.style.paddingTop = 'calc(var(--vh)*11)';
  bg.innerHTML = `<div class="modal cmdk" role="dialog" aria-label="Поиск и команды">
    <div class="cmdk-top">${ic('search')}<input id="sq" placeholder="Раздел, действие, настройка или слово из работы" autocomplete="off" spellcheck="false">
      <label class="switch small" style="white-space:nowrap;gap:8px" data-btip="Поиск по смыслу: «где я использовал сортировку» найдёт и пузырёк, и quicksort, и sort() в коде. Один короткий запрос к Claude."><input type="checkbox" id="sq-smart" ${S.smartSearch ? 'checked' : ''}><i></i>По смыслу</label></div>
    <div id="sq-terms" class="small muted" style="padding:0 16px"></div>
    <div class="cmdk-list" id="sr"></div>
    <div class="cmdk-foot"><span><kbd>↑</kbd><kbd>↓</kbd> выбор</span><span><kbd>Enter</kbd> открыть</span><span><kbd>Esc</kbd> закрыть</span></div></div>`;
  document.body.appendChild(bg);
  const inp = $('#sq', bg), res = $('#sr', bg), CMDS = paletteCommands();
  let recent = []; try { recent = JSON.parse(localStorage.getItem('cmd_recent') || '[]'); } catch {}
  let items = [], docs = [], sel = 0;
  const KIND = { work: ['book', 'работа'], section: ['file', 'раздел'], lab: ['flask', 'лаба'], deck: ['slides', 'презентация'] };
  const match = q => {
    const ws = normq(q).split(/\s+/).filter(Boolean);
    return CMDS.map(c => { const hay = normq(`${c.title} ${c.sub || ''} ${c.keys || ''} ${c.sec}`), t = normq(c.title);
      if (!ws.every(w => hay.includes(w))) return null;
      return { c, score: (t.startsWith(ws[0]) ? 3 : 0) + (t.includes(ws[0]) ? 1 : 0) - c.title.length / 200 }; })
      .filter(Boolean).sort((a, b) => b.score - a.score).slice(0, 9).map(x => x.c);
  };
  const draw = () => {
    const q = inp.value.trim();
    let cmds;
    if (!q) {
      const rec = recent.map(id => CMDS.find(c => c.id === id)).filter(Boolean).map(c => ({ ...c, sec: 'Недавние' }));
      const base = ['act:new', 'act:lab', 'act:deck', 'nav:#/works', 'act:quality', 'look:scheme', 'set:look'].filter(id => !recent.includes(id)).map(id => ({ ...CMDS.find(c => c.id === id), sec: 'Быстрые действия' }));
      cmds = [...rec, ...base];
    } else cmds = match(q);
    items = [...cmds.map(c => ({ type: 'cmd', c })), ...docs.map(d => ({ type: 'doc', d }))];
    if (sel >= items.length) sel = Math.max(0, items.length - 1);
    let sec = '', html = '';
    items.forEach((it, i) => {
      const s2 = it.type === 'cmd' ? it.c.sec : 'Работы и разделы';
      if (s2 !== sec) { html += `<div class="cmd-sec">${esc(s2)}</div>`; sec = s2; }
      if (it.type === 'cmd') html += `<div class="cmd-item ${i === sel ? 'on' : ''}" data-si="${i}"><span class="ci">${ic(it.c.icon, 15)}</span><div class="ct"><b>${esc(it.c.title)}</b>${it.c.sub ? `<span>${esc(it.c.sub)}</span>` : ''}</div></div>`;
      else { const k = KIND[it.d.kind] || ['file', '']; html += `<div class="cmd-item ${i === sel ? 'on' : ''}" data-si="${i}"><span class="ci">${ic(k[0], 15)}</span><div class="ct"><b>${esc(it.d.title)}</b><span>${esc(it.d.sub || '')}${it.d.snip ? ' · ' + esc(it.d.snip) : ''}</span></div><span class="kind">${k[1]}</span></div>`; }
    });
    res.innerHTML = html || `<div class="sr-empty">${q.length < 2 ? 'Начни вводить...' : 'Ничего не найдено. Попробуй «По смыслу».'}</div>`;
    const on = $('.cmd-item.on', res); if (on) on.scrollIntoView({ block: 'nearest' });
  };
  const close = () => bg.remove();
  const go = it => {
    close();
    if (it.type === 'cmd') {
      recent = [it.c.id, ...recent.filter(x => x !== it.c.id)].slice(0, 5);
      try { localStorage.setItem('cmd_recent', JSON.stringify(recent)); } catch {}
      Promise.resolve(it.c.run()).catch(er => toast(esc(er.message), 'err'));
      return;
    }
    if (it.d.section) S.pendingCur = it.d.section;
    if (location.hash === it.d.href) route(); else location.hash = it.d.href;
  };
  const smart = () => $('#sq-smart', bg).checked;
  const find = async () => {
    const q = inp.value.trim();
    if (q.length < 2) { docs = []; $('#sq-terms', bg).textContent = ''; draw(); return; }
    if (smart() && q.length >= 3) {
      $('#sq-terms', bg).innerHTML = '<span class="spin dark"></span> Ищу по смыслу...';
      const r = await api.get('/api/search_smart?q=' + encodeURIComponent(q)).catch(() => ({ items: [], terms: [] }));
      docs = r.items; $('#sq-terms', bg).textContent = r.terms.length ? 'Искал также: ' + r.terms.slice(0, 12).join(', ') : '';
    } else { docs = await api.get('/api/search?q=' + encodeURIComponent(q)).catch(() => []); $('#sq-terms', bg).textContent = ''; }
    draw();
  };
  const fast = debounce(find, 180), slow = debounce(find, 700);
  inp.oninput = () => { sel = 0; draw(); (smart() ? slow : fast)(); };
  $('#sq-smart', bg).onchange = e => { S.smartSearch = e.target.checked; find(); inp.focus(); };
  inp.onkeydown = e => {
    if (e.key === 'ArrowDown') { sel = Math.min(items.length - 1, sel + 1); draw(); e.preventDefault(); }
    if (e.key === 'ArrowUp') { sel = Math.max(0, sel - 1); draw(); e.preventDefault(); }
    if (e.key === 'Enter' && items[sel]) { e.preventDefault(); go(items[sel]); }
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(); }
  };
  bg.addEventListener('click', e => { const r = e.target.closest('[data-si]'); if (r) return go(items[+r.dataset.si]); if (e.target === bg) close(); });
  res.addEventListener('mousemove', e => { const r = e.target.closest('[data-si]'); if (r && +r.dataset.si !== sel) { sel = +r.dataset.si; $$('.cmd-item', res).forEach((x, i) => x.classList.toggle('on', i === sel)); } });
  draw(); inp.focus();
}
document.addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'л' || e.code === 'KeyK')) { e.preventDefault(); searchModal(); } });


// ---------- мышечная память ----------
const MEM_SCOPES = [['all', 'Везде'], ['works', 'Курсовые и статьи'], ['labs', 'Лабы и отчёты'], ['code', 'Код']];
async function saveMemory(list) { return (await api.put('/api/settings', { memory: list })).memory; }
async function renderMemory() {
  const el = $('#memory-card'); if (!el) return;
  let mem = (await api.get('/api/settings')).memory || [];
  const draw = () => {
    const on = mem.filter(m => m.on !== false).length;
    el.innerHTML = `<div class="card"><div class="card-h"><div><h2>${ic('bulb')} Мышечная память</h2><p>Что приложение помнит всегда: замечания преподавателей и твои привычки. Добавляется к нужным запросам.</p></div>
        <span class="badge ${on ? 'ok' : ''}">активно ${on} из ${mem.length}</span></div>
      <div class="row" style="gap:8px;align-items:stretch"><input class="in" id="mem-new" placeholder="Например: во введении всегда указывай объект и предмет исследования" style="flex:1">
        <select class="in" id="mem-scope" style="width:auto">${MEM_SCOPES.map(([v, t]) => `<option value="${v}">${t}</option>`).join('')}</select>
        <button class="btn primary" id="mem-add">${ic('plus')}Запомнить</button></div>
      <div class="grid" style="gap:6px;margin-top:12px;max-height:420px;overflow:auto">${mem.map((m, i) => `<div class="row" style="padding:8px 10px;border:1px solid var(--line);border-radius:10px;gap:8px;${m.on === false ? 'opacity:.5' : ''}">
          <label class="switch small" title="Включено"><input type="checkbox" data-mem-on="${i}" ${m.on !== false ? 'checked' : ''}><i></i></label>
          <input class="in" data-mem-text="${i}" value="${esc(m.text)}" style="flex:1;border-color:transparent;background:transparent">
          <select class="in" data-mem-scope="${i}" style="width:auto">${MEM_SCOPES.map(([v, t]) => `<option value="${v}" ${m.scope === v ? 'selected' : ''}>${t}</option>`).join('')}</select>
          <input class="in" data-mem-only="${i}" value="${esc(m.only || '')}" placeholder="для всех" title="Только для дисциплины или языка, например C# или «Базы данных»" style="width:120px">
          <span class="small muted" title="${esc(m.source || '')}">${esc(m.added || '')}</span>
          <button class="btn sm ghost danger" data-mem-del="${i}">${ic('trash', 13)}</button></div>`).join('')
        || '<div class="small muted">Пока пусто. Добавь правило здесь или нажми «🧠 Запомнить на будущее» в карточке замечаний преподавателя.</div>'}</div>
      ${mem.length > 30 ? '<p class="small" style="color:var(--warn);margin-top:8px">Правил много: каждое добавляет токены к запросу. Выключи устаревшие.</p>' : ''}</div>`;
    const add = async () => {
      const t = $('#mem-new').value.trim(); if (!t) return;
      mem = await saveMemory([{ text: t, scope: $('#mem-scope').value, on: true, source: 'вручную' }, ...mem]); draw(); toast('Запомнил', 'ok', 1500);
    };
    $('#mem-add').onclick = add;
    $('#mem-new').onkeydown = e => { if (e.key === 'Enter') add(); };
  };
  const persist = debounce(async () => { mem = await saveMemory(mem); }, 600);
  el.oninput = e => {
    const t = e.target.closest('[data-mem-text]'); if (t) { mem[+t.dataset.memText].text = t.value; persist(); }
    const o = e.target.closest('[data-mem-only]'); if (o) { mem[+o.dataset.memOnly].only = o.value; persist(); }
  };
  el.onchange = async e => {
    const o = e.target.closest('[data-mem-on]'), sc = e.target.closest('[data-mem-scope]');
    if (o) { mem[+o.dataset.memOn].on = o.checked; mem = await saveMemory(mem); draw(); }
    if (sc) { mem[+sc.dataset.memScope].scope = sc.value; mem = await saveMemory(mem); }
  };
  el.onclick = async e => { const d = e.target.closest('[data-mem-del]'); if (d) { mem.splice(+d.dataset.memDel, 1); mem = await saveMemory(mem); draw(); } };
  draw();
}
async function memoryFromRemarks(remarks, work, defScope) {
  const bg = document.createElement('div');
  bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(720px,94vw)"><h2>🧠 Запомнить на будущее</h2>
    <p class="small muted">Делаю из замечаний общие правила, чтобы эти ошибки не повторились в следующих работах. Сними галочки с лишнего и поправь формулировки.</p>
    <div id="mr-list" style="margin-top:10px"><span class="spin dark"></span> Формулирую правила...</div>
    <div class="row" style="justify-content:flex-end;margin-top:14px"><button class="btn" data-close>Отмена</button><button class="btn primary" id="mr-save" disabled>${ic('check')}Запомнить выбранное</button></div></div>`;
  document.body.appendChild(bg);
  bg.addEventListener('click', e => { if (e.target === bg || e.target.closest('[data-close]')) bg.remove(); });
  let rules = [];
  try {
    const raw = await streamPost('/api/stream/memory_rules', { remarks, work }, () => {});
    rules = (await api.post('/api/memory/parse', { raw, default: defScope })).rules;
    if (!rules.length) throw new Error('Из этих замечаний не получилось общих правил: похоже, они касаются только этой работы.');
  } catch (er) { $('#mr-list', bg).innerHTML = `<div class="note">${esc(er.message)}</div>`; return; }
  $('#mr-list', bg).innerHTML = `<div class="grid" style="gap:8px">${rules.map((r, i) => `<label class="pick" style="align-items:center;gap:8px"><input type="checkbox" data-mr="${i}" checked>
    <input class="in" data-mr-t="${i}" value="${esc(r.text)}" style="flex:1"><select class="in" data-mr-s="${i}" style="width:auto">${MEM_SCOPES.map(([v, t]) => `<option value="${v}" ${r.scope === v ? 'selected' : ''}>${t}</option>`).join('')}</select></label>`).join('')}</div>`;
  const sb = $('#mr-save', bg); sb.disabled = false;
  sb.onclick = async () => {
    const pick = rules.map((r, i) => ({ text: $(`[data-mr-t="${i}"]`, bg).value.trim(), scope: $(`[data-mr-s="${i}"]`, bg).value, on: true, source: work }))
      .filter((r, i) => $(`[data-mr="${i}"]`, bg).checked && r.text);
    const cur = (await api.get('/api/settings')).memory || [];
    const have = new Set(cur.map(m => m.text.toLowerCase()));
    await saveMemory([...pick.filter(r => !have.has(r.text.toLowerCase())), ...cur]);
    bg.remove(); toast(`Запомнил правил: ${pick.length}. Они уже действуют для новых разделов и лаб.`, 'ok', 4500); refreshFoot();
  };
}


// ---------- внешний вид ----------
const thPreview = t => `<div class="th-prev tp-${t.scheme}" data-tp="${t.id}" aria-hidden="true"><div class="tp-side"><i></i><i class="on"></i><i></i><i></i></div>
  <div class="tp-main"><div class="tp-card"><i></i><i></i><i></i></div><div class="tp-btn"></div></div>
  <div class="tp-sw"><b style="background:var(--bg)"></b><b style="background:var(--card)"></b><b style="background:var(--accent)"></b></div></div>`;
// строка настройки: подпись и короткое пояснение слева, элемент справа
const srow = (title, hint, ctl, attrs = '') => `<div class="srow" ${attrs}><div class="sl"><b>${title}</b>${hint ? `<span>${hint}</span>` : ''}</div><div class="sc">${ctl}</div></div>`;
const sw = (id, on, extra = '') => `<label class="switch"><input type="checkbox" id="${id}" ${on ? 'checked' : ''} ${extra}><i></i></label>`;
function lookCard() {
  const d = document.documentElement.dataset, cur = curTheme().id;
  const group = sc => THEMES.filter(t => sc === 'premium' ? t.premium : (!t.premium && t.scheme === sc)).map(t => `<button class="th-card ${t.id === cur ? 'on' : ''}" data-theme-pick="${t.id}" role="radio" aria-checked="${t.id === cur}">
      ${thPreview(t)}<div class="tn">${t.name}${ic('check')}</div><div class="td">${t.desc}</div></button>`).join('');
  return `<div id="look-card">
    <div class="card" data-sk="тема оформление цвет палитра светлая тёмная тёмный темная ночная изумруд зелёная янтарь оранжевая midnight emerald amber рубин лазурит аметист обсидиан жемчуг ruby lapis amethyst obsidian pearl премиальная">
      <div class="card-h"><div><h2>Тема</h2><p>Применяется сразу и сохраняется. Кнопка с луной внизу панели переключает светлую и тёмную пару.</p></div></div>
      <div class="small muted" style="margin:0 0 8px">Светлые</div><div class="th-grid" role="radiogroup" aria-label="Светлые темы">${group('light')}</div>
      <div class="small muted" style="margin:16px 0 8px">Тёмные</div><div class="th-grid" role="radiogroup" aria-label="Тёмные темы">${group('dark')}</div>
      <div class="th-group-h"><span>Премиальная коллекция</span><em>Самостоятельные палитры, лучше всего раскрываются с Liquid Glass</em></div>
      <div class="th-grid th-premium" role="radiogroup" aria-label="Премиальные темы">${group('premium')}</div>
    </div>
    <div class="card" data-sk="стекло liquid glass прозрачность размытие эффекты блики производительность тормозит">
      <div class="card-h"><div><h2>Поверхности</h2><p>Liquid Glass подходит к любой теме. Если окно начнёт подтормаживать, включи облегчённый режим.</p></div></div>
      <div class="fx-grid">
        <label class="fx-card"><input type="radio" name="lk-surf" value="solid" ${d.glass ? '' : 'checked'}><div class="fx-prev"><i></i></div><div><b>Обычные</b><span>Плотные панели, максимум чёткости</span></div></label>
        <label class="fx-card"><input type="radio" name="lk-surf" value="glass" ${d.glass ? 'checked' : ''}><div class="fx-prev glass"><i></i></div><div><b>Liquid Glass</b><span>Полупрозрачные слои и мягкие блики</span></div></label>
      </div>
      <input type="checkbox" id="lk-glass" ${d.glass ? 'checked' : ''} hidden>
      <div style="margin-top:6px">
        ${srow('Облегчённое стекло', 'Без размытия под панелями: быстрее на слабых ноутбуках', sw('lk-fx', d.fx === 'low'), 'data-sk="производительность тормозит размытие blur слабый ноутбук"')}
        ${srow('Плавный фон', 'Цветные пятна под стеклом медленно двигаются', sw('lk-bgmove', d.bgmove === '1'), 'data-sk="анимация фон движение"')}
        ${srow('Фоновое свечение', 'Мягкие пятна цвета темы по углам окна, без стекла тоже', sw('lk-ambient', d.ambient !== '0'), 'data-sk="свечение фон пятна ambient"')}
      </div>
    </div>
    <div class="card" data-sk="интерфейс размер масштаб zoom шрифт крупнее мельче компактный анимации панель меню">
      <div class="card-h"><div><h2>Интерфейс</h2></div></div>
      ${srow('Размер интерфейса', 'Ctrl и плюс или минус, Ctrl и 0 вернёт 100%', `<div class="seg zoom-seg">${ZOOMS.map(z => `<label><input type="radio" name="lk-zoom" value="${z}" ${Math.abs((parseFloat(d.zoom) || 1) - z) < .01 ? 'checked' : ''}>${Math.round(z * 100)}%</label>`).join('')}</div>`, 'data-sk="масштаб шрифт крупнее мельче zoom"')}
      ${srow('Компактный режим', 'Меньше отступов, больше помещается на экран', sw('lk-compact', !!d.compact), 'data-sk="плотность отступы"')}
      ${srow('Анимации', 'Плавные переходы и появление окон', sw('lk-motion', d.motion !== 'off'), 'data-sk="движение переходы"')}
      ${srow('Свернуть боковую панель', 'Только значки, подписи при наведении', sw('lk-side', d.side === 'mini'), 'data-sk="меню панель сайдбар значки"')}
    </div></div>`;
}
function bindLook() {
  const c = $('#look-card'); if (!c) return;
  c.onclick = e => { const b = e.target.closest('[data-theme-pick]'); if (b) setTheme(b.dataset.themePick); };
  c.onchange = e => {
    const t = e.target;
    if (t.name === 'lk-surf') { setLookFlag('glass', t.value === 'glass' ? '1' : ''); $('#lk-glass').checked = t.value === 'glass'; }
    if (t.id === 'lk-fx') setLookFlag('fx', t.checked ? 'low' : '');
    if (t.id === 'lk-bgmove') setLookFlag('bgmove', t.checked ? '1' : '');
    if (t.id === 'lk-ambient') { const d = document.documentElement.dataset; if (t.checked) delete d.ambient; else d.ambient = '0'; try { localStorage.setItem('ambient', t.checked ? '1' : '0'); } catch {} }
    if (t.name === 'lk-zoom') applyZoom(parseFloat(t.value));
    if (t.id === 'lk-compact') setLookFlag('compact', t.checked ? '1' : '');
    if (t.id === 'lk-motion') { const d = document.documentElement.dataset; if (t.checked) delete d.motion; else d.motion = 'off'; try { localStorage.setItem('motion', t.checked ? 'on' : 'off'); } catch {} }
    if (t.id === 'lk-side') { const d = document.documentElement.dataset; if (t.checked) d.side = 'mini'; else delete d.side; try { localStorage.setItem('side', d.side || ''); } catch {} applySideIcon(); }
  };
}


// ---------- размер интерфейса ----------
// от 50 до 125%: на ноутбуке с маленьким экраном интерфейс в 100% бывает слишком крупным
const ZOOMS = [0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.25];
// Ctrl и минус, Ctrl и плюс, Ctrl и 0: меньше, больше, как было
document.addEventListener('keydown', e => {
  if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
  const cur = parseFloat(document.documentElement.dataset.zoom) || 1;
  let i = ZOOMS.findIndex(z => Math.abs(z - cur) < .01); if (i < 0) i = ZOOMS.indexOf(1);
  let next = null;
  if (e.key === '-' || e.key === '_') next = ZOOMS[Math.max(0, i - 1)];
  else if (e.key === '=' || e.key === '+') next = ZOOMS[Math.min(ZOOMS.length - 1, i + 1)];
  else if (e.key === '0') next = 1;
  if (next == null) return;
  e.preventDefault(); applyZoom(next);
  $$('input[name="lk-zoom"]').forEach(x => { x.checked = Math.abs(parseFloat(x.value) - next) < .01; });
  toast(`Размер интерфейса: ${Math.round(next * 100)}%`, '', 1200);
});
function applyZoom(z) {
  const r = document.documentElement;
  if (!z || z === 1) { r.style.zoom = ''; r.style.removeProperty('--zoom'); delete r.dataset.zoom; }
  else { r.style.zoom = z; r.style.setProperty('--zoom', z); r.dataset.zoom = z; }
  try { localStorage.setItem('zoom', String(z || 1)); } catch {}
}

// ---------- уведомления ----------
let NOTIFY = { on: true, sound: true };
api.get('/api/settings').then(s => { if (s.notify) NOTIFY = s.notify; }).catch(() => {});
function chime() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    [[880, 0], [1320, .16]].forEach(([f, t]) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = 'sine'; o.frequency.value = f; o.connect(g); g.connect(ctx.destination);
      g.gain.setValueAtTime(0, ctx.currentTime + t); g.gain.linearRampToValueAtTime(.18, ctx.currentTime + t + .02);
      g.gain.exponentialRampToValueAtTime(.0001, ctx.currentTime + t + .5);
      o.start(ctx.currentTime + t); o.stop(ctx.currentTime + t + .55);
    });
    setTimeout(() => ctx.close(), 1200);
  } catch {}
}
let titleTimer = null;
function notifyDone(title, body, important = false) {
  if (!NOTIFY.on) return;
  const away = document.hidden || !document.hasFocus();
  if (!away && !important) return;  // приложение перед глазами, хватит обычной подсказки
  if (NOTIFY.sound) chime();
  if (away) {
    api.post('/api/notify', { title: '✅ ' + title, body }).catch(() => {});
    const base = 'Учебный писатель'; let on = false; clearInterval(titleTimer);
    titleTimer = setInterval(() => { document.title = (on = !on) ? '✅ ' + title : base; }, 1200);
    const stop = () => { clearInterval(titleTimer); document.title = base; window.removeEventListener('focus', stop); };
    window.addEventListener('focus', stop);
  }
}
function renderNotify(s) {
  const el = $('#notify-card'); if (!el) return;
  const n = s.notify || { on: true, sound: true };
  el.innerHTML = `<div class="card" data-sk="уведомления звук windows оповещение готово"><div class="card-h"><div><h2>${ic('bell')} Уведомления</h2><p>Когда работа, лаба, пакет лаб, схемы или очередь на ночь закончены, а ты в другом окне, Windows покажет уведомление в углу экрана.</p></div>
    <button class="btn sm" id="nt-test">${ic('bell', 14)}Проверить</button></div>
    ${srow('Уведомлять об окончании', 'Только если приложение не на переднем плане', sw('nt-on', n.on !== false))}
    ${srow('Звук', 'Короткий сигнал при готовности', sw('nt-sound', n.sound !== false))}</div>`;
  const save = async () => { NOTIFY = { on: $('#nt-on').checked, sound: $('#nt-sound').checked }; await api.put('/api/settings', { notify: NOTIFY }); };
  $('#nt-on').onchange = save; $('#nt-sound').onchange = save;
  $('#nt-test').onclick = async () => {
    if (NOTIFY.sound) chime();
    const r = await api.post('/api/notify', { title: '✅ Учебный писатель', body: 'Так будет выглядеть уведомление о готовой работе', test: true });
    toast(r.windows ? 'Уведомление отправлено. Если его не видно, проверь в Windows «Параметры», «Уведомления».' : 'Уведомления Windows работают только на Windows. Звук и мигание вкладки работают везде.', 'ok', 6000);
  };
}

// ---------- перенос настроек ----------
const TRANSFER_PARTS = [['profile', 'Профиль студента и требования вуза'], ['models', 'Подключение (Anthropic, OctavApi, шлюз) и бюджет'], ['format', 'Оформление по ГОСТ'],
  ['filter', 'Стоп-слова и правила стиля'], ['style', 'Мой стиль'], ['memory', 'Мышечная память'], ['prompts', 'Промпты'],
  ['look', 'Внешний вид'], ['notify', 'Уведомления и резервные копии'], ['key', 'API-ключ']];
function lookState() {
  const d = document.documentElement.dataset;
  return { theme: curTheme().id, glass: !!d.glass, zoom: parseFloat(d.zoom) || 1, compact: !!d.compact, fx: d.fx || '', motion: d.motion || '', bgmove: d.bgmove || '', side: d.side || '', ambient: d.ambient === '0' ? '0' : '1' };
}
function applyLook(l) {
  if (!l) return;
  setTheme(l.theme || 'pure', { anim: false });
  setLookFlag('glass', l.glass ? '1' : ''); setLookFlag('compact', l.compact ? '1' : '');
  setLookFlag('fx', l.fx === 'low' ? 'low' : ''); setLookFlag('bgmove', l.bgmove === '1' ? '1' : '');
  const d = document.documentElement.dataset;
  if (l.motion === 'off') d.motion = 'off'; else delete d.motion;
  if (l.ambient === '0') d.ambient = '0'; else delete d.ambient;
  try { localStorage.setItem('ambient', l.ambient === '0' ? '0' : '1'); } catch {}
  if (l.side === 'mini' || l.side === 'full') d.side = l.side; else delete d.side;
  try { localStorage.setItem('motion', l.motion === 'off' ? 'off' : 'on'); localStorage.setItem('side', d.side || ''); } catch {}
  applyZoom(l.zoom || 1); applySideIcon();
}
function renderTransfer() {
  const el = $('#transfer-card'); if (!el) return;
  el.innerHTML = `<div class="card"><div class="card-h"><div><h2>${ic('download')} Перенос настроек</h2><p>Все настройки одним файлом: для нового компьютера или чтобы поделиться.</p></div></div>
    <div class="grid g2" style="gap:6px 18px">${TRANSFER_PARTS.map(([id, t]) => `<label class="switch small"><input type="checkbox" data-tp="${id}" ${id === 'key' ? '' : 'checked'}><i></i>${t}${id === 'key' ? ' <span class="muted">(не советую, если файл уйдёт другому)</span>' : ''}</label>`).join('')}</div>
    <div class="row wrap" style="margin-top:14px;gap:8px"><button class="btn primary" id="tp-exp">${ic('download')}Сохранить в файл</button>
      <button class="btn" id="tp-imp">${ic('upload')}Загрузить из файла</button><input type="file" id="tp-file" accept=".json" hidden></div><div id="tp-res"></div></div>`;
  $('#tp-exp').onclick = async () => {
    const parts = $$('[data-tp]', el).filter(x => x.checked).map(x => x.dataset.tp);
    if (!parts.length) { toast('Отметь, что сохранить', 'warn'); return; }
    const r = await api.post('/api/config/export', { parts, look: lookState() });
    $('#tp-res').innerHTML = `<div class="row" style="margin-top:12px;gap:8px"><span class="badge ok">Сохранено</span><span class="small">${esc(r.filename)}</span>
      <button class="btn sm" data-openpath="${esc(r.path)}">${ic('open', 14)}Показать в папке</button><a class="btn sm" href="/api/download?name=${encodeURIComponent(r.filename)}" download>${ic('download', 14)}Скачать</a></div>`;
  };
  $('#tp-imp').onclick = () => $('#tp-file').click();
  $('#tp-file').onchange = async e => {
    const f = e.target.files[0]; e.target.value = ''; if (!f) return;
    let info; try { info = await api.upload('/api/config/inspect', f); } catch (er) { toast(esc(er.message), 'err', 6000); return; }
    const bg = document.createElement('div'); bg.className = 'modal-bg';
    bg.innerHTML = `<div class="modal" style="width:min(520px,94vw)"><h2>📦 Загрузить настройки</h2><p class="small muted">Файл от ${esc(info.exported || '?')}, версия ${esc(info.version || '?')}. Выбери, что взять. Перед загрузкой сделаю резервную копию. Память и промпты добавятся к твоим, остальное заменится.</p>
      <div class="grid" style="gap:6px;margin-top:10px">${info.parts.map(p => `<label class="switch small"><input type="checkbox" data-ip="${p.id}" checked><i></i>${esc(p.title)}</label>`).join('')}</div>
      <div class="row" style="justify-content:flex-end;margin-top:16px"><button class="btn" data-close>Отмена</button><button class="btn primary" id="ip-go">${ic('check')}Загрузить</button></div></div>`;
    document.body.appendChild(bg);
    bg.addEventListener('click', ev => { if (ev.target === bg || ev.target.closest('[data-close]')) bg.remove(); });
    $('#ip-go', bg).onclick = async () => {
      const parts = $$('[data-ip]', bg).filter(x => x.checked).map(x => x.dataset.ip);
      try {
        const r = await api.post('/api/config/import', { parts });
        applyLook(r.look); bg.remove();
        toast('Загружено: ' + r.done.join(', '), 'ok', 6000); route(); refreshFoot();
      } catch (er) { toast(esc(er.message), 'err', 6000); }
    };
  };
}
