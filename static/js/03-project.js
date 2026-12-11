'use strict';
// Учебный писатель: 03-project. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- проект ----------
let saveTimer = null;
function setSaved(state) {
  const el = $('#saved'); if (!el) return;
  el.innerHTML = state === 'saving' ? '<span class="spin dark"></span>Сохраняю' :
    state === 'err' ? '<span style="color:var(--err)">Не сохранено</span>' : ic('check', 15) + 'Сохранено';
}
function scheduleSave() { setSaved('saving'); clearTimeout(saveTimer); saveTimer = setTimeout(saveNow, 600); }
// на сервер уходят только изменённые поля и разделы: очередь и другое окно не затираются
const snapOf = o => JSON.parse(JSON.stringify(o));
function diffDoc(cur, snap, subkeys) {
  const out = {};
  for (const k of Object.keys(cur)) {
    if (subkeys.includes(k) && cur[k] && typeof cur[k] === 'object') {
      const ch = {}; const s = (snap && snap[k]) || {};
      for (const h of Object.keys(cur[k])) if (JSON.stringify(cur[k][h]) !== JSON.stringify(s[h])) ch[h] = cur[k][h];
      if (Object.keys(ch).length) out[k + '_patch'] = ch;
    } else if (!snap || JSON.stringify(cur[k]) !== JSON.stringify(snap[k])) out[k] = cur[k];
  }
  return out;
}
async function saveNow() {
  clearTimeout(saveTimer);
  await saveBg();
  if (!S.P) return;
  const P = S.P, body = diffDoc(P, S.Psnap && S.Psnap.id === P.id ? S.Psnap : null, ['sections', 'extras']);
  if (!Object.keys(body).length) { setSaved('ok'); return; }
  const sent = snapOf(P);
  try {
    const r = await api.put('/api/projects/' + P.id, body);
    for (const [a, b] of Object.entries(r.moved || {})) {  // план перенумеровали: тексты переехали
      if (P.sections[a] !== undefined && !P.sections[b]) { P.sections[b] = P.sections[a]; delete P.sections[a]; }
      if (sent.sections[a] !== undefined) { sent.sections[b] = sent.sections[a]; delete sent.sections[a]; }
      if (S.cur === a) S.cur = b;
    }
    S.Psnap = sent; setSaved('ok');
  } catch { setSaved('err'); }
}
const reparse = debounce(async () => { await parsePlan(); if (S.tab === 'plan') renderPlanPreview(); updateSteps(); }, 400);
async function parsePlan() { S.parsed = await api.post('/api/parse', { plan: S.P.plan, pages: S.P.pages }); }
const leaves = () => S.parsed.items.filter(i => i.leaf);
// статусы разделов словами: счётчик «Готово N из M» считает только «Готов»
const SEC_ST = { ready: ['Готов', 'ok'], short: ['Короткий', 'warn'], cut: ['Оборван', 'err'], wait: ['Ждёт данных', 'warn'], skip: ['Пропущен', 'muted'], empty: ['', ''] };
const END_OK = /[.!?…»)\]"':;]\s*$/;
function endsComplete(t) {
  t = (t || '').trimEnd(); if (!t) return true;
  const last = t.split('\n').pop().trim();
  if (t.endsWith('```') || /^(\||#|-|\*|•|\[|\d+[.)]\s)/.test(last)) return END_OK.test(last) || /^(\||#|\[)/.test(last) || last.length < 120;
  return END_OK.test(t);
}
function secStatus(h) {
  const t = S.P.sections[h] || '', it = leaves().find(i => i.heading === h) || {};
  const need = ((S.P.passport || {}).need || []).filter(f => f.section === h && !String(f.value || '').trim());
  if (!t.trim()) return S.skip.has(h) ? 'skip' : need.length ? 'wait' : 'empty';
  if (t.includes(PARTIAL_MARK) || /\[\[ОБРЕЗАНО/.test(t)) return 'cut';
  if (/\[нужны твои данные/i.test(t) || need.length) return 'wait';
  if (!['sources', 'keywords', 'defs', 'appendix'].includes(it.kind) && !endsComplete(t)) return 'cut';
  const target = (S.parsed.alloc || {})[h] || 0;
  if (target >= 100 && words(t) < target * 0.7) return 'short';
  return 'ready';
}
const doneCount = () => leaves().filter(i => secStatus(i.heading) === 'ready').length;

async function openProject(id, tab) {
  if (S.bg && S.bg.kind === 'p' && S.bg.doc.id === id && S.P !== S.bg.doc) { await saveNow(); S.P = S.bg.doc; S.Psnap = S.bg.snap; S.cur = S.running || S.cur; }
  else if (!S.P || S.P.id !== id) { await saveNow(); S.P = await api.get('/api/projects/' + id); S.Psnap = snapOf(S.P); S.cur = null; S.lastExport = null; }
  if (S.pendingCur) { S.cur = S.pendingCur; S.pendingCur = null; }
  await parsePlan();
  S.tab = tab;
  const P = S.P;
  main().innerHTML = `<div class="page wide">
    <div class="ph"><a class="btn ghost" href="#/works" title="К списку">${ic('back')}</a>
      <input class="name" id="pname" value="${esc(P.name || P.topic)}" placeholder="Название работы">
      <span class="badge accent">${esc(P.work_type)}</span><span id="st-slot"></span>
      <button class="btn sm" data-versions="project" data-btip="Назвать текущее состояние («черновик для сдачи»), сравнить любые две версии и вернуть старую">${ic('history', 15)}Версии</button>
      <span class="saved" id="saved">${ic('check', 15)}Сохранено</span></div>
    <div class="steps" id="steps"></div>
    <div id="tab"></div></div>`;
  $('#pname').oninput = e => { P.name = e.target.value; scheduleSave(); };
  statusSlot('project', P);
  updateSteps();
  S.ctx = 'project';
  ({ params: tabParams, plan: tabPlan, code: tabCode, text: tabText, export: tabExport, slides: tabSlides }[tab] || tabParams)();
}
function updateSteps() {
  const el = $('#steps'); if (!el || !S.P) return;
  const total = leaves().length, done = doneCount();
  const st = [
    ['params', 'Параметры', !!S.P.topic],
    ['plan', 'План', total > 0],
    ...(S.P.options && S.P.options.app ? [['code', `Программа${S.P.files.length ? ` · ${S.P.files.length}` : ''}`, S.P.files.length > 0]] : []),
    ['text', `Текст${total ? ` · ${done}/${total}` : ''}`, total > 0 && done === total],
    ['export', 'Оформление', !!S.lastExport],
    ['slides', `Презентация${S.P.slides && S.P.slides.length ? ` · ${S.P.slides.length}` : ''}`, !!(S.P.slides && S.P.slides.length)],
  ];
  el.innerHTML = st.map(([k, t, ok], i) => `<a href="#/p/${S.P.id}/${k}" class="${S.tab === k ? 'active' : ''} ${ok && S.tab !== k ? 'done' : ''}"><span class="n">${ok && S.tab !== k ? ic('check', 13) : i + 1}</span>${t}</a>`).join('');
}

// --- вкладка: параметры
function tabParams() {
  const root = $('#tab');
  root.innerHTML = paramsFields(S.P, false) + projectMemoryCard() + `<div class="row" style="justify-content:flex-end;margin-top:20px">
    <button class="btn big" data-mq-open>${ic('sparkles')}Сделать максимально качественно</button>
    <a class="btn primary big" href="#/p/${S.P.id}/plan">Дальше: план ${ic('arrow')}</a></div>`;
  bindProjectMemory();
  $('[data-mq-open]', root).onclick = async () => { await saveNow(); maxQualityModal(S.P.id); };
  bindFields(root, S.P, k => { scheduleSave(); if (k === 'pages') reparse(); if (k === 'options.app') updateSteps(); });
  bindManual(root, false);
  bindOcr(root, async text => { S.P.manual = (S.P.manual ? S.P.manual + '\n\n' : '') + 'Распознано с фото:\n' + text; S.P.manual_name = S.P.manual_name ? S.P.manual_name + ' + фото' : 'Распознано с фото'; await saveNow(); $('#manual-box', root).innerHTML = manualBox(S.P, false); });
}

// --- вкладка: план
function tabPlan() {
  const root = $('#tab'), P = S.P;
  root.innerHTML = `<div class="grid" style="grid-template-columns:1.25fr 1fr;align-items:start">
    <div class="card">
      <div class="card-h"><div><h2>План работы</h2><p>Каждый пункт с новой строки. Можно править руками: добавлять, удалять, переименовывать.</p></div></div>
      <label class="f"><span>Пожелания к плану <em>необязательно</em></span>
        <input class="in" data-bind="plan_wishes" value="${esc(P.plan_wishes)}" placeholder="Например: три главы, во второй главе отдельный подраздел про базу данных"></label>
      <div class="row" style="margin:14px 0"><button class="btn primary" id="gen-plan">${ic('sparkles')}${P.plan.trim() ? 'Составить заново' : 'Составить план'}</button>
        <button class="btn" id="plan-hist">${ic('history')}История плана</button>
        <span class="small muted" id="plan-hint">${P.plan.trim() ? 'Старый план заменится, написанные разделы с теми же названиями сохранятся.' : ''}</span></div>
      <textarea class="ta mono" id="plan" style="min-height:440px" placeholder="ВВЕДЕНИЕ&#10;1 Название главы&#10;1.1 Название подраздела&#10;...&#10;ЗАКЛЮЧЕНИЕ&#10;СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ">${esc(P.plan)}</textarea>
    </div>
    <div class="card" style="position:sticky;top:0">
      <div class="card-h"><div><h2>Структура</h2><p>Как приложение поняло план и сколько слов пойдёт на раздел.</p></div></div>
      <div id="plan-prev"></div>
      <div class="row" style="margin-top:16px"><span class="spacer"></span>${P.options && P.options.app ? `<a class="btn" href="#/p/${P.id}/code">${ic('code')}К программе</a>` : ''}<a class="btn primary" id="to-text" href="#/p/${P.id}/text">К тексту ${ic('arrow')}</a></div>
    </div></div>`;
  bindFields(root, P, scheduleSave);
  $('#plan').oninput = e => { P.plan = e.target.value; scheduleSave(); reparse(); };
  $('#gen-plan').onclick = genPlan;
  $('#plan-hist').onclick = () => historyModal('project', P.id, 'plan', 'План', P.plan, async v => { P.plan = v; $('#plan').value = v; await saveNow(); await parsePlan(); renderPlanPreview(); updateSteps(); });
  renderPlanPreview();
  if (S.autoPlan) { S.autoPlan = false; genPlan(); }
}
function renderPlanPreview() {
  const el = $('#plan-prev'); if (!el) return;
  const items = S.parsed.items;
  if (!items.length) { el.innerHTML = `<div class="note">План пока пуст. Нажми «Составить план» или впиши свой.</div>`; return; }
  const total = Object.values(S.parsed.alloc).reduce((a, b) => a + b, 0);
  el.innerHTML = `<div class="plan-prev">${items.map(i => `<div class="pp l${Math.min(i.level, 3)}">${!i.leaf ? '' : `<span class="st ${(S.P.sections[i.heading] || '').trim() ? 'done' : ''}" style="margin-top:6px"></span>`}<span>${esc(i.heading)}</span>
    ${i.leaf && S.parsed.alloc[i.heading] ? `<span class="w">~${fmt(S.parsed.alloc[i.heading])} сл.</span>` : ''}</div>`).join('')}</div>
    <div class="row small muted" style="margin-top:12px;border-top:1px solid var(--line);padding-top:12px">
    <span>${leaves().length} ${plural(leaves().length, 'раздел', 'раздела', 'разделов')} для написания</span><span class="spacer"></span><span>≈ ${fmt(total)} слов</span></div>`;
}
async function genPlan() {
  const P = S.P, btn = $('#gen-plan'), ta = $('#plan');
  if (S.busy) return;
  await saveNow();
  snap('project', P.id, 'plan', P.plan, 'до пересоставления');
  S.busy = 'plan'; S.abort = new AbortController();
  btn.disabled = true; btn.innerHTML = '<span class="spin"></span>Составляю план...';
  try {
    const txt = await streamPost('/api/stream/plan', { project_id: P.id, wishes: P.plan_wishes }, t => { if (ta) ta.value = t; }, S.abort.signal);
    P.plan = txt.split('\n').map(l => l.trim().replace(/^[*#\s]+|[*#\s]+$/g, '')).filter(Boolean).join('\n');
    if ($('#plan')) $('#plan').value = P.plan;
    await saveNow(); await parsePlan(); renderPlanPreview(); updateSteps();
    toast('План готов. Поправь его, если нужно, и переходи к тексту.', 'ok');
  } catch (e) {
    if (e.name !== 'AbortError') toast(esc(e.message), 'err', 7000);
    if ($('#plan')) $('#plan').value = P.plan;
  } finally {
    S.busy = null; S.abort = null;
    const b = $('#gen-plan'); if (b) { b.disabled = false; b.innerHTML = ic('sparkles') + 'Составить заново'; }
    refreshFoot();
  }
}

// --- вкладка: текст
function tabText() {
  const root = $('#tab'), P = S.P, ls = leaves();
  if (!ls.length) {
    root.innerHTML = `<div class="card empty"><div class="big-ico">${ic('list')}</div><h2>Сначала нужен план</h2>
      <p class="sub">Без плана непонятно, какие разделы писать.</p><a class="btn primary" href="#/p/${P.id}/plan">Перейти к плану</a></div>`;
    return;
  }
  if (!S.cur || !ls.find(i => i.heading === S.cur)) S.cur = (ls.find(i => !(P.sections[i.heading] || '').trim()) || ls[0]).heading;
  root.innerHTML = `<div class="ws">
    <div class="card toc">
      <div id="prog"></div>
      <div class="row" style="margin-top:12px" id="all-box"></div>
      <div id="passport-line"></div>
      <div class="toc-list" id="toc"></div>
    </div>
    <div class="card editor" id="editor"></div></div>`;
  renderToc(); renderEditor(); drawPassport();
}
function renderProgress() {
  const el = $('#prog'); if (!el) return;
  const total = leaves().length, done = doneCount();
  const w = Object.values(S.P.sections).reduce((a, t) => a + words(t), 0);
  el.innerHTML = `<div class="row" style="justify-content:space-between;margin-bottom:8px"><b>Готово ${done} из ${total}</b><span class="small muted">${fmt(w)} слов · ≈ ${Math.max(1, Math.round(w * 7 / 1800))} стр.</span></div>
    <div class="bar"><i style="width:${total ? done / total * 100 : 0}%"></i></div>
    ${done < total && S.busy !== 'all' ? `<div class="small muted" style="margin-top:8px" id="est-line">считаю стоимость…</div>` : ''}`;
  if (done < total && S.busy !== 'all') api.post('/api/estimate', { kind: 'project', id: S.P.id }).then(r => { const e = $('#est-line'); if (e) e.textContent = 'Осталось написать: ' + estLabel(r); }).catch(() => {});
  const box = $('#all-box');
  if (box) box.innerHTML = S.busy === 'all'
    ? `<div style="flex:1"><div class="row" style="gap:6px"><button class="btn stop" style="flex:1" id="stop-all" title="Прервать текущий раздел">${ic('stop')}Стоп</button>
        <button class="btn" style="flex:1" id="stop-after" ${S.stopAfter ? 'disabled' : ''}>${S.stopAfter ? 'Остановлюсь…' : 'После текущего'}</button></div>
        <label class="switch small" style="margin-top:10px"><input type="checkbox" id="follow" ${S.follow ? 'checked' : ''}><i></i>Следить за написанием</label>
        <div class="small muted" style="margin-top:6px">Пока пишется, можно открывать и править готовые разделы, менять пожелания и план.</div></div>`
    : `<button class="btn primary" style="flex:1" id="write-all" ${done === total || S.busy ? 'disabled' : ''}>${ic('sparkles')}${done ? 'Дописать остальное' : 'Написать всю работу'}</button>`;
  const wa = $('#write-all'), sa = $('#stop-all'), saf = $('#stop-after'), fl = $('#follow');
  if (wa) wa.onclick = writeAll;
  if (sa) sa.onclick = () => { S.stopAll = true; if (S.abort) S.abort.abort(); };
  if (saf) saf.onclick = () => { S.stopAfter = true; renderProgress(); toast('Остановлюсь, когда допишу текущий раздел', '', 2500); };
  if (fl) fl.onchange = e => { S.follow = e.target.checked; if (S.follow && S.running) { S.cur = S.running; renderToc(); renderEditor(); } };
}
function renderToc() {
  renderProgress();
  const el = $('#toc'); if (!el) return;
  el.innerHTML = S.parsed.items.map(i => {
    if (!i.leaf) return `<div class="ti grp">${esc(i.heading)}</div>`;
    const done = (S.P.sections[i.heading] || '').trim(), st = secStatus(i.heading);
    const run = S.running === i.heading, skip = S.skip.has(i.heading), fail = S.failed.has(i.heading);
    const tag = run ? 'пишу…' : fail ? 'ошибка' : st === 'ready' ? fmt(words(done)) : st !== 'empty' ? SEC_ST[st][0] : S.busy === 'all' ? 'в очереди' : '';
    return `<div class="ti ${i.level > 1 ? 'child' : ''} ${S.cur === i.heading ? 'on' : ''}" data-h="${esc(i.heading)}" style="${skip ? 'opacity:.55;text-decoration:line-through' : ''}">
      <span class="st ${run ? 'run' : st === 'ready' ? 'done' : st !== 'empty' ? 'st-' + SEC_ST[st][1] : ''}" style="${fail ? 'background:var(--err)' : ''}"></span><span>${esc(i.heading)}</span>
      <span class="w ${st !== 'ready' && st !== 'empty' ? 'w-' + SEC_ST[st][1] : ''}">${tag}</span></div>`;
  }).join('');
  el.onclick = e => {
    const t = e.target.closest('[data-h]');
    if (!t) return;
    S.cur = t.dataset.h;
    if (S.busy === 'all' && S.cur !== S.running) S.follow = false;  // пользователь сам выбрал раздел: не перескакиваем
    renderToc(); renderEditor();
  };
}
function renderEditor() {
  const el = $('#editor'); if (!el) return;
  const P = S.P, h = S.cur, it = leaves().find(i => i.heading === h);
  const txt = P.sections[h] || '', target = S.parsed.alloc[h];
  const busyHere = S.running === h;
  el.innerHTML = `
    <div class="ed-h"><div style="flex:1"><h2>${esc(h)}</h2>
      <div class="stats" id="ed-stats"></div></div>
      <div class="tools">
        ${S.busy === 'all' && !busyHere && !txt.trim() ? `<button class="btn" id="ed-skip">${S.skip.has(h) ? ic('refresh') + 'Вернуть в очередь' : ic('x') + 'Пропустить'}</button>` : ''}
        ${busyHere ? `<button class="btn stop" id="ed-stop">${ic('stop')}${S.busy === 'all' ? 'Прервать раздел' : 'Остановить'}</button>` : `
        <button class="btn primary" id="ed-write" ${S.busy ? 'disabled' : ''}>${ic(txt.trim() ? 'refresh' : 'sparkles')}${txt.trim() ? 'Написать заново' : 'Написать раздел'}</button>
        <button class="btn" id="ed-style" ${!txt.trim() || S.busy || it.kind === 'sources' ? 'disabled' : ''}>${ic('wand')}Стилизовать</button>
        ${it.kind === 'sources' ? `<button class="btn" id="ed-real" ${S.busy ? 'disabled' : ''} title="Подобрать через поиск в интернете, со ссылками и датой обращения">${ic('globe')}Реальные источники</button>
          <button class="btn" id="ed-db" ${S.busy ? 'disabled' : ''} data-btip="OpenAlex и КиберЛенинка: настоящие статьи с DOI или ссылкой. Бесплатно, без модели.">${ic('book')}Из научных баз</button>
          <button class="btn" id="ed-refs" data-btip="Каждая [n] ведёт на номер из списка, каждый источник упомянут, нумерация по порядку упоминания. Без интернета.">${ic('check2')}Проверить ссылки</button>`
          : `<button class="btn" id="ed-var" ${!txt.trim() || S.busy ? 'disabled' : ''} title="Написать другой вариант и сравнить">${ic('copy')}Вариант Б</button>`}`}
      </div></div>
    ${S.busy === 'all' && !busyHere && !txt.trim() ? `<div class="note">Раздел ещё в очереди. Впиши пожелания сейчас: они применятся, когда дойдёт очередь.</div>` : ''}
    <label class="f"><span>Пожелания к этому разделу <em>учтутся при написании и стилизации</em></span>
      <input class="in" id="ed-wish" value="${esc(P.section_wishes[h] || '')}" placeholder="Например: добавь сравнение трёх СУБД в виде перечня, приведи пример SQL-запроса"></label>
    <textarea class="ta body" id="ed-body" placeholder="Текст раздела появится здесь. Можно писать и править вручную.">${esc(txt)}</textarea>
    <div class="row">
      <button class="btn sm" id="ed-check" ${!txt.trim() ? 'disabled' : ''}>${ic('search', 15)}Найти штампы</button>
      <button class="btn sm" id="ed-copy" ${!txt.trim() ? 'disabled' : ''}>${ic('copy', 15)}Копировать</button>
      <button class="btn sm" id="ed-hist">${ic('history', 15)}История</button>
      <button class="btn sm" id="ed-fig" title="Нарисовать схему или график и вставить в раздел">${ic('image', 15)}Схема</button>
      <span class="spacer"></span>
      ${navBtns(h)}
      <button class="btn sm ghost danger" id="ed-clear" ${!txt.trim() || S.busy ? 'disabled' : ''}>${ic('trash', 15)}Очистить</button></div>
    <div id="ed-hl"></div>`;
  updateEdStats();
  const body = $('#ed-body');
  body.oninput = () => { P.sections[h] = body.value; scheduleSave(); updateEdStats(); updateTocItem(h); };
  $('#ed-wish').oninput = e => { P.section_wishes[h] = e.target.value; scheduleSave(); };
  const w = $('#ed-write'), s = $('#ed-style'), st = $('#ed-stop');
  if (w) w.onclick = async () => {
    if ((P.sections[h] || '').trim() && !(await confirmBox('Написать раздел заново?', 'Текущий текст раздела будет заменён новым.', 'Написать заново'))) return;
    writeSection(h);
  };
  if (s) s.onclick = () => styleSection(h);
  if (st) st.onclick = () => { if (S.abort) S.abort.abort(); };
  const vb = $('#ed-var'); if (vb) vb.onclick = () => variantModal(h);
  const rb = $('#ed-real'); if (rb) rb.onclick = async () => {
    if (S.settings && S.settings.api_format === 'openai') { toast('Поиск в интернете работает только в формате Anthropic', 'warn', 5000); return; }
    if ((P.sections[h] || '').trim() && !(await confirmBox('Подобрать заново?', 'Текущий список заменится найденными источниками. Старый останется в «Истории».', 'Подобрать'))) return;
    const was = P.options.real_sources; P.options.real_sources = true;
    await writeSection(h); P.options.real_sources = was; scheduleSave();
  };
  const db = $('#ed-db'); if (db) db.onclick = () => sourcesDbModal(h);
  const rf = $('#ed-refs'); if (rf) rf.onclick = () => refsModal();
  const sk = $('#ed-skip');
  if (sk) sk.onclick = () => { S.skip.has(h) ? S.skip.delete(h) : S.skip.add(h); renderToc(); renderEditor(); };
  $('#ed-copy').onclick = () => { navigator.clipboard.writeText(body.value).then(() => toast('Скопировано', 'ok', 1800)); };
  $('#ed-fig').onclick = () => figureAddModal('project', P.id, h, line => {
    const b = $('#ed-body'); const pos = b.selectionStart || b.value.length;
    b.value = b.value.slice(0, pos) + (pos && b.value[pos - 1] !== '\n' ? '\n' : '') + line + '\n' + b.value.slice(pos);
    P.sections[h] = b.value; saveNow(); updateEdStats();
  });
  $('#ed-hist').onclick = () => historyModal('project', P.id, 'sections:' + h, h, P.sections[h] || '', async v => { P.sections[h] = v; await saveNow(); renderToc(); renderEditor(); updateSteps(); });
  $('#ed-check').onclick = async () => {
    const r = await api.post('/api/stamps', { text: body.value });
    $('#ed-hl').innerHTML = stampsView(body.value, r, true);
  };
  $('#ed-clear').onclick = async () => {
    if (await confirmBox('Очистить раздел?', 'Текст раздела будет удалён.', 'Очистить', true)) { P.sections[h] = ''; await saveNow(); renderToc(); renderEditor(); updateSteps(); }
  };
  $$('[data-go]', el).forEach(b => b.onclick = () => { S.cur = b.dataset.go; renderToc(); renderEditor(); });
}
function navBtns(h) {
  const ls = leaves(), i = ls.findIndex(x => x.heading === h);
  const prev = ls[i - 1], next = ls[i + 1];
  return `${prev ? `<button class="btn sm ghost" data-go="${esc(prev.heading)}">← Назад</button>` : ''}${next ? `<button class="btn sm ghost" data-go="${esc(next.heading)}">Дальше →</button>` : ''}`;
}
function updateEdStats() {
  const el = $('#ed-stats'); if (!el) return;
  const t = $('#ed-body') ? $('#ed-body').value : '', target = S.parsed.alloc[S.cur], n = words(t);
  const it = leaves().find(i => i.heading === S.cur);
  const dashes = it && ['sources', 'defs'].includes(it.kind) ? 0 : (t.match(/[—–]/g) || []).length;
  el.innerHTML = `<span class="badge ${target && n >= target * 0.85 ? 'ok' : ''}">${fmt(n)}${target ? ' / ' + fmt(target) : ''} слов</span>
    ${dashes ? `<span class="badge warn">тире: ${dashes}</span>` : ''}
    ${S.running === S.cur ? '<span class="badge accent"><span class="spin dark" style="width:11px;height:11px"></span>пишу...</span>' : ''}`;
}
function updateTocItem(h) {
  const el = $(`#toc [data-h="${CSS.escape(h)}"]`); if (!el) return;
  const t = (S.P.sections[h] || '').trim();
  { const st0 = secStatus(h); $('.st', el).className = 'st ' + (S.running === h ? 'run' : st0 === 'ready' ? 'done' : st0 !== 'empty' ? 'st-' + SEC_ST[st0][1] : ''); }
  $('.w', el).textContent = S.running === h ? 'пишу…' : t ? fmt(words(t)) : '';
}
async function writeSection(h, fromAll = false, P = S.P, kindOf = it_kind) {
  await saveNow();
  S.running = h; if (!fromAll) S.busy = 'one';
  S.abort = new AbortController();
  if (S.P === P) { if (S.cur === h) renderEditor(); updateTocItem(h); renderProgress(); }
  const old = P.sections[h] || '';
  snap('project', P.id, 'sections:' + h, old, 'до перегенерации');
  try {
    const real = kindOf(h) === 'sources' && P.options && P.options.real_sources && S.settings && S.settings.api_format !== 'openai';
    const txt = await streamPost(real ? '/api/stream/sources_search' : '/api/stream/section',
      { project_id: P.id, heading: h, wishes: P.section_wishes[h] || '', style_after: ((S.settings || {}).quality || {}).style_after !== false },
      t => {
        if (S.cur === h && S.P === P && $('#ed-body')) { const b = $('#ed-body'); const atEnd = b.scrollTop + b.clientHeight >= b.scrollHeight - 40; b.value = t; if (atEnd) b.scrollTop = b.scrollHeight; updateEdStats(); }
        partialSave(P.id, h, t);  // окно закроют посреди генерации, а оплаченный текст останется
      },
      S.abort.signal);
    partialSave.cancel();
    P.sections[h] = await cleanText(cleanSection(txt, h), ['sources', 'defs'].includes(kindOf(h)));
    if (kindOf(h) === 'sources') {  // SRC-01: список сразу сверяется с каталогами в фоне, итог виден в Центре качества
      saveNow().then(() => api.post(`/api/projects/${P.id}/sources_verify`, {})).then(v => {
        if (v.counts.missing) toast(`Список литературы: не найдено в каталогах ${v.counts.missing} из ${v.items.length}. Открой «Ссылки», чтобы посмотреть.`, 'warn', 8000);
      }).catch(() => {});
    }
    await saveNow();
    return true;
  } catch (e) {
    if (e.partial) { P.sections[h] = cleanSection(e.partial, h); await saveNow(); }
    else P.sections[h] = old;
    if (e.name !== 'AbortError') toast(esc(e.message), 'err', 8000);
    else if (fromAll && !S.stopAll) { S.skip.add(h); toast(`Раздел «${esc(h)}» прерван и пропущен`, '', 2500); }
    return false;
  } finally {
    S.running = null; if (!fromAll) { S.busy = null; S.abort = null; }
    if (S.P === P) { if ($('#editor')) { if (S.cur === h) renderEditor(); renderToc(); } updateSteps(); }
    refreshFoot();
  }
}
const it_kind = h => (leaves().find(i => i.heading === h) || {}).kind;
async function cleanText(t, sources = false) {
  try { return (await api.post('/api/clean', { text: t, sources })).text; } catch { return t; }
}
const PARTIAL_MARK = '⟦раздел не дописан⟧';
const isUnfinished = t => !(t || '').trim() || (t || '').includes(PARTIAL_MARK);
const partialSave = (() => {
  let last = 0, timer = null;
  const f = (pid, h, t) => {
    clearTimeout(timer);
    const run = () => { last = Date.now(); api.post(`/api/projects/${pid}/section`, { heading: h, text: t + '\n\n' + PARTIAL_MARK }).catch(() => {}); };
    if (Date.now() - last > 4000) run(); else timer = setTimeout(run, 4000);
  };
  f.cancel = () => clearTimeout(timer);
  return f;
})();
function nextPending() {
  // «Ждёт данных» не пишем, пока пользователь не заполнит форму «Нужно от тебя»; оборванные переписываем
  S.recut = S.recut || new Set();  // оборванный раздел переписываем один раз, без бесконечного круга
  const h = S.parsed.order.find(h => (isUnfinished(S.P.sections[h]) || (secStatus(h) === 'cut' && !S.recut.has(h))) && secStatus(h) !== 'wait' && !S.skip.has(h) && !S.failed.has(h));
  if (h && secStatus(h) === 'cut') S.recut.add(h);
  return h;
}
async function writeAll() {
  if (S.busy) return;
  if (!(await profileGate(S.P.work_type === 'Научная статья' ? 'article' : 'project'))) return;
  if (!(S.P.passport || {}).at && !(await ensurePassport())) return;
  S.busy = 'all'; S.stopAll = false; S.stopAfter = false; S.failed = new Set();
  S.follow = S.follow !== false;
  renderProgress(); if ($('#editor')) renderEditor();
  let n = 0;
  // своя работа и свой план: если уйти на другую страницу, раздел за разделом пишется дальше в фоне
  const P = S.P, plan = S.parsed;
  const here = () => S.P === P;
  const kinds = h => ((here() ? S.parsed : plan).items.find(i => i.heading === h) || {}).kind;
  const pending = () => (here() ? S.parsed : plan).order.find(h => isUnfinished(P.sections[h]) && !S.skip.has(h) && !S.failed.has(h));
  while (true) {
    if (S.stopAll || S.stopAfter) break;
    const h = pending();  // очередь пересчитывается каждый раз: правки плана и пропуски применяются сразу
    if (!h) break;
    if (here()) { if ($('#editor') && S.follow) { S.cur = h; renderToc(); renderEditor(); } else renderToc(); }
    const ok = await writeSection(h, true, P, kinds);
    if (!ok) { if (S.stopAll) break; S.failed.add(h); continue; }
    n++;
  }
  const all = plan.items.filter(i => i.leaf), finished = all.every(i => (P.sections[i.heading] || '').trim() && !isUnfinished(P.sections[i.heading]));
  await saveNow();
  S.busy = null; S.abort = null;
  if (here() && $('#editor')) { renderToc(); renderEditor(); }
  if (finished) { toast(`«${P.topic}»: работа написана целиком. Проверь разделы и переходи к оформлению.`, 'ok', 6000); notifyDone('Работа написана', `«${P.topic}»: все разделы готовы`, true); }
  else if (S.stopAll || S.stopAfter) toast(`Остановлено. Написано разделов: ${n}`, '');
  else if (S.failed.size) toast(`Готово, но ${S.failed.size} ${plural(S.failed.size, 'раздел', 'раздела', 'разделов')} не удалось написать. Нажми «Дописать остальное».`, 'warn', 7000);
  if (here() && (finished || !S.stopAll)) {
    const need = ((P.passport || {}).need || []).filter(f => !String(f.value || '').trim());
    if (need.length) setTimeout(() => passportModal(true), 600);  // одна форма «Нужно от тебя» вместо вопросов по разделам
    else if (typeof autoQuality === 'function') autoQuality('project', P.id);  // прогон «Качества» сразу после генерации
  }
}
async function styleSection(h) {
  const P = S.P, src = P.sections[h] || '';
  snap('project', P.id, 'sections:' + h, src, 'до стилизации');
  await saveNow();
  S.running = h; S.busy = 'one'; S.abort = new AbortController();
  renderEditor(); updateTocItem(h);
  try {
    const out = await streamPost('/api/stream/rewrite', { text: src, wishes: P.section_wishes[h] || '', project_id: P.id },
      t => { const b = $('#ed-body'); if (S.cur === h && b) { b.value = t; updateEdStats(); } }, S.abort.signal);
    P.sections[h] = await cleanText(out.trim()); await saveNow();
    toast('Раздел переписан', 'ok', 2500);
  } catch (e) {
    P.sections[h] = src;
    if (e.name !== 'AbortError') toast(esc(e.message), 'err', 7000);
  } finally { S.running = null; S.busy = null; S.abort = null; renderEditor(); renderToc(); refreshFoot(); }
}

// --- вкладка: оформление
function tabExport() {
  const root = $('#tab'), P = S.P, T = P.title, E = P.export;
  const isArticle = P.work_type === 'Научная статья';
  const total = leaves().length, done = doneCount();
  const w = Object.values(P.sections).reduce((a, t) => a + words(t), 0);
  root.innerHTML = `<div class="grid" style="grid-template-columns:1.4fr 1fr;align-items:start">
    ${isArticle ? `<div class="card"><div class="card-h"><div><h2>Оформление статьи</h2><p>Без титульного листа и содержания, как принято в журналах и сборниках РИНЦ.</p></div></div>
      <ol class="small" style="line-height:1.9;margin:0;padding-left:20px"><li>УДК (из раздела «Ключевые слова» или поля ниже)</li><li>Название статьи заглавными</li><li>Авторы с аффилиацией</li><li>Аннотация и ключевые слова</li><li>Текст статьи без разрывов страниц</li><li>Список литературы</li><li>Блок на английском: Title, Authors, Abstract, Keywords</li></ol>
      <label class="f" style="margin-top:14px"><span>УДК <em>если пусто, возьмётся из сгенерированного раздела</em></span><input class="in" data-bind="article.udk" value="${esc((P.article || {}).udk || '')}" placeholder="Например: 004.43"></label>
      <div class="small" style="color:var(--warn);margin-top:6px">УДК, предложенный моделью, ни с чем не сверяется. Проверь код по классификатору УДК (например, на udcsummary.info или teacode.com): журналы возвращают статьи с неверным УДК.</div>
      <label class="f" style="margin-top:12px"><span>Авторы <em>каждый с новой строки</em></span><textarea class="ta" rows="3" data-bind="article.authors">${esc((P.article || {}).authors || '')}</textarea></label></div>` : `<div class="card">
      <div class="card-h"><div><h2>Титульный лист</h2><p>${(() => { const F = (S.settings && S.settings.format) || {}; return `Оформление из «Настроек»: ${esc(F.font || 'Times New Roman')} ${esc(F.size || 14)}, интервал ${esc(F.spacing || 1.5)}, поля ${esc(F.left || 30)}/${esc(F.right || 15)}/${esc(F.top || 20)}/${esc(F.bottom || 20)} мм.`; })()} Изменения здесь касаются только этой работы.</p></div></div>
      <div class="grid g2">
        <label class="f" style="grid-column:1/-1"><span>Министерство</span><input class="in" data-bind="title.ministry" value="${esc(T.ministry || '')}" placeholder="Например: Министерство науки и высшего образования Российской Федерации"></label>
        <label class="f" style="grid-column:1/-1"><span>Учебное заведение <em>каждая строка отдельно</em></span>
          <textarea class="ta" rows="3" data-bind="title.university" placeholder="Например: ФГБОУ ВО «Кубанский государственный технологический университет»">${esc(T.university)}</textarea></label>
        <label class="f"><span>Факультет или институт</span><input class="in" data-bind="title.faculty" value="${esc(T.faculty || '')}"></label>
        <label class="f"><span>Направление или специальность</span><input class="in" data-bind="title.specialty" value="${esc(T.specialty || '')}" placeholder="09.03.04 Программная инженерия"></label>
        <label class="f"><span>Кафедра</span><input class="in" data-bind="title.department" value="${esc(T.department)}"></label>
        <label class="f"><span>Руководитель</span><input class="in" data-bind="title.supervisor" value="${esc(T.supervisor)}" placeholder="доцент Иванов И.И."></label>
        <label class="f"><span>Студент</span><input class="in" data-bind="title.student" value="${esc(T.student)}" placeholder="Фамилия И.О."></label>
        <label class="f"><span>Группа</span><input class="in" data-bind="title.group" value="${esc(T.group)}"></label>
        <label class="f"><span>Город</span><input class="in" data-bind="title.city" value="${esc(T.city)}"></label>
        <label class="f"><span>Год <em>пусто = год сборки</em></span><input class="in" data-bind="title.year" value="${esc(T.year)}" placeholder="${new Date().getFullYear()}"></label>
        <label class="f"><span>Подпись</span><select class="in" data-bind="title.gender"><option value="" ${T.gender !== 'f' ? 'selected' : ''}>Выполнил: студент</option><option value="f" ${T.gender === 'f' ? 'selected' : ''}>Выполнила: студентка</option></select></label>
        ${['Отчёт по практике', 'ВКР', 'Дипломная работа'].includes(P.work_type) ? `
        <label class="f"><span>Руководитель от организации</span><input class="in" data-bind="title.org_supervisor" value="${esc(T.org_supervisor || '')}"></label>
        <label class="f"><span>Заведующий кафедрой</span><input class="in" data-bind="title.head" value="${esc(T.head || '')}"></label>
        <label class="f"><span>Нормоконтролёр</span><input class="in" data-bind="title.normcontrol" value="${esc(T.normcontrol || '')}"></label>` : ''}
      </div>${titleTools('project')}
    </div>`}
    <div>
      <div class="card">
        <h2>Готовность</h2>
        <div class="row" style="margin:12px 0 8px;justify-content:space-between"><span>Разделов ${done} из ${total}</span><span class="muted">${fmt(w)} слов · ≈ ${Math.max(1, Math.round(w * 7 / 1800))} стр.</span></div>
        <div class="bar"><i style="width:${total ? done / total * 100 : 0}%"></i></div>
        ${done < total ? `<div class="note warn" style="margin-top:14px">Не все разделы написаны: пустые попадут в файл только заголовками.</div>` : ''}
      </div>
      <div class="card">
        <h2 style="margin-bottom:14px">Что включить</h2>
        <div class="grid" style="gap:12px">
          ${isArticle ? '' : `<label class="switch"><input type="checkbox" data-bind="export.title" ${E.title ? 'checked' : ''}><i></i>Титульный лист</label>
          <label class="switch"><input type="checkbox" data-bind="export.toc" ${E.toc ? 'checked' : ''}><i></i>Содержание с номерами страниц</label>`}
          <label class="switch"><input type="checkbox" data-bind="export.fix" ${E.fix ? 'checked' : ''}><i></i>Убрать длинные тире из текста</label>
          ${isArticle ? '' : `<label class="switch" data-btip="Многие технические кафедры требуют пояснительную записку курсового проекта в рамке со штампом: на листе содержания большой штамп (форма 2), дальше малый (форма 2а). Номер листа и число листов Word посчитает сам."><input type="checkbox" data-bind="export.frame" id="ex-frame" ${E.frame ? 'checked' : ''}><i></i>Рамка и штамп по ГОСТ 2.104</label>
          <div id="frame-opts" style="display:${E.frame ? 'grid' : 'none'};gap:8px;padding-left:44px">
            <label class="f"><span>Обозначение документа <em>шифр из методички</em></span><input class="in" data-bind="export.designation" value="${esc(E.designation || '')}" placeholder="Например: КП.09.03.04.025.ПЗ"></label>
            <div class="grid g2" style="gap:8px"><label class="f"><span>Н. контр.</span><input class="in" data-bind="export.norm" value="${esc(E.norm || '')}" placeholder="Фамилия И.О."></label>
            <label class="f"><span>Утв.</span><input class="in" data-bind="export.head" value="${esc(E.head || '')}" placeholder="Зав. кафедрой"></label></div>
            <label class="f"><span>Организация в штампе</span><input class="in" data-bind="export.org" value="${esc(E.org || '')}" placeholder="Например: КубГТУ, гр. 25-КБ-ПР4"></label></div>`}
        </div>
        <button class="btn primary big" id="do-export" style="width:100%;margin-top:20px">${ic('download')}Собрать Word-файл</button>
        <div class="row" style="gap:8px;margin-top:8px"><a class="btn" style="flex:1" href="#/quality?project=${P.id}">${ic('shield')}Проверка качества</a><button class="btn" style="flex:1" data-mq-open2>${ic('sparkles')}Максимально качественно</button></div>
        <div id="export-res" style="margin-top:14px">${S.lastExport ? exportRes(S.lastExport) : ''}</div>
      </div>
      ${zipCard('project')}
    </div></div>
    ${extrasCard()}
    ${figuresCard('project')}
    <div class="grid g2 pair" style="margin-top:18px">${checklistCard()}${remarksCard('project')}</div>
    <div class="grid g2 pair" style="margin-top:18px">${defsCard()}${trainerCard('project')}</div>
    <div style="margin-top:18px">${plagCard()}</div>`;
  bindZip('project'); bindRemarks('project'); bindDefs(); bindTrainer('project'); bindFigures('project'); bindChecklist(); bindPlag();
  $('[data-mq-open2]').onclick = async () => { await saveNow(); maxQualityModal(P.id); };
  bindFields(root, P, k => { scheduleSave(); syncProfile(k, P.title); if (k === 'export.frame') $('#frame-opts').style.display = P.export.frame ? 'grid' : 'none'; });
  bindExtras(root);
  $('#do-export').onclick = async () => {
    const b = $('#do-export'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Собираю...';
    try {
      await saveNow();
      S.lastExport = await api.post(`/api/projects/${P.id}/export`);
      $('#export-res').innerHTML = exportRes(S.lastExport); updateSteps();
    } catch (e) { toast(esc(e.message), 'err'); }
    finally { b.disabled = false; b.innerHTML = ic('download') + 'Собрать Word-файл'; }
  };
  root.addEventListener('click', openHandler);
}
function warnBox(r) {
  const w = (r && r.warnings) || [];
  return w.length ? `<div class="note warn" style="margin-top:10px;display:block"><b>В файле остались недоделки</b><ul style="margin:6px 0 0 18px">${w.map(x => `<li>${esc(x)}</li>`).join('')}</ul></div>` : '';
}
function exportRes(r, wordNote = true) {
  return warnBox(r) + `<div class="export-res"><div class="ico">${ic('file', 22)}</div>
    <div style="flex:1;min-width:0"><b style="word-break:break-all">${esc(r.filename)}</b><div class="small muted">в папке «Готовые работы»</div></div></div>
    <div class="row wrap" style="margin-top:10px">
      <button class="btn sm primary" data-openpath="${esc(r.path)}">${ic('open', 15)}Открыть</button>
      <button class="btn sm" data-openfolder="${esc(r.path)}">${ic('folder', 15)}Папка</button>
      <a class="btn sm" href="/api/download?name=${encodeURIComponent(r.filename)}" download>${ic('download', 15)}Скачать копию</a>
      ${/\.docx$/i.test(r.filename) ? `<button class="btn sm" data-pdf="${esc(r.filename)}">${ic('file', 15)}PDF</button>` : ''}</div><div data-pdf-res></div>
    ${wordNote ? '<div class="small muted" style="margin-top:8px">Word спросит про обновление полей: нажми «Да», и содержание заполнится.</div>' : ''}`;
}
async function openHandler(e) {
  const pdf = e.target.closest('[data-pdf]');
  if (pdf) {
    const label = pdf.innerHTML; pdf.disabled = true; pdf.innerHTML = '<span class="spin"></span>PDF...';
    try {
      const r = await api.post('/api/pdf', { filename: pdf.dataset.pdf });
      const box = pdf.parentElement.parentElement.querySelector('[data-pdf-res]') || pdf.parentElement;
      box.insertAdjacentHTML('beforeend', `<div class="row" style="margin-top:8px"><span class="badge ok">PDF готов</span><button class="btn sm" data-openpath="${esc(r.path)}">${ic('open', 14)}Открыть PDF</button></div>`);
    } catch (er) { toast(esc(er.message), 'err', 7000); }
    finally { pdf.disabled = false; pdf.innerHTML = label; }
    return;
  }
  const a = e.target.closest('[data-openpath],[data-openfolder]');
  if (!a) return;
  const r = await api.post('/api/open', a.dataset.openpath ? { path: a.dataset.openpath } : { path: a.dataset.openfolder, folder: true });
  if (!r.ok) toast('Не удалось открыть: ' + esc(r.message), 'err');
}
