'use strict';
// Учебный писатель: 13-code-run. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- распознавание фото ----------
function bindOcr(root, onText) {
  root.addEventListener('click', async e => {
    const b = e.target.closest('[data-ocr]'); if (!b) return;
    const inp = document.createElement('input');
    inp.type = 'file'; inp.accept = 'image/*,.heic'; inp.multiple = true;
    inp.onchange = async () => {
      if (!inp.files.length) return;
      const fd = new FormData(); [...inp.files].slice(0, 10).forEach(f => fd.append('files', f));
      const label = b.innerHTML; b.disabled = true; b.innerHTML = '<span class="spin"></span>Распознаю...';
      try {
        const r = await fetch('/api/ocr', { method: 'POST', body: fd }).then(handle);
        await onText(r.text);
        if (r.warning) toast(r.warning, 'warn', 9000);
        else toast(`Распознано ${fmt(words(r.text))} слов. Проверь текст: цифры и формулы на фото иногда читаются неточно.`, 'ok', 6000);
      } catch (er) { toast(esc(er.message), 'err', 8000); }
      finally { b.disabled = false; b.innerHTML = label; refreshFoot(); }
    };
    inp.click();
  });
}

// ---------- запуск кода: Python и C# ----------
const runLang = o => { const l = ((o && o.language) || '').toLowerCase(), names = ((o && o.files) || []).map(f => f.name.toLowerCase());
  return (l.includes('c#') || names.some(n => n.endsWith('.cs') || n.endsWith('.xaml'))) ? 'csharp' : (l.includes('python') || names.some(n => n.endsWith('.py'))) ? 'python' : ''; };
const isPyLab = L => runLang(L) === 'python';
const isRunnable = o => !!runLang(o);
function renderRunBox() {
  const box = $('#run-box'); if (!box) return;
  const O = S.ctx === 'lab' ? S.L : S.ctx === 'project' ? S.P : null;
  if (!O || !isRunnable(O) || !O.files.length) { box.innerHTML = ''; return; }
  const cs = runLang(O) === 'csharp', isLab = S.ctx === 'lab';
  box.innerHTML = `<div class="card" style="padding:16px;margin-top:14px">
    <b>▶ Запуск ${cs ? 'C#' : 'Python'}</b><div class="small muted" style="margin:4px 0 8px">${cs ? 'Нужен .NET SDK 8 или новее. Программа с окном (WinForms, WPF) снимется скриншотом окна.' : 'Ввод для программы, каждое значение с новой строки. У программы с окном снимется само окно.'}</div>
    <textarea class="ta mono" id="run-in" rows="3" style="min-height:60px" placeholder="Ввод с клавиатуры, по строке на значение">${esc(O.last_input || '')}</textarea>
    <div class="grid" style="gap:6px;margin-top:8px">
      <button class="btn sm primary" id="run-go">${ic('play', 14)}Запустить</button>
      ${isLab ? `<button class="btn sm" id="run-gen">${ic('sparkles', 14)}Подобрать ввод</button>
      <button class="btn sm" id="run-fix" title="Подобрать ввод, запустить, при ошибке исправить код и повторить">${ic('wand', 14)}Проверить и исправить</button>
      <button class="btn sm ghost" id="run-data" title="Файл с исходными данными из задания (txt, csv, json): положится рядом с программой, в листинг не попадёт">${ic('upload', 14)}Файл данных</button>
      <input type="file" id="run-data-file" hidden>` : ''}
      ${!cs ? `<button class="btn sm ghost" id="run-trace" data-btip="Пошаговая таблица: какая строка выполняется и какие значения у переменных. Удобно для защиты и раздела «Тестирование».">${ic('list', 14)}Пошагово (отладчик)</button>` : ''}
      <button class="btn sm ghost" id="run-tests" data-btip="Claude придумает тест-кейсы, приложение прогонит программу на каждом и соберёт таблицу «вход, ожидаемый, фактический»">${ic('check2', 14)}Таблица тестирования</button></div>
    <div id="run-out"></div></div>`;
  if (isLab) {
    $('#run-data').onclick = () => $('#run-data-file').click();
    $('#run-data-file').onchange = async e => {
      const f = e.target.files[0]; if (!f) return;
      try { const r = await api.upload(`/api/labs/${O.id}/datafile`, f); O.files = r.files; if (S.Lsnap) S.Lsnap.files = snapOf(r.files); renderFiles(); toast(`Файл «${esc(f.name)}» добавлен рядом с программой`, 'ok', 3000); }
      catch (er) { toast(esc(er.message), 'err', 6000); }
    };
    $('#run-gen').onclick = async () => { const b = $('#run-gen'); b.disabled = true; try { $('#run-in').value = await genTestInput(O.id); } catch (e) { toast(esc(e.message), 'err'); } b.disabled = false; };
    $('#run-fix').onclick = () => runLab(true);
  }
  $('#run-go').onclick = () => isLab ? runLab(false) : runProject();
  const tr = $('#run-trace'); if (tr) tr.onclick = () => traceModal(S.ctx, O.id, $('#run-in').value);
  $('#run-tests').onclick = () => testsModal(S.ctx, O.id);
}
async function genTestInput(lid) {
  const t = await streamPost('/api/stream/test_input', { lab_id: lid }, () => {});
  return t.replace(/```\w*\n?|```/g, '').trim();
}
async function runLabOnce(lid, stdin) { return api.post(`/api/labs/${lid}/run`, { stdin }); }
async function runProject() {
  const b = $('#run-go'), label = b.innerHTML; b.disabled = true; b.innerHTML = '<span class="spin"></span>Запускаю...';
  try { await saveNow(); const r = await api.post(`/api/projects/${S.P.id}/run`, { stdin: $('#run-in').value }); S.P.last_input = $('#run-in').value; showRun(r); }
  catch (e) { toast(esc(e.message), 'err', 8000); }
  b.disabled = false; b.innerHTML = label;
}
async function attachSelect(kind, id) {
  try { const r = await api.post('/api/figures/scan', { kind, id }); return r.items.filter(it => !it.skip); } catch (e) { return []; }
}
async function showRun(r) {
  const out = $('#run-out'); if (!out) return;
  const plots = r.plot_shots || [], isLab = S.ctx === 'lab';
  const O = isLab ? S.L : S.P;
  const status = r.ok ? (r.window ? 'окно программы снято' : r.gui ? 'окно программы открылось' : 'отработала без ошибок')
    : r.compile_error ? 'ошибки компиляции' : r.missing_module ? 'не хватает библиотеки' : r.timeout ? 'не завершилась' : 'ошибка';
  const slots = await attachSelect(S.ctx, O.id);
  out.innerHTML = `<div style="margin-top:10px"><span class="badge ${r.ok ? 'ok' : 'warn'}">${status}</span>
    ${r.missing_module ? `<div class="note" style="margin-top:8px">Программе нужна библиотека <b>${esc(r.missing_module)}</b>, её нет в Python на этом компьютере. Код менять не нужно. <button class="btn sm" id="run-pip">Установить ${esc(r.missing_module)}</button></div>` : ''}
    ${r.gui && !r.window ? `<div class="small muted" style="margin-top:6px">${esc(r.stderr || 'Окно снять не получилось.')} Можно снять вручную: Win+Shift+S.</div>` : ''}
    <img src="/api/shots/${esc(r.shot)}" style="width:100%;margin-top:8px;border-radius:8px;border:1px solid var(--line);cursor:zoom-in" onclick="window.open(this.src)">
    ${plots.map(p => `<img src="/api/shots/${esc(p)}" style="width:100%;margin-top:8px;border-radius:8px;border:1px solid var(--line);background:#fff">`).join('')}
    ${r.ok && isLab && S.L.options.report ? (r.auto_added ? `<div class="note" style="margin-top:8px;display:flex;gap:8px;align-items:center">${ic('check', 15)}<span style="flex:1">Снимок${plots.length ? ` и графики (${plots.length})` : ''} сами встанут в отчёт: вместо заглушек «[Рисунок N…]» или в «Результаты». Следующий удачный запуск их заменит.</span><button class="btn sm ghost" id="run-unshot">Не вставлять</button></div>`
      : `<button class="btn sm" id="run-shot" style="margin-top:8px;width:100%">${ic('download', 14)}В отчёт как рисунок${plots.length ? ` (+ графики: ${plots.length})` : ''}</button>`) : ''}
    ${slots.length ? `<div class="row" style="gap:6px;margin-top:8px"><select class="in" id="run-slot" style="flex:1;min-width:0">${slots.map(it => `<option value="${esc(it.key)}" data-line="${esc(it.line)}">${it.figure ? '✓ ' : ''}${esc(it.line.slice(0, 70))}</option>`).join('')}</select>
      <button class="btn sm" id="run-attach">Вставить вместо заглушки</button></div>` : ''}</div>`;
  const b = $('#run-shot');
  if (b) b.onclick = async () => {
    S.L.shots = (S.L.shots || []).concat({ file: r.shot, caption: r.window ? 'Окно программы' : 'Результат работы программы' }, ...plots.map((p, i) => ({ file: p, caption: plots.length > 1 ? `График ${i + 1}` : 'График, построенный программой' })));
    await labSaveNow(); b.disabled = true; b.textContent = 'Добавлено в отчёт';
  };
  const un = $('#run-unshot');
  if (un) un.onclick = async () => {
    const fresh = await api.get('/api/labs/' + S.L.id);
    S.L.shots = (fresh.shots || []).filter(s => !s.auto); S.L.options.auto_shots = false; await labSaveNow();
    un.closest('.note').innerHTML = 'Автоснимки убраны. Чтобы снова вставлять сами, включи «Снимки запуска в отчёт сами» в задании.';
  };
  const at = $('#run-attach');
  if (at) at.onclick = async () => {
    const sel = $('#run-slot'), opt = sel.options[sel.selectedIndex];
    await api.post('/api/figures/attach', { kind: S.ctx, id: O.id, key: sel.value, line: opt.dataset.line, shot: r.shot });
    O.figures = O.figures || {}; toast('Снимок встанет в Word вместо этой заглушки', 'ok', 3500); at.disabled = true; at.textContent = 'Вставлено';
  };
  const pip = $('#run-pip');
  if (pip) pip.onclick = async () => {
    pip.disabled = true; pip.innerHTML = '<span class="spin"></span>Ставлю...';
    try { await api.post(`/api/labs/${S.L.id}/pip`, { module: r.missing_module }); toast('Установлено. Запускаю снова.', 'ok', 2500); runLab(false); }
    catch (e) { toast(esc(e.message), 'err', 8000); pip.disabled = false; pip.textContent = 'Установить ' + r.missing_module; }
  };
}
async function runLab(fix) {
  const L = S.L; await labSaveNow();
  const b = $(fix ? '#run-fix' : '#run-go'); const label = b.innerHTML; b.disabled = true; b.innerHTML = '<span class="spin"></span>' + (fix ? 'Проверяю...' : 'Запускаю...');
  try {
    let stdin = $('#run-in').value;
    if (fix && !stdin.trim()) { stdin = await genTestInput(L.id); $('#run-in').value = stdin; }
    let r = await runLabOnce(L.id, stdin);
    if (fix && r.needs_input) { stdin = await genTestInput(L.id); $('#run-in').value = stdin; r = await runLabOnce(L.id, stdin); }
    for (let a = 0; fix && !r.ok && !r.needs_input && !r.missing_module && !r.gui && a < 2; a++) {  // нет библиотеки: код не трогаем
      b.innerHTML = `<span class="spin"></span>Исправляю код (${a + 1})...`;
      snap('lab', L.id, 'files', L.files, 'до исправления по ошибке запуска');
      const what = r.compile_error ? `Программа не компилируется:\n${r.stderr}\nИсправь ошибки компиляции.` : `При запуске с вводом:\n${stdin}\nпрограмма упала с ошибкой:\n${r.stderr}\nИсправь причину ошибки.`;
      const raw = await streamPost('/api/stream/lab_code', { lab_id: L.id, request: what }, () => {});
      const { files, notes } = codeAnswer(raw, L.files);
      if (!files.length) break;
      L.files = files; L.notes = notes; await labSaveNow(); renderFiles(); renderFileEditor();
      r = await runLabOnce(L.id, stdin);
    }
    showRun(r);
    if (fix) toast(r.ok ? 'Программа работает. Скриншот можно добавить в отчёт.' : 'Исправить автоматически не получилось, посмотри ошибку на скриншоте.', r.ok ? 'ok' : 'warn', 5000);
  } catch (e) { toast(esc(e.message), 'err', 7000); }
  finally { b.disabled = false; b.innerHTML = label; refreshFoot(); }
}
// ---------- AI-проектировщик программ ----------
const DEV = [['tz', '📄 ТЗ (ГОСТ 19.201)', 'espd'], ['operator', '📘 Руководство оператора (19.505)', 'espd'], ['pmi', '🧪 Программа и методика испытаний (19.301)', 'espd'],
  ['arch', '🏛 Архитектура'], ['uml', '🧩 UML: диаграмма классов'], ['structure', '🗂 Структура проекта'], ['docs', '📝 Документация (README)'],
  ['review', '🔍 Code review'], ['complexity', '⏱ Сложность алгоритмов'], ['security', '🛡 Поиск уязвимостей'], ['tests', '✅ Генератор тестов']];
function renderDevBox() {
  const box = $('#dev-box'); if (!box) return;
  const O = S.ctx === 'lab' ? S.L : S.P; if (!O) return;
  box.innerHTML = `<div class="card" style="padding:16px;margin-top:14px"><b>🛠 Проектировщик программ</b>
    <div class="small muted" style="margin:4px 0 8px">Документы ЕСПД, архитектура, UML, ревью и тесты по твоему коду. Отладчик и таблица тестирования в блоке «Запуск».</div>
    <div class="grid" style="gap:6px">${DEV.map(([k, t]) => `<button class="btn sm ${k === 'tz' ? '' : 'ghost'}" data-dev="${k}" style="justify-content:flex-start">${t}</button>`).join('')}</div></div>`;
  box.onclick = async e => {
    const b = e.target.closest('[data-dev]'); if (!b) return;
    const tool = b.dataset.dev, kind = S.ctx, id = O.id;
    if (kind === 'project') await saveNow(); else await labSaveNow();
    if (tool === 'uml') {
      b.disabled = true; b.innerHTML = '<span class="spin"></span>Рисую...';
      try {
        const line = '[Рисунок. Диаграмма классов программы]';
        await api.post('/api/figures/make', { kind, id, line, description: 'Диаграмма классов программы по коду', type: 'class' });
        navigator.clipboard.writeText(line).catch(() => {});
        toast('Диаграмма готова, она в «Схемах и графиках». Строка-заглушка скопирована: вставь её в нужный раздел текста.', 'ok', 7000);
      } catch (er) { toast(esc(er.message), 'err', 6000); }
      b.disabled = false; b.innerHTML = DEV.find(x => x[0] === 'uml')[1]; return;
    }
    devModal(kind, id, tool, b.textContent);
  };
}
async function devModal(kind, id, tool, title) {
  const espd = ['tz', 'operator', 'pmi'].includes(tool), files = ['docs', 'tests'].includes(tool);
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(980px,96vw);max-height:calc(var(--vh)*92);display:flex;flex-direction:column">
    <div class="row"><h2>${esc(title)}</h2><span class="spacer"></span><button class="btn ghost sm" data-close>${ic('x', 16)}</button></div>
    <input class="in" id="dv-wish" placeholder="Пожелания (необязательно): например «учесть работу с SQLite», «таблицу сообщений подробнее»" style="margin-top:8px">
    <textarea class="ta" id="dv-out" style="flex:1;min-height:46vh;margin-top:8px" placeholder="Нажми «Создать»"></textarea>
    <div class="row" style="justify-content:flex-end;gap:8px;margin-top:10px"><button class="btn primary" id="dv-go">${ic('sparkles')}Создать</button>
      <button class="btn" id="dv-copy" disabled>${ic('copy', 14)}Копировать</button>
      ${tool === 'arch' ? `<button class="btn" id="dv-fig" disabled>${ic('image', 14)}Нарисовать схему архитектуры</button>` : ''}
      ${espd ? `<button class="btn" id="dv-save" disabled>${ic('download', 14)}Сохранить в Word</button>` : ''}
      ${files ? `<button class="btn" id="dv-save" disabled>${ic('plus', 14)}Добавить в файлы решения</button>` : ''}</div></div>`;
  document.body.appendChild(bg);
  const out = $('#dv-out', bg), en = on => $$('#dv-copy,#dv-save,#dv-fig', bg).forEach(x => x.disabled = !on);
  bg.addEventListener('click', async e => {
    if (e.target === bg || e.target.closest('[data-close]')) { bg.remove(); return; }
    if (e.target.closest('#dv-go')) {
      const b = $('#dv-go', bg); b.disabled = true; b.innerHTML = '<span class="spin"></span>Пишу...'; en(false);
      try { await streamPost('/api/stream/devtool', { kind, id, tool, wishes: $('#dv-wish', bg).value }, t => { out.value = t; out.scrollTop = out.scrollHeight; }); en(true); }
      catch (er) { toast(esc(er.message), 'err', 6000); }
      b.disabled = false; b.innerHTML = ic('refresh') + 'Создать заново';
    }
    if (e.target.closest('#dv-copy')) navigator.clipboard.writeText(out.value).then(() => toast('Скопировано', 'ok', 1500));
    if (e.target.closest('#dv-fig')) {
      const b = $('#dv-fig', bg); b.disabled = true;
      try { await api.post('/api/figures/make', { kind, id, line: '[Рисунок. Архитектура программы]', description: 'Архитектура программы: ' + out.value.slice(0, 3000), type: 'arch' }); toast('Схема в «Схемах и графиках»', 'ok', 4000); }
      catch (er) { toast(esc(er.message), 'err', 6000); }
      b.disabled = false;
    }
    if (e.target.closest('#dv-save')) {
      try {
        const r = await api.post(`/api/code/${kind}/${id}/devtool_save`, { tool, text: out.value });
        if (r.files) { CC().o.files = r.files; renderFiles(); toast('Добавлены файлы: ' + r.added.join(', ') + '. В листинг они не попадут.', 'ok', 5000); }
        else toast(`Сохранено: Готовые работы/${esc(r.rel)}`, 'ok', 5000);
      } catch (er) { toast(esc(er.message), 'err', 6000); }
    }
  });
}
async function traceModal(kind, id, stdin) {
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(980px,96vw);max-height:calc(var(--vh)*90);overflow:auto"><div class="row"><h2>${ic('list')} Пошаговое выполнение</h2><span class="spacer"></span><button class="btn ghost sm" data-close>${ic('x', 16)}</button></div><div id="tr-out"><span class="spin"></span> Выполняю по шагам...</div></div>`;
  document.body.appendChild(bg);
  bg.addEventListener('click', e => { if (e.target === bg || e.target.closest('[data-close]')) bg.remove(); });
  try {
    const r = await api.post(`/api/code/${kind}/${id}/trace`, { stdin });
    const vars = [...new Set(r.rows.flatMap(x => Object.keys(x.vars)))].slice(0, 8);
    $('#tr-out', bg).innerHTML = `${r.error ? `<div class="note warn" style="display:block">${esc(r.error)}</div>` : ''}${r.cut ? '<div class="small muted">Показаны первые 400 шагов.</div>' : ''}
      <div style="overflow:auto;margin-top:8px"><table class="tbl"><thead><tr><th>Шаг</th><th>Строка</th><th>Функция</th>${vars.map(v => `<th>${esc(v)}</th>`).join('')}</tr></thead>
      <tbody>${r.rows.map((x, i) => `<tr><td>${i + 1}</td><td>${x.line}</td><td>${esc(x.func)}</td>${vars.map(v => `<td class="mono">${esc(x.vars[v] ?? '')}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      ${r.stdout ? `<pre class="hl" style="margin-top:10px">${esc(r.stdout)}</pre>` : ''}
      <div class="row" style="justify-content:flex-end;margin-top:10px"><button class="btn" id="tr-copy">${ic('copy', 14)}Копировать таблицу для отчёта</button></div>`;
    $('#tr-copy', bg).onclick = () => {
      const md = `| Шаг | Строка | ${vars.join(' | ')} |\n|${'---|'.repeat(vars.length + 2)}\n` + r.rows.slice(0, 60).map((x, i) => `| ${i + 1} | ${x.line} | ${vars.map(v => x.vars[v] ?? '').join(' | ')} |`).join('\n');
      navigator.clipboard.writeText(md).then(() => toast('Таблица скопирована (до 60 шагов). Вставь её в раздел текста.', 'ok', 4000));
    };
  } catch (er) { $('#tr-out', bg).innerHTML = `<div class="note warn" style="display:block">${esc(er.message)}</div>`; }
}
async function testsModal(kind, id) {
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(980px,96vw);max-height:calc(var(--vh)*90);overflow:auto"><div class="row"><h2>${ic('check2')} Таблица тестирования</h2><span class="spacer"></span><button class="btn ghost sm" data-close>${ic('x', 16)}</button></div>
    <p class="small muted">Claude придумает 5-8 тест-кейсов по заданию и коду (обычные, граничные, ошибочные), приложение прогонит программу на каждом и сравнит ответ с ожидаемым. Фактические результаты настоящие.</p>
    <div id="ts-out"><span class="spin"></span> Придумываю тесты и запускаю...</div></div>`;
  document.body.appendChild(bg);
  bg.addEventListener('click', e => { if (e.target === bg || e.target.closest('[data-close]')) bg.remove(); });
  try {
    const r = await api.post(`/api/code/${kind}/${id}/tests`, {});
    $('#ts-out', bg).innerHTML = `<div class="row" style="gap:6px"><span class="badge ok">совпало ${r.passed}</span><span class="badge ${r.failed ? 'warn' : ''}">не совпало ${r.failed}</span></div>
      <div style="overflow:auto;margin-top:8px"><table class="tbl"><thead><tr><th>№</th><th>Что проверяем</th><th>Вход</th><th>Ожидаемо</th><th>Фактически</th><th></th></tr></thead>
      <tbody>${r.rows.map((x, i) => `<tr><td>${i + 1}</td><td>${esc(x.name)}</td><td class="mono">${esc(x.input).replace(/\n/g, '<br>')}</td><td class="mono">${esc(x.expected)}</td><td class="mono">${esc(x.actual)}</td><td>${x.pass ? '✅' : '❌'}</td></tr>`).join('')}</tbody></table></div>
      <div class="row" style="justify-content:flex-end;gap:8px;margin-top:10px"><button class="btn" id="ts-copy">${ic('copy', 14)}Копировать для отчёта</button></div>`;
    $('#ts-copy', bg).onclick = () => navigator.clipboard.writeText(r.markdown).then(() => toast('Скопировано: таблица с подписью по ГОСТ. Вставь в раздел «Тестирование».', 'ok', 4500));
  } catch (er) { $('#ts-out', bg).innerHTML = `<div class="note warn" style="display:block">${esc(er.message)}</div>`; }
}
