'use strict';
// Учебный писатель: 14-figures-checklist. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- схемы и графики ----------
const FIG_TYPES = [['', 'Автоматически'], ['flowchart', 'Блок-схема алгоритма'], ['er', 'Схема базы данных'], ['class', 'Диаграмма классов'], ['arch', 'Структура системы'], ['chart', 'График по данным']];
const FIG_NAMES = { flowchart: 'блок-схема', er: 'схема БД', class: 'классы', arch: 'структура', chart: 'график' };
function figuresCard(kind) {
  return `<div class="card" id="figs-${kind}" style="margin-top:18px">
    <div class="card-h"><div><h2>${ic('image')} Схемы и графики</h2><p>Приложение рисует блок-схемы, схемы БД, диаграммы классов, структуру системы и графики и вставляет их в Word вместо заглушек «[Рисунок N...]». Скриншоты остаются за тобой.</p></div>
      <div class="row"><button class="btn" data-fig-add>${ic('plus')}Добавить схему</button><button class="btn primary" data-fig-all>${ic('sparkles')}Нарисовать все</button></div></div>
    <div id="figs-list-${kind}"><span class="small muted">Загружаю...</span></div></div>`;
}
async function bindFigures(kind) {
  const card = $('#figs-' + kind); if (!card) return;
  const id = kind === 'project' ? S.P.id : S.L.id;
  const save = kind === 'project' ? saveNow : labSaveNow;
  const list = $('#figs-list-' + kind);
  let items = [];
  const draw = () => {
    list.innerHTML = items.length ? `<div class="grid g3" style="gap:12px">${items.map((it, i) => `<div class="card" style="box-shadow:none;padding:12px">
      ${it.figure ? `<img src="/api/figures/img/${esc(it.figure.file)}" style="width:100%;height:150px;object-fit:contain;background:#fff;border:1px solid var(--line);border-radius:8px;cursor:zoom-in" onclick="window.open(this.src)">`
        : `<div style="height:150px;display:grid;place-items:center;border:1.5px dashed var(--line);border-radius:8px" class="small muted">${it.skip ? 'здесь нужен скриншот или фото' : it.busy ? '<span class="spin" style="border-color:#ccd;border-top-color:var(--accent)"></span>' : 'ещё не нарисовано'}</div>`}
      <div class="small" style="margin-top:8px"><b>${esc(it.line.replace(/^\[|\]$/g, ''))}</b><div class="muted">${esc(it.where)}${it.figure ? ' · ' + (FIG_NAMES[it.figure.type] || '') : ''}</div></div>
      <div class="row" style="margin-top:6px;gap:4px"><button class="btn sm" data-fig-make="${i}">${ic(it.figure ? 'refresh' : 'sparkles', 13)}${it.figure ? 'Перерисовать' : 'Нарисовать'}</button>
        ${it.figure ? `<button class="btn sm ghost danger" data-fig-del="${i}">${ic('trash', 13)}</button>` : ''}</div></div>`).join('')}</div>`
      : `<div class="small muted">В тексте пока нет заглушек «[Рисунок N...]». Включи «Места под рисунки» в параметрах или нажми «Добавить схему».</div>`;
  };
  const load = async () => { await save(); items = (await api.post('/api/figures/scan', { kind, id })).items; draw(); };
  const make = async i => {
    const it = items[i]; it.busy = true; draw();
    try {
      const r = await api.post('/api/figures/make', { kind, id, line: it.line, key: it.key });
      it.figure = r.skip ? null : r.figure; it.skip = !!r.skip;
      if (r.warning) toast(esc(r.warning), 'warn', 6000);
    } catch (e) { toast(esc(e.message), 'err', 6000); }
    it.busy = false; draw(); refreshFoot();
  };
  card.onclick = async e => {
    const m = e.target.closest('[data-fig-make]'), d = e.target.closest('[data-fig-del]');
    if (m) return make(+m.dataset.figMake);
    if (d) { await api.post('/api/figures/delete', { kind, id, key: items[+d.dataset.figDel].key }); return load(); }
    if (e.target.closest('[data-fig-all]')) {
      const b = e.target.closest('[data-fig-all]'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Рисую все...';
      try { await save(); const r = await makeAllFigures(kind, id); if (!r.cancelled) notifyDone('Схемы нарисованы', `Готово ${r.ok} из ${r.tried}`); } catch (er) { toast(esc(er.message), 'err', 6000); }
      b.disabled = false; await load();
    }
    if (e.target.closest('[data-fig-add]')) {
      figureAddModal(kind, id, null, async line => {
        if (kind === 'project') {
          const h = prompt('В какой раздел вставить? Впиши точное название раздела', leaves().find(x => /реализ|проект|практ|разработ/i.test(x.heading))?.heading || leaves()[0].heading);
          if (h && S.P.sections[h] !== undefined) { S.P.sections[h] = (S.P.sections[h] || '').trim() + '\n' + line; await saveNow(); }
        } else {
          const L = S.L; const i = L.report.search(/^##\s*Вывод/im);
          L.report = i >= 0 ? L.report.slice(0, i) + line + '\n\n' + L.report.slice(i) : L.report.trim() + '\n' + line;
          await labSaveNow(); if ($('#rep')) $('#rep').value = L.report;
        }
        load();
      });
    }
  };
  load();
}
function figureAddModal(kind, id, heading, onLine) {
  const bg = document.createElement('div');
  bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(560px,94vw)"><h2>${ic('image')} Новая схема</h2>
    <label class="f" style="margin-top:12px"><span>Тип</span><select class="in" id="fa-type">${FIG_TYPES.map(([v, t]) => `<option value="${v}">${t}</option>`).join('')}</select></label>
    <label class="f" style="margin-top:12px"><span>Что нарисовать <em>это же станет подписью рисунка</em></span><input class="in" id="fa-desc" placeholder="Например: Схема базы данных учёта абонентов"></label>
    <p class="small muted">Для блок-схемы и диаграммы классов приложение возьмёт логику из кода, для графика только числа из текста.</p>
    <div id="fa-prev"></div>
    <div class="row" style="justify-content:flex-end;margin-top:10px"><button class="btn" data-close>Отмена</button><button class="btn primary" id="fa-go">${ic('sparkles')}Нарисовать</button></div></div>`;
  document.body.appendChild(bg);
  $('#fa-desc', bg).focus();
  bg.addEventListener('click', async e => {
    if (e.target === bg || e.target.closest('[data-close]')) { bg.remove(); return; }
    if (!e.target.closest('#fa-go')) return;
    const desc = $('#fa-desc', bg).value.trim(); if (!desc) { toast('Опиши, что нарисовать', 'warn'); return; }
    const b = $('#fa-go', bg); b.disabled = true; b.innerHTML = '<span class="spin"></span>Рисую...';
    const line = `[Рисунок. ${desc}]`;
    try {
      if (kind === 'project') await saveNow(); else await labSaveNow();
      const r = await api.post('/api/figures/make', { kind, id, line, description: desc + (heading ? ` (раздел «${heading}»)` : ''), type: $('#fa-type', bg).value });
      if (r.skip) { toast('Такое не нарисовать блоками. Здесь нужен скриншот или фото.', 'warn', 5000); b.disabled = false; b.innerHTML = ic('sparkles') + 'Нарисовать'; return; }
      bg.remove(); await onLine(line); toast(r.warning ? esc(r.warning) : 'Схема готова, заглушка вставлена в текст', r.warning ? 'warn' : 'ok', r.warning ? 6000 : 3500); refreshFoot();
    } catch (er) { toast(esc(er.message), 'err', 6000); b.disabled = false; b.innerHTML = ic('sparkles') + 'Нарисовать'; }
  });
}

// ---------- чек-лист по методичке ----------
function checklistCard() {
  const C = S.P.checklist || [];
  const ok = C.filter(c => c.status === 'ok').length, bad = C.filter(c => c.status === 'fail').length;
  return `<div class="card" id="check-card"><div class="card-h"><div><h2>${ic('check2')} Чек-лист по методичке</h2><p>Требования из методички и требований вуза: что выполнено, а что нет.</p></div></div>
    ${C.length ? `<div class="row" style="gap:6px;margin-bottom:10px"><span class="badge ok">выполнено ${ok}</span><span class="badge warn">не выполнено ${bad}</span><span class="badge">всего ${C.length}</span></div>
      <div class="grid" style="gap:6px;max-height:360px;overflow:auto">${C.map((c, i) => `<div class="row" style="align-items:flex-start;padding:8px 10px;border:1px solid var(--line);border-radius:10px">
        <span style="width:20px">${c.status === 'ok' ? '✅' : c.status === 'fail' ? '❌' : c.status === 'unknown' ? '❔' : '▫️'}</span>
        <div style="flex:1"><div class="small"><b>${esc(c.text)}</b></div>${c.note ? `<div class="small muted">${esc(c.note)}</div>` : ''}
          ${(c.quotes || []).map(q => `<div class="small quote-ck">«${esc(q.length > 260 ? q.slice(0, 260) + '…' : q)}»</div>`).join('')}
          ${c.quotes && !c.quotes.length ? '<div class="small" style="color:var(--warn)">Цитаты из методички нет: проверь, не додумано ли требование</div>' : ''}</div>
        <button class="btn sm ghost" data-ck-del="${i}">${ic('x', 12)}</button></div>`).join('')}</div>` : '<div class="small muted">Чек-листа пока нет.</div>'}
    <div class="row wrap" style="margin-top:12px;gap:8px">
      <button class="btn" data-ck="extract">${ic('list')}${C.length ? 'Составить заново' : 'Составить из методички'}</button>
      <button class="btn primary" data-ck="check" ${C.length ? '' : 'disabled'}>${ic('check2')}Проверить работу</button>
      ${bad ? `<button class="btn" data-ck="fix">${ic('wand')}Исправить невыполненное</button>` : ''}</div></div>`;
}
function bindChecklist() {
  const card = $('#check-card'); if (!card) return;
  const redraw = () => { card.outerHTML = checklistCard(); bindChecklist(); };
  card.onclick = async e => {
    const del = e.target.closest('[data-ck-del]');
    if (del) { S.P.checklist.splice(+del.dataset.ckDel, 1); await saveNow(); return redraw(); }
    const b = e.target.closest('[data-ck]'); if (!b) return;
    const act = b.dataset.ck; await saveNow();
    if (act === 'fix') {
      const fails = S.P.checklist.filter(c => c.status === 'fail').map(c => `${c.text}${c.note ? ' (' + c.note + ')' : ''}`).join('\n');
      const ta = $('#rm-text-project'); if (ta) { ta.value = 'Не выполнены требования методички:\n' + fails; ta.scrollIntoView({ behavior: 'smooth', block: 'center' }); toast('Невыполненные требования вставлены в «Замечания». Нажми «Разобрать замечания».', 'ok', 6000); }
      return;
    }
    const label = b.innerHTML; b.disabled = true; b.innerHTML = '<span class="spin"></span>' + (act === 'extract' ? 'Читаю методичку...' : 'Проверяю...');
    try {
      if (act === 'extract') {
        const r = await api.post('/api/checklist_cited', { project_id: S.P.id });
        S.P.checklist = r.checklist; S.Psnap = snapOf(S.P);
        if (!r.openai && r.cited < r.checklist.length) toast(`У ${r.checklist.length - r.cited} требований нет цитаты из методички: проверь, не придуманы ли они.`, 'warn', 7000);
      } else {
        const t = await streamPost('/api/stream/checklist_check', { project_id: S.P.id }, () => {});
        t.split('\n').forEach(l => {
          const m = l.match(/^\s*(\d+)\s*[|.)]\s*(OK|ОК|НЕТ|\?)\s*\|?\s*(.*)$/i); if (!m) return;
          const c = S.P.checklist[+m[1] - 1]; if (!c) return;
          c.status = /^(OK|ОК)$/i.test(m[2]) ? 'ok' : m[2] === '?' ? 'unknown' : 'fail'; c.note = m[3].trim();
        });
      }
      await saveNow(); redraw(); refreshFoot();
    } catch (er) { toast(esc(er.message), 'err', 7000); b.disabled = false; b.innerHTML = label; }
  };
}

// ---------- мой стиль ----------
async function renderStyle(s) {
  const el = $('#style-card'); if (!el) return;
  const sp = (await api.get('/api/settings')).style_profile;
  el.innerHTML = `<div class="card"><div class="card-h"><div><h2>✍️ Мой стиль</h2><p>Загрузи от 1 до 5 своих старых работ. Приложение опишет твою манеру, и новые тексты будут написаны так же, как пишешь ты.</p></div>
      <label class="switch"><input type="checkbox" id="st-use" ${sp.use ? 'checked' : ''}><i></i>Писать моим стилем</label></div>
    <div class="row wrap" style="gap:8px">${sp.samples.map((x, i) => `<span class="badge">${ic('file', 13)}${esc(x.name)} · ${fmt(x.chars)} симв. <button class="btn sm ghost" data-st-rm="${i}" style="padding:0 4px">${ic('x', 11)}</button></span>`).join('')}
      <button class="btn sm" id="st-add">${ic('upload', 14)}Добавить работу</button><input type="file" id="st-file" accept=".docx,.txt,.pdf" multiple hidden></div>
    <div class="row" style="margin-top:12px"><button class="btn primary" id="st-go" ${sp.samples.length ? '' : 'disabled'}>${ic('sparkles')}${sp.description ? 'Описать заново' : 'Описать мой стиль'}</button>
      <label class="switch small"><input type="checkbox" id="st-ex" ${sp.with_examples !== false ? 'checked' : ''}><i></i>Добавлять в запросы примеры абзацев</label></div>
    <label class="f" style="margin-top:12px"><span>Описание стиля <em>можно поправить руками</em></span><textarea class="ta" id="st-desc" style="min-height:180px" placeholder="Появится после анализа">${esc(sp.description || '')}</textarea></label></div>`;
  const put = v => api.put('/api/settings', { style_profile: v });
  $('#st-use').onchange = e => { put({ use: e.target.checked }); toast(e.target.checked ? 'Тексты будут писаться твоим стилем' : 'Стиль выключен', 'ok', 2000); };
  $('#st-ex').onchange = e => put({ with_examples: e.target.checked });
  $('#st-desc').oninput = debounce(e => put({ description: e.target.value }), 700);
  $('#st-add').onclick = () => $('#st-file').click();
  $('#st-file').onchange = async e => {
    for (const f of e.target.files) { try { await api.upload('/api/style/sample', f); } catch (er) { toast(esc(f.name) + ': ' + esc(er.message), 'err'); } }
    renderStyle(s);
  };
  el.onclick = async e => { const b = e.target.closest('[data-st-rm]'); if (b) { await api.post('/api/style/remove', { index: +b.dataset.stRm }); renderStyle(s); } };
  $('#st-go').onclick = async () => {
    const b = $('#st-go'), ta = $('#st-desc'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Анализирую...';
    try {
      const t = await streamPost('/api/stream/style_profile', {}, x => { ta.value = x; });
      await put({ description: t.trim(), use: true }); $('#st-use').checked = true;
      toast('Стиль описан и включён. Новые разделы будут писаться в твоей манере.', 'ok', 5000);
    } catch (er) { toast(esc(er.message), 'err', 7000); }
    finally { b.disabled = false; b.innerHTML = ic('sparkles') + 'Описать заново'; refreshFoot(); }
  };
}


// ---------- FIG-01: все схемы разом, с повторами и отчётом по каждой ----------
async function makeAllFigures(kind, id, { quiet = false, ask = true } = {}) {
  // AI-02: оценка расхода до запуска
  if (ask) {
    try {
      const est = await api.post('/api/figures/estimate', { kind, id });
      if (est.count && !(await confirmBox(`Нарисовать схемы: ${est.run}${est.count > est.run ? ` из ${est.count}` : ''}?`,
        `Модель ${est.model}. Примерно $${est.total} (до $${est.worst}, если понадобятся все повторы: до ${est.retries} на схему).` +
        (est.count > est.run ? ` За раз рисую не больше ${est.max_run}, остальные следующим запуском.` : '') + (est.budget ? ` Потолок за запуск: $${est.budget}.` : ''), 'Нарисовать'))) return { ok: 0, tried: 0, failed: [], skip: [], cancelled: true };
    } catch {}
  }
  const r = await api.post('/api/figures/make_all', { kind, id });
  const bad = r.failed.length + r.skip.length;
  if (!r.tried) { if (!quiet) toast('Все места под рисунки уже заполнены', 'ok', 2500); return r; }
  const tail = `${r.spent ? ` Потрачено около $${r.spent.toFixed(3)}.` : ''}${r.left ? ` Осталось ${r.left}: запусти ещё раз.` : ''}${r.stopped ? ' ' + r.stopped + '.' : ''}`;
  const warned = (r.items || []).filter(x => x.warning);
  if (!bad) { if (!quiet) toast(`Нарисовано схем: ${r.ok} из ${r.tried}.${tail}${warned.length ? ` У ${warned.length} остались пересечения линий, посмотри их.` : ''}`, warned.length || r.left ? 'warn' : 'ok', 6000); return r; }
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(640px,94vw)"><h2>${ic('alert')} Схемы: ${r.ok} из ${r.tried} готово</h2>
    ${r.failed.length ? `<p class="small"><b>Не получилось (${r.failed.length}):</b></p><ul style="margin:4px 0 0 18px">${r.failed.map(x => `<li class="small" style="margin-bottom:6px"><b>${esc(x.line)}</b><br><span class="muted">${esc(x.error || '')} · попыток ${x.attempts}</span></li>`).join('')}</ul>` : ''}
    ${r.skip.length ? `<p class="small" style="margin-top:10px"><b>Нужен скриншот или фото (${r.skip.length}):</b> схему из блоков тут не нарисовать, вставь картинку сам.</p><ul style="margin:4px 0 0 18px">${r.skip.map(x => `<li class="small">${esc(x.line)}</li>`).join('')}</ul>` : ''}
    <div class="row" style="justify-content:flex-end;gap:8px;margin-top:14px">${r.failed.length ? `<button class="btn" id="fa-retry">${ic('refresh', 14)}Повторить неудачные</button>` : ''}<button class="btn primary" data-close>Понятно</button></div></div>`;
  document.body.appendChild(bg);
  bg.addEventListener('click', async e => {
    if (e.target === bg || e.target.closest('[data-close]')) bg.remove();
    if (e.target.closest('#fa-retry')) { bg.remove(); await makeAllFigures(kind, id, { ask: false }); }
  });
  return r;
}