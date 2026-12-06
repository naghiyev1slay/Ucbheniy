'use strict';
// Учебный писатель: 12-queue. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- очередь на ночь ----------
const Q_TASKS = {
  project: [['text', 'Дописать текст'], ['program', 'Программа'], ['real_sources', 'Реальные источники'], ['defs', 'Список сокращений'],
    ['slides', 'Презентация'], ['extras', 'Материалы к защите'], ['export', 'Собрать Word и архив']],
  lab: [['code', 'Код'], ['report', 'Отчёт'], ['explain', 'Объяснение .md'], ['export', 'Сохранить в папку']],
  batch: [['run', 'Выполнить выбранные работы пакета']],
};
async function qSave() { if (S.Q) await api.put('/api/queue', S.Q).catch(() => {}); }
function qLog(item, text) {
  item.log = (item.log || []).concat(`${new Date().toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })} ${text}`).slice(-60);
  const el = $(`[data-qlog="${item.id}"]`); if (el) { el.textContent = item.log.join('\n'); el.scrollTop = el.scrollHeight; }
}
async function renderQueue() {
  S.P = null; S.L = null; S.D = null;
  if (!S.qRun) S.Q = await api.get('/api/queue');
  const Q = S.Q, cfg = Q.settings;
  const [works, labs, batches] = await Promise.all([api.get('/api/projects'), api.get('/api/labs'), api.get('/api/batches')]);
  const opts = { project: works.map(w => [w.id, w.name]), lab: labs.map(l => [l.id, l.name]), batch: batches.map(b => [b.id, b.name]) };
  const running = !!S.qRun;
  main().innerHTML = `<div class="page">
    <div class="row" style="margin-bottom:6px"><div><h1>Очередь на ночь</h1><p class="sub" style="margin:0">Поставь работы, лабы и пакеты, нажми «Запустить» и иди спать. Утром здесь будет отчёт.</p></div><span class="spacer"></span>
      ${running ? `<button class="btn" id="q-after" ${S.qRun.stopAfter ? 'disabled' : ''}>${S.qRun.stopAfter ? 'Остановлюсь…' : 'Стоп после текущего'}</button><button class="btn stop" id="q-stop">${ic('stop')}Стоп</button>`
        : `<button class="btn primary big" id="q-start" ${Q.items.some(i => i.status !== 'done') ? '' : 'disabled'}>${ic('moon')}Запустить</button>`}</div>
    <div class="note" style="margin:14px 0 18px">Чтобы утром не было разочарований, каждый шаг проходит проверки: объём, штампы, обрезанные ответы, пустой код, разделы отчёта. ${cfg.review ? 'Плюс Claude сам проверяет каждый раздел и код как преподаватель и исправляет найденное.' : ''} При сбоях сети приложение ждёт и повторяет. Окно приложения должно оставаться открытым${cfg.awake ? ', а уснуть компьютеру приложение не даст' : ''}.</div>
    <div class="grid" style="grid-template-columns:1.6fr 1fr;align-items:start">
      <div>
        <div class="card"><div class="row wrap" style="gap:8px">
          <select class="in" id="q-kind" style="width:auto"><option value="project">Курсовая или реферат</option><option value="lab">Лабораторная</option><option value="batch">Пакет «Лабы extra»</option></select>
          <select class="in" id="q-ref" style="flex:1;min-width:200px"></select>
          <button class="btn primary" id="q-add">${ic('plus')}В очередь</button></div></div>
        <div id="q-list" style="margin-top:14px"></div>
      </div>
      <div>
        <div class="card"><h2 style="margin-bottom:12px">Настройки</h2><div class="grid" style="gap:12px" id="q-cfg">
          <label class="switch"><input type="checkbox" data-qc="review" ${cfg.review ? 'checked' : ''}><i></i><span>Самопроверка Claude<br><span class="small muted">дороже, но качественнее</span></span></label>
          <label class="switch"><input type="checkbox" data-qc="awake" ${cfg.awake ? 'checked' : ''}><i></i>Не давать компьютеру уснуть</label>
          <label class="switch"><input type="checkbox" data-qc="export" ${cfg.export ? 'checked' : ''}><i></i>Утром собрать файлы</label>
          <label class="f"><span>Повторов при ошибке</span><select class="in" data-qc="retries">${[1, 2, 3].map(n => `<option ${+cfg.retries === n ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
          <label class="f"><span>Штампов на 1000 слов не больше</span><input class="in" data-qc="stamps_max" value="${esc(cfg.stamps_max)}"></label></div>
          <div class="small muted" id="q-est" style="margin-top:12px"></div></div>
        <div class="card"><h2>Сейчас</h2><div class="small muted" id="q-now" style="margin-top:6px">${running ? '' : 'Очередь не запущена.'}</div><div class="live" id="q-live" style="display:none"></div></div>
        ${Q.reports && Q.reports.length ? `<div class="card"><h2 style="margin-bottom:10px">☀️ Отчёты</h2>${Q.reports.slice(0, 5).map((r, i) => qReportHtml(r, i === 0)).join('')}</div>` : ''}
      </div></div></div>`;
  const fillRefs = () => { const k = $('#q-kind').value; $('#q-ref').innerHTML = opts[k].length ? opts[k].map(([id, n]) => `<option value="${id}">${esc(n)}</option>`).join('') : '<option value="">пусто</option>'; };
  fillRefs(); $('#q-kind').onchange = fillRefs;
  $('#q-add').onclick = async () => {
    const kind = $('#q-kind').value, ref = $('#q-ref').value; if (!ref) return;
    const name = (opts[kind].find(o => o[0] === ref) || [0, ''])[1];
    const tasks = {}; Q_TASKS[kind].forEach(([k]) => tasks[k] = !['program', 'real_sources', 'defs', 'slides', 'extras'].includes(k));
    if (kind === 'project') { const p = await api.get('/api/projects/' + ref); tasks.program = !!(p.options && p.options.app); tasks.real_sources = !!(p.options && p.options.real_sources); }
    if (kind === 'lab') { const l = await api.get('/api/labs/' + ref); tasks.report = !!l.options.report; tasks.explain = !!l.options.explain; }
    Q.items.push({ id: Math.random().toString(36).slice(2, 10), kind, ref, name, tasks, status: '', log: [] });
    await qSave(); drawQueueList(); qEstimate();
  };
  $('#q-cfg').onchange = async e => { const k = e.target.dataset.qc; if (!k) return; cfg[k] = e.target.type === 'checkbox' ? e.target.checked : e.target.tagName === 'SELECT' ? +e.target.value : (parseFloat(e.target.value) || 8); await qSave(); qEstimate(); if (k === 'review' || k === 'awake') renderQueue(); };
  const s1 = $('#q-start'), s2 = $('#q-stop'), s3 = $('#q-after');
  if (s1) s1.onclick = () => runQueue();
  if (s2) s2.onclick = () => { S.qRun.stop = true; S.qRun.abort && S.qRun.abort.abort(); };
  if (s3) s3.onclick = () => { S.qRun.stopAfter = true; renderQueue(); };
  drawQueueList(); qEstimate();
  main().onclick = openHandler;
}
function drawQueueList() {
  const Q = S.Q, el = $('#q-list'); if (!el) return;
  const sb = $('#q-start'); if (sb) sb.disabled = !Q.items.some(i => i.status !== 'done');
  el.innerHTML = Q.items.length ? Q.items.map((it, i) => `<div class="q-item ${S.qRun && S.qRun.cur === it.id ? 'run' : it.status}" data-qi="${i}">
    <div class="row"><span class="badge accent">${{ project: 'работа', lab: 'лаба', batch: 'пакет' }[it.kind]}</span><b style="flex:1">${esc(it.name)}</b>
      <span class="chip-st ${it.status === 'done' ? 'done' : it.status === 'error' ? 'err' : it.status === 'warn' ? 'work' : S.qRun && S.qRun.cur === it.id ? 'work' : ''}">${S.qRun && S.qRun.cur === it.id ? 'выполняется' : { done: 'готово', error: 'ошибка', warn: 'готово с замечаниями' }[it.status] || 'в очереди'}</span>
      <button class="btn sm ghost" data-qup="${i}" ${i === 0 ? 'disabled' : ''}>${ic('up', 14)}</button>
      ${it.status ? `<button class="btn sm ghost" data-qreset="${i}" title="Поставить заново">${ic('refresh', 14)}</button>` : ''}
      <button class="btn sm ghost danger" data-qdel="${i}" ${S.qRun && S.qRun.cur === it.id ? 'disabled' : ''}>${ic('trash', 14)}</button></div>
    <div class="q-tasks">${Q_TASKS[it.kind].map(([k, t]) => `<label class="switch small"><input type="checkbox" data-qt="${k}" ${it.tasks[k] ? 'checked' : ''}><i></i>${t}</label>`).join('')}</div>
    ${it.log && it.log.length ? `<div class="q-log" data-qlog="${it.id}">${esc(it.log.join('\n'))}</div>` : `<div class="q-log" data-qlog="${it.id}"></div>`}</div>`).join('')
    : `<div class="card empty"><div class="big-ico">${ic('moon')}</div><h2>Очередь пуста</h2><p class="sub">Добавь работы сверху. Можно ставить сколько угодно.</p></div>`;
  el.onchange = async e => {
    const row = e.target.closest('[data-qi]'), k = e.target.dataset.qt; if (!row || !k) return;
    Q.items[+row.dataset.qi].tasks[k] = e.target.checked; await qSave(); qEstimate();
  };
  el.onclick = async e => {
    const up = e.target.closest('[data-qup]'), del = e.target.closest('[data-qdel]'), rs = e.target.closest('[data-qreset]');
    if (up) { const i = +up.dataset.qup; [Q.items[i - 1], Q.items[i]] = [Q.items[i], Q.items[i - 1]]; }
    else if (del) Q.items.splice(+del.dataset.qdel, 1);
    else if (rs) { const it = Q.items[+rs.dataset.qreset]; it.status = ''; it.log = []; }
    else return;
    await qSave(); drawQueueList(); qEstimate();
  };
}
async function qEstimate() {
  const el = $('#q-est'); if (!el) return;
  let inp = 0, out = 0, cost = 0, units = 0, req = 0, hasUnits = false;
  for (const it of S.Q.items.filter(i => i.status !== 'done')) {
    try {
      const body = it.kind === 'project' ? { kind: 'project', id: it.ref, with_program: it.tasks.program, with_slides: it.tasks.slides } : { kind: it.kind === 'lab' ? 'lab' : 'batch', id: it.ref };
      const r = await api.post('/api/estimate', { ...body, review: S.Q.settings.review });
      inp += r.input; out += r.output; cost += r.cost; req += r.requests; if (r.units != null) { units += r.units; hasUnits = true; }
    } catch {}
  }
  el.textContent = req ? 'Вся очередь: ' + estLabel({ input: inp, output: out, cost, requests: req, units: hasUnits ? units : null }) : '';
}
function qReportHtml(r, open) {
  const dur = r.finished ? Math.round((r.finished - r.started) / 60) : 0;
  return `<details ${open ? 'open' : ''} style="margin-bottom:10px"><summary style="cursor:pointer"><b>${when(r.started)}</b> <span class="small muted">· ${dur} мин · ${r.items.length} ${plural(r.items.length, 'задача', 'задачи', 'задач')}${r.spent ? ' · ' + (r.units != null ? fmtTok(r.units) + ' токенов ключа' : money(r.spent)) : ''}</span></summary>
    ${r.items.map(x => `<div style="margin:8px 0 0 6px"><b>${x.errors.length ? '❌' : x.warn.length ? '🟡' : '✅'} ${esc(x.name)}</b>
      ${x.done.length ? `<div class="small">Сделано: ${esc(x.done.join(', '))}</div>` : ''}
      ${x.fixed.length ? `<div class="small" style="color:var(--accent)">Исправлено автоматически: ${esc(x.fixed.join('; '))}</div>` : ''}
      ${x.warn.length ? `<div class="small" style="color:var(--warn)">Проверь сам: ${esc(x.warn.join('; '))}</div>` : ''}
      ${x.errors.length ? `<div class="small" style="color:var(--err)">Ошибки: ${esc(x.errors.join('; '))}</div>` : ''}</div>`).join('')}</details>`;
}
function qNow(text) { const n = $('#q-now'); if (n) n.innerHTML = text; renderActivity(); }
function qLive(t) { const l = $('#q-live'); if (l) { l.style.display = t ? 'block' : 'none'; l.textContent = (t || '').slice(-2500); l.scrollTop = l.scrollHeight; } }
const FATAL = /баланс|лимит .*исчерпан|закончились|не принял ключ|API-ключ не принят|Не указан API-ключ/i;
const NETERR = /failed to fetch|networkerror|load failed|связ|подключ|connect|timed? ?out|timeout|соединени|интернет|502|503|504|529|overloaded|перегруж/i;
async function netWait(stopRef, log, maxMin = 60) {
  // обрыв интернета ночью (роутер перезагружался): ждём сеть, а не сжигаем попытки и всю очередь
  const t0 = Date.now();
  while (Date.now() - t0 < maxMin * 60000) {
    if (stopRef && stopRef.stop) return false;
    try { const r = await api.get('/api/net_check'); if (r.ok) return true; } catch {}
    log && log('нет связи, жду сеть...');
    await new Promise(r => setTimeout(r, 30000));
  }
  return false;
}
async function withRetry(fn, { label = '', stopRef = null, log = null, tries = 3, onFatal = null } = {}) {
  for (let a = 1; a <= tries; a++) {
    if (stopRef && stopRef.stop) throw Object.assign(new Error('остановлено'), { name: 'AbortError' });
    try { return await fn(); }
    catch (e) {
      if (e.name === 'AbortError') throw e;
      if (FATAL.test(e.message)) { onFatal && onFatal(e.message); throw e; }
      if (NETERR.test(e.message)) {
        log && log(`⚠ ${label}: ${e.message}. Жду, пока появится связь`);
        if (await netWait(stopRef, log)) { a--; continue; }  // попытка не тратится, если просто не было сети
      }
      log && log(`⚠ ${label}: ${e.message}${a < tries ? `, повтор через ${a * 30} с` : ''}`);
      if (a === tries) throw e;
      await new Promise(r => setTimeout(r, a * 30000));
    }
  }
}
async function qRetry(item, label, fn) {
  const R = S.qRun;
  return withRetry(fn, { label, stopRef: R, log: m => qLog(item, m), tries: (S.Q.settings.retries || 2) + 1, onFatal: m => { R.fatal = m; } });
}
const qStream = (url, body) => streamPost(url, body, qLive, S.qRun.abort.signal);
async function qPutSection(pid, h, text) {
  await api.post(`/api/projects/${pid}/section`, { heading: h, text });
  if (S.P && S.P.id === pid) { S.P.sections[h] = text; if (S.Psnap && S.Psnap.id === pid) S.Psnap.sections[h] = text; if ($('#toc')) renderToc(); }
}
async function qCheckFix(item, rep, pid, h, kind, target) {
  // проверки без токенов, затем самопроверка Claude
  const cfg = S.Q.settings;
  let text = (await api.get('/api/projects/' + pid)).sections[h] || '';
  if (['sources', 'keywords', 'abstract_en', 'defs'].includes(kind)) return;
  if (target && words(text) < target * 0.75) {
    qLog(item, `  «${h}»: коротко (${words(text)} из ${target}), дописываю`);
    const out = await qRetry(item, 'дописать', () => qStream('/api/stream/section_fix', { project_id: pid, heading: h, instruction: `Раздел получился коротким. Дополни его до объёма около ${target} слов: раскрой подробнее, добавь примеры и пояснения, не повторяйся.` }));
    text = await cleanText(cleanSection(out, h)); await qPutSection(pid, h, text);
    if (words(text) < target * 0.6) rep.warn.push(`«${h}»: всё ещё коротко (${words(text)} из ${target} слов)`);
    else rep.fixed.push(`«${h}» дописан до объёма`);
  }
  const st = await api.post('/api/stamps', { text });
  if (st.per1k > (cfg.stamps_max || 8) && st.words > 120) {
    qLog(item, `  «${h}»: много штампов (${st.per1k}), стилизую`);
    const out = await qRetry(item, 'стилизация', () => qStream('/api/stream/rewrite', { text, project_id: pid }));
    snap('project', pid, 'sections:' + h, text, 'очередь: до стилизации');
    text = await cleanText(out.trim()); await qPutSection(pid, h, text); rep.fixed.push(`«${h}» очищен от штампов`);
  }
  if (cfg.review) {
    const rv = await qRetry(item, 'самопроверка', () => qStream('/api/stream/review', { kind: 'section', project_id: pid, heading: h }));
    if (!/^\s*OK\b/i.test(rv) && /ПРОБЛЕМЫ|^-/m.test(rv)) {
      const issues = rv.replace(/===\s*ПРОБЛЕМЫ\s*===/, '').trim();
      qLog(item, `  «${h}»: самопроверка нашла замечания, исправляю`);
      snap('project', pid, 'sections:' + h, text, 'очередь: до исправления по самопроверке');
      const out = await qRetry(item, 'исправление', () => qStream('/api/stream/section_fix', { project_id: pid, heading: h, instruction: issues }));
      await qPutSection(pid, h, await cleanText(cleanSection(out, h)));
      rep.fixed.push(`«${h}»: ${issues.split('\n')[0].replace(/^-\s*/, '').slice(0, 80)}`);
    }
  }
}
async function qProject(item, rep) {
  const pid = item.ref, T = item.tasks;
  try { await api.post(`/api/versions/project/${pid}`, { label: 'перед ночной очередью', auto: true }); } catch (er) { /* пустая работа */ }
  let p = await api.get('/api/projects/' + pid);
  if (!p.plan.trim()) {
    qNow(`<b>${esc(item.name)}</b><br>составляю план`); qLog(item, 'План');
    const plan = await qRetry(item, 'план', () => qStream('/api/stream/plan', { project_id: pid }));
    await api.put('/api/projects/' + pid, { plan: plan.split('\n').map(l => l.trim()).filter(Boolean).join('\n') }); rep.done.push('план');
  }
  if (T.program && !(p.files || []).length) {
    qNow(`<b>${esc(item.name)}</b><br>пишу программу`); qLog(item, 'Программа');
    const raw = await qRetry(item, 'программа', () => qStream('/api/stream/project_code', { project_id: pid }));
    const { files, notes } = await filesOrRepair(raw, parseFiles(raw));
    if (!files.length) rep.warn.push('программа не разобралась на файлы');
    else {
      await api.put('/api/projects/' + pid, { files, notes, code_raw: raw }); rep.done.push(`программа (${files.length} ${plural(files.length, 'файл', 'файла', 'файлов')})`);
      if (S.Q.settings.review) {  // программу курсового тоже проверяем и исправляем, как код лаб
        const rv = await qRetry(item, 'проверка программы', () => qStream('/api/stream/review', { kind: 'code', project_id: pid }));
        if (!/^\s*OK\b/i.test(rv) && /ПРОБЛЕМЫ|^-/m.test(rv)) {
          const issues = rv.replace(/===\s*ПРОБЛЕМЫ\s*===/, '').trim();
          qLog(item, '  проверка программы нашла замечания, исправляю');
          snap('project', pid, 'files', files, 'очередь: до исправления программы');
          const raw2 = await qRetry(item, 'исправление программы', () => qStream('/api/stream/project_code', { project_id: pid, request: 'Исправь по замечаниям проверки: ' + issues }));
          const f2 = codeAnswer(raw2, files);
          if (f2.files.length) { await api.put('/api/projects/' + pid, { files: f2.files, notes: f2.notes || notes }); rep.fixed.push('программа исправлена по проверке'); }
        }
      }
    }
  }
  if (T.text) {
    p = await api.get('/api/projects/' + pid);
    const r = await api.post('/api/parse', { plan: p.plan, pages: p.pages });
    const kinds = Object.fromEntries(r.items.map(i => [i.heading, i.kind]));
    let n = 0;
    for (const h of r.order) {
      if (S.qRun.stop) break;
      p = await api.get('/api/projects/' + pid);
      if (!isUnfinished(p.sections[h])) continue;
      qNow(`<b>${esc(item.name)}</b><br>${esc(h)}`); qLog(item, `Раздел «${h}»`);
      const real = kinds[h] === 'sources' && T.real_sources && S.settings.api_format !== 'openai';
      const out = await qRetry(item, h, () => qStream(real ? '/api/stream/sources_search' : '/api/stream/section', { project_id: pid, heading: h }));
      await qPutSection(pid, h, await cleanText(cleanSection(out, h), ['sources', 'defs'].includes(kinds[h])));
      await qCheckFix(item, rep, pid, h, kinds[h], r.alloc[h]);
      n++;
    }
    if (n) rep.done.push(`разделов: ${n}`);
  }
  if (T.defs) {
    qNow(`<b>${esc(item.name)}</b><br>список сокращений`); qLog(item, 'Сокращения');
    const d = await api.post(`/api/projects/${pid}/add_defs`, { kind: 'abbr' });
    const out = await qRetry(item, 'сокращения', () => qStream('/api/stream/section', { project_id: pid, heading: d.heading }));
    await qPutSection(pid, d.heading, await cleanText(cleanSection(out, d.heading), true)); rep.done.push('сокращения');
  }
  if (T.slides) {
    p = await api.get('/api/projects/' + pid);
    if (!(p.slides || []).length) {
      qNow(`<b>${esc(item.name)}</b><br>презентация`); qLog(item, 'Презентация');
      const raw = await qRetry(item, 'презентация', () => qStream('/api/stream/slides', { project_id: pid, count: p.slides_count || 10, wishes: p.slides_wishes || '' }));
      const sl = await api.post('/api/parse_slides', { raw, expected: p.slides_count || 10, repair: true });
      if (sl.slides.length) { await api.put('/api/projects/' + pid, { slides: sl.slides }); rep.done.push(`презентация (${sl.slides.length} сл.)`); }
      else rep.warn.push('слайды не разобрались');
    }
  }
  if (T.extras) {
    for (const k of ['defense_speech', 'defense_questions']) {
      p = await api.get('/api/projects/' + pid);
      if ((p.extras[k] || '').trim()) continue;
      qLog(item, k === 'defense_speech' ? 'Текст выступления' : 'Вопросы к защите');
      const out = await qRetry(item, k, () => qStream('/api/stream/extra', { project_id: pid, kind: k }));
      p.extras[k] = await cleanText(out); await api.put('/api/projects/' + pid, { extras_patch: { [k]: p.extras[k] } });
    }
    rep.done.push('материалы к защите');
  }
  if (item.mq) await qMaxQuality(item, rep);
  if (T.export && S.Q.settings.export) {
    try { const ex = await api.post(`/api/projects/${pid}/export`); (ex.warnings || []).forEach(w => rep.warn.push(`Word: ${w}`)); await api.post(`/api/projects/${pid}/export_zip`, { mode: 'all' }); rep.done.push('Word и архив собраны'); }
    catch (e) { rep.warn.push('сборка файлов: ' + e.message); }
  }
  p = await api.get('/api/projects/' + pid);
  const left = (await api.post('/api/parse', { plan: p.plan, pages: p.pages })).items.filter(i => i.leaf && isUnfinished(p.sections[i.heading])).length;
  if (left && T.text) rep.warn.push(`не написано разделов: ${left}`);
}
async function qLab(item, rep, lid, T) {
  const cfg = S.Q.settings;
  try { await api.post(`/api/versions/lab/${lid}`, { label: 'перед ночной очередью', auto: true }); } catch (er) { /* пустая лаба */ }
  let L = await api.get('/api/labs/' + lid);
  const label = L.number ? `ЛР ${L.number}` : 'лаба';
  if (T.code && !L.files.length && isOffice(L)) {  // офисная лаба: настоящий файл Excel или Word вместо кода
    qNow(`<b>${esc(item.name)}</b><br>${label}: файл ${esc(L.language)}`); qLog(item, `${label}: файл ${L.language}`);
    const r = await qRetry(item, 'офисный файл', () => api.post(`/api/labs/${lid}/office`, {}));
    if (r.shots && r.shots.length) await api.put('/api/labs/' + lid, { shots: r.shots });
    rep.done.push(`${label}: файл ${L.language}`);
    L = await api.get('/api/labs/' + lid);
  }
  if (T.code && !L.files.length) {
    qNow(`<b>${esc(item.name)}</b><br>${label}: код`); qLog(item, `${label}: код`);
    const raw = await qRetry(item, 'код', () => qStream('/api/stream/lab_code', { lab_id: lid }));
    let { files, notes } = await filesOrRepair(raw, parseFiles(raw));
    if (!files.length) {
      qLog(item, '  код не разобрался, пробую ещё раз');
      ({ files, notes } = parseFiles(await qRetry(item, 'код', () => qStream('/api/stream/lab_code', { lab_id: lid, request: 'Строго соблюдай формат === FILE: имя === и блоки кода.' }))));
    }
    if (!files.length) throw new Error(`${label}: модель не вернула код`);
    await api.put('/api/labs/' + lid, { files, notes, code_raw: raw });
    if (cfg.review) {
      const rv = await qRetry(item, 'проверка кода', () => qStream('/api/stream/review', { kind: 'code', lab_id: lid }));
      if (!/^\s*OK\b/i.test(rv) && /ПРОБЛЕМЫ|^-/m.test(rv)) {
        const issues = rv.replace(/===\s*ПРОБЛЕМЫ\s*===/, '').trim();
        qLog(item, '  проверка кода нашла замечания, исправляю');
        snap('lab', lid, 'files', files, 'очередь: до исправления по проверке');
        const raw2 = await qRetry(item, 'исправление кода', () => qStream('/api/stream/lab_code', { lab_id: lid, request: 'Исправь по замечаниям проверки: ' + issues }));
        const f2 = codeAnswer(raw2, files);
        if (f2.files.length) { await api.put('/api/labs/' + lid, { files: f2.files, notes: f2.notes }); rep.fixed.push(`${label}: код исправлен (${issues.split('\n')[0].replace(/^-\s*/, '').slice(0, 70)})`); }
      }
    }
    rep.done.push(`${label}: код`);
  }
  L = await api.get('/api/labs/' + lid);
  if (isRunnable(L) && L.files.length && !(L.shots || []).length) {
    qNow(`<b>${esc(item.name)}</b><br>${label}: проверка запуском`); qLog(item, `${label}: запуск`);
    try {
      let stdin = await qRetry(item, 'ввод', () => genTestInput(lid));
      let r = await runLabOnce(lid, stdin);
      if (r.needs_input) { stdin = await qRetry(item, 'ввод', () => genTestInput(lid)); r = await runLabOnce(lid, stdin); }
      if (r.missing_module) {
        qLog(item, `  нужна библиотека ${r.missing_module}, ставлю её`);
        try { await api.post(`/api/labs/${lid}/pip`, { module: r.missing_module }); r = await runLabOnce(lid, stdin); rep.done.push(`${label}: установлена библиотека ${r.missing_module || ''}`.trim()); }
        catch (e) { rep.warn.push(`${label}: не удалось поставить библиотеку ${r.missing_module}: ${e.message}`); }
      }
      for (let a = 0; !r.ok && !r.needs_input && !r.missing_module && a < 2; a++) {
        qLog(item, `  упала с ошибкой, исправляю (${a + 1})`);
        snap('lab', lid, 'files', L.files, 'очередь: до исправления по запуску');
        const raw = await qRetry(item, 'исправление', () => qStream('/api/stream/lab_code', { lab_id: lid, request: `При запуске с вводом:\n${stdin}\nпрограмма упала:\n${r.stderr}\nИсправь причину.` }));
        const f = codeAnswer(raw, L.files);
        if (!f.files.length) break;
        await api.put('/api/labs/' + lid, { files: f.files, notes: f.notes }); L.files = f.files;
        r = await runLabOnce(lid, stdin);
        if (r.ok) rep.fixed.push(`${label}: код исправлен по ошибке запуска`);
      }
      if (r.ok) { await api.put('/api/labs/' + lid, { shots: [{ file: r.shot, caption: 'Результат работы программы' }, ...(r.plot_shots || []).map(p => ({ file: p, caption: 'График, построенный программой' }))] }); rep.done.push(`${label}: проверена запуском, скриншот в отчёте`); }
      else rep.warn.push(`${label}: программа не прошла запуск (${(r.stderr || '').trim().split('\n').pop().slice(0, 80)})`);
    } catch (e) { if (e.name === 'AbortError' || S.qRun.fatal) throw e; rep.warn.push(`${label}: запуск не удался: ${e.message}`); }
  }
  L = await api.get('/api/labs/' + lid);
  if (T.report && L.options.report && !L.report.trim()) {
    qNow(`<b>${esc(item.name)}</b><br>${label}: отчёт`); qLog(item, `${label}: отчёт`);
    let rep_t = await cleanText((await qRetry(item, 'отчёт', () => qStream('/api/stream/lab_report', { lab_id: lid }))).trim());
    await api.put('/api/labs/' + lid, { report: rep_t });
    const heads = (rep_t.match(/^##\s+.+$/gm) || []).length;
    if (heads < 3 || !/##\s*Вывод/i.test(rep_t)) {
      qLog(item, '  в отчёте не хватает разделов, дополняю');
      rep_t = await cleanText((await qRetry(item, 'отчёт', () => qStream('/api/stream/lab_report_fix', { lab_id: lid, remarks: 'Добавь недостающие разделы: Цель работы, Задание, Ход работы, Результаты работы, Вывод. Каждый с «## ».' }))).trim());
      await api.put('/api/labs/' + lid, { report: rep_t }); rep.fixed.push(`${label}: дополнены разделы отчёта`);
    }
    if (cfg.review) {
      const rv = await qRetry(item, 'проверка отчёта', () => qStream('/api/stream/review', { kind: 'report', lab_id: lid }));
      if (!/^\s*OK\b/i.test(rv) && /ПРОБЛЕМЫ|^-/m.test(rv)) {
        const issues = rv.replace(/===\s*ПРОБЛЕМЫ\s*===/, '').trim();
        snap('lab', lid, 'report', rep_t, 'очередь: до исправления по проверке');
        rep_t = await cleanText((await qRetry(item, 'исправление отчёта', () => qStream('/api/stream/lab_report_fix', { lab_id: lid, remarks: issues }))).trim());
        await api.put('/api/labs/' + lid, { report: rep_t }); rep.fixed.push(`${label}: отчёт исправлен по самопроверке`);
      }
    }
    rep.done.push(`${label}: отчёт`);
  }
  L = await api.get('/api/labs/' + lid);
  if (T.explain && L.options.explain && !(L.explain || '').trim()) {
    qNow(`<b>${esc(item.name)}</b><br>${label}: объяснение`); qLog(item, `${label}: объяснение`);
    const ex = await qRetry(item, 'объяснение', () => qStream('/api/stream/lab_explain', { lab_id: lid }));
    await api.put('/api/labs/' + lid, { explain: ex.trim() }); rep.done.push(`${label}: объяснение`);
  }
  if (T.export && S.Q.settings.export) { try { const ex = await api.post(`/api/labs/${lid}/export`); (ex.warnings || []).forEach(w => rep.warn.push(`${label}: ${w}`)); } catch (e) { rep.warn.push(`${label}: сохранение: ${e.message}`); } }
}
async function qBatch(item, rep) {
  const B = await api.get('/api/batches/' + item.ref);
  for (let idx = 0; idx < B.items.length; idx++) {
    const it = B.items[idx];
    if (S.qRun.stop || !it.selected || it.skip || it.status === 'done') continue;
    try {
      const { lab_id } = await api.post(`/api/batches/${B.id}/make_lab/${idx}`);
      it.lab_id = lab_id;
      await qLab(item, rep, lab_id, { code: true, report: true, explain: true, export: true });
      it.status = 'done'; it.error = '';
    } catch (e) { if (e.name === 'AbortError' || S.qRun.fatal) throw e; it.status = 'error'; it.error = e.message; rep.errors.push(`ЛР ${it.number}: ${e.message}`); }
    await api.put('/api/batches/' + B.id, { items: B.items });
  }
}
async function runQueue() {
  if (S.qRun || S.batch) { if (S.batch) toast('Сначала дождись окончания «Лаб extra»', 'warn'); return; }
  const Q = S.Q;
  S.qRun = { stop: false, stopAfter: false, abort: new AbortController(), cur: null, fatal: null };
  if (Q.settings.awake) api.post('/api/keepawake', { on: true }).catch(() => {});
  const u0 = await api.get('/api/usage');
  const report = { started: Date.now() / 1000, items: [] };
  renderQueue();
  for (const item of Q.items) {
    if (S.qRun.stop || S.qRun.stopAfter || S.qRun.fatal) break;
    if (item.status === 'done') continue;
    S.qRun.cur = item.id; item.log = []; drawQueueList();
    const rep = { name: item.name, done: [], fixed: [], warn: [], errors: [] };
    qLog(item, '▶ Старт');
    try {
      if (item.kind === 'project') await qProject(item, rep);
      else if (item.kind === 'lab') await qLab(item, rep, item.ref, item.tasks);
      else await qBatch(item, rep);
    } catch (e) {
      if (e.name === 'AbortError') { rep.warn.push('остановлено вручную'); }
      else rep.errors.push(e.message);
    }
    item.status = rep.errors.length ? 'error' : rep.warn.length ? 'warn' : 'done';
    qLog(item, item.status === 'done' ? '✅ Готово' : item.status === 'warn' ? '🟡 Готово с замечаниями' : '❌ С ошибками');
    report.items.push(rep);
    await qSave(); drawQueueList(); qLive('');
  }
  const u1 = await api.get('/api/usage').catch(() => u0);
  report.finished = Date.now() / 1000; report.spent = (u1.total || 0) - (u0.total || 0);
  report.units = S.settings.reseller && S.settings.reseller.enabled ? (u1.units_used || 0) - (u0.units_used || 0) : null;
  if (S.qRun.fatal) report.items.push({ name: 'Очередь остановлена', done: [], fixed: [], warn: [], errors: [S.qRun.fatal] });
  Q.reports = [report].concat(Q.reports || []).slice(0, 10);
  S.qRun = null;
  await qSave();
  if (Q.settings.awake) api.post('/api/keepawake', { on: false }).catch(() => {});
  qNow('Очередь не запущена.'); refreshFoot();
  if ($('#q-list')) renderQueue();
  toast('Очередь на ночь завершена. Отчёт на странице очереди.', 'ok', 8000); notifyDone('Очередь на ночь завершена', 'Отчёт ждёт на странице очереди', true);
}
