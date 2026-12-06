'use strict';
// Учебный писатель: 10-remarks-defense. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- замечания преподавателя ----------
function remarksCard(kind) {
  return `<div class="card" id="remarks-${kind}">
    <div class="card-h"><div><h2>📝 Замечания преподавателя</h2><p>${kind === 'project' ? 'Вставь замечания: приложение найдёт нужные разделы, покажет, что исправит, и поправит только их.' : 'Вставь замечания: приложение доработает код и поправит отчёт.'}</p></div></div>
    <textarea class="ta" id="rm-text-${kind}" rows="5" placeholder="Например: во введении нет объекта и предмета исследования; в главе 2 мало про базу данных; выводы слишком общие"></textarea>
    ${kind === 'lab' ? `<div class="row" style="margin-top:10px;gap:16px"><label class="switch small"><input type="checkbox" id="rm-code" checked><i></i>Исправить код</label><label class="switch small"><input type="checkbox" id="rm-rep" checked><i></i>Исправить отчёт</label></div>` : ''}
    <div class="row wrap" style="margin-top:12px;gap:8px"><button class="btn primary" id="rm-go-${kind}">${ic('wand')}${kind === 'project' ? 'Разобрать замечания' : 'Исправить по замечаниям'}</button>
      <button class="btn" id="rm-mem-${kind}" title="Сделать из замечаний постоянные правила, чтобы в следующих работах этих ошибок не было">🧠 Запомнить на будущее</button></div>
    <div id="rm-res-${kind}"></div></div>`;
}
function bindRemarks(kind) {
  const card = $('#remarks-' + kind); if (!card) return;
  const go = $('#rm-go-' + kind), res = $('#rm-res-' + kind);
  $('#rm-mem-' + kind).onclick = () => {
    const remarks = $('#rm-text-' + kind).value.trim();
    if (!remarks) { toast('Сначала вставь замечания', 'warn'); return; }
    const work = kind === 'project' ? `${S.P.work_type} «${S.P.topic}»` : `лабораторная ${S.L.number || ''} по «${S.L.discipline || ''}»`;
    memoryFromRemarks(remarks, work, kind === 'project' ? 'works' : 'labs');
  };
  go.onclick = async () => {
    const remarks = $('#rm-text-' + kind).value.trim();
    if (!remarks) { toast('Вставь замечания', 'warn'); return; }
    if (S.busy) { toast('Дождись окончания текущей генерации', 'warn'); return; }
    if (kind === 'lab') return fixLab(remarks, go, res);
    await saveNow();
    go.disabled = true; go.innerHTML = '<span class="spin"></span>Разбираю...';
    try {
      const raw = await streamPost('/api/stream/remarks_plan', { project_id: S.P.id, remarks }, () => {});
      const known = leaves().map(i => i.heading);
      const R = await api.post('/api/parse_fixes', { raw, headings: known });
      const list = R.fixes.concat(R.unmatched.map(u => ({ ...u, unmatched: true })));
      if (!list.length && !R.new.length && !R.format.length && !R.code.length && !R.title.length) throw new Error('Не удалось разобрать замечания. Уточни формулировки.');
      const extraBlock = (title, items, act) => items.length ? `<div class="note" style="margin-top:10px"><b>${title}</b><ul style="margin:6px 0 0 18px">${items.map(t => `<li>${esc(t)}</li>`).join('')}</ul>${act || ''}</div>` : '';
      res.innerHTML = `<div style="margin-top:14px">${list.length ? `<b>Что будет исправлено в тексте</b><div class="grid" style="gap:8px;margin-top:8px">${list.map((f, i) => `<label class="pick" style="align-items:flex-start"><input type="checkbox" data-fx="${i}" ${f.unmatched ? '' : 'checked'} style="margin-top:3px">
        <span style="flex:1"><b>${esc(f.heading)}</b>${f.unmatched ? ' <span class="badge warn">раздел не найден, выбери</span>' : ''}<br>
        ${f.unmatched ? `<select class="in" data-fh="${i}" style="margin-top:6px"><option value="">выбери раздел</option>${known.map(h => `<option>${esc(h)}</option>`).join('')}</select>` : ''}
        <input class="in" data-fi="${i}" value="${esc(f.instruction)}" style="margin-top:6px"></span><span class="chip-st" data-fs="${i}"></span></label>`).join('')}</div>` : ''}
        ${R.new.length ? `<div class="note" style="margin-top:10px"><b>Новые разделы</b>${R.new.map((n, i) => `<label class="pick" style="margin-top:6px"><input type="checkbox" data-nw="${i}" checked><span>«${esc(n.title)}»${n.after ? ` после «${esc(n.after)}»` : ''}: ${esc(n.instruction)}</span></label>`).join('')}<div class="small muted">Отмеченные добавятся в план и напишутся.</div></div>` : ''}
        ${extraBlock('Оформление', R.format, '<div class="small muted" style="margin-top:6px">Текст от этого не меняется. Поправь параметры в «Настройках» → «Параметры оформления Word» и пересобери Word.</div>')}
        ${extraBlock('Программа', R.code, S.P.files && S.P.files.length ? `<button class="btn sm" id="rm-code-fix" style="margin-top:8px">${ic('wand', 14)}Доработать программу по этим замечаниям</button>` : '')}
        ${extraBlock('Титульный лист', R.title, '<div class="small muted" style="margin-top:6px">Поправь поля на вкладке «Параметры» → «Титульный лист».</div>')}
        ${list.length || R.new.length ? `<button class="btn primary" id="rm-apply" style="margin-top:12px">${ic('check')}Исправить выбранное</button>` : ''}</div>`;
      const cf = $('#rm-code-fix', res);
      if (cf) cf.onclick = async () => {
        cf.disabled = true; cf.innerHTML = '<span class="spin"></span>Дорабатываю...';
        try {
          snap('project', S.P.id, 'files', S.P.files, 'до правки программы по замечаниям');
          const out = await streamPost('/api/stream/project_code', { project_id: S.P.id, request: 'Замечания преподавателя к программе: ' + R.code.join('; ') }, () => {});
          const r = codeAnswer(out, S.P.files); if (r.files.length) { S.P.files = r.files; S.P.notes = r.notes || S.P.notes; await saveNow(); }
          cf.textContent = 'Программа доработана';
        } catch (e) { toast(esc(e.message), 'err', 7000); cf.disabled = false; cf.textContent = 'Повторить'; }
      };
      if (!$('#rm-apply', res)) return;
      $('#rm-apply', res).onclick = async () => {
        const btn = $('#rm-apply', res); btn.disabled = true;
        try { if (kind === 'project') { await saveNow(); await api.post(`/api/versions/project/${S.P.id}`, { label: 'перед правками по замечаниям', auto: true }); } else if (S.L) { await labSaveNow(); await api.post(`/api/versions/lab/${S.L.id}`, { label: 'перед правками по замечаниям', auto: true }); } } catch (er) { /* версия не обязательна */ }
        S.busy = 'fix'; S.abort = new AbortController();
        let n = 0;
        for (let i = 0; i < R.new.length; i++) {  // новые главы: в план, потом пишем
          if (!$(`[data-nw="${i}"]`, res).checked) continue;
          const nw = R.new[i], lines = S.P.plan.split('\n');
          const at = nw.after ? lines.findIndex(l => l.trim() === nw.after) : -1;
          lines.splice(at >= 0 ? at + 1 : lines.length, 0, nw.title);
          S.P.plan = lines.join('\n'); S.P.section_wishes[nw.title] = nw.instruction; await saveNow(); await parsePlan();
          try { await writeSection(nw.title); n++; } catch {}
        }
        for (let i = 0; i < list.length; i++) {
          if (!$(`[data-fx="${i}"]`, res) || !$(`[data-fx="${i}"]`, res).checked) continue;
          const f = list[i], stEl = $(`[data-fs="${i}"]`, res);
          const h = f.unmatched ? ($(`[data-fh="${i}"]`, res) || {}).value : f.heading;
          if (!h) { stEl.textContent = 'не выбран раздел'; continue; }
          stEl.className = 'chip-st work'; stEl.textContent = 'правлю...';
          try {
            snap('project', S.P.id, 'sections:' + h, S.P.sections[h] || '', 'до правки по замечаниям');
            const out = await streamPost('/api/stream/section_fix', { project_id: S.P.id, heading: h, instruction: $(`[data-fi="${i}"]`, res).value }, () => {}, S.abort.signal);
            S.P.sections[h] = await cleanText(cleanSection(out, h)); await saveNow();
            stEl.className = 'chip-st done'; stEl.textContent = 'готово'; n++;
          } catch (e) { stEl.className = 'chip-st err'; stEl.textContent = 'ошибка'; if (e.name === 'AbortError') break; toast(esc(e.message), 'err'); }
        }
        S.busy = null; S.abort = null; btn.disabled = false; refreshFoot();
        toast(`Исправлено разделов: ${n}. Старые версии лежат в «Истории» каждого раздела.`, 'ok', 6000);
      };
    } catch (e) { toast(esc(e.message), 'err', 7000); }
    finally { go.disabled = false; go.innerHTML = ic('wand') + 'Разобрать замечания'; refreshFoot(); }
  };
}
async function fixLab(remarks, go, res) {
  const L = S.L, doCode = $('#rm-code').checked, doRep = $('#rm-rep').checked;
  await labSaveNow();
  go.disabled = true; S.busy = 'fix';
  const step = t => { go.innerHTML = `<span class="spin"></span>${t}`; };
  try {
    if (doCode && L.files.length) {
      step('Правлю код...');
      snap('lab', L.id, 'files', L.files, 'до правки по замечаниям');
      const raw = await streamPost('/api/stream/lab_code', { lab_id: L.id, request: 'Замечания преподавателя: ' + remarks }, () => {});
      const { files, notes } = codeAnswer(raw, L.files);
      if (files.length) { L.files = files; L.notes = notes; await labSaveNow(); }
    }
    if (doRep && L.report.trim()) {
      step('Правлю отчёт...');
      snap('lab', L.id, 'report', L.report, 'до правки по замечаниям');
      L.report = await cleanText((await streamPost('/api/stream/lab_report_fix', { lab_id: L.id, remarks }, () => {})).trim());
      await labSaveNow();
      if ($('#rep')) $('#rep').value = L.report;
    }
    res.innerHTML = `<div class="note" style="margin-top:12px;background:var(--ok-soft);color:var(--ok)">Готово. Прошлые версии можно вернуть кнопкой «История».</div>`;
  } catch (e) { toast(esc(e.message), 'err', 7000); }
  finally { S.busy = null; go.disabled = false; go.innerHTML = ic('wand') + 'Исправить по замечаниям'; labSteps(); refreshFoot(); }
}

// ---------- сокращения и глоссарий ----------
function defsCard() {
  const has = k => leaves().some(i => i.heading === k && (S.P.sections[k] || '').trim());
  return `<div class="card" id="defs-card"><div class="card-h"><div><h2>🔤 Сокращения и термины</h2><p>Разделы по ГОСТ 7.32 собираются из уже написанного текста и встают в план перед введением.</p></div></div>
    <div class="grid" style="gap:10px">
      <div class="row"><button class="btn" data-defs="abbr">${ic('list')}${has('ОБОЗНАЧЕНИЯ И СОКРАЩЕНИЯ') ? 'Обновить' : 'Составить'} список сокращений</button>${has('ОБОЗНАЧЕНИЯ И СОКРАЩЕНИЯ') ? '<span class="badge ok">есть</span>' : ''}</div>
      <div class="row"><button class="btn" data-defs="terms">${ic('book')}${has('ТЕРМИНЫ И ОПРЕДЕЛЕНИЯ') ? 'Обновить' : 'Составить'} глоссарий</button>${has('ТЕРМИНЫ И ОПРЕДЕЛЕНИЯ') ? '<span class="badge ok">есть</span>' : ''}</div></div>
    <div id="defs-live"></div></div>`;
}
function bindDefs() {
  const card = $('#defs-card'); if (!card) return;
  card.onclick = async e => {
    const b = e.target.closest('[data-defs]'); if (!b) return;
    if (S.busy) { toast('Дождись окончания текущей генерации', 'warn'); return; }
    if (!doneCount()) { toast('Сначала напиши текст работы', 'warn'); return; }
    await saveNow();
    b.disabled = true; const label = b.innerHTML; b.innerHTML = '<span class="spin"></span>Составляю...';
    try {
      const r = await api.post(`/api/projects/${S.P.id}/add_defs`, { kind: b.dataset.defs });
      S.P.plan = r.plan; await parsePlan();
      const h = r.heading;
      snap('project', S.P.id, 'sections:' + h, S.P.sections[h] || '', 'до обновления');
      const out = await streamPost('/api/stream/section', { project_id: S.P.id, heading: h }, t => { $('#defs-live').innerHTML = `<pre class="hl" style="margin-top:12px;max-height:200px">${esc(t)}</pre>`; });
      S.P.sections[h] = await cleanText(cleanSection(out, h), true); await saveNow(); updateSteps();
      toast(`Раздел «${h}» готов и добавлен в план`, 'ok', 4000);
      card.outerHTML = defsCard(); bindDefs();
    } catch (er) { toast(esc(er.message), 'err', 7000); b.disabled = false; b.innerHTML = label; }
    finally { refreshFoot(); }
  };
}

// ---------- тренажёр защиты ----------
function trainerCard(kind) {
  return `<div class="card" id="trainer-${kind}">
    <div class="card-h"><div><h2>🎓 Тренажёр защиты</h2><p>По желанию: Claude играет преподавателя, задаёт вопросы по твоей ${kind === 'project' ? 'работе' : 'лабораторной'}, оценивает ответы и подсказывает, как ответить лучше.</p></div>
      <button class="btn primary" data-tr-open>${ic('grad')}Начать тренировку</button></div></div>`;
}
function bindTrainer(kind) {
  const card = $('#trainer-' + kind); if (!card) return;
  $('[data-tr-open]', card).onclick = () => trainerModal(kind, kind === 'project' ? S.P.id : S.L.id);
}
function trainerModal(kind, id) {
  const T = { msgs: [], strict: localStorage.getItem('trStrict') || 'normal', count: +(localStorage.getItem('trCount') || 7) };
  const bg = document.createElement('div');
  bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(820px,95vw);max-height:calc(var(--vh)*92);display:flex;flex-direction:column;gap:12px">
    <div class="row"><h2>🎓 Тренажёр защиты</h2><span class="spacer"></span>
      <select class="in" id="tr-strict" style="width:auto;padding:6px 10px">${[['soft', 'Мягкий'], ['normal', 'Обычный'], ['hard', 'Строгий']].map(([v, t]) => `<option value="${v}" ${v === T.strict ? 'selected' : ''}>${t}</option>`).join('')}</select>
      <select class="in" id="tr-count" style="width:auto;padding:6px 10px">${[5, 7, 10, 15].map(n => `<option ${n === T.count ? 'selected' : ''}>${n}</option>`).join('')}</select>
      <button class="btn ghost sm" data-close>${ic('x', 16)}</button></div>
    <div class="chat" id="tr-chat"><div class="msg t">Выбери строгость и число вопросов, потом нажми «Начать». Отвечай так, как ответил бы на защите.</div></div>
    <div class="row" style="align-items:flex-end"><textarea class="ta" id="tr-in" rows="2" style="min-height:52px" placeholder="Твой ответ... (Ctrl+Enter, чтобы отправить)" disabled></textarea>
      <div class="grid" style="gap:6px"><button class="btn primary" id="tr-send">${ic('play')}Начать</button><button class="btn sm" id="tr-end" disabled>Итог</button></div></div></div>`;
  document.body.appendChild(bg);
  const chat = $('#tr-chat', bg), inp = $('#tr-in', bg), send = $('#tr-send', bg), end = $('#tr-end', bg);
  let busy = false, ctrl = null;
  const add = (role, text) => { const d = document.createElement('div'); d.className = 'msg ' + (role === 'assistant' ? 't' : 's'); d.textContent = text; chat.appendChild(d); chat.scrollTop = chat.scrollHeight; return d; };
  const ask = async userText => {
    if (busy) return;
    if (userText) { T.msgs.push({ role: 'user', content: userText }); add('user', userText); }
    busy = true; send.disabled = end.disabled = true; inp.disabled = true;
    const bubble = add('assistant', '…');
    ctrl = new AbortController();
    try {
      const out = await streamPost('/api/stream/trainer', { kind, id, messages: T.msgs, strictness: T.strict, count: T.count }, t => { bubble.textContent = t; chat.scrollTop = chat.scrollHeight; }, ctrl.signal);
      T.msgs.push({ role: 'assistant', content: out });
    } catch (e) { if (e.name !== 'AbortError') { bubble.textContent = 'Ошибка: ' + e.message; } }
    finally {
      busy = false; send.disabled = end.disabled = false; inp.disabled = false; inp.focus(); send.innerHTML = ic('play') + 'Ответить'; refreshFoot();
      api.post(`/api/trainer_log/${kind}/${id}`, { msgs: T.msgs }).catch(() => {});
    }
  };
  api.get(`/api/trainer_log/${kind}/${id}`).then(r => {  // прошлая сессия продолжается с того же места
    if (!r.msgs || !r.msgs.length) return;
    T.msgs = r.msgs; chat.innerHTML = ''; T.msgs.forEach(m => add(m.role, m.content));
    inp.disabled = false; end.disabled = false; send.innerHTML = ic('play') + 'Ответить';
    chat.insertAdjacentHTML('afterbegin', `<div class="msg t" style="opacity:.75">Прошлая сессия. <a href="#" id="tr-reset">Начать заново</a></div>`);
    $('#tr-reset', bg).onclick = ev => { ev.preventDefault(); T.msgs = []; api.post(`/api/trainer_log/${kind}/${id}`, { msgs: [] }); chat.innerHTML = '<div class="msg t">Нажми «Начать».</div>'; send.innerHTML = ic('play') + 'Начать'; inp.disabled = true; };
  }).catch(() => {});
  $('#tr-strict', bg).onchange = e => { T.strict = e.target.value; localStorage.setItem('trStrict', T.strict); };
  $('#tr-count', bg).onchange = e => { T.count = +e.target.value; localStorage.setItem('trCount', T.count); };
  send.onclick = () => {
    if (!T.msgs.length) { chat.innerHTML = ''; ask(''); return; }
    const v = inp.value.trim(); if (!v) return; inp.value = ''; ask(v);
  };
  inp.onkeydown = e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); send.click(); } };
  end.onclick = () => ask('Подведите, пожалуйста, итог защиты: оценка, сильные стороны и что подтянуть.');
  bg.addEventListener('click', e => { if (e.target === bg || e.target.closest('[data-close]')) { ctrl && ctrl.abort(); bg.remove(); } });
}

// ---------- проверка оформления ----------
function renderFormat() {
  S.P = null; S.L = null; S.D = null;
  const F = (S.settings && S.settings.format) || {};
  main().innerHTML = `<div class="page">
    <h1>Проверка оформления</h1><p class="sub">Загрузи готовый Word: приложение сверит его с параметрами из «Настроек» и покажет ошибки. Работает без интернета и без расхода токенов.</p>
    <div class="card"><div class="row wrap" style="gap:10px">${[['Шрифт', F.font], ['Кегль', F.size], ['Интервал', F.spacing], ['Отступ', (F.indent || '') + ' см'], ['Поля', `${F.left}/${F.right}/${F.top}/${F.bottom} мм`]].map(([k, v]) => `<span class="badge">${k}: ${esc(v)}</span>`).join('')}
      <a class="small" href="#/settings" style="margin-left:auto">Изменить требования</a></div>
      <div class="drop" id="fc-drop" style="margin-top:14px">${ic('upload', 24)}<div style="margin-top:6px"><b>Перетащи .docx</b> или нажми, чтобы выбрать</div></div>
      <input type="file" id="fc-file" accept=".docx" hidden></div>
    <div id="fc-res"></div></div>`;
  let file = null;
  const run = async fix => {
    if (!file) return;
    const res = $('#fc-res');
    res.innerHTML = `<div class="card"><span class="spin" style="border-color:#ccd;border-top-color:var(--accent)"></span> Проверяю...</div>`;
    const fd = new FormData(); fd.append('file', file); fd.append('fix', fix ? '1' : '0');
    try {
      const r = await fetch('/api/check_docx', { method: 'POST', body: fd }).then(handle);
      const errs = r.issues.filter(i => i.sev === 'err').length;
      res.innerHTML = `<div class="card">
        <div class="row wrap"><div><h2>${r.issues.length ? `Найдено замечаний: ${r.issues.length}` : 'Ошибок не найдено 🎉'}</h2>
          <div class="small muted">${esc(file.name)} · абзацев ${r.stats.paragraphs}, проверено основного текста ${r.stats.body_checked}, таблиц ${r.stats.tables}</div></div>
          <span class="spacer"></span>${r.issues.length && !fix ? `<button class="btn primary" id="fc-fix">${ic('wand')}Исправить автоматически</button>` : ''}</div>
        ${fix && r.fixed ? `<div style="margin-top:12px">${exportRes(r.fixed, false).replace('в папке «Готовые работы»', 'исправленная копия, оригинал не тронут')}</div>
          <div class="small muted" style="margin-top:8px">Ниже показано, что осталось после автоисправления. Это стоит поправить вручную.</div>` : ''}
        <div style="margin-top:14px">${r.issues.map(i => `<div class="issue ${i.sev}"><div class="row"><b style="flex:1">${esc(i.title)}</b><span class="badge ${i.sev === 'err' ? 'warn' : ''}">${i.count}</span></div>
          ${i.examples.length ? `<div class="small muted" style="margin-top:6px">${i.examples.map(x => '…' + esc(x)).join('<br>')}</div>` : ''}</div>`).join('')}</div>
        ${errs ? '' : r.issues.length ? '<div class="note" style="margin-top:10px">Грубых ошибок нет, остались мелочи.</div>' : ''}</div>`;
      const fb = $('#fc-fix'); if (fb) fb.onclick = () => run(true);
      res.addEventListener('click', openHandler);
    } catch (e) { res.innerHTML = ''; toast(esc(e.message), 'err', 7000); }
  };
  const take = f => { if (!f) return; if (!/\.docx$/i.test(f.name)) { toast('Нужен файл .docx', 'warn'); return; } file = f; run(false); };
  $('#fc-drop').onclick = () => $('#fc-file').click();
  $('#fc-file').onchange = e => { take(e.target.files[0]); e.target.value = ''; };
  const dz = $('#fc-drop');
  dz.ondragover = e => { e.preventDefault(); dz.classList.add('over'); };
  dz.ondragleave = () => dz.classList.remove('over');
  dz.ondrop = e => { e.preventDefault(); dz.classList.remove('over'); take(e.dataTransfer.files[0]); };
}

// ---------- дедлайны ----------
function daysLeft(date) {
  // считаем по календарным дням: в день сдачи 0 («сегодня»), назавтра -1 («просрочено на 1 дн.»)
  const [y, m, d] = String(date).split('-').map(Number); if (!y) return null;
  const now = new Date(); const a = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()), b = Date.UTC(y, m - 1, d);
  return Math.round((b - a) / 86400000);
}
async function loadDeadlines() { try { S.deadlines = await api.get('/api/deadlines'); } catch { S.deadlines = []; } renderActivity(); }
async function renderDeadlines() {
  S.P = null; S.L = null; S.D = null;
  await loadDeadlines();
  const [works, labs] = await Promise.all([api.get('/api/projects'), api.get('/api/labs')]);
  const links = [...works.map(w => ({ v: `p:${w.id}`, t: w.name })), ...labs.map(l => ({ v: `lab:${l.id}`, t: l.name }))];
  const save = debounce(async () => { await api.put('/api/deadlines', S.deadlines); renderActivity(); }, 500);
  const draw = () => {
    const list = [...S.deadlines].map((d, i) => ({ ...d, i })).sort((a, b) => (a.done - b.done) || String(a.date || '9').localeCompare(String(b.date || '9')));
    $('#dl-list').innerHTML = list.length ? list.map(d => {
      const left = d.date ? daysLeft(d.date) : null;
      const cls = d.done ? 'done' : left !== null && left < 0 ? 'over' : left !== null && left <= 3 ? 'soon' : '';
      const tag = d.done ? 'сдано' : left === null ? 'без даты' : left < 0 ? `просрочено на ${-left} дн.` : left === 0 ? 'сегодня' : `через ${left} ${plural(left, 'день', 'дня', 'дней')}`;
      const link = d.link ? links.find(l => l.v === d.link) : null;
      return `<div class="dl-row ${cls}" data-di="${d.i}"><input type="checkbox" data-df="done" ${d.done ? 'checked' : ''} style="width:18px;height:18px;accent-color:var(--accent)">
        <div><input class="in" data-df="title" value="${esc(d.title)}" placeholder="Что сдать" style="padding:7px 10px">${link ? `<a class="small" href="#/${d.link.replace(':', '/')}">${ic('open', 12)} ${esc(link.t)}</a>` : ''}</div>
        <input class="in" type="date" data-df="date" value="${esc(d.date || '')}" style="padding:7px 10px">
        <select class="in" data-df="link" style="padding:7px 10px"><option value="">не привязано</option>${links.map(l => `<option value="${l.v}" ${l.v === d.link ? 'selected' : ''}>${esc(l.t.slice(0, 40))}</option>`).join('')}</select>
        <div class="row" style="gap:6px"><span class="chip-st ${cls === 'over' ? 'err' : cls === 'soon' ? 'work' : cls === 'done' ? 'done' : ''}">${tag}</span><button class="btn sm ghost danger" data-ddel="${d.i}">${ic('trash', 14)}</button></div></div>`;
    }).join('') : `<div class="card empty"><div class="big-ico">${ic('clock')}</div><h2>Дедлайнов пока нет</h2><p class="sub">Добавь сроки сдачи: за 3 дня до срока слева в меню появится напоминание.</p></div>`;
  };
  main().innerHTML = `<div class="page">
    <div class="row" style="margin-bottom:22px"><div><h1>Дедлайны</h1><p class="sub" style="margin:0">Сроки сдачи работ и лабораторных</p></div><span class="spacer"></span>
      <button class="btn primary" id="dl-add">${ic('plus')}Добавить</button></div><div id="dl-list"></div></div>`;
  draw();
  $('#dl-add').onclick = () => { S.deadlines.push({ title: '', date: '', link: '', done: false }); save(); draw(); const ins = $$('[data-df="title"]'); const last = ins.find(x => !x.value); if (last) last.focus(); };
  const list = $('#dl-list');
  list.addEventListener('input', e => {
    const row = e.target.closest('[data-di]'), k = e.target.dataset.df; if (!row || !k) return;
    const d = S.deadlines[+row.dataset.di];
    d[k] = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    save(); if (k !== 'title') draw();
  });
  list.addEventListener('change', e => { if (e.target.dataset.df === 'link') { draw(); } });
  list.addEventListener('click', e => { const b = e.target.closest('[data-ddel]'); if (b) { S.deadlines.splice(+b.dataset.ddel, 1); save(); draw(); } });
}
