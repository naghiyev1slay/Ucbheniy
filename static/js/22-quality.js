// Раздел «Качество»: все проверки одним прогоном, одна карточка «Найдено N проблем, M критичных»,
// список по тяжести, у каждой проблемы «Исправить», внизу «Исправить всё». Подробности по клику.
const Q_GROUPS = { clean: 'Чистка текста', facts: 'Сверка фактов и связей', plagiat: 'Антиплагиат', teacher: 'Взгляд преподавателя' };

async function renderQuality() {
  S.P = null; S.L = null; S.D = null;
  const [works, labs, decks] = await Promise.all([api.get('/api/projects'), api.get('/api/labs'), api.get('/api/decks').catch(() => [])]);
  const q = new URLSearchParams((location.hash.split('?')[1] || ''));
  const sel = q.get('project') ? 'project:' + q.get('project') : q.get('lab') ? 'lab:' + q.get('lab') : q.get('deck') ? 'deck:' + q.get('deck')
    : (works[0] ? 'project:' + works[0].id : labs[0] ? 'lab:' + labs[0].id : '');
  const qs = (S.settings || {}).quality || {};
  main().innerHTML = `<div class="page"><div class="ph"><div class="name">Качество</div></div>
    <p class="muted" style="margin:-6px 0 14px">Все проверки одним прогоном. Сразу после генерации он запускается сам.</p>
    <div class="row" style="gap:8px"><select class="in" id="qc-doc" style="flex:1">
      ${works.map(w => `<option value="project:${w.id}" ${sel === 'project:' + w.id ? 'selected' : ''}>Работа: ${esc(w.name || w.topic || 'без названия')}</option>`).join('')}
      ${labs.map(l => `<option value="lab:${l.id}" ${sel === 'lab:' + l.id ? 'selected' : ''}>Лабораторная: ${esc(l.name || (l.number ? 'ЛР ' + l.number : 'без названия'))}</option>`).join('')}
      ${(decks || []).map(d => `<option value="deck:${d.id}" ${sel === 'deck:' + d.id ? 'selected' : ''}>Презентация: ${esc(d.name || d.topic || 'без названия')}</option>`).join('')}</select>
      <button class="btn primary" id="qc-go">${ic('shield')}Проверить</button></div>
    <div id="qc-out" style="margin-top:16px"></div>
    <details class="card qc-more"><summary><b>Дополнительно</b></summary>
      <div class="grid g2" style="gap:10px;margin-top:10px">
        <label class="switch"><input type="checkbox" data-qs="style_after" ${qs.style_after !== false ? 'checked' : ''}><i></i>Стилизовать после написания</label>
        <label class="switch"><input type="checkbox" data-qs="auto_run" ${qs.auto_run !== false ? 'checked' : ''}><i></i>Проверять сразу после генерации</label>
        <label class="switch"><input type="checkbox" data-qs="teacher" ${qs.teacher !== false ? 'checked' : ''}><i></i>Сверка связей и взгляд преподавателя моделью</label>
        <label class="switch"><input type="checkbox" data-qs="seed" ${qs.seed !== false ? 'checked' : ''}><i></i>Одинаковые случайные данные в лабах (по варианту)</label>
        <label class="switch" data-btip="Экспертные инструкции (исследователь, автор, методолог, проверка источников и другие) подклеиваются к запросам по типу работы и этапу. Список в «Настройки» → «Дополнительно»"><input type="checkbox" data-qs="skills" ${qs.skills !== false ? 'checked' : ''}><i></i>Academic Skills в запросах</label>
        <label class="f"><span>Нужная оригинальность, %</span><input class="in" type="number" min="50" max="99" data-qs="plagiat_target" value="${qs.plagiat_target || 80}"></label>
        <label class="f"><span>Уровень кода в лабах</span><select class="in" data-qs="code_level">${[['auto', 'по курсу из профиля'], ['1', '1 курс'], ['3', '3 курс'], ['as_is', 'как есть']].map(([v, n]) => `<option value="${v}" ${String(qs.code_level || 'auto') === v ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
      </div></details></div>`;
  $$('[data-qs]').forEach(x => x.onchange = async () => {
    const v = x.type === 'checkbox' ? x.checked : x.value;
    S.settings = await api.put('/api/settings', { quality: { [x.dataset.qs]: x.type === 'number' ? +v : v } });
    toast('Сохранено', 'ok', 1200);
  });
  $('#qc-go').onclick = () => qualityRun(true);
  $('#qc-doc').onchange = () => qualityRun(false);
  $('#qc-out').onclick = qualityClick;
  if (sel) qualityRun(false);
}

function qDoc() { const v = ($('#qc-doc') || {}).value || ''; const [kind, id] = v.split(':'); return { kind, id }; }

async function qualityRun(deep) {
  const { kind, id } = qDoc(); if (!id) return;
  const out = $('#qc-out'); out.innerHTML = '<div class="card"><span class="spin"></span> Проверяю...</div>';
  try {
    let r = await api.get(`/api/q/${kind}/${id}`);
    drawQuality(r);
    const qs = r.settings || {};
    if (kind !== 'deck' && qs.teacher !== false && (deep || !r.deep_at || r.deep_stale)) {
      const st = $('#qc-deep'); if (st) st.innerHTML = '<span class="spin"></span> Сверяю связи и читаю глазами преподавателя...';
      try { await api.post(`/api/q/${kind}/${id}/deep`); r = await api.get(`/api/q/${kind}/${id}`); drawQuality(r); }
      catch (e) { const s2 = $('#qc-deep'); if (s2) s2.textContent = 'Проверка моделью не прошла: ' + e.message; }
    }
  } catch (e) { out.innerHTML = `<div class="note warn" style="display:block">${esc(e.message)}</div>`; }
}

const SEV_UI = { critical: ['блокирует', 'err'], high: ['существенно', 'warn'], medium: ['желательно', ''], low: ['мелочь', ''], info: ['к сведению', ''] };
// 2.3.4: отчёт по источникам работы (Source Verification Report)
async function qSourceReport(pid) {
  const el = $('#qc-src'); if (!el) return;
  let r; try { r = await api.get(`/api/projects/${pid}/source_report`); } catch (e) { el.innerHTML = `<div class="note warn" style="margin-top:12px">Отчёт по источникам не собрался: ${esc(e.message)}</div>`; return; }
  if (!r.total) { el.innerHTML = `<div class="card" style="margin-top:12px"><h2>${ic('book')} Источники</h2><p class="muted">${r.has_list ? 'Список литературы пока пуст.' : 'В плане нет списка литературы.'}</p></div>`; return; }
  const cell = (n, l, warn) => `<div><div style="font-size:22px;font-weight:800;${warn && n ? 'color:var(--warn)' : ''}">${n}</div><div class="small muted">${l}</div></div>`;
  el.innerHTML = `<div class="card" style="margin-top:12px"><div class="card-h"><div><h2>${ic('book')} Отчёт по источникам</h2><p>${Object.entries(r.by_type).map(([k, n]) => `${esc(k)} ${n}`).join(', ')}${r.with_year ? ` · за последние 5 лет ${r.fresh_5y} из ${r.with_year}` : ''}</p></div>
      <div class="row" style="gap:6px">${r.with_url ? `<button class="btn sm ghost" id="qs-links" data-btip="Откроет каждую ссылку из списка: в сеть уходят только адреса">Проверить ссылки (${r.with_url})</button>` : ''}<a class="btn sm" href="#/p/${pid}/check">Сверить с каталогами</a></div></div>
    <div class="grid g4" style="gap:10px">${cell(r.total, 'всего')}${cell(`${r.checked}`, 'сверено с каталогами' + (r.checked < r.total ? ` (не сверено ${r.total - r.checked})` : ''), r.checked < r.total)}${cell(r.incomplete, 'с неполными данными', 1)}${cell(r.unavailable, 'каталоги не ответили', 1)}
      ${cell(r.maybe_irrelevant, 'возможно не по теме ≈', 1)}${cell(r.duplicates, 'повторов', 1)}${cell(r.uncited, 'без ссылки в тексте', 1)}${cell(r.missing_refs.length, 'ссылок на несуществующие номера', 1)}
      ${r.with_url ? cell(r.links_checked ? r.links_broken : '?', r.links_checked ? `ссылок не открывается из ${r.links_checked}` : 'ссылки ещё не проверялись', 1) : ''}</div>
    ${r.manual.length ? `<details style="margin-top:10px"><summary><b>Проверить вручную: ${r.manual.length}</b></summary>${r.manual.map(i => `<div class="lb-hit"><div class="small"><b>[${i.n}]</b> ${esc(i.text)}</div><div class="small" style="color:var(--warn)">${i.reasons.map(esc).join(' · ')}</div></div>`).join('')}</details>` : '<div class="small" style="margin-top:10px;color:var(--ok)">Ручной проверки ничего не требует.</div>'}
    <div class="small muted" style="margin-top:8px">${r.notes.map(esc).join(' ')}</div></div>`;
  const lb = $('#qs-links'); if (lb) lb.onclick = async () => {
    lb.disabled = true; lb.innerHTML = '<span class="spin dark"></span>Открываю ссылки...';
    try { const x = await api.post(`/api/projects/${pid}/source_links`); toast(`Проверено ссылок: ${x.checked}, не открываются: ${x.broken}`, x.broken ? 'warn' : 'ok', 5000); qSourceReport(pid); }
    catch (er) { toast(esc(er.message), 'err', 6000); lb.disabled = false; }
  };
}

function qMapCard(m) {
  if (!m || !m.ready) return '';
  const ok = v => v === true ? `<span class="badge ok">${ic('check', 11)}да</span>` : v === false ? '<span class="badge warn">нет</span>' : '<span class="muted">·</span>';
  const used = m.sources.filter(s => s.used_in.length).length;
  return `<details class="card qc-map" ${m.tasks.some(t => !t.section || t.in_conclusion === false) ? 'open' : ''}><summary><b>Карта согласованности</b>
      <span class="small muted">тема → цель → задачи → гипотеза → объект и предмет → методы → разделы → результаты → заключение → источники</span></summary>
    <div style="margin-top:12px"><div class="small muted">Цель</div><div style="margin:2px 0 10px">${m.goal ? esc(m.goal) : '<span class="badge warn">во введении не найдена</span>'}
      ${m.goal ? ` <span class="small muted">· достигнута в заключении:</span> ${ok(m.goal_in_conclusion)}` : ''}</div>
    <div class="grid g2" style="gap:6px 16px;margin-bottom:10px">${[['Объект', m.object], ['Предмет', m.subject], ['Гипотеза', m.hypothesis], ['Методы', m.methods]].map(([l, v]) => `<div><span class="small muted">${l}:</span> ${v ? esc(v) : '<span class="muted small">не указано во введении</span>'}</div>`).join('')}</div>
    ${(m.methods_unused || []).length ? `<div class="note warn" style="margin-bottom:10px">Методы из введения, которых не видно в разделах: ${m.methods_unused.map(esc).join(', ')}</div>` : ''}
    ${m.hypothesis ? `<div class="small" style="margin-bottom:10px">Гипотеза оценена в заключении: ${ok(m.hypothesis_in_conclusion)}</div>` : ''}
    ${(m.results || []).length ? `<details style="margin-bottom:10px"><summary class="small"><b>Результаты в заключении: ${m.results.length}</b></summary>${m.results.map(x => `<div class="small" style="padding:3px 0">• ${esc(x)}</div>`).join('')}</details>` : (m.conclusion ? '<div class="note warn" style="margin-bottom:10px">В заключении не найдено конкретных результатов.</div>' : '')}
    ${(m.results_unsupported || []).length ? `<div class="note warn" style="margin-bottom:10px">Числа в заключении, которых нет в разделах: ${m.results_unsupported.map(u => esc(u.number)).join(', ')}</div>` : ''}
    ${m.tasks.length ? `<table class="tbl qc-map-t"><tr><th>Задача из введения</th><th>Где решается</th><th>В выводах</th></tr>
      ${m.tasks.map(t => `<tr><td>${esc(t.task)}</td><td>${t.section ? esc(t.section) : '<span class="badge warn">не найдено</span>'}</td><td>${ok(t.in_conclusion)}</td></tr>`).join('')}</table>`
      : '<div class="note warn">Во введении не найден список задач, поэтому связать их с разделами не получилось.</div>'}
    ${m.sources.length ? `<details style="margin-top:10px"><summary class="small">Источники и тезисы: используются ${used} из ${m.sources.length}</summary>
      <table class="tbl" style="margin-top:6px"><tr><th>№</th><th>Источник</th><th>Где на него ссылаются</th></tr>
      ${m.sources.map(s => `<tr><td>${s.n}</td><td>${esc(s.entry)}</td><td>${s.used_in.length ? s.used_in.map(esc).join('; ') : '<span class="badge warn">нигде</span>'}</td></tr>`).join('')}</table></details>` : ''}
    <div class="small muted" style="margin-top:8px">Карта строится по словам, без модели. Расхождения не исправляются сами: для этого могут понадобиться твои данные.</div></div></details>`;
}
function qImproveBox(r, kind) {
  if (kind !== 'project') return '';
  const im = r.improve;
  return `<div class="card qc-improve"><div class="row wrap" style="gap:10px"><div style="flex:1;min-width:220px"><h2 style="margin:0">${ic('wand')} Улучшить по шагам</h2>
      <div class="small muted">Проверка, исправление пакетом, перепроверка. До трёх кругов, перед стартом точка восстановления в «Версиях».</div></div>
      <label class="switch small"><input type="checkbox" id="qi-model"><i></i>И правки моделью (до 3 разделов)</label>
      <button class="btn primary" id="qi-go">${ic('zap', 15)}Запустить</button></div>
    ${im ? `<div class="qi-res"><div class="row wrap" style="gap:8px;margin-top:12px"><span class="badge">было ${im.before}</span>${ic('arrow', 14)}<span class="badge ${im.after < im.before ? 'ok' : ''}">стало ${im.after}</span>
        <span class="badge ok">исправлено ${im.fixed.length}</span><span class="badge">осталось ${im.left}</span>${im.new.length ? `<span class="badge warn">появилось ${im.new.length}</span>` : ''}
        ${im.need_user ? `<span class="badge warn">ждут твоего решения ${im.need_user}</span>` : ''}<span class="small muted">${new Date(im.ts * 1000).toLocaleString('ru-RU', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}</span></div>
      <details style="margin-top:8px"><summary class="small">Журнал по кругам</summary>${im.log.map(l => `<div class="small" style="margin-top:6px"><b>Круг ${l.iter}.</b> ${l.note ? esc(l.note) : ''}
        ${(l.applied || []).map(a => `<div class="muted">· ${esc(a.what || a.kind)}${a.section ? ' (' + esc(a.section) + ')' : ''}${a.error ? ' <span style="color:var(--err)">' + esc(a.error) + '</span>' : a.changed != null ? ', правок: ' + a.changed : ''}</div>`).join('')}
        ${l.fixed != null ? `<div>Исправлено ${l.fixed}, осталось ${l.left}${l.new ? ', появилось ' + l.new : ''}</div>` : ''}</div>`).join('')}
        ${im.fixed.length ? `<div class="small" style="margin-top:6px"><b>Исправлено:</b> ${im.fixed.map(esc).join('; ')}</div>` : ''}</details></div>` : ''}</div>`;
}
function drawQuality(r) {
  S.qres = r;
  const { kind, id } = qDoc();
  const f = S.qfilter || (S.qfilter = { sev: '', cat: '' });
  const fixable = r.problems.filter(x => x.fix && !['write', 'need', 'figures'].includes(x.fix.kind)).length;
  const bs = r.by_sev || {};
  const verdict = r.total ? `Найдено ${r.total} ${plural(r.total, 'проблема', 'проблемы', 'проблем')}${r.crit ? `, ${r.crit} ${plural(r.crit, 'критичная', 'критичных', 'критичных')}` : ''}` : 'Проблем не найдено';
  const cov = r.coverage || {}, notChecked = Object.entries(cov).filter(([, v]) => v === 'not_checked' || v === 'stale');
  const P = r.plagiat, rs = r.run_status;
  const vis = r.problems.map((x, i) => [x, i]).filter(([x]) => (!f.sev || x.severity === f.sev) && (!f.cat || x.category === f.cat));
  const names = r.cat_names || {};
  $('#qc-out').innerHTML = `<div class="card qc-card ${r.crit ? 'bad' : r.total ? 'warn' : 'ok'}">
    <div class="row" style="gap:12px"><div class="qc-big">${r.crit ? '!' : r.total ? r.total : '✓'}</div><div style="flex:1"><h2 style="margin:0">${verdict}${!r.total && notChecked.length ? ' в проверенных категориях' : ''}</h2>
      <div class="small muted">${esc(r.title)}${r.blocking ? ` · блокируют сдачу: ${r.blocking}` : ''}</div></div>
      <button class="btn sm ghost" id="qc-file" data-btip="Отчёт Word: что проверено и что нет, все замечания, карта согласованности, источники">${ic('download', 14)}Отчёт файлом</button>
      <a class="btn sm" href="${kind === 'project' ? `#/p/${id}/text` : kind === 'lab' ? `#/lab/${id}` : `#/deck/${id}`}">Открыть</a></div>
    <div class="qc-groups">${r.groups.map(g => `<span class="qc-g ${g.crit ? 'bad' : g.count ? 'warn' : 'ok'}">${esc(g.name)}${g.count ? `: ${g.count}` : ' ✓'}</span>`).join('')}</div>
    ${Object.keys(cov).length ? `<div class="qc-cov small" style="margin-top:8px">${Object.entries(cov).filter(([, v]) => v !== 'na').map(([k, v]) => `<span class="qc-cv ${v}" data-btip="${{ checked: 'Проверено', partial: 'Проверено частично: только локальные правила или примерная оценка', stale: 'Модельный разбор старше текста: нужен повтор', not_checked: 'NOT CHECKED: проверки не было, ошибки здесь не исключены' }[v]}">${esc(names[k] || k)}${v === 'checked' ? '' : v === 'partial' ? ' ≈' : v === 'stale' ? ' ⟳' : ': не проверено'}</span>`).join('')}</div>` : ''}
    ${rs && rs.state !== 'none' ? `<div class="small" style="margin-top:8px">${rs.state === 'run' ? ic('check', 13) : ic('alert', 13)} Код: ${esc(rs.text)}</div>` : ''}
    ${P ? `<div class="small" style="margin-top:8px">${P.checked ? `Оригинальность <b>${P.value}%</b> при требовании ${P.target}%.
        ${P.counts ? `Из отмеченных абзацев: ${Object.entries(P.counts).filter(([, n]) => n).map(([k, n]) => `${esc((P.names || {})[k] || k)} ${n}`).join(', ')}.` : ''}
        <div class="muted" style="margin-top:2px">Процент совпадений не равен плагиату: цитаты, термины и библиография совпадают законно. Итог решает человек по правилам вуза, программа процент не обещает.</div>`
      : `Антиплагиат ещё не проверялся. Требование: ${P.target}%. <a href="#/p/${id}/check">Загрузить отчёт</a>`}</div>` : ''}
    <div class="small muted" id="qc-deep" style="margin-top:6px">${r.deep_at ? (r.deep_stale ? 'Работа менялась после проверки моделью: проверю заново' : '') : ''}</div>
    ${r.problems.length ? `<div class="qc-filter"><div class="seg qc-sev">${[['', 'Все', r.problems.length], ['critical', 'Блокирует', bs.critical], ['high', 'Существенно', bs.high], ['medium', 'Желательно', bs.medium], ['low', 'Мелочь', bs.low], ['info', 'К сведению', bs.info]]
        .filter(([v, , n]) => !v || n).map(([v, n, c]) => `<label><input type="radio" name="qsev" value="${v}" ${f.sev === v ? 'checked' : ''}>${n}${c ? ` ${c}` : ''}</label>`).join('')}</div>
      <select class="in qc-cat" id="qc-cat"><option value="">Все категории</option>${(r.cats || []).map(c => `<option value="${c.id}" ${f.cat === c.id ? 'selected' : ''}>${esc(c.name)} (${c.count})</option>`).join('')}</select></div>` : ''}
    ${vis.length ? `<div class="qc-list">${vis.map(([x, i]) => `<div class="qc-item ${x.sev} sev-${x.severity}">
        <div class="row" style="gap:8px;align-items:flex-start"><span class="qc-dot"></span><div style="flex:1;min-width:0">
          <b>${esc(x.title)}</b>${x.where ? `<span class="muted"> · ${esc(x.where)}</span>` : ''}
          <div class="qc-tags"><span class="badge ${SEV_UI[x.severity] ? SEV_UI[x.severity][1] : ''}">${SEV_UI[x.severity] ? SEV_UI[x.severity][0] : ''}</span><span class="badge">${esc(names[x.category] || x.category || '')}</span>${x.status === 'needs_user' ? '<span class="badge accent">нужно твоё решение</span>' : ''}${x.auto ? '<span class="badge ok">исправится само</span>' : ''}</div>
          <details><summary class="small muted">почему и что делать</summary><div class="qc-why small">
            ${x.evidence ? `<div><span class="muted">Где видно:</span> «${esc(x.evidence)}»</div>` : ''}
            ${x.why ? `<div><span class="muted">Почему это проблема:</span> ${esc(x.why)}</div>` : ''}
            ${x.action ? `<div><span class="muted">${x.fix ? 'Что сделает кнопка' : 'Что сделать'}:</span> ${esc(x.action)}</div>` : ''}
            ${x.fix && x.fix.remark ? `<div><span class="muted">Замечание:</span> ${esc(x.fix.remark)}</div>` : ''}</div></details></div>
          ${x.fix ? `<button class="btn sm" data-qfix="${i}">${fixLabel(x.fix)}</button>` : x.href ? `<a class="btn sm ghost" href="${x.href}">Перейти</a>` : ''}</div></div>`).join('')}</div>`
      : r.problems.length ? '<div class="empty-line" style="margin-top:10px">По этому фильтру ничего.</div>' : ''}
    <div class="row" style="margin-top:12px;gap:8px">${kind !== 'deck' ? `<button class="btn sm ghost" id="qc-proof" data-btip="Орфография, пунктуация и грамматика списком правок, стиль не меняется. Стоит как один проход по тексту">${ic('check2', 14)}Вычитать орфографию</button>` : ''}
      <span class="spacer"></span>${fixable > 1 ? `<button class="btn primary" id="qc-fixall">${ic('wand', 15)}Исправить всё (${fixable})</button>` : ''}</div></div>
    ${qImproveBox(r, kind)}${qMapCard(r.map)}${kind === 'project' ? '<div id="qc-src"></div>' : ''}
    <div class="small muted" style="margin-top:10px">Оценка показывает найденные проблемы, а не будущую оценку преподавателя.</div>`;
  if (kind === 'project') qSourceReport(id);
  const qf = $('#qc-file'); if (qf) qf.onclick = async () => {
    qf.disabled = true; qf.innerHTML = '<span class="spin dark"></span>Собираю...';
    try { const x = await api.post(`/api/q/${kind}/${id}/report`); toast(`Готово: Готовые работы/Отчёты о качестве/${x.name}`, 'ok', 5000); api.post('/api/open', { path: x.path }).catch(() => {}); }
    catch (er) { toast(esc(er.message), 'err', 6000); }
    qf.disabled = false; qf.innerHTML = ic('download', 14) + 'Отчёт файлом';
  };
  const sevSeg = $('.qc-sev'); if (sevSeg) sevSeg.onchange = e => { f.sev = e.target.value; drawQuality(S.qres); };
  const cat = $('#qc-cat'); if (cat) cat.onchange = () => { f.cat = cat.value; drawQuality(S.qres); };
  const go = $('#qi-go'); if (go) go.onclick = async () => {
    go.disabled = true; go.innerHTML = '<span class="spin"></span>Работаю...';
    try {
      const res = await api.post(`/api/q/${kind}/${id}/improve`, { model: $('#qi-model').checked });
      toast(`Было ${res.before}, стало ${res.after}. Исправлено ${res.fixed.length}`, res.after < res.before ? 'ok' : '', 5000);
      qualityRun(false);
    } catch (er) { toast(esc(er.message), 'err', 6000); go.disabled = false; go.innerHTML = ic('zap', 15) + 'Запустить'; }
  };
}

function fixLabel(f) {
  return { write: 'Дописать', need: 'Заполнить', figures: 'Нарисовать', plagiat: 'Поднять', remark: 'Исправить' }[f.kind] || 'Исправить';
}

async function qualityFixOne(x) {
  const { kind, id } = qDoc(), f = x.fix;
  if (f.kind === 'write') { location.hash = `#/p/${id}/text`; setTimeout(() => { if (S.P) { S.cur = f.section; renderToc(); renderEditor(); } }, 700); return false; }
  if (f.kind === 'need') { location.hash = `#/p/${id}/text`; setTimeout(() => S.P && passportModal(true), 900); return false; }
  if (f.kind === 'figures') { await makeAllFigures(kind, id); return true; }
  if (f.kind === 'plagiat') { location.hash = `#/p/${id}/check`; return false; }
  await api.post(`/api/q/${kind}/${id}/fix`, { fix: f });
  return true;
}

async function proofModal(kind, id, btn) {
  btn.disabled = true; btn.innerHTML = '<span class="spin"></span>Вычитываю...';
  try {
    const r = await api.post('/api/proofread', { kind, id });
    const bg = document.createElement('div'); bg.className = 'modal-bg';
    bg.innerHTML = `<div class="modal" style="width:min(720px,94vw);max-height:calc(var(--vh)*88);overflow:auto"><h2>Вычитка</h2>
      ${r.items.length ? r.items.map((it, i) => `<label class="row small" style="gap:8px;padding:6px 0;border-bottom:1px solid var(--line2);align-items:flex-start">
        <input type="checkbox" data-pi="${i}" checked><div><b>${esc(it.where)}</b>: <s>${esc(it.wrong)}</s> → <b>${esc(it.right)}</b><div class="muted">${esc(it.why)}</div></div></label>`).join('') : '<p>Ошибок не найдено.</p>'}
      <div class="row" style="justify-content:flex-end;gap:8px;margin-top:12px"><button class="btn" data-x>Закрыть</button>${r.items.length ? '<button class="btn primary" data-ok>Применить отмеченные</button>' : ''}</div></div>`;
    document.body.appendChild(bg);
    bg.addEventListener('click', async ev => {
      if (ev.target === bg || ev.target.closest('[data-x]')) bg.remove();
      if (ev.target.closest('[data-ok]')) {
        const items = $$('[data-pi]', bg).filter(x => x.checked).map(x => r.items[+x.dataset.pi]);
        const a = await api.post('/api/proofread/apply', { kind, id, items }); bg.remove();
        toast(`Исправлено: ${a.applied}. Прошлые версии в «Истории»`, 'ok', 3500); qualityRun(false);
      }
    });
  } catch (er) { toast(esc(er.message), 'err', 6000); }
  btn.disabled = false; btn.innerHTML = ic('check2', 14) + 'Вычитать орфографию';
}

async function qualityClick(e) {
  const pr = e.target.closest('#qc-proof'); if (pr) { const { kind, id } = qDoc(); return proofModal(kind, id, pr); }
  const b = e.target.closest('[data-qfix]'), all = e.target.closest('#qc-fixall');
  if (b) {
    const x = S.qres.problems[+b.dataset.qfix];
    b.disabled = true; b.innerHTML = '<span class="spin"></span>';
    try { if (await qualityFixOne(x)) { toast('Исправлено. Прошлая версия в «Истории»', 'ok', 2500); qualityRun(false); } }
    catch (er) { toast(esc(er.message), 'err', 6000); b.disabled = false; b.textContent = fixLabel(x.fix); }
  }
  if (all) {
    const list = S.qres.problems.filter(x => x.fix && !['write', 'need', 'figures', 'plagiat'].includes(x.fix.kind));
    const seen = new Set(); all.disabled = true;
    let n = 0;
    for (const x of list) {
      const key = x.fix.kind === 'remark' ? 'r:' + x.fix.remark : x.fix.kind;
      if (seen.has(key)) continue; seen.add(key);
      all.innerHTML = `<span class="spin"></span>${++n} из ${list.length}...`;
      try { await qualityFixOne(x); } catch (er) { toast(esc(x.title) + ': ' + esc(er.message), 'warn', 4000); }
    }
    toast('Готово. Прошлые версии разделов в «Истории»', 'ok', 3000);
    qualityRun(false);
  }
}

// сразу после генерации: короткая карточка-уведомление, полный отчёт по клику
async function autoQuality(kind, id) {
  const qs = (S.settings || {}).quality || {};
  if (qs.auto_run === false) return;
  try {
    const r = await api.get(`/api/q/${kind}/${id}`);
    if (!r.total) { toast('Качество: проблем не найдено', 'ok', 3000); return; }
    const t = toast(`Качество: найдено ${r.total} ${plural(r.total, 'проблема', 'проблемы', 'проблем')}${r.crit ? `, ${r.crit} критичных` : ''}. Нажми, чтобы открыть`, r.crit ? 'warn' : '', 9000);
    if (t) { t.style.cursor = 'pointer'; t.onclick = () => { location.hash = `#/quality?${kind}=${id}`; }; }
  } catch {}
}
