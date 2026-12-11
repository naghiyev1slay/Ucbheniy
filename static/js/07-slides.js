'use strict';
// Учебный писатель: 07-slides. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- презентации: общий редактор слайдов ----------
const SLIDE_TYPES = [['title', 'Титульный'], ['bullets', 'Тезисы'], ['two_columns', 'Две колонки'], ['steps', 'Этапы'],
  ['table', 'Таблица'], ['code', 'Код'], ['image', 'Картинка'], ['end', 'Финал']];
async function getThemes() { if (!S.themes) S.themes = await api.get('/api/themes'); return S.themes; }
async function getFonts() { if (!S.slideFonts) S.slideFonts = await api.get('/api/slide_fonts'); return S.slideFonts; }
async function getLayouts() { if (!S.slideLayouts) S.slideLayouts = await api.get('/api/slide_layouts'); return S.slideLayouts; }
// своё оформление поверх темы (правка 6): так же, как theme_for в pptx_export.py
const hexMix = (a, b, k) => [0, 2, 4].map(i => { const x = parseInt(a.substr(i, 2), 16), y = parseInt(b.substr(i, 2), 16); return Math.round(x + (y - x) * k).toString(16).padStart(2, '0'); }).join('').toUpperCase();
const hexLight = h => { const [r, g, b] = [0, 2, 4].map(i => parseInt(h.substr(i, 2), 16)); return 0.299 * r + 0.587 * g + 0.114 * b > 150; };
function mergeTheme(base, c) {
  const t = { ...base };
  if (!c || !c.on) return t;
  const ok = v => /^#?[0-9a-f]{6}$/i.test(v || '');
  ['accent', 'bg', 'title', 'text', 'dark_bg'].forEach(k => { if (ok(c[k])) t[k] = c[k].replace('#', '').toUpperCase(); });
  if (ok(c.accent) || ok(c.bg)) { t.accent2 = hexMix(t.bg, t.accent, 0.14); t.muted = hexMix(t.text, t.bg, 0.4); }
  t.dark_text = hexLight(t.dark_bg) ? '111111' : 'FFFFFF';
  if (c.layout) t.layout = c.layout;
  return t;
}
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
  else if (s.type === 'image' || (s.pic && s.type === 'bullets')) {
    const src = s.pic ? `/api/slide_photo/${s.pic}` : (s.fig ? `/api/figures/img/${s.fig}` : '');
    body = `<div class="sp-img" style="border-color:${c('accent')};background:${src ? `${c('accent2')} url(${src}) center/contain no-repeat` : c('accent2')}">${src ? '' : '🖼 ' + esc(s.image || 'картинка') + '<br><small>схему нарисую при сборке</small>'}</div>${s.bullets.length ? `<ul class="sp-side">${li(s.bullets)}</ul>` : ''}`;
  }
  else body = `<ul class="sp-ul">${li(s.bullets)}</ul>`;
  if (dark) return `<div class="sp"><div class="sp-in" style="background:${c('dark_bg')};color:${c('dark_text')}">
      <div style="position:absolute;left:0;top:0;bottom:0;width:22px;background:${c('accent')}"></div>
      <div class="sp-big" style="${s.type === 'end' ? 'text-align:center;left:60px;top:200px' : ''}">${esc(s.title || ' ')}</div>
      ${s.subtitle ? `<div class="sp-sub" style="${s.type === 'end' ? 'text-align:center;left:60px;top:300px' : ''}">${esc(s.subtitle)}</div>` : ''}</div></div>`;
  // превью повторяет композицию темы (PPT-01)
  const L = T.layout || 'bar';
  const deco = {
    bar: `<div style="position:absolute;left:40px;top:36px;width:8px;height:48px;background:${c('accent')}"></div>`,
    band: `<div style="position:absolute;left:0;right:0;top:0;height:100px;background:${c('dark_bg')};border-bottom:5px solid ${c('accent')}"></div>`,
    side: `<div style="position:absolute;left:0;top:0;bottom:0;width:240px;background:${c('dark_bg')};border-right:5px solid ${c('accent')}"></div>`,
    underline: `<div style="position:absolute;left:420px;top:100px;width:120px;height:5px;background:${c('accent')}"></div>`,
    card: `<div style="position:absolute;left:40px;right:40px;top:100px;bottom:40px;border-radius:14px;background:${c('bg')}"></div>`,
  }[L] || '';
  const ttl = { band: `color:${c('dark_text')};top:26px`, side: `color:${c('dark_text')};left:28px;right:auto;width:190px;top:40px;font-size:28px`,
    underline: `color:${c('title')};text-align:center;left:40px`, card: `color:${c('title')};left:48px` }[L] || `color:${c('title')}`;
  const bod = { side: 'left:276px;top:50px', band: 'top:128px' }[L] || '';
  return `<div class="sp"><div class="sp-in" style="background:${L === 'card' ? c('accent2') : c('bg')};color:${c('text')}">
    ${deco}
    <div class="sp-title" style="${ttl}">${esc(s.title || ' ')}</div>
    <div class="sp-body" style="${bod}">${body}</div>
    <div class="sp-num" style="color:${c('muted')}">${n} / ${total}</div></div></div>`;
}
function slideFields(s, i) {
  const ta = (k, rows, ph) => `<textarea class="ta" rows="${rows}" data-sf="${k}" data-i="${i}" placeholder="${ph}">${esc(Array.isArray(s[k]) ? s[k].join('\n') : s[k])}</textarea>`;
  let f = `<label class="f"><span>Заголовок</span><input class="in" data-sf="title" data-i="${i}" value="${esc(s.title)}"></label>`;
  if (['title', 'end'].includes(s.type)) f += `<label class="f"><span>Подзаголовок</span><input class="in" data-sf="subtitle" data-i="${i}" value="${esc(s.subtitle)}"></label>`;
  if (['bullets', 'steps', 'image'].includes(s.type)) f += `<label class="f"><span>${s.type === 'steps' ? 'Этапы' : 'Тезисы'} <em>по одному в строке</em></span>${ta('bullets', 4, 'Тезис')}</label>`;
  if (s.type === 'image') f += `<label class="f"><span>Что вставить <em>описание, если своего фото нет: подберётся рисунок работы</em></span><input class="in" data-sf="image" data-i="${i}" value="${esc(s.image)}" placeholder="Скриншот главного окна"></label>`;
  if (['image', 'bullets'].includes(s.type)) {
    const ph = (SX().o.slides_photos || []);
    f += `<div class="row wrap" style="gap:8px;align-items:center"><span class="small muted">Фото на слайде:</span>
      <select class="in" data-sf="pic" data-i="${i}" style="width:auto;min-width:180px"><option value="">${s.type === 'image' ? 'подобрать само' : 'без фото'}</option>${ph.map(x => `<option value="${x.file}" ${s.pic === x.file ? 'selected' : ''}>${esc(x.name)}</option>`).join('')}</select>
      <button class="btn sm" data-pic-up="${i}">${ic('upload', 14)}Загрузить</button>
      ${s.pic ? `<input class="in" data-sf="pic_cap" data-i="${i}" value="${esc(s.pic_cap || '')}" placeholder="Подпись под фото" style="flex:1;min-width:160px">` : ''}</div>`;
  }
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
  const th = () => mergeTheme(themes.find(t => t.id === (o.slides_theme || 'academic')) || themes[0], o.slides_custom);
  if (!o.slides_custom) o.slides_custom = { on: false };
  if (!o.slides_photos) o.slides_photos = [];
  const fonts = await getFonts(), LAYOUTS = await getLayouts();
  root.innerHTML = `
    <div class="card"><div class="grid" style="grid-template-columns:1fr 130px;gap:14px;align-items:end">
      <label class="f"><span>Пожелания к презентации</span><input class="in" id="sl-w" value="${esc(o.slides_wishes || '')}" placeholder="Например: больше схем, меньше текста, отдельный слайд про базу данных"></label>
      <label class="f"><span>Слайдов</span><input class="in" type="number" min="4" max="30" id="sl-n" value="${o.slides_count || 10}"></label></div>
      <div style="margin-top:14px"><label class="f"><span>Тема оформления</span></label>
        <div class="row wrap" id="themes">${themes.map(t => `<button class="theme-sw ${t.id === (o.slides_theme || 'academic') ? 'on' : ''}" data-th="${t.id}">
          <span style="background:#${t.dark_bg}"></span><span style="background:#${t.bg}"></span><span style="background:#${t.accent}"></span><b>${esc(t.name)}</b><small class="muted" style="margin-left:4px">${esc(t.layout_name || '')}</small></button>`).join('')}</div></div>
      <div class="row wrap" style="margin-top:14px;gap:18px">
        <label class="switch" data-btip="Выключи, если титульник не нужен: например, презентация идёт после чужого доклада или титул будет в начале общей презентации"><input type="checkbox" id="sl-title" ${o.slides_title !== false ? 'checked' : ''}><i></i>Титульный слайд</label>
        ${S.ctx === 'project' ? `<label class="switch" data-btip="Слайд «Источники» перед последним: записи из списка литературы, на которые ссылаются слайды. Неподтверждённые не попадают"><input type="checkbox" id="sl-src" ${o.slides_sources !== false ? 'checked' : ''}><i></i>Слайд с источниками</label>` : ''}
        <label class="switch"><input type="checkbox" id="sl-custom-on" ${(o.slides_custom || {}).on ? 'checked' : ''}><i></i>Своё оформление</label></div>
      <div id="sl-custom"></div>
      <div class="sl-photos"><div class="row wrap" style="gap:8px"><b>Свои фото и картинки</b><span class="small muted">фото с практики, логотип предприятия, схемы, скриншоты: Claude поставит их на слайды при создании, а в любом слайде можно выбрать фото вручную</span></div>
        <div class="row wrap" id="sl-ph" style="gap:10px;margin-top:10px"></div>
        <input type="file" id="sl-ph-file" accept="image/*,.heic,.heif" multiple hidden></div>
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
  list.addEventListener('change', e => { const t = e.target.dataset.stype; if (t !== undefined) { o.slides[+t].type = e.target.value; drawList(); X.save(); }
    if (e.target.dataset.sf === 'pic') drawList(); });
  list.addEventListener('click', async e => {
    const mv = e.target.closest('[data-mv]'), dp = e.target.closest('[data-dup]'), dl = e.target.closest('[data-del]');
    if (mv) { const [i, d] = mv.dataset.mv.split(':').map(Number); [o.slides[i], o.slides[i + d]] = [o.slides[i + d], o.slides[i]]; drawList(); X.save(); }
    if (dp) { const i = +dp.dataset.dup; o.slides.splice(i + 1, 0, JSON.parse(JSON.stringify(o.slides[i]))); drawList(); X.save(); }
    if (dl) { o.slides.splice(+dl.dataset.del, 1); drawList(); X.save(); }
  });
  $('#sl-hist', root).onclick = () => historyModal(S.ctx === 'deck' ? 'deck' : 'project', o.id, 'slides', 'Слайды', o.slides, async v => { o.slides = v; await X.saveNow(); drawList(); });
  $('#sl-add', root).onclick = () => { o.slides.push(blankSlide($('#sl-add-type', root).value)); drawList(); X.save(); $('#sl-build', root).disabled = false; };
  $('#themes', root).onclick = e => { const b = e.target.closest('[data-th]'); if (!b) return; o.slides_theme = b.dataset.th; $$('.theme-sw', root).forEach(x => x.classList.toggle('on', x === b)); drawCustom(); drawList(); X.save(); };
  // --- титульный слайд, своё оформление, свои фото ---
  const dimTitle = () => { const t = $('#deck-title-card'); if (t) { t.style.opacity = o.slides_title === false ? '.45' : ''; t.title = o.slides_title === false ? 'Титульный слайд выключен: эти данные в PowerPoint не попадут' : ''; } };
  dimTitle();
  $('#sl-title', root).onchange = e => { o.slides_title = e.target.checked; dimTitle(); X.save(); };
  if ($('#sl-src', root)) $('#sl-src', root).onchange = e => { o.slides_sources = e.target.checked; X.save(); };
  const C = o.slides_custom;
  const base = () => themes.find(t => t.id === (o.slides_theme || 'academic')) || themes[0];
  const drawCustom = () => {
    const box = $('#sl-custom', root);
    if (!C.on) { box.innerHTML = ''; return; }
    const B = base(), col = (k, t) => `<label class="f"><span>${t}</span><input type="color" class="in color" data-cc="${k}" value="#${(C[k] || B[k]).replace('#', '')}"></label>`;
    const fsel = (k, t) => `<label class="f"><span>${t}</span><select class="in" data-cc="${k}"><option value="">как в теме (${esc(B[k])})</option>${fonts.map(f => `<option ${C[k] === f ? 'selected' : ''} style="font-family:'${f}'">${f}</option>`).join('')}</select></label>`;
    box.innerHTML = `<div class="sl-custom"><div class="grid g5" style="gap:10px">${col('accent', 'Акцент')}${col('bg', 'Фон слайдов')}${col('title', 'Заголовки')}${col('text', 'Текст')}${col('dark_bg', 'Фон титула и финала')}</div>
      <div class="grid g3" style="gap:10px;margin-top:10px">${fsel('font_title', 'Шрифт заголовков')}${fsel('font', 'Шрифт текста')}
        <label class="f"><span>Композиция</span><select class="in" data-cc="layout"><option value="">как в теме (${esc(B.layout_name || '')})</option>${Object.entries(LAYOUTS).map(([k, v]) => `<option value="${k}" ${C.layout === k ? 'selected' : ''}>${esc(v)}</option>`).join('')}</select></label></div>
      <div class="row wrap" style="gap:10px;margin-top:10px;align-items:center"><b class="small">Логотип</b>
        ${C.logo ? `<img src="/api/slide_photo/${C.logo}" alt="" class="sl-logo"><button class="btn sm ghost danger" data-logo-rm>${ic('x', 14)}</button>` : ''}
        <button class="btn sm" data-logo-up>${ic('upload', 14)}${C.logo ? 'Заменить' : 'Загрузить логотип вуза или предприятия'}</button>
        ${C.logo ? `<label class="switch"><input type="checkbox" data-cc="logo_all" ${C.logo_all ? 'checked' : ''}><i></i>На каждом слайде, а не только на титуле</label>` : ''}
        <span class="spacer"></span><button class="btn sm ghost" data-cc-reset>${ic('refresh', 14)}Сбросить к теме</button></div>
      <input type="file" id="sl-logo-file" accept="image/*" hidden></div>`;
  };
  drawCustom();
  const upload = async files => { const out = []; for (const f of files) { try { out.push(await api.upload('/api/slide_photo', f)); } catch (er) { toast(esc(er.message), 'err'); } } return out; };
  const drawPhotos = () => {
    $('#sl-ph', root).innerHTML = o.slides_photos.map((x, i) => `<div class="ph-item"><div class="ph-img" style="background-image:url(/api/slide_photo/${x.file})"></div>
      <input class="in" data-phn="${i}" value="${esc(x.name)}" title="Название: по нему Claude поймёт, что на фото"><button class="btn sm ghost danger" data-phd="${i}" title="Убрать">${ic('x', 13)}</button></div>`).join('') +
      `<button class="ph-add" id="sl-ph-add">${ic('plus', 20)}<span>Добавить</span></button>`;
  };
  drawPhotos();
  $('#sl-custom-on', root).onchange = e => { C.on = e.target.checked; drawCustom(); drawList(); X.save(); };
  $('#sl-custom', root).addEventListener('input', e => { const k = e.target.dataset.cc; if (!k) return; C[k] = e.target.type === 'checkbox' ? e.target.checked : e.target.value.replace('#', ''); drawList(); X.save(); });
  $('#sl-custom', root).addEventListener('click', async e => {
    if (e.target.closest('[data-cc-reset]')) { ['accent', 'bg', 'title', 'text', 'dark_bg', 'font', 'font_title', 'layout'].forEach(k => C[k] = ''); drawCustom(); drawList(); X.save(); }
    if (e.target.closest('[data-logo-rm]')) { C.logo = ''; drawCustom(); X.save(); }
    if (e.target.closest('[data-logo-up]')) $('#sl-logo-file', root).click();
  });
  $('#sl-custom', root).addEventListener('change', async e => {
    if (e.target.id !== 'sl-logo-file' || !e.target.files[0]) return;
    const [r] = await upload([e.target.files[0]]); if (r) { C.logo = r.file; drawCustom(); X.save(); }
  });
  $('#sl-ph', root).addEventListener('click', e => {
    if (e.target.closest('#sl-ph-add')) { $('#sl-ph-file', root).click(); return; }
    const d = e.target.closest('[data-phd]'); if (d) { const f = o.slides_photos[+d.dataset.phd].file; o.slides_photos.splice(+d.dataset.phd, 1); o.slides.forEach(sl => { if (sl.pic === f) sl.pic = ''; }); drawPhotos(); drawList(); X.save(); }
  });
  $('#sl-ph', root).addEventListener('input', e => { const n = e.target.dataset.phn; if (n !== undefined) { o.slides_photos[+n].name = e.target.value; X.save(); } });
  $('#sl-ph-file', root).onchange = async e => {
    const got = await upload([...e.target.files]); e.target.value = '';
    got.forEach(r => { if (!o.slides_photos.some(x => x.file === r.file)) o.slides_photos.push(r); });
    drawPhotos(); drawList(); X.save(); if (got.length) toast(`Добавлено фото: ${got.length}. Названия можно поправить: по ним Claude поймёт, где что показать.`, 'ok', 4000);
  };
  list.addEventListener('click', e => {
    const up = e.target.closest('[data-pic-up]'); if (!up) return;
    const inp = document.createElement('input'); inp.type = 'file'; inp.accept = 'image/*,.heic,.heif';
    inp.onchange = async () => { const [r] = await upload([...inp.files]); if (!r) return;
      if (!o.slides_photos.some(x => x.file === r.file)) o.slides_photos.push(r);
      o.slides[+up.dataset.picUp].pic = r.file; drawPhotos(); drawList(); X.save(); };
    inp.click();
  });
  $('#sl-w', root).oninput = e => { o.slides_wishes = e.target.value; X.save(); };
  $('#sl-n', root).oninput = e => { o.slides_count = +e.target.value || 10; X.save(); };
  $('#sl-gen', root).onclick = async () => {
    const b = $('#sl-gen', root);
    if (S.busy === 'slides') { S.abort && S.abort.abort(); return; }
    if (S.busy) return;
    if (!(await profileGate('deck'))) return;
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
    try {
      await X.saveNow();
      // PPT-03: пустые слайды с картинкой сначала получают схему по описанию, заглушек в файле нет
      const id = S.ctx === 'deck' ? S.D.id : S.P.id;
      const chk = await api.get(`/api/slides/unfilled?kind=${S.ctx === 'deck' ? 'deck' : 'project'}&id=${encodeURIComponent(id)}`);
      let warn = chk.warnings.length ? `<div class="note warn" style="margin-top:10px">${chk.warnings.map(esc).join('<br>')}</div>` : '';
      if (chk.slides.length) {
        b.innerHTML = `<span class="spin"></span>Рисую схемы: ${chk.slides.length}...`;
        const f = await api.post('/api/slides/fill_images', { kind: S.ctx === 'deck' ? 'deck' : 'project', id });
        const fresh = await api.get(S.ctx === 'deck' ? `/api/decks/${id}` : `/api/projects/${id}`);
        o.slides = fresh.slides; drawList();
        const bad = f.items.filter(x => x.status !== 'ok');
        if (bad.length || f.left) warn += `<div class="note warn" style="margin-top:10px"><b>${esc(f.message)}.</b> ${bad.map(x => `Слайд ${x.slide} «${esc(x.title)}»: ${esc(x.log.slice(-1)[0] || 'не вышло')}`).join('<br>')}${bad.length ? '<br>На этих слайдах вместо картинки стоят тезисы. Загрузи своё фото в слайд, если нужно.' : ''}</div>`;
        b.innerHTML = '<span class="spin"></span>Собираю...';
      }
      const r = await api.post(X.pptx());
      if ((r.warnings || []).length) warn += `<div class="note warn" style="margin-top:10px"><b>Автопроверка слайдов:</b><br>${r.warnings.slice(0, 8).map(esc).join('<br>')}</div>`;
      $('#sl-res', root).innerHTML = `<div style="margin-top:12px">${exportRes(r, false).replace('в папке «Готовые работы»', 'PowerPoint, в папке «Готовые работы»')}</div>${warn}`;
    }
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
async function deckSaveNow() { clearTimeout(deckTimer); await saveBg(); if (!S.D) return; try { await api.put('/api/decks/' + S.D.id, S.D); setSaved('ok'); } catch { setSaved('err'); } }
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
  if (S.bg && S.bg.kind === 'd' && S.bg.doc.id === id && S.D !== S.bg.doc) { await deckSaveNow(); S.D = S.bg.doc; }
  else if (!S.D || S.D.id !== id) { await deckSaveNow(); S.D = await api.get('/api/decks/' + id); }
  S.P = null; S.L = null; S.ctx = 'deck';
  const D = S.D, T = D.title_page;
  main().innerHTML = `<div class="page wide">
    <div class="ph"><a class="btn ghost" href="#/decks">${ic('back')}</a><input class="name" id="dname" value="${esc(D.name || D.topic)}" placeholder="Название"><span class="saved" id="saved">${ic('check', 15)}Сохранено</span></div>
    <div class="grid g2 pair">
      <div class="card"><h2 style="margin-bottom:14px">О чём доклад</h2>
        <label class="f"><span>Тема</span><input class="in big" data-bind="topic" value="${esc(D.topic)}" placeholder="Например: Архитектура фон Неймана"></label>
        <label class="f" style="margin-top:12px"><span>Для чего</span><input class="in" data-bind="purpose" list="purp" value="${esc(D.purpose)}"><datalist id="purp">${PURPOSES.map(p => `<option>${p}</option>`).join('')}</datalist></label>
        <label class="f" style="margin-top:12px"><span>Материалы <em>необязательно: лекция, статья, методичка</em></span></label>
        <div id="dmats"></div><button class="btn sm" id="dmat-add">${ic('upload', 15)}Добавить файл</button><input type="file" id="dmat-file" accept=".pdf,.docx,.txt" multiple hidden></div>
      <div class="card" id="deck-title-card"><h2 style="margin-bottom:14px">Титульный слайд</h2><div class="grid g2" style="gap:12px">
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
