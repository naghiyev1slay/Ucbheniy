'use strict';
// Учебный писатель: 18-hub. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ================= Учебный центр =================
const GREET = () => { const h = new Date().getHours(); return h < 5 ? 'Доброй ночи' : h < 12 ? 'Доброе утро' : h < 18 ? 'Добрый день' : 'Добрый вечер'; };
const DAYS = ['Воскресенье', 'Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота'];
async function renderHome() {
  S.P = null; S.L = null; S.D = null;
  main().innerHTML = '<div class="page"><span class="spin"></span></div>';
  const H = await api.get('/api/home');
  const name = ((S.settings && S.settings.persona) || {}).name || '';
  const total = H.counts.passed + H.counts.ready + H.counts.progress + H.counts.rework;
  const now = new Date(), date = now.toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' });
  const item = x => `<a class="hc-item" href="${esc(x.href || '#/home')}"><div class="hc-t">${esc(x.title)}</div><div class="hc-s">${esc(x.text)}</div>${x.hint ? `<div class="hc-hint">${esc(x.hint)}</div>` : ''}</a>`;
  // длинный список не растягивает главную: первые пункты видны, остальные по щелчку
  const capped = (items, n, empty) => !items.length ? `<div class="empty-line">${empty}</div>` : items.slice(0, n).map(item).join('') +
    (items.length > n ? `<details class="more"><summary class="small">Ещё ${items.length - n}</summary>${items.slice(n).map(item).join('')}</details>` : '');
  const list = (items, empty) => items.length ? items.map(x => `<a class="hc-item" href="${esc(x.href || '#/home')}"><div class="hc-t">${esc(x.title)}</div><div class="hc-s">${esc(x.text)}</div>${x.hint ? `<div class="hc-hint">${esc(x.hint)}</div>` : ''}</a>`).join('') : `<div class="empty-line">${empty}</div>`;
  const left = d => d <= 0 ? 'сегодня' : d === 1 ? 'завтра' : 'через ' + d + ' дн.';
  // фоновые задачи: генерация в фоне, очередь на ночь, пакет лаб
  const bgTasks = [];
  if (S.bg) bgTasks.push(`<a class="task-row" href="${esc(S.bg.href)}"><span class="spin dark"></span><span style="flex:1;min-width:0"><b>${esc(bgTitle(S.bg))}</b><div class="small muted">${esc(S.running || 'работаю в фоне')}</div></span>${ic('arrow', 15)}</a>`);
  if (S.qRun && S.Q) bgTasks.push(`<a class="task-row" href="#/queue"><span class="spin dark"></span><span style="flex:1">Очередь на ночь: ${S.Q.items.filter(i => i.status).length} из ${S.Q.items.length}</span>${ic('arrow', 15)}</a>`);
  if (S.batch) bgTasks.push(`<a class="task-row" href="#/batch/${S.batch.B.id}/run"><span class="spin dark"></span><span style="flex:1">Пакет лаб: ${S.batch.B.items.filter(i => i.status === 'done').length} из ${S.batch.B.items.filter(i => i.selected && !i.skip).length}</span>${ic('arrow', 15)}</a>`);
  main().innerHTML = `<div class="page home">
    <div class="home-hero"><div><div class="eyebrow">${DAYS[now.getDay()]}, ${date}</div>
      <h1 class="home-h">${GREET()}${name ? ', ' + esc(name) : ''}</h1>
      <p class="sub">${H.attention.length ? `Сегодня ${H.attention.length} ${plural(H.attention.length, 'важное дело', 'важных дела', 'важных дел')}.` : H.active.length ? 'Срочного нет, можно спокойно продолжать.' : 'Начни с новой работы или лабораторной.'}</p></div>
      <span class="spacer"></span>${H.has_key ? '' : `<a class="btn primary" href="#/settings" onclick="S.setTab='ai'">${ic('key')}Подключить API-ключ</a>`}</div>
    <div class="qa-row">
      <a class="qa main-qa" href="#/new"><span class="qi">${ic('plus')}</span><div><b>Новая работа</b><span>Курсовая, реферат, статья</span></div></a>
      <a class="qa" href="#" data-qa-new="lab"><span class="qi">${ic('flask')}</span><div><b>Лабораторная</b><span>Код, запуск и отчёт</span></div></a>
      <a class="qa" href="#" data-qa-new="deck"><span class="qi">${ic('slides')}</span><div><b>Презентация</b><span>Слайды по теме или работе</span></div></a>
      <a class="qa" href="#/rewrite"><span class="qi">${ic('wand')}</span><div><b>Переписать текст</b><span>Своими словами или перевод</span></div></a>
    </div>
    <div class="home-cols"><div>
      ${H.next ? `<a class="card qa" href="${esc(H.next.href)}" style="padding:16px 18px"><span class="qi">${ic('arrow')}</span><div style="min-width:0"><div class="eyebrow" style="margin-bottom:2px">Следующий шаг</div><b style="font-size:15.5px">${esc(H.next.text)}</b><span>${esc(H.next.title)}</span></div></a>` : ''}
      <div class="card"><div class="sec-h"><h2>Продолжить</h2><a href="#/works">Все работы</a></div>
        ${H.active.length ? H.active.slice(0, 6).map(a => `<a class="row act-row" href="${esc(a.href)}"><span class="ai">${a.kind === 'lab' ? ic('flask', 17) : ic('book', 17)}</span><div style="flex:1;min-width:0"><b>${esc(a.title)}</b><div class="small muted">${esc(a.sub || '')}</div>
          <div class="bar" style="margin-top:6px"><i style="width:${a.total ? a.done / a.total * 100 : 0}%"></i></div></div><span class="small muted">${a.done}/${a.total}</span></a>`).join('') + (H.active.length > 6 ? `<a class="small" href="#/planner" style="display:block;margin-top:8px">И ещё ${H.active.length - 6} на доске задач</a>` : '') : '<div class="empty-line">Активных работ нет. Самое время начать новую.</div>'}</div>
      <div class="card"><div class="sec-h"><h2>Последние документы</h2><a href="#" data-open-exports>Папка</a></div>
        ${H.recent.length ? H.recent.map(f => `<div class="task-row"><span style="color:var(--muted)">${ic('file', 16)}</span><span style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(f.rel)}">${esc(f.name)}</span><button class="btn sm ghost icon" data-open-path="${esc(f.path)}" data-btip="Открыть файл">${ic('open', 14)}</button></div>`).join('') : '<div class="empty-line">Пока ничего не собрано.</div>'}</div>
    </div><div>
      <div class="home-card att"><div class="hc-h">${ic('alert', 18)}<b>Требует внимания</b></div>${capped(H.attention, 4, 'Ничего не горит. Хорошо!')}</div>
      <div class="card"><div class="sec-h"><h2>Фоновые задачи</h2><a href="#/queue">Очередь</a></div>${bgTasks.join('') || '<div class="empty-line">Сейчас ничего не выполняется.</div>'}</div>
      <div class="card"><div class="sec-h"><h2>Дедлайны</h2><a href="#/deadlines">Все</a></div>
        ${H.deadlines.length ? H.deadlines.map(d => `<div class="task-row"><span style="flex:1">${esc(d.title)}</span><span class="badge ${d.left <= 3 ? 'warn' : ''}">${left(d.left)}</span></div>`).join('') : '<div class="empty-line">Дедлайнов нет. Добавь их во вкладке «Дедлайны».</div>'}</div>
      <div class="card"><div class="sec-h"><h2>Прогресс</h2><a href="#/planner">Доска</a></div>
        <div class="grid g4" style="gap:8px"><div class="mini-stat"><b>${H.counts.passed}</b><span>сдано</span></div><div class="mini-stat"><b>${H.counts.ready}</b><span>готово</span></div><div class="mini-stat"><b>${H.counts.progress}</b><span>в работе</span></div><div class="mini-stat"><b style="${H.counts.rework ? 'color:var(--warn)' : ''}">${H.counts.rework}</b><span>доработка</span></div></div>
        ${total ? `<div class="bar" style="margin-top:12px;height:8px"><i style="width:${(H.counts.passed + H.counts.ready) / total * 100}%"></i></div>` : ''}
        <div class="small muted" style="margin-top:10px">Сегодня изменено работ: ${H.today.changed}, потрачено ${money(H.today.spent || 0)}.</div></div>
      ${H.suggest.length > 1 ? `<details class="disc home-card sug" style="padding:0"><summary>${ic('bulb', 16)} Предложения <span>${H.suggest.length - 1}</span></summary><div class="disc-b">${list(H.suggest.slice(1), '')}</div></details>` : ''}
    </div></div></div>`;
  main().onclick = async e => {
    const o = e.target.closest('[data-open-path]'); if (o) { e.preventDefault(); api.post('/api/open', { path: o.dataset.openPath }).catch(er => toast(esc(er.message), 'err')); return; }
    if (e.target.closest('[data-open-exports]')) { e.preventDefault(); api.post('/api/open', {}); return; }
    const q = e.target.closest('[data-qa-new]'); if (!q) return;
    e.preventDefault();
    try {
      if (q.dataset.qaNew === 'lab') { const l = await api.post('/api/labs', {}); location.hash = `#/lab/${l.id}/task`; }
      else { const x = await api.post('/api/decks', {}); location.hash = `#/deck/${x.id}`; }
    } catch (er) { toast(esc(er.message), 'err'); }
  };
}

// ---------- центр задач (канбан) ----------
const BOARD = [['progress', 'В работе', ['']], ['rework', 'Требует исправлений', ['rework']], ['ready', 'Готово к сдаче', ['ready']], ['sent', 'Ожидает проверки', ['sent']], ['passed', 'Сдано', ['passed', 'passed_hard']]];
async function renderPlanner() {
  S.P = null; S.L = null; S.D = null;
  const [works, labs, decks] = await Promise.all([api.get('/api/projects'), api.get('/api/labs'), api.get('/api/decks')]);
  const all = [...works.map(w => ({ kind: 'project', id: w.id, title: w.name || w.topic || 'Работа', sub: w.work_type, status: w.status || '', href: `#/p/${w.id}/text` })),
    ...labs.map(l => ({ kind: 'lab', id: l.id, title: l.name || (l.number ? 'ЛР ' + l.number : 'Лабораторная'), sub: l.discipline, status: l.status || '', href: `#/lab/${l.id}/code` })),
    ...decks.map(d => ({ kind: 'deck', id: d.id, title: d.name || d.topic || 'Презентация', sub: 'презентация', status: d.status || '', href: `#/deck/${d.id}` }))];
  const filt = S.boardFilter || 'all';
  const list = all.filter(x => filt === 'all' || x.kind === filt);
  main().innerHTML = `<div class="page wide"><div class="row" style="margin-bottom:14px"><div><h1>Центр задач</h1><p class="sub" style="margin:0">Курсовые, лабораторные и презентации в одной доске. Перетащи карточку, чтобы сменить статус.</p></div><span class="spacer"></span>
    <select class="in" id="bd-f" style="width:auto">${[['all', 'Всё'], ['project', 'Работы'], ['lab', 'Лабораторные'], ['deck', 'Презентации']].map(([v, t]) => `<option value="${v}" ${filt === v ? 'selected' : ''}>${t}</option>`).join('')}</select></div>
    <div class="board">${BOARD.map(([k, t, sts]) => { const items = list.filter(x => sts.includes(x.status)); return `<div class="col" data-col="${k}"><div class="col-h">${t} <span class="badge">${items.length}</span></div>
      ${items.map(x => `<div class="bcard" draggable="true" data-bk="${x.kind}" data-bid="${x.id}"><a href="${x.href}"><b>${esc(x.title)}</b></a><div class="small muted">${x.kind === 'lab' ? '🧪 ' : x.kind === 'deck' ? '🖥 ' : '📘 '}${esc(x.sub || '')}</div></div>`).join('') || '<div class="small muted" style="padding:8px">Пусто</div>'}</div>`; }).join('')}</div></div>`;
  $('#bd-f').onchange = e => { S.boardFilter = e.target.value; renderPlanner().then(() => addHubTabs(location.hash)); };
  let drag = null;
  main().ondragstart = e => { const c = e.target.closest && e.target.closest('.bcard'); if (c) { drag = c; c.classList.add('drag'); } };
  main().ondragend = () => { if (drag) drag.classList.remove('drag'); drag = null; $$('.col').forEach(c => c.classList.remove('over')); };
  $$('.col').forEach(col => {
    col.addEventListener('dragover', e => { e.preventDefault(); col.classList.add('over'); });
    col.addEventListener('dragleave', () => col.classList.remove('over'));
    col.addEventListener('drop', async e => {
      e.preventDefault(); col.classList.remove('over'); if (!drag) return;
      const st = BOARD.find(b => b[0] === col.dataset.col)[2][0];
      try { await saveStatus(drag.dataset.bk, drag.dataset.bid, { status: st }); toast('Статус обновлён', 'ok', 1500); await renderPlanner(); addHubTabs(location.hash); }
      catch (er) { toast(esc(er.message), 'err'); }
    });
  });
}

// ---------- центр качества ----------
async function renderQuality() {
  S.P = null; S.L = null; S.D = null;
  const [works, labs] = await Promise.all([api.get('/api/projects'), api.get('/api/labs')]);
  const q = new URLSearchParams((location.hash.split('?')[1] || ''));
  const sel = q.get('project') ? 'project:' + q.get('project') : q.get('lab') ? 'lab:' + q.get('lab') : (works[0] ? 'project:' + works[0].id : labs[0] ? 'lab:' + labs[0].id : '');
  main().innerHTML = `<div class="page"><h1>Центр качества</h1><p class="sub">Проверка перед сдачей без интернета и бесплатно, кроме кнопок с ✨.</p>
    <div class="row" style="gap:8px"><select class="in" id="qc-doc" style="flex:1">${works.map(w => `<option value="project:${w.id}" ${sel === 'project:' + w.id ? 'selected' : ''}>📘 ${esc(w.name || w.topic || 'Работа')}</option>`).join('')}${labs.map(l => `<option value="lab:${l.id}" ${sel === 'lab:' + l.id ? 'selected' : ''}>🧪 ${esc(l.name || (l.number ? 'ЛР ' + l.number : 'Лабораторная'))}</option>`).join('')}</select>
      <button class="btn primary" id="qc-go">${ic('shield')}Проверить</button></div>
    <div id="qc-out" style="margin-top:16px"></div></div>`;
  const run = async () => {
    const [kind, id] = $('#qc-doc').value.split(':'); if (!id) return;
    const out = $('#qc-out'); out.innerHTML = '<span class="spin"></span> Проверяю, собираю Word для проверки оформления...';
    try {
      const r = await api.get(`/api/quality/${kind}/${id}`);
      out.innerHTML = `<div class="card"><div class="row"><div class="qc-score ${r.score >= 80 ? 'ok' : r.score >= 55 ? 'warn' : 'err'}">${r.score}</div><div><h2 style="margin:0">${esc(r.title)}</h2><div class="small muted">${r.problems ? `Ошибок: ${r.problems}` : 'Ошибок не найдено'}${r.warnings ? `, предупреждений: ${r.warnings}` : ''}. Проверок выполнено ${r.checks ? `${r.checks.done} из ${r.checks.all}` : ''}.</div><div class="small muted" style="margin-top:2px">${esc(r.score_note || '')}</div></div><span class="spacer"></span>
        <a class="btn" href="${kind === 'project' ? `#/p/${id}/text` : `#/lab/${id}/code`}">${ic('open', 15)}Открыть</a></div>
        ${r.actions.length ? `<div class="row wrap" style="gap:6px;margin-top:12px">${r.actions.map(a => a.href ? `<a class="btn sm" href="${a.href}">${esc(a.title)}</a>` : `<button class="btn sm" data-qa="${a.id}">${ic('wand', 13)}${esc(a.title)}</button>`).join('')}</div>` : ''}</div>
        ${r.groups.map(g => { const W = g.warnings || []; const icon = g.skipped ? '⏸️' : g.problems.length ? '❌' : W.length ? '⚠️' : '✅';
          return `<div class="card qc-group"><div class="row"><span style="font-size:18px">${icon}</span><h3 style="margin:0 0 0 8px">${esc(g.name)}</h3>${g.skipped ? '<span class="badge" style="margin-left:8px">не проверялось</span>' : ''}</div>
          ${g.skipped ? `<div class="small muted" style="margin:6px 0 0 30px">Не проверялось: ${esc(g.skipped)}</div>` : ''}
          ${g.problems.length ? `<ul style="margin:8px 0 0 30px">${g.problems.map(x => `<li class="small" style="margin-bottom:3px">${esc(x)}</li>`).join('')}</ul>` : ''}
          ${W.length ? `<div class="small" style="margin:8px 0 0 30px;color:var(--warn)"><b>Предупреждения:</b></div><ul style="margin:4px 0 0 30px">${W.map(x => `<li class="small muted" style="margin-bottom:3px">${esc(x)}</li>`).join('')}</ul>` : ''}
          ${!g.skipped && !g.problems.length && !W.length ? `<div class="small muted" style="margin:6px 0 0 30px">${esc(g.ok)}</div>` : ''}</div>`; }).join('')}
        <div class="card"><h3>✍️ Вычитка орфографии</h3><p class="small muted">Орфография, пунктуация и грамматика списком правок. Стиль не меняется.</p>
          <button class="btn sm" id="qc-proof">${ic('check2', 14)}Вычитать${kind === 'lab' ? ' отчёт' : ' работу'}</button><div id="qc-proof-out"></div></div>
        ${kind === 'project' ? `<div class="card"><h3>✨ Проверки с Claude</h3><p class="small muted">Стоят токенов, поэтому по кнопке.</p><div class="row wrap" style="gap:8px">
          <a class="btn sm" href="#/p/${id}/export">Чек-лист по методичке</a><a class="btn sm" href="#/p/${id}/code">Code review программы</a><button class="btn sm" data-mq="${id}">${ic('sparkles', 13)}Сделать максимально качественно</button></div></div>` : ''}`;
    } catch (er) { out.innerHTML = `<div class="note warn" style="display:block">${esc(er.message)}</div>`; }
  };
  $('#qc-go').onclick = run;
  $('#qc-out').addEventListener('click', async e => {
    const b = e.target.closest('#qc-proof, #qc-proof-apply'); if (!b) return;
    const [kind, id] = $('#qc-doc').value.split(':'); const box = $('#qc-proof-out');
    if (b.id === 'qc-proof') {
      b.disabled = true; b.innerHTML = '<span class="spin"></span>Вычитываю...';
      try {
        const r = await api.post('/api/proofread', { kind, id }); S.proof = r.items;
        box.innerHTML = r.items.length ? `<div style="margin-top:10px">${r.items.map((it, i) => `<label class="row small" style="gap:8px;padding:6px 0;border-bottom:1px solid var(--line2);align-items:flex-start">
            <input type="checkbox" data-pf="${i}" checked><div><b>${esc(it.where)}</b>: <s>${esc(it.wrong)}</s> → <b>${esc(it.right)}</b><div class="muted">${esc(it.why)}</div></div></label>`).join('')}
            <button class="btn sm primary" id="qc-proof-apply" style="margin-top:10px">${ic('check', 14)}Применить отмеченные</button></div>`
          : '<div class="small" style="margin-top:8px">Ошибок не найдено.</div>';
      } catch (er) { toast(er.message, 'err', 6000); }
      b.disabled = false; b.innerHTML = ic('check2', 14) + 'Вычитать ещё раз';
    } else {
      const items = $$('[data-pf]', box).filter(x => x.checked).map(x => S.proof[+x.dataset.pf]);
      const r = await api.post('/api/proofread/apply', { kind, id, items }); toast(`Исправлено: ${r.applied}. Старые версии разделов в «Истории».`, 'ok', 4000); run();
    }
  });
  $('#qc-doc').onchange = run;
  main().onclick = async e => {
    const a = e.target.closest('[data-qa]'), mq = e.target.closest('[data-mq]');
    const [, id] = $('#qc-doc').value.split(':');
    if (mq) return maxQualityModal(mq.dataset.mq);
    if (!a) return;
    if (a.dataset.qa === 'renumber') { const x = await api.post(`/api/projects/${id}/refs_renumber`); toast(`Перенумеровано, исправлены ссылки в ${x.changed} разделах`, 'ok', 4000); run(); }
    if (a.dataset.qa === 'figures') {
      a.disabled = true; a.innerHTML = '<span class="spin"></span>Рисую...';
      try { await makeAllFigures('project', id); } catch (er) { toast(esc(er.message), 'err', 6000); }
      run();
    }
  };
  if (sel) run();
}

// ---------- режим «максимально качественно» ----------
function maxQualityModal(pid) {
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(560px,94vw)"><h2>${ic('sparkles')} Максимально качественно</h2>
    <p class="small muted">Допишет недостающее, проверит и исправит разделы, проверит снова. Перед стартом сохранится версия.</p>
    <div class="grid g2" style="gap:12px"><label class="f"><span>Циклов проверки и исправления</span><input class="in" type="number" id="mq-c" min="1" max="5" value="2"></label>
      <label class="f"><span>Бюджет, $ <em>0 = без ограничения</em></span><input class="in" type="number" id="mq-b" min="0" step="0.5" value="3"></label></div>
    <label class="switch" style="margin-top:8px"><input type="checkbox" id="mq-sl"><i></i>Ещё презентация и материалы к защите</label>
    <div class="row" style="justify-content:flex-end;gap:8px;margin-top:14px"><button class="btn" data-close>Отмена</button><button class="btn primary" id="mq-go">${ic('play')}Запустить</button></div></div>`;
  document.body.appendChild(bg);
  bg.addEventListener('click', async e => {
    if (e.target === bg || e.target.closest('[data-close]')) { bg.remove(); return; }
    if (!e.target.closest('#mq-go')) return;
    const p = await api.get('/api/projects/' + pid);
    S.Q = await api.get('/api/queue');
    const sl = $('#mq-sl', bg).checked;
    const tasks = { text: true, program: !!(p.options && p.options.app), real_sources: false, defs: false, slides: sl, extras: sl, export: true };
    S.Q.items.push({ id: Math.random().toString(36).slice(2, 10), kind: 'project', ref: pid, name: '✨ ' + (p.name || p.topic), tasks, status: '', log: [],
      mq: { cycles: Math.max(1, Math.min(5, +$('#mq-c', bg).value || 2)), budget: Math.max(0, +$('#mq-b', bg).value || 0) } });
    await qSave(); bg.remove(); location.hash = '#/queue';
    setTimeout(() => runQueue(), 400);
  });
}
async function qMaxQuality(item, rep) {
  // доп. циклы: проверка без модели, затем самопроверка Claude по разделам и исправление; стоп по бюджету или когда чисто
  const pid = item.ref, M = item.mq, u0 = await api.get('/api/usage');
  const spent = async () => ((await api.get('/api/usage')).total || 0) - (u0.total || 0);
  const was = S.Q.settings.review; S.Q.settings.review = true;
  rep.cycles = [];
  try {
    for (let c = 1; c <= M.cycles; c++) {
      if (S.qRun.stop) break;
      if (M.budget && await spent() >= M.budget) { rep.warn.push(`остановлено по бюджету $${M.budget}`); break; }
      const before = await api.get(`/api/quality/project/${pid}`);
      qNow(`<b>${esc(item.name)}</b><br>цикл ${c} из ${M.cycles}: проблем ${before.problems}`); qLog(item, `Цикл ${c}: найдено проблем ${before.problems}`);
      if (before.actions.some(a => a.id === 'renumber')) { await api.post(`/api/projects/${pid}/refs_renumber`); rep.fixed.push('источники перенумерованы по порядку упоминания'); }
      if (before.actions.some(a => a.id === 'figures')) {
        const fr = await api.post('/api/figures/make_all', { kind: 'project', id: pid });
        if (fr.ok) rep.fixed.push(`нарисовано схем: ${fr.ok}`);
        fr.failed.forEach(x => rep.warn.push(`схема не получилась: ${x.line.slice(0, 60)} (${x.error || 'ошибка'})`));
        fr.skip.forEach(x => rep.warn.push(`нужен скриншот или фото: ${x.line.slice(0, 60)}`));
      }
      const p = await api.get('/api/projects/' + pid);
      const r = await api.post('/api/parse', { plan: p.plan, pages: p.pages });
      const kinds = Object.fromEntries(r.items.map(i => [i.heading, i.kind]));
      const fixedBefore = rep.fixed.length;
      for (const h of r.order) {
        if (S.qRun.stop || (M.budget && await spent() >= M.budget)) break;
        qLog(item, `  цикл ${c}: «${h}»`);
        await qCheckFix(item, rep, pid, h, kinds[h], r.alloc[h]);
      }
      const after = await api.get(`/api/quality/project/${pid}`);
      rep.cycles.push({ n: c, before: before.problems, after: after.problems, fixed: rep.fixed.length - fixedBefore, score: after.score });
      qLog(item, `Цикл ${c}: проблем было ${before.problems}, стало ${after.problems}, исправлено ${rep.fixed.length - fixedBefore}`);
      if (after.problems === 0 && rep.fixed.length === fixedBefore) break;
    }
    rep.done.push(`режим «максимально качественно»: ${rep.cycles.map(x => `цикл ${x.n}: ${x.before}→${x.after}`).join(', ')}, потрачено $${(await spent()).toFixed(2)}`);
  } finally { S.Q.settings.review = was; }
}

// ---------- база знаний ----------
async function renderKnowledge() {
  S.P = null; S.L = null; S.D = null;
  main().innerHTML = `<div class="page"><h1>База знаний</h1><p class="sub">Что приложение помнит о тебе: правила из замечаний преподавателей и твой стиль письма. Сданные работы и эталоны, шаблоны во вкладках выше.</p>
    <div id="memory-card"></div><div id="style-card"></div></div>`;
  const s = await api.get('/api/settings');
  renderMemory(); renderStyle(s);
}

// ---------- архив ----------
async function renderArchive(tab) {
  S.P = null; S.L = null; S.D = null;
  if (tab === 'backups') {
    main().innerHTML = `<div class="page"><h1>Резервные копии</h1><div id="backup-card"></div></div>`;
    return renderBackups(await api.get('/api/settings'));
  }
  if (tab === 'trash') {
    const items = await api.get('/api/trash');
    const KIND = { project: '📘 работа', lab: '🧪 лаба', deck: '🖥 презентация', batch: '📚 пакет лаб' };
    main().innerHTML = `<div class="page"><h1>Корзина</h1><p class="sub">Удалённое хранится 30 дней, потом стирается вместе со схемами, скриншотами и историей.</p>
      <div class="card">${items.length ? items.map(t => `<div class="row" style="padding:8px 4px;border-bottom:1px solid var(--line2);gap:8px"><div style="flex:1;min-width:0"><b>${esc(t.name)}</b><div class="small muted">${KIND[t.kind] || t.kind} · осталось ${t.left_days} дн.</div></div>
        <button class="btn sm" data-tr-restore="${esc(t.file)}">${ic('refresh', 13)}Вернуть</button><button class="btn sm ghost danger" data-tr-del="${esc(t.file)}">${ic('trash', 13)}</button></div>`).join('') : '<div class="small muted">Корзина пуста.</div>'}</div></div>`;
    main().onclick = async e => {
      const r = e.target.closest('[data-tr-restore]'), d = e.target.closest('[data-tr-del]');
      if (r) { await api.post('/api/trash/restore', { file: r.dataset.trRestore }); toast('Возвращено', 'ok', 2000); route(); }
      if (d && await confirmBox('Удалить навсегда?', 'Вернуть будет нельзя.', 'Удалить', true)) { await api.post('/api/trash/purge', { file: d.dataset.trDel }); route(); }
    };
    return;
  }
  const [works, labs, decks] = await Promise.all([api.get('/api/projects'), api.get('/api/labs'), api.get('/api/decks')]);
  const done = st => ['passed', 'passed_hard', 'sent'].includes(st || '');
  const rows = [...works.filter(w => done(w.status)).map(w => ['📘', w.name || w.topic, w.work_type, `#/p/${w.id}/export`, w]),
    ...labs.filter(l => done(l.status)).map(l => ['🧪', l.name || ('ЛР ' + (l.number || '')), l.discipline, `#/lab/${l.id}/report`, l]),
    ...decks.filter(d => done(d.status)).map(d => ['🖥', d.name || d.topic, 'презентация', `#/deck/${d.id}`, d])];
  main().innerHTML = `<div class="page"><h1>Сданные работы</h1><p class="sub">Всё, что уже у преподавателя или принято. Ничего не удаляется, просто не мешает в списках.</p>
    <div class="card">${rows.length ? rows.map(([i, t, sub, href, o]) => `<a class="row act-row" href="${href}"><span>${i}</span><div style="flex:1"><b>${esc(t || '')}</b><div class="small muted">${esc(sub || '')}</div></div>${statusBadge(o)}</a>`).join('') : '<div class="small muted">Сданных работ пока нет. Статус меняется в шапке работы или перетаскиванием в «Центре задач».</div>'}</div></div>`;
}

// ---------- AI-лаборатория ----------
async function renderAiLab() {
  S.P = null; S.L = null; S.D = null;
  const token = sessionStorage.getItem('ailab') || '';
  // токен сессии лаборатории идёт в заголовке, не в адресе (P1-02)
  const labReq = (u, b) => fetch(u, { method: b === undefined ? 'GET' : 'POST', headers: { 'Content-Type': 'application/json', 'X-Lab-Token': token }, body: b === undefined ? undefined : JSON.stringify(b) })
    .then(r => { if (r.status === 401) { sessionStorage.removeItem('ailab'); setTimeout(route, 50); } return handle(r); });
  const st = await labReq('/api/ailab/state');
  if (st.need_password) {
    main().innerHTML = `<div class="page"><div class="card" style="max-width:460px;margin:40px auto"><h2>${ic('beaker')} AI-лаборатория</h2>
      <p class="small muted">${st.new ? `Придумай пароль от ${st.min || 8} символов. Без него лаборатория закрыта: здесь эксперименты с промптами, случайные траты не нужны.` : 'Введи пароль лаборатории.'}</p>
      <input class="in" type="password" id="al-pw" placeholder="Пароль"><button class="btn primary" id="al-in" style="margin-top:10px;width:100%">${st.new ? 'Создать и войти' : 'Войти'}</button></div></div>`;
    const go = async () => { try { const r = await api.post(st.new ? '/api/ailab/setup' : '/api/ailab/login', { password: $('#al-pw').value }); sessionStorage.setItem('ailab', r.token); route(); } catch (er) { toast(esc(er.message), 'err'); } };
    $('#al-in').onclick = go; $('#al-pw').onkeydown = e => { if (e.key === 'Enter') go(); };
    return;
  }
  const M = st.models;
  main().innerHTML = `<div class="page wide"><div class="row"><h1>${ic('beaker')} AI-лаборатория</h1><span class="spacer"></span><button class="btn ghost sm" id="al-out">Выйти</button></div>
    <p class="sub">Сравнивай модели и промпты на одном задании, смотри время, токены и цену, проси модель-судью оценить качество и сохраняй лучшие настройки.</p>
    <div class="grid" style="grid-template-columns:1fr 1fr;gap:16px;align-items:start">
      <div class="card"><h3>Задание</h3>
        <label class="f"><span>Взять промпт приложения</span><select class="in" id="al-pr"><option value="">свой текст</option>${st.prompts.map(p => `<option value="${esc(p.key)}">${esc(p.title)}</option>`).join('')}</select></label>
        <label class="f"><span>Системный промпт</span><textarea class="ta" id="al-sys" rows="3">Ты пишешь учебные работы для студента технического вуза.</textarea></label>
        <label class="f"><span>Запрос</span><textarea class="ta" id="al-q" rows="8" placeholder="Например: напиши введение к курсовой «Учёт телефонных абонентов» на 300 слов"></textarea></label>
        <div class="grid g2" style="gap:8px"><label class="f"><span>Модели для сравнения <em>Ctrl для нескольких</em></span><select class="in" id="al-m" multiple size="5">${M.map((m, i) => `<option ${i < 2 ? 'selected' : ''}>${esc(m)}</option>`).join('')}</select></label>
          <div><label class="f"><span>Своя модель</span><input class="in" id="al-mx" placeholder="например claude-haiku-5-5"></label><label class="f"><span>Макс. токенов</span><input class="in" type="number" id="al-max" value="1500"></label></div></div>
        <label class="f"><span>Вариант Б промпта <em>необязательно: тот же запрос с другим текстом</em></span><textarea class="ta" id="al-q2" rows="3"></textarea></label>
        <div class="row wrap" style="gap:8px;margin-top:8px"><button class="btn primary" id="al-run">${ic('play')}Запустить сравнение</button><button class="btn" id="al-judge" disabled>${ic('star')}Оценить судьёй</button><button class="btn ghost" id="al-save">Сохранить конфигурацию</button></div></div>
      <div><div id="al-res"></div>
        <div class="card"><h3>Сохранённые конфигурации</h3><div id="al-cfg">${st.configs.length ? st.configs.map(c => `<div class="row" style="padding:5px 0;gap:6px"><span style="flex:1"><b>${esc(c.name)}</b> <span class="small muted">${esc(c.model || '')}</span></span><button class="btn sm" data-al-load="${esc(c.name)}">Загрузить</button><button class="btn sm ghost danger" data-al-del="${esc(c.name)}">${ic('trash', 12)}</button></div>`).join('') : '<div class="small muted">Пока пусто.</div>'}</div></div>
        <div class="card" id="sc-card"><h3>Сценарии агентов</h3><p class="small muted">Цепочка шагов: {input} исходные данные, {prev} ответ прошлого шага, {шаг1} ответ любого шага.</p>
          <div class="row" style="gap:6px"><select class="in" id="sc-pick" style="flex:1"><option value="">новый сценарий</option>${st.scenarios.map(x => `<option>${esc(x.name)}</option>`).join('')}</select><button class="btn sm ghost danger" id="sc-del">${ic('trash', 13)}</button></div>
          <label class="f"><span>Исходные данные {input}</span><textarea class="ta" id="sc-in" rows="3" placeholder="Тема, задание или текст"></textarea></label>
          <div id="sc-steps"></div>
          <div class="row wrap" style="gap:6px;margin-top:6px"><button class="btn sm" id="sc-add">${ic('plus', 13)}Шаг</button><button class="btn sm primary" id="sc-run">${ic('play', 13)}Запустить сценарий</button><button class="btn sm ghost" id="sc-save">Сохранить сценарий</button></div>
          <div id="sc-out"></div></div>
        <div class="card"><h3>Последние прогоны</h3><div style="max-height:260px;overflow:auto"><table class="tbl"><thead><tr><th>Модель</th><th>Время</th><th>Вход</th><th>Выход</th><th>Цена</th><th>Запрос</th></tr></thead><tbody>
          ${st.runs.map(r => `<tr><td>${esc(r.model)}</td><td>${r.seconds} с</td><td>${fmt(r.input)}</td><td>${fmt(r.output)}</td><td>${money(r.cost || 0)}</td><td class="small">${esc((r.label ? r.label + ': ' : '') + r.prompt.slice(0, 60))}</td></tr>`).join('')}</tbody></table></div></div></div></div></div>`;
  let last = [];
  $('#al-out').onclick = async () => { await labReq('/api/ailab/logout', {}).catch(() => {}); sessionStorage.removeItem('ailab'); route(); };
  $('#al-pr').onchange = e => { const p = st.prompts.find(x => x.key === e.target.value); if (p) $('#al-q').value = p.text; };
  $('#al-run').onclick = async () => {
    const models = [...$('#al-m').selectedOptions].map(o => o.value).concat($('#al-mx').value.trim() ? [$('#al-mx').value.trim()] : []);
    const variants = [['А', $('#al-q').value]].concat($('#al-q2').value.trim() ? [['Б', $('#al-q2').value]] : []);
    if (!variants[0][1].trim() || !models.length) { toast('Нужны запрос и хотя бы одна модель', 'warn'); return; }
    const b = $('#al-run'); b.disabled = true; last = [];
    const res = $('#al-res'); res.innerHTML = '';
    for (const m of models) for (const [vn, q] of variants) {
      const label = `${m}${variants.length > 1 ? ' · вариант ' + vn : ''}`;
      res.insertAdjacentHTML('beforeend', `<div class="card al-ans"><div class="row"><b>${esc(label)}</b><span class="spacer"></span><span class="small muted" data-al-meta><span class="spin"></span></span></div><pre class="hl" style="white-space:pre-wrap;max-height:300px;overflow:auto;margin-top:8px"></pre></div>`);
      const cardEl = res.lastElementChild;
      try {
        const r = await labReq('/api/ailab/run', { model: m, system: $('#al-sys').value, prompt: q, max_tokens: +$('#al-max').value || 1500, label: vn });
        $('pre', cardEl).textContent = r.text; $('[data-al-meta]', cardEl).textContent = `${r.seconds} с · ${fmt(r.input)} → ${fmt(r.output)} ток. · ${money(r.cost || 0)}`;
        last.push({ label, text: r.text });
      } catch (er) { $('[data-al-meta]', cardEl).textContent = 'ошибка'; $('pre', cardEl).textContent = er.message; }
    }
    b.disabled = false; $('#al-judge').disabled = last.length < 1;
  };
  $('#al-judge').onclick = async () => {
    const b = $('#al-judge'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Оцениваю...';
    try { const r = await labReq('/api/ailab/judge', { task: $('#al-q').value, answers: last }); $('#al-res').insertAdjacentHTML('afterbegin', `<div class="card"><h3>Оценка судьи</h3><pre class="hl" style="white-space:pre-wrap">${esc(r.text)}</pre></div>`); }
    catch (er) { toast(esc(er.message), 'err'); }
    b.disabled = false; b.innerHTML = ic('star') + 'Оценить судьёй';
  };
  let steps = [{ name: 'План', model: M[0] || '', prompt: 'Составь подробный план по теме: {input}' }, { name: 'Текст', model: M[0] || '', prompt: 'Напиши текст по плану:\n{prev}' }];
  const drawSteps = () => {
    $('#sc-steps').innerHTML = steps.map((x, i) => `<div class="card" style="box-shadow:none;padding:10px;margin-top:8px"><div class="row" style="gap:6px"><b>Шаг ${i + 1}</b><input class="in" data-sc="name" data-i="${i}" value="${esc(x.name)}" style="flex:1">
      <select class="in" data-sc="model" data-i="${i}" style="width:auto">${M.map(m => `<option ${m === x.model ? 'selected' : ''}>${esc(m)}</option>`).join('')}</select><button class="btn sm ghost" data-sc-rm="${i}">${ic('x', 12)}</button></div>
      <textarea class="ta" data-sc="prompt" data-i="${i}" rows="3" style="margin-top:6px">${esc(x.prompt)}</textarea></div>`).join('');
  };
  drawSteps();
  $('#sc-steps').oninput = e => { const t = e.target.closest('[data-sc]'); if (t) steps[+t.dataset.i][t.dataset.sc] = t.value; };
  $('#sc-steps').onchange = e => { const t = e.target.closest('[data-sc]'); if (t) steps[+t.dataset.i][t.dataset.sc] = t.value; };
  $('#sc-steps').onclick = e => { const r = e.target.closest('[data-sc-rm]'); if (r) { steps.splice(+r.dataset.scRm, 1); drawSteps(); } };
  $('#sc-add').onclick = () => { steps.push({ name: 'Шаг ' + (steps.length + 1), model: M[0] || '', prompt: 'Проверь и улучши:\n{prev}' }); drawSteps(); };
  $('#sc-pick').onchange = e => { const x = st.scenarios.find(y => y.name === e.target.value); if (x) { steps = JSON.parse(JSON.stringify(x.steps || [])); $('#sc-in').value = x.input || ''; drawSteps(); } };
  $('#sc-save').onclick = async () => { const name = prompt('Название сценария', $('#sc-pick').value || ''); if (!name) return; await labReq('/api/ailab/save', { kind: 'scenario', item: { name, steps, input: $('#sc-in').value } }); toast('Сценарий сохранён', 'ok', 1500); route(); };
  $('#sc-del').onclick = async () => { const n = $('#sc-pick').value; if (n && await confirmBox('Удалить сценарий?', n, 'Удалить', true)) { await labReq('/api/ailab/save', { kind: 'scenario', item: { name: n }, delete: true }); route(); } };
  $('#sc-run').onclick = async () => {
    const b = $('#sc-run'); b.disabled = true; const out = $('#sc-out'); out.innerHTML = '';
    const results = {}; let prev = '', total = 0, secs = 0;
    for (const [i, x] of steps.entries()) {
      let q = x.prompt.replace(/\{input\}/g, $('#sc-in').value).replace(/\{prev\}/g, prev);
      q = q.replace(/\{шаг(\d+)\}/gi, (m, n) => results[+n] || '');
      out.insertAdjacentHTML('beforeend', `<div class="card" style="box-shadow:none;padding:10px;margin-top:8px"><div class="row"><b>${i + 1}. ${esc(x.name)}</b><span class="spacer"></span><span class="small muted" data-m><span class="spin"></span></span></div><pre class="hl" style="white-space:pre-wrap;max-height:220px;overflow:auto;margin-top:6px"></pre></div>`);
      const c = out.lastElementChild;
      try {
        const r = await labReq('/api/ailab/run', { model: x.model, system: $('#al-sys').value, prompt: q, max_tokens: +$('#al-max').value || 1500, label: 'сценарий: ' + x.name });
        prev = r.text; results[i + 1] = r.text; total += r.cost || 0; secs += r.seconds;
        $('pre', c).textContent = r.text; $('[data-m]', c).textContent = `${r.seconds} с · ${money(r.cost || 0)}`;
      } catch (er) { $('[data-m]', c).textContent = 'ошибка'; $('pre', c).textContent = er.message; break; }
    }
    out.insertAdjacentHTML('beforeend', `<div class="small muted" style="margin-top:6px">Итого: ${secs.toFixed(1)} с, ${money(total)}</div>`);
    b.disabled = false;
  };
  $('#al-save').onclick = async () => {
    const name = prompt('Название конфигурации'); if (!name) return;
    const model = [...$('#al-m').selectedOptions].map(o => o.value)[0] || $('#al-mx').value.trim();
    await labReq('/api/ailab/save', { item: { name, model, system: $('#al-sys').value, prompt: $('#al-q').value, max_tokens: +$('#al-max').value } });
    toast('Сохранено', 'ok', 1500); route();
  };
  main().onclick = async e => {
    const ld = e.target.closest('[data-al-load]'), ap = e.target.closest('[data-al-apply]'), dl = e.target.closest('[data-al-del]');
    const key = (ld && ld.dataset.alLoad) || (ap && ap.dataset.alApply) || (dl && dl.dataset.alDel);
    const c = key && st.configs.find(x => x.name === key);
    if (ld && c) { $('#al-sys').value = c.system || ''; $('#al-q').value = c.prompt || ''; $('#al-max').value = c.max_tokens || 1500; $('#al-mx').value = c.model || ''; }
    if (ap && c) {
      const task = prompt('Для какой задачи сделать эту модель рабочей? plan, text, style, code, report, review, search', 'text'); if (!task) return;
      try { await labReq('/api/ailab/apply', { task, model: c.model }); toast(`Модель ${esc(c.model)} теперь для задачи «${esc(task)}»`, 'ok', 3000); } catch (er) { toast(esc(er.message), 'err'); }
    }
    if (dl && c && await confirmBox('Удалить конфигурацию?', c.name, 'Удалить', true)) { await labReq('/api/ailab/save', { item: { name: c.name }, delete: true }); route(); }
  };
}

// ---------- память проекта ----------
const MEMK = { arch: '🏛 Архитектура', tech: '🧰 Технологии', decision: '✅ Решения', error: '🐞 Ошибки', remark: '👩‍🏫 Замечания', rule: '⛔ Нельзя нарушать' };
function projectMemoryCard() {
  const M = S.P.project_memory || [];
  return `<div class="card" id="pm-card" style="margin-top:18px"><div class="card-h"><div><h2>🧠 Память этой работы</h2><p>Решения этой работы: архитектура, технологии, ошибки, замечания. Каждый раздел получает своё.</p></div>
    <button class="btn" id="pm-collect">${ic('sparkles')}Собрать из работы</button></div>
    <div id="pm-list">${M.length ? M.map((m, i) => `<div class="row" style="gap:6px;padding:4px 0"><span class="badge" style="white-space:nowrap">${MEMK[m.kind] || m.kind}</span><span style="flex:1" class="small">${esc(m.text)}</span>
      <label class="switch small" title="Учитывать"><input type="checkbox" data-pm-on="${i}" ${m.on !== false ? 'checked' : ''}><i></i></label><button class="btn sm ghost" data-pm-del="${i}">${ic('x', 12)}</button></div>`).join('') : '<div class="small muted">Пока пусто. Замечания преподавателя попадают сюда сами.</div>'}</div>
    <div class="row" style="gap:6px;margin-top:8px"><select class="in" id="pm-k" style="width:auto">${Object.entries(MEMK).map(([k, t]) => `<option value="${k}">${t}</option>`).join('')}</select><input class="in" id="pm-t" placeholder="Например: база данных SQLite, без ORM" style="flex:1"><button class="btn" id="pm-add">${ic('plus', 14)}</button></div></div>`;
}
function bindProjectMemory() {
  const card = $('#pm-card'); if (!card) return;
  const redraw = () => { card.outerHTML = projectMemoryCard(); bindProjectMemory(); };
  $('#pm-add').onclick = async () => { const t = $('#pm-t').value.trim(); if (!t) return; S.P.project_memory = (S.P.project_memory || []).concat({ kind: $('#pm-k').value, text: t, on: true, added: new Date().toLocaleDateString('ru-RU') }); await saveNow(); redraw(); };
  $('#pm-collect').onclick = async () => {
    const b = $('#pm-collect'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Собираю...';
    try { await saveNow(); const r = await api.post(`/api/projects/${S.P.id}/memory_collect`); S.P.project_memory = r.items; S.Psnap = snapOf(S.P); redraw(); }
    catch (er) { toast(esc(er.message), 'err', 6000); b.disabled = false; b.innerHTML = ic('sparkles') + 'Собрать из работы'; }
  };
  card.onclick = async e => { const d = e.target.closest('[data-pm-del]'); if (d) { S.P.project_memory.splice(+d.dataset.pmDel, 1); await saveNow(); redraw(); } };
  card.onchange = async e => { const o = e.target.closest('[data-pm-on]'); if (o) { S.P.project_memory[+o.dataset.pmOn].on = o.checked; await saveNow(); } };
}
// Esc закрывает верхнее окно, переход на другую страницу закрывает все окна
document.addEventListener('keydown', e => {
  if (e.key !== 'Escape' || e.defaultPrevented) return;
  const m = [...document.querySelectorAll('.modal-bg')].pop();
  if (m && !m.querySelector('#sq')) m.remove();
});
window.addEventListener('hashchange', () => document.querySelectorAll('.modal-bg').forEach(m => { if (!m.dataset.keep) m.remove(); }));
