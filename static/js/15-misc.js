'use strict';
// Учебный писатель: 15-misc. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- обновление ----------
async function renderUpdate() {
  const el = $('#update-card'); if (!el) return;
  const v = await api.get('/api/version');
  el.innerHTML = `<div class="card"><div class="row"><div style="flex:1"><h2>⬆️ Обновление</h2><p class="small muted" style="margin:2px 0 0">Версия ${esc(v.version)}. Пришлю новую версию, выбери архив здесь: код заменится, а работы, настройки и промпты останутся. Перед обновлением делается резервная копия.</p></div>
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

// ---------- поиск Ctrl+K ----------
function searchModal() {
  if ($('#search-modal')) return;
  const bg = document.createElement('div');
  bg.className = 'modal-bg'; bg.id = 'search-modal'; bg.style.alignItems = 'start'; bg.style.paddingTop = 'calc(var(--vh)*12)';
  bg.innerHTML = `<div class="modal" style="width:min(680px,94vw);padding:14px">
    <div class="row">${ic('search')}<input class="in" id="sq" placeholder="Работа, лаба, раздел или слово из текста" style="border:0;box-shadow:none;font-size:16px" autocomplete="off">
      <label class="switch small" style="white-space:nowrap" data-btip="Поиск по смыслу: «где я использовал сортировку» найдёт и пузырёк, и quicksort, и sort() в коде. Один короткий запрос к Claude."><input type="checkbox" id="sq-smart" ${S.smartSearch ? 'checked' : ''}><i></i>По смыслу</label><span class="badge">Esc</span></div>
    <div id="sq-terms" class="small muted" style="margin-top:4px"></div>
    <div id="sr" style="margin-top:8px;max-height:calc(var(--vh)*56);overflow:auto"></div></div>`;
  document.body.appendChild(bg);
  const inp = $('#sq', bg), res = $('#sr', bg);
  let items = [], sel = 0;
  const KIND = { work: ['📘', 'работа'], section: ['📄', 'раздел'], lab: ['🧪', 'лаба'], deck: ['🖥', 'презентация'] };
  const draw = () => {
    res.innerHTML = items.length ? items.map((it, i) => `<div class="hist-item ${i === sel ? 'on' : ''}" data-si="${i}" style="margin-bottom:4px;grid-template-columns:28px 1fr auto">
      <span>${KIND[it.kind][0]}</span><div><b>${esc(it.title)}</b><div class="small muted">${esc(it.sub || '')}${it.snip ? ' · ' + esc(it.snip) : ''}</div></div><span class="small muted">${KIND[it.kind][1]}</span></div>`).join('')
      : `<div class="small muted" style="padding:10px">${inp.value.trim().length < 2 ? 'Начни вводить...' : 'Ничего не найдено'}</div>`;
  };
  const go = it => {
    bg.remove();
    if (it.section) S.pendingCur = it.section;
    if (location.hash === it.href) route(); else location.hash = it.href;
  };
  const smart = () => $('#sq-smart', bg).checked;
  const find = async () => {
    const q = inp.value.trim();
    if (smart() && q.length >= 3) {
      res.innerHTML = '<div class="small muted" style="padding:10px"><span class="spin"></span> Ищу по смыслу...</div>';
      const r = await api.get('/api/search_smart?q=' + encodeURIComponent(q)).catch(() => ({ items: [], terms: [] }));
      items = r.items; $('#sq-terms', bg).textContent = r.terms.length ? 'Искал также: ' + r.terms.slice(0, 12).join(', ') : '';
    } else { items = await api.get('/api/search?q=' + encodeURIComponent(q)); $('#sq-terms', bg).textContent = ''; }
    sel = 0; draw();
  };
  const fast = debounce(find, 200), slow = debounce(find, 700);
  inp.oninput = () => (smart() ? slow : fast)();
  $('#sq-smart', bg).onchange = e => { S.smartSearch = e.target.checked; find(); inp.focus(); };
  inp.onkeydown = e => {
    if (e.key === 'ArrowDown') { sel = Math.min(items.length - 1, sel + 1); draw(); e.preventDefault(); }
    if (e.key === 'ArrowUp') { sel = Math.max(0, sel - 1); draw(); e.preventDefault(); }
    if (e.key === 'Enter' && items[sel]) go(items[sel]);
    if (e.key === 'Escape') bg.remove();
  };
  bg.addEventListener('click', e => { const r = e.target.closest('[data-si]'); if (r) return go(items[+r.dataset.si]); if (e.target === bg) bg.remove(); });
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
    el.innerHTML = `<div class="card"><div class="card-h"><div><h2>🧠 Мышечная память</h2><p>Правила, которые приложение помнит всегда: замечания преподавателей, твои привычки, требования конкретных преподов. Они добавляются к каждому запросу нужного вида и важнее общих правил стиля.</p></div>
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
    <div id="mr-list" style="margin-top:10px"><span class="spin" style="border-color:#ccd;border-top-color:var(--accent)"></span> Формулирую правила...</div>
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
function lookCard() {
  const d = document.documentElement.dataset;
  return `<div class="card" id="look-card"><div class="card-h"><div><h2>🎨 Внешний вид</h2><p>Тема и эффект жидкого стекла в стиле Apple. Если на слабом ноутбуке интерфейс начнёт подтормаживать, выключи стекло.</p></div></div>
    <div class="row wrap" style="gap:18px">
      <div class="seg" style="width:260px"><label><input type="radio" name="lk-theme" value="light" ${d.theme !== 'dark' ? 'checked' : ''}>Светлая</label><label><input type="radio" name="lk-theme" value="dark" ${d.theme === 'dark' ? 'checked' : ''}>Тёмная</label></div>
      <label class="switch"><input type="checkbox" id="lk-glass" ${d.glass ? 'checked' : ''}><i></i>Liquid Glass</label></div>
    <div class="row wrap" style="gap:18px;margin-top:14px"><span class="small muted" style="width:120px">Размер интерфейса</span>
      <div class="seg zoom-seg">${ZOOMS.map(z => `<label><input type="radio" name="lk-zoom" value="${z}" ${Math.abs((parseFloat(d.zoom) || 1) - z) < .01 ? 'checked' : ''}>${Math.round(z * 100)}%</label>`).join('')}</div>
      <label class="switch"><input type="checkbox" id="lk-compact" ${d.compact ? 'checked' : ''}><i></i>Компактный режим</label></div></div>`;
}
function bindLook() {
  const c = $('#look-card'); if (!c) return;
  const d = document.documentElement.dataset;
  const set = (k, v) => { if (v) d[k] = v; else delete d[k]; try { localStorage.setItem(k, k === 'theme' ? (v || 'light') : (v ? '1' : '0')); } catch {} };
  c.onchange = e => {
    if (e.target.name === 'lk-theme') { set('theme', e.target.value === 'dark' ? 'dark' : ''); applyThemeIcon(); }
    if (e.target.id === 'lk-glass') set('glass', e.target.checked ? '1' : '');
    if (e.target.name === 'lk-zoom') applyZoom(parseFloat(e.target.value));
    if (e.target.id === 'lk-compact') set('compact', e.target.checked ? '1' : '');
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
  el.innerHTML = `<div class="card"><div class="card-h"><div><h2>🔔 Уведомления</h2><p>Когда работа, лаба, пакет «Лабы extra», схемы или очередь на ночь закончены, а ты в другом окне, Windows покажет уведомление в углу экрана.</p></div>
    <button class="btn" id="nt-test">${ic('bell', 15)}Проверить</button></div>
    <div class="row wrap" style="gap:18px"><label class="switch"><input type="checkbox" id="nt-on" ${n.on !== false ? 'checked' : ''}><i></i>Уведомлять об окончании</label>
      <label class="switch"><input type="checkbox" id="nt-sound" ${n.sound !== false ? 'checked' : ''}><i></i>Звук</label></div></div>`;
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
function lookState() { const d = document.documentElement.dataset; return { theme: d.theme || 'light', glass: !!d.glass, zoom: parseFloat(d.zoom) || 1, compact: !!d.compact }; }
function applyLook(l) {
  if (!l) return;
  const d = document.documentElement.dataset;
  const set = (k, v) => { if (v) d[k] = v; else delete d[k]; };
  set('theme', l.theme === 'dark' ? 'dark' : ''); set('glass', l.glass ? '1' : ''); set('compact', l.compact ? '1' : '');
  try { localStorage.setItem('theme', l.theme || 'light'); localStorage.setItem('glass', l.glass ? '1' : '0'); localStorage.setItem('compact', l.compact ? '1' : '0'); } catch {}
  applyZoom(l.zoom || 1); applyThemeIcon();
}
function renderTransfer() {
  const el = $('#transfer-card'); if (!el) return;
  el.innerHTML = `<div class="card"><div class="card-h"><div><h2>📦 Перенос настроек</h2><p>Всё, что ты настроил, одним файлом: профиль, модели, оформление, стоп-слова, стиль, память, промпты и внешний вид. Удобно для нового компьютера или чтобы поделиться настройками.</p></div></div>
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
