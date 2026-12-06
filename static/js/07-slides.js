'use strict';
// Учебный писатель: 07-slides. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- презентации: общий редактор слайдов ----------
const SLIDE_TYPES = [['title', 'Титульный'], ['bullets', 'Тезисы'], ['two_columns', 'Две колонки'], ['steps', 'Этапы'],
  ['table', 'Таблица'], ['code', 'Код'], ['image', 'Картинка'], ['end', 'Финал']];
async function getThemes() { if (!S.themes) S.themes = await api.get('/api/themes'); return S.themes; }
function SX() {
  return S.ctx === 'deck'
    ? { o: S.D, save: deckSave, saveNow: deckSaveNow, body: { deck_id: S.D && S.D.id }, pptx: () => `/api/decks/${S.D.id}/pptx` }
    : { o: S.P, save: scheduleSave, saveNow, body: { project_id: S.P && S.P.id }, pptx: () => `/api/projects/${S.P.id}/pptx` };
}
const blankSlide = type => ({ type, title: '', subtitle: '', bullets: [], left_title: '', left: [], right_title: '', right: [], table: [], code: '', lang: '', image: '', notes: '' });
function slidePreview(s, th, n, total) {
  const T = th || {}, c = k => '#' + (T[k] || '000');
  const dark = s.type === 'title' || s.type === 'end';
  const li = arr => arr.slice(0, 6).map(x => `<li>${esc(x)}</li>`).join('');
  let body = '';
  if (s.type === 'two_columns') body = `<div class="sp-cols">${[[s.left_title, s.left], [s.right_title, s.right]].map(([t, a]) => `<div class="sp-col" style="background:${c('accent2')}"><b style="color:${c('accent')}">${esc(t)}</b><ul>${li(a)}</ul></div>`).join('')}</div>`;
  else if (s.type === 'steps') body = `<div class="sp-steps">${s.bullets.slice(0, 6).map((x, i) => `<div style="background:${c('accent2')}"><i style="background:${c('accent')}">${i + 1}</i>${esc(x)}</div>`).join('')}</div>`;
  else if (s.type === 'table') body = `<table class="sp-tbl">${s.table.slice(0, 6).map((r, i) => `<tr>${r.map(x => `<td style="${i === 0 ? `background:${c('accent')};color:#fff;font-weight:700` : ''}">${esc(x)}</td>`).join('')}</tr>`).join('')}</table>`;
  else if (s.type === 'code') body = `<pre class="sp-code">${esc(s.code.split('\n').slice(0, 14).join('\n'))}</pre>`;
  else if (s.type === 'image') body = `<div class="sp-img" style="border-color:${c('accent')};background:${c('accent2')}">🖼 ${esc(s.image || 'Место для изображения')}</div>${s.bullets.length ? `<ul class="sp-side">${li(s.bullets)}</ul>` : ''}`;
  else body = `<ul class="sp-ul">${li(s.bullets)}</ul>`;
  if (dark) return `<div class="sp"><div class="sp-in" style="background:${c('dark_bg')};color:${c('dark_text')}">
      <div style="position:absolute;left:0;top:0;bottom:0;width:22px;background:${c('accent')}"></div>
      <div class="sp-big" style="${s.type === 'end' ? 'text-align:center;left:60px;top:200px' : ''}">${esc(s.title || ' ')}</div>
      ${s.subtitle ? `<div class="sp-sub" style="${s.type === 'end' ? 'text-align:center;left:60px;top:300px' : ''}">${esc(s.subtitle)}</div>` : ''}</div></div>`;
  return `<div class="sp"><div class="sp-in" style="background:${c('bg')};color:${c('text')}">
    <div style="position:absolute;left:40px;top:36px;width:8px;height:48px;background:${c('accent')}"></div>
    <div class="sp-title" style="color:${c('title')}">${esc(s.title || ' ')}</div>
    <div class="sp-body">${body}</div>
    <div class="sp-num" style="color:${c('muted')}">${n} / ${total}</div></div></div>`;
}
function slideFields(s, i) {
  const ta = (k, rows, ph) => `<textarea class="ta" rows="${rows}" data-sf="${k}" data-i="${i}" placeholder="${ph}">${esc(Array.isArray(s[k]) ? s[k].join('\n') : s[k])}</textarea>`;
  let f = `<label class="f"><span>Заголовок</span><input class="in" data-sf="title" data-i="${i}" value="${esc(s.title)}"></label>`;
  if (['title', 'end'].includes(s.type)) f += `<label class="f"><span>Подзаголовок</span><input class="in" data-sf="subtitle" data-i="${i}" value="${esc(s.subtitle)}"></label>`;
  if (['bullets', 'steps', 'image'].includes(s.type)) f += `<label class="f"><span>${s.type === 'steps' ? 'Этапы' : 'Тезисы'} <em>по одному в строке</em></span>${ta('bullets', 4, 'Тезис')}</label>`;
  if (s.type === 'image') f += `<label class="f"><span>Что вставить</span><input class="in" data-sf="image" data-i="${i}" value="${esc(s.image)}" placeholder="Скриншот главного окна"></label>`;
  if (s.type === 'two_columns') f += `<div class="grid g2" style="gap:10px"><div><input class="in" data-sf="left_title" data-i="${i}" value="${esc(s.left_title)}" placeholder="Левая колонка">${ta('left', 3, 'Пункты')}</div>
      <div><input class="in" data-sf="right_title" data-i="${i}" value="${esc(s.right_title)}" placeholder="Правая колонка">${ta('right', 3, 'Пункты')}</div></div>`;
  if (s.type === 'table') f += `<label class="f"><span>Таблица <em>ячейки через |, первая строка заголовки</em></span><textarea class="ta mono" rows="4" data-sf="table" data-i="${i}">${esc(s.table.map(r => r.join(' | ')).join('\n'))}</textarea></label>`;
  if (s.type === 'code') f += `<label class="f"><span>Код</span><textarea class="ta mono" rows="6" data-sf="code" data-i="${i}" style="white-space:pre">${esc(s.code)}</textarea></label>`;
  f += `<label class="f"><span>Заметки докладчика <em>что говорить на этом слайде</em></span>${ta('notes', 3, 'Текст для выступления')}</label>`;
  return f;
}
async function slidesEditor(root) {
  const X = SX(), o = X.o, themes = await getThemes();
  if (!o.slides) o.slides = [];
  const th = () => themes.find(t => t.id === (o.slides_theme || 'academic')) || themes[0];
  root.innerHTML = `
    <div class="card"><div class="grid" style="grid-template-columns:1fr 130px;gap:14px;align-items:end">
      <label class="f"><span>Пожелания к презентации</span><input class="in" id="sl-w" value="${esc(o.slides_wishes || '')}" placeholder="Например: больше схем, меньше текста, отдельный слайд про базу данных"></label>
      <label class="f"><span>Слайдов</span><input class="in" type="number" min="4" max="30" id="sl-n" value="${o.slides_count || 10}"></label></div>
      <div style="margin-top:14px"><label class="f"><span>Тема оформления</span></label>
        <div class="row wrap" id="themes">${themes.map(t => `<button class="theme-sw ${t.id === (o.slides_theme || 'academic') ? 'on' : ''}" data-th="${t.id}">
          <span style="background:#${t.dark_bg}"></span><span style="background:#${t.bg}"></span><span style="background:#${t.accent}"></span><b>${esc(t.name)}</b></button>`).join('')}</div></div>
      <div class="row wrap" style="margin-top:16px"><button class="btn primary" id="sl-gen">${ic('sparkles')}${o.slides.length ? 'Создать заново' : 'Создать слайды'}</button>
        <button class="btn" id="sl-build" ${o.slides.length ? '' : 'disabled'}>${ic('download')}Собрать PowerPoint</button>
        <button class="btn" id="sl-hist">${ic('history')}История</button>
        <span class="small muted" id="sl-hint">${o.slides.length ? `${o.slides.length} ${plural(o.slides.length, 'слайд', 'слайда', 'слайдов')}. Правь прямо здесь, превью обновляется сразу.` : ''}</span></div>
      <div id="sl-live"></div><div id="sl-res"></div></div>
    <div id="sl-list"></div>
    <div class="row" style="margin-top:14px;justify-content:center"><select class="in" id="sl-add-type" style="width:180px">${SLIDE_TYPES.map(([k, t]) => `<option value="${k}">${t}</option>`).join('')}</select>
      <button class="btn" id="sl-add">${ic('plus')}Добавить слайд</button></div>`;
  const list = $('#sl-list', root);
  const drawList = () => {
    const T = th(), n = o.slides.length;
    list.innerHTML = o.slides.map((s, i) => `<div class="card slide-row" data-row="${i}">
      <div class="slide-prev">${slidePreview(s, T, i + 1, n)}
        <div class="row" style="gap:4px;margin-top:8px"><span class="badge">${i + 1}</span>
          <select class="in" data-stype="${i}" style="padding:5px 8px;font-size:13px">${SLIDE_TYPES.map(([k, t]) => `<option value="${k}" ${k === s.type ? 'selected' : ''}>${t}</option>`).join('')}</select>
          <button class="btn sm ghost" data-mv="${i}:-1" ${i === 0 ? 'disabled' : ''}>${ic('up', 15)}</button><button class="btn sm ghost" data-mv="${i}:1" ${i === n - 1 ? 'disabled' : ''}>${ic('down', 15)}</button>
          <button class="btn sm ghost" data-dup="${i}">${ic('copy', 15)}</button><button class="btn sm ghost danger" data-del="${i}">${ic('trash', 15)}</button></div></div>
      <div class="grid" style="gap:10px;flex:1">${slideFields(s, i)}</div></div>`).join('') || `<div class="card empty" style="margin-top:18px"><div class="big-ico">${ic('slides')}</div><h2>Слайдов пока нет</h2><p class="sub">Нажми «Создать слайды» или добавь их вручную.</p></div>`;
  };
  drawList();
  const refreshPrev = i => { const r = $(`[data-row="${i}"] .slide-prev .sp`, list); if (r) r.outerHTML = slidePreview(o.slides[i], th(), i + 1, o.slides.length); };
  list.addEventListener('input', e => {
    const el = e.target, k = el.dataset.sf; if (!k) return;
    const s = o.slides[+el.dataset.i];
    if (['bullets', 'left', 'right'].includes(k)) s[k] = el.value.split('\n').map(x => x.trim()).filter(Boolean);
    else if (k === 'table') s.table = el.value.split('\n').filter(x => x.trim()).map(r => r.split('|').map(c => c.trim()).filter((c, ci, a) => !(c === '' && (ci === 0 || ci === a.length - 1))));
    else s[k] = el.value;
    refreshPrev(+el.dataset.i); X.save();
  });
  list.addEventListener('change', e => { const t = e.target.dataset.stype; if (t !== undefined) { o.slides[+t].type = e.target.value; drawList(); X.save(); } });
  list.addEventListener('click', async e => {
    const mv = e.target.closest('[data-mv]'), dp = e.target.closest('[data-dup]'), dl = e.target.closest('[data-del]');
    if (mv) { const [i, d] = mv.dataset.mv.split(':').map(Number); [o.slides[i], o.slides[i + d]] = [o.slides[i + d], o.slides[i]]; drawList(); X.save(); }
    if (dp) { const i = +dp.dataset.dup; o.slides.splice(i + 1, 0, JSON.parse(JSON.stringify(o.slides[i]))); drawList(); X.save(); }
    if (dl) { o.slides.splice(+dl.dataset.del, 1); drawList(); X.save(); }
  });
  $('#sl-hist', root).onclick = () => historyModal(S.ctx === 'deck' ? 'deck' : 'project', o.id, 'slides', 'Слайды', o.slides, async v => { o.slides = v; await X.saveNow(); drawList(); });
  $('#sl-add', root).onclick = () => { o.slides.push(blankSlide($('#sl-add-type', root).value)); drawList(); X.save(); $('#sl-build', root).disabled = false; };
  $('#themes', root).onclick = e => { const b = e.target.closest('[data-th]'); if (!b) return; o.slides_theme = b.dataset.th; $$('.theme-sw', root).forEach(x => x.classList.toggle('on', x === b)); drawList(); X.save(); };
  $('#sl-w', root).oninput = e => { o.slides_wishes = e.target.value; X.save(); };
  $('#sl-n', root).oninput = e => { o.slides_count = +e.target.value || 10; X.save(); };
  $('#sl-gen', root).onclick = async () => {
    const b = $('#sl-gen', root);
    if (S.busy === 'slides') { S.abort && S.abort.abort(); return; }
    if (S.busy) return;
    if (o.slides.length && !(await confirmBox('Создать заново?', 'Текущие слайды и правки будут заменены.', 'Создать заново'))) return;
    await X.saveNow();
    snap(S.ctx === 'deck' ? 'deck' : 'project', o.id, 'slides', o.slides, 'до пересоздания');
    S.busy = 'slides'; S.abort = new AbortController();
    b.className = 'btn stop'; b.innerHTML = ic('stop') + 'Остановить';
    $('#sl-live', root).innerHTML = `<div class="note" style="margin-top:14px" id="sl-cnt">Составляю слайды...</div>`;
    try {
      const raw = await streamPost('/api/stream/slides', { ...X.body, count: o.slides_count || 10, wishes: o.slides_wishes || '' },
        t => { const n = (t.match(/===\s*SLIDE:/g) || []).length; const c = $('#sl-cnt', root); if (c) c.textContent = `Готово слайдов: ${n}...`; }, S.abort.signal);
      const r = await api.post('/api/parse_slides', { raw, expected: o.slides_count || 10, repair: true });
      if (!r.slides.length) throw new Error('Не получилось разобрать слайды. Попробуй ещё раз.');
      o.slides = r.slides; await X.saveNow(); drawList();
      $('#sl-build', root).disabled = false;
      $('#sl-hint', root).textContent = `${o.slides.length} ${plural(o.slides.length, 'слайд', 'слайда', 'слайдов')}. Правь прямо здесь, превью обновляется сразу.`;
      toast('Слайды готовы. Проверь их и собери PowerPoint.', 'ok', 4000); notifyDone('Презентация', 'Слайды готовы');
      if (S.ctx === 'project') updateSteps();
    } catch (e) { if (e.name !== 'AbortError') toast(esc(e.message), 'err', 7000); }
    finally { S.busy = null; S.abort = null; $('#sl-live', root).innerHTML = ''; b.className = 'btn primary'; b.innerHTML = ic('sparkles') + 'Создать заново'; refreshFoot(); }
  };
  $('#sl-build', root).onclick = async () => {
    const b = $('#sl-build', root); b.disabled = true; b.innerHTML = '<span class="spin"></span>Собираю...';
    try { await X.saveNow(); const r = await api.post(X.pptx()); $('#sl-res', root).innerHTML = `<div style="margin-top:12px">${exportRes(r, false).replace('в папке «Готовые работы»', 'PowerPoint, в папке «Готовые работы»')}</div>`; }
    catch (e) { toast(esc(e.message), 'err'); }
    finally { b.disabled = false; b.innerHTML = ic('download') + 'Собрать PowerPoint'; }
  };
  root.addEventListener('click', openHandler);
}
function tabSlides() {
  S.ctx = 'project';
  const root = $('#tab');
  root.innerHTML = `<div class="note" style="margin-bottom:14px">Слайды строятся по тексту работы. Лучше создавать презентацию, когда текст уже написан. Презентация попадёт в архив вместе с работой.</div><div id="slides-root"></div>`;
  slidesEditor($('#slides-root'));
}

// ---------- раздел «Презентации» ----------
let deckTimer = null;
function deckSave() { setSaved('saving'); clearTimeout(deckTimer); deckTimer = setTimeout(deckSaveNow, 600); }
async function deckSaveNow() { clearTimeout(deckTimer); if (!S.D) return; try { await api.put('/api/decks/' + S.D.id, S.D); setSaved('ok'); } catch { setSaved('err'); } }
async function renderDecks() {
  S.P = null; S.L = null; S.D = null;
  const list = await api.get('/api/decks');
  const head = `<div class="row" style="margin-bottom:22px"><div><h1>Презентации</h1><p class="sub" style="margin:0">Доклад по любой теме или по своим материалам, готовый PowerPoint с заметками докладчика</p></div>
    <div class="spacer"></div><button class="btn primary" id="new-deck">${ic('plus')}Новая презентация</button></div>`;
  main().innerHTML = `<div class="page">${head}${list.length ? `<div class="works">${list.map(d => `
    <div class="card work" data-dopen="${d.id}"><div class="row"><span class="badge accent">${esc(d.purpose || 'Презентация')}</span><span class="spacer"></span><span class="small muted">${when(d.updated)}</span></div>
      <h3>${esc(d.name)}</h3><div class="row small"><span class="badge ${d.slides ? 'ok' : ''}">${ic('slides', 13)}${d.slides ? `${d.slides} ${plural(d.slides, 'слайд', 'слайда', 'слайдов')}` : 'слайдов нет'}</span></div>
      <div class="acts"><span class="spacer"></span><button class="btn sm ghost danger" data-ddel="${d.id}">${ic('trash', 15)}</button></div></div>`).join('')}</div>`
    : `<div class="card empty"><div class="big-ico">${ic('slides')}</div><h1>Презентаций пока нет</h1><p class="sub">Презентации к курсовым живут внутри самих работ, во вкладке «Презентация». Здесь можно сделать доклад на любую тему.</p></div>`}</div>`;
  $('#new-deck').onclick = async () => { const d = await api.post('/api/decks', {}); location.hash = '#/deck/' + d.id; };
  main().onclick = async e => {
    const del = e.target.closest('[data-ddel]'), op = e.target.closest('[data-dopen]');
    if (del) { e.stopPropagation(); if (await confirmBox('Удалить презентацию?', 'Презентация уйдёт в корзину на 30 дней. Собранные файлы останутся.', 'Удалить', true)) { await api.del('/api/decks/' + del.dataset.ddel); renderDecks(); } }
    else if (op) location.hash = '#/deck/' + op.dataset.dopen;
  };
}
const PURPOSES = ['Доклад на семинаре', 'Защита курсовой', 'Защита лабораторной', 'Защита практики', 'Научная конференция', 'Выступление на паре'];
async function openDeck(id) {
  if (!S.D || S.D.id !== id) { await deckSaveNow(); S.D = await api.get('/api/decks/' + id); }
  S.P = null; S.L = null; S.ctx = 'deck';
  const D = S.D, T = D.title_page;
  main().innerHTML = `<div class="page wide">
    <div class="ph"><a class="btn ghost" href="#/decks">${ic('back')}</a><input class="name" id="dname" value="${esc(D.name || D.topic)}" placeholder="Название"><span class="saved" id="saved">${ic('check', 15)}Сохранено</span></div>
    <div class="grid g2" style="align-items:start">
      <div class="card"><h2 style="margin-bottom:14px">О чём доклад</h2>
        <label class="f"><span>Тема</span><input class="in big" data-bind="topic" value="${esc(D.topic)}" placeholder="Например: Архитектура фон Неймана"></label>
        <label class="f" style="margin-top:12px"><span>Для чего</span><input class="in" data-bind="purpose" list="purp" value="${esc(D.purpose)}"><datalist id="purp">${PURPOSES.map(p => `<option>${p}</option>`).join('')}</datalist></label>
        <label class="f" style="margin-top:12px"><span>Материалы <em>необязательно: лекция, статья, методичка</em></span></label>
        <div id="dmats"></div><button class="btn sm" id="dmat-add">${ic('upload', 15)}Добавить файл</button><input type="file" id="dmat-file" accept=".pdf,.docx,.txt" multiple hidden></div>
      <div class="card"><h2 style="margin-bottom:14px">Титульный слайд</h2><div class="grid g2" style="gap:12px">
        <label class="f"><span>Докладчик</span><input class="in" data-bind="title_page.student" value="${esc(T.student)}"></label>
        <label class="f"><span>Группа</span><input class="in" data-bind="title_page.group" value="${esc(T.group)}"></label>
        <label class="f"><span>Руководитель</span><input class="in" data-bind="title_page.supervisor" value="${esc(T.supervisor)}"></label>
        <label class="f"><span>Город и год</span><div class="row" style="gap:8px"><input class="in" data-bind="title_page.city" value="${esc(T.city)}"><input class="in" style="width:90px" data-bind="title_page.year" value="${esc(T.year)}"></div></label>
        <label class="f" style="grid-column:1/-1"><span>Вуз</span><input class="in" data-bind="title_page.university" value="${esc((T.university || '').replace(/\n/g, ' '))}"></label></div></div>
    </div>
    <div id="slides-root" style="margin-top:18px"></div></div>`;
  const page = $('.page', main());
  bindFields(page, D, () => deckSave());
  $('#dname').oninput = e => { D.name = e.target.value; deckSave(); };
  const drawMats = () => { $('#dmats').innerHTML = D.materials.map((m, i) => `<div class="row" style="padding:8px 10px;border:1px solid var(--line);border-radius:10px;margin-bottom:6px">${ic('book', 16)}<span style="flex:1;word-break:break-all">${esc(m.name)}</span><span class="small muted">${fmt(m.text.length)} симв.</span><button class="btn sm ghost danger" data-dm="${i}">${ic('x', 14)}</button></div>`).join(''); };
  drawMats();
  $('#dmats').onclick = async e => { const b = e.target.closest('[data-dm]'); if (b) { D.materials.splice(+b.dataset.dm, 1); await deckSaveNow(); drawMats(); } };
  $('#dmat-add').onclick = () => $('#dmat-file').click();
  $('#dmat-file').onchange = async e => {
    await deckSaveNow();
    for (const f of e.target.files) { try { await api.upload(`/api/decks/${D.id}/material`, f); } catch (er) { toast(esc(er.message), 'err'); } }
    D.materials = (await api.get('/api/decks/' + D.id)).materials; drawMats(); e.target.value = '';
  };
  slidesEditor($('#slides-root'));
}
