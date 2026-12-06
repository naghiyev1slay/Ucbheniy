'use strict';
// Учебный писатель: 08-batches. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- лабы extra ----------
let batchTimer = null;
function batchSave(B) { setSaved('saving'); clearTimeout(batchTimer); batchTimer = setTimeout(() => batchSaveNow(B), 600); }
async function batchSaveNow(B) { clearTimeout(batchTimer); B = B || S.B; if (!B) return; try { await api.put('/api/batches/' + B.id, B); setSaved('ok'); } catch { setSaved('err'); } }
const ST_LABEL = { '': 'в очереди', code: 'пишу код', report: 'пишу отчёт', explain: 'объяснение', done: 'готово', error: 'ошибка' };

function renderActivity() {
  const el = $('#activity'); if (!el) return;
  const b = S.batch;
  const soon = (S.deadlines || []).filter(d => !d.done && d.date && daysLeft(d.date) <= 3);
  const qa = S.qRun ? `<a href="#/queue"><span class="spin" style="border-color:#c9ccf7;border-top-color:var(--accent)"></span><span style="flex:1">Очередь: ${S.Q.items.filter(i => i.status).length} из ${S.Q.items.length}</span></a>` : '';
  el.innerHTML = qa + (soon.length ? `<a href="#/deadlines" style="background:var(--warn-soft);color:var(--warn)">${ic('clock', 16)}<span style="flex:1">${soon.length} ${plural(soon.length, 'дедлайн', 'дедлайна', 'дедлайнов')} на этой неделе</span></a>` : '') + (b ? `<a href="#/batch/${b.B.id}/run"><span class="spin" style="border-color:#c9ccf7;border-top-color:var(--accent)"></span>
    <span style="flex:1">Лабы extra: ${b.B.items.filter(i => i.status === 'done').length} из ${b.B.items.filter(i => i.selected && !i.skip).length}</span></a>` : '');
}

async function renderBatches() {
  S.P = null; S.L = null; S.D = null;
  const list = await api.get('/api/batches');
  main().innerHTML = `<div class="page">
    <div class="row" style="margin-bottom:22px"><div><h1>Лабы extra</h1><p class="sub" style="margin:0">Загрузи методичку, и приложение выполнит сразу 10, 15, 20 или 30 лабораторных</p></div>
      <div class="spacer"></div><button class="btn primary" id="new-batch">${ic('plus')}Новый пакет</button></div>
    <div class="grid g3" style="margin-bottom:20px">${[['book', 'Методичка', 'Загрузи методичку курса и укажи вариант'], ['list', 'Список', 'Приложение найдёт все работы и задания твоего варианта'], ['play', 'Выполнение', 'Код, отчёты и объяснения по очереди, с правками на ходу']]
      .map(([i, t, d], k) => `<div class="card" style="padding:18px"><div class="row"><span class="badge accent">${k + 1}</span>${ic(i)}<b>${t}</b></div><div class="small muted" style="margin-top:8px">${d}</div></div>`).join('')}</div>
    ${list.length ? `<div class="works">${list.map(b => `<div class="card work" data-bopen="${b.id}">
      <div class="row wrap" style="gap:6px">${b.language ? `<span class="badge accent">${esc(b.language)}</span>` : ''}${b.variant ? `<span class="badge">Вариант ${esc(b.variant)}</span>` : ''}<span class="spacer"></span><span class="small muted">${when(b.updated)}</span></div>
      <h3>${esc(b.name)}</h3>
      <div><div class="row small muted" style="justify-content:space-between;margin-bottom:6px"><span>${b.total ? `Готово ${b.done} из ${b.selected}` : 'Список работ ещё не составлен'}</span><span>${b.total} в методичке</span></div>
        <div class="bar"><i style="width:${b.selected ? b.done / b.selected * 100 : 0}%"></i></div></div>
      <div class="acts"><span class="spacer"></span><button class="btn sm ghost danger" data-bdel="${b.id}">${ic('trash', 15)}</button></div></div>`).join('')}</div>` : ''}</div>`;
  $('#new-batch').onclick = async () => { const b = await api.post('/api/batches', {}); location.hash = `#/batch/${b.id}/setup`; };
  main().onclick = async e => {
    const del = e.target.closest('[data-bdel]'), op = e.target.closest('[data-bopen]');
    if (del) { e.stopPropagation(); if (S.batch && S.batch.B.id === del.dataset.bdel) { toast('Сначала останови выполнение', 'warn'); return; }
      if (await confirmBox('Удалить пакет?', 'Пакет уйдёт в корзину на 30 дней. Созданные лабораторные останутся.', 'Удалить', true)) { await api.del('/api/batches/' + del.dataset.bdel); renderBatches(); } }
    else if (op) location.hash = `#/batch/${op.dataset.bopen}/${'run'}`;
  };
}

async function openBatch(id, tab) {
  if (S.batch && S.batch.B.id === id) S.B = S.batch.B;  // пока идёт выполнение, работаем с тем же объектом
  else if (!S.B || S.B.id !== id) { await batchSaveNow(); S.B = await api.get('/api/batches/' + id); }
  S.P = null; S.L = null; S.D = null; S.btab = tab;
  const B = S.B;
  main().innerHTML = `<div class="page wide">
    <div class="ph"><a class="btn ghost" href="#/batches">${ic('back')}</a><input class="name" id="bname" value="${esc(B.name || B.discipline || 'Пакет лабораторных')}" placeholder="Название">
      <span class="saved" id="saved">${ic('check', 15)}Сохранено</span></div>
    <div class="steps" id="steps"></div><div id="tab"></div></div>`;
  $('#bname').oninput = e => { B.name = e.target.value; batchSave(B); };
  batchSteps();
  ({ setup: batchSetup, list: batchList, run: batchRun }[tab] || batchSetup)();
}
function batchSteps() {
  const B = S.B, el = $('#steps'); if (!el) return;
  const sel = B.items.filter(i => i.selected).length, done = B.items.filter(i => i.status === 'done').length;
  const st = [['setup', 'Методичка и настройки', B.materials.length > 0], ['list', `Список работ${B.items.length ? ` · ${sel}/${B.items.length}` : ''}`, B.items.length > 0],
    ['run', `Выполнение${sel ? ` · ${done}/${sel}` : ''}`, sel > 0 && done === sel]];
  el.innerHTML = st.map(([k, t, ok], i) => `<a href="#/batch/${B.id}/${k}" class="${S.btab === k ? 'active' : ''} ${ok && S.btab !== k ? 'done' : ''}"><span class="n">${ok && S.btab !== k ? ic('check', 13) : i + 1}</span>${t}</a>`).join('');
}
function batchSetup() {
  const B = S.B, root = $('#tab'), T = B.title_page;
  root.innerHTML = `
  <div class="card"><div class="grid" style="grid-template-columns:2fr 0.7fr 1.2fr 1.3fr;gap:16px">
    <label class="f"><span>Дисциплина</span><input class="in" data-bind="discipline" value="${esc(B.discipline)}" placeholder="Архитектура ЭВМ и систем"></label>
    <label class="f"><span>Вариант</span><input class="in" data-bind="variant" value="${esc(B.variant)}" placeholder="7"></label>
    <label class="f"><span>Язык и технологии</span><input class="in" data-bind="language" list="langs2" value="${esc(B.language)}" placeholder="Python, Assembler..."><datalist id="langs2">${LANGS.map(x => `<option>${x}</option>`).join('')}</datalist></label>
    <label class="f"><span>Преподаватель</span><input class="in" data-bind="title_page.supervisor" value="${esc(T.supervisor)}" placeholder="доцент Иванов И.И."></label></div></div>
  <div class="grid g2" style="align-items:start">
    <div class="card"><div class="card-h"><div><h2>Методичка</h2><p>Один или несколько файлов, где описаны все лабораторные курса.</p></div></div>
      <div id="bmats"></div>
      <div class="drop" data-act="bmat-pick" style="margin-top:10px">${ic('upload', 22)}<div style="margin-top:6px"><b>Перетащи методичку</b> или нажми, чтобы выбрать</div></div>
      <input type="file" id="bmat-file" accept=".pdf,.docx,.txt" multiple hidden>
      <div class="row" style="margin-top:10px"><button class="btn sm" data-ocr="batch">📷 Методичка с фото</button><span class="small muted">сфотографируй страницы, можно до 10 за раз</span></div></div>
    <div class="card"><div class="card-h"><div><h2>Что нужно для каждой работы</h2><p>Применится ко всем лабораторным пакета.</p></div></div>
      <div class="grid g2" style="gap:12px">${LAB_OPTS.map(([k, t]) => `<label class="switch"><input type="checkbox" data-bind="options.${k}" ${B.options[k] ? 'checked' : ''}><i></i>${t}</label>`).join('')}</div>
      ${commentBox(B.options)}</div>
  </div>
  <div class="card"><div class="grid g2">
    <label class="f"><span>Пожелания к решениям</span><textarea class="ta" rows="3" data-bind="wishes" placeholder="Например: без сторонних библиотек, код попроще">${esc(B.wishes)}</textarea></label>
    <label class="f"><span>Пожелания к отчётам</span><textarea class="ta" rows="3" data-bind="style_wishes" placeholder="Например: выводы по 3-4 предложения">${esc(B.style_wishes)}</textarea></label></div></div>
  <div class="row" style="justify-content:flex-end;margin-top:20px"><button class="btn primary big" id="b-find">${ic('search')}${B.items.length ? 'К списку работ' : 'Найти лабораторные в методичке'} ${ic('arrow')}</button></div>`;
  bindCommentBox(root, B.options);
  bindFields(root, B, () => batchSave(B));
  const drawMats = () => { $('#bmats').innerHTML = B.materials.map((m, i) => `<div class="row" style="padding:10px 12px;border:1px solid var(--line);border-radius:12px;margin-bottom:8px">${ic('book')}<div style="flex:1;min-width:0"><b style="word-break:break-all">${esc(m.name)}</b><div class="small muted">${fmt((m.text || '').length)} символов</div>${matPdfToggle(m, i, 'batches')}</div><button class="btn sm ghost danger" data-bm="${i}">${ic('x', 15)}</button></div>`).join(''); };
  drawMats();
  const inp = $('#bmat-file');
  const take = async files => {
    await batchSaveNow(B);
    for (const f of files) { const t = toast('Читаю ' + esc(f.name) + '...'); try { const r = await api.upload(`/api/batches/${B.id}/material`, f); if (r.empty) toast('Из файла почти не извлёкся текст. Если это скан, сохрани методичку как DOCX.', 'warn', 7000); } catch (e) { toast(esc(e.message), 'err'); } finally { t.remove(); } }
    B.materials = (await api.get('/api/batches/' + B.id)).materials; drawMats(); batchSteps();
  };
  inp.onchange = () => { take([...inp.files]); inp.value = ''; };
  root.addEventListener('click', async e => {
    const bm = e.target.closest('[data-bm]'); if (bm) { B.materials.splice(+bm.dataset.bm, 1); await batchSaveNow(B); drawMats(); return; }
    if (e.target.closest('[data-act="bmat-pick"]')) inp.click();
  });
  root.addEventListener('dragover', e => { const d = e.target.closest('.drop'); if (d) { e.preventDefault(); d.classList.add('over'); } });
  root.addEventListener('dragleave', e => { const d = e.target.closest('.drop'); if (d) d.classList.remove('over'); });
  root.addEventListener('drop', e => { const d = e.target.closest('.drop'); if (d) { e.preventDefault(); d.classList.remove('over'); take([...e.dataTransfer.files]); } });
  bindOcr(root, async text => { B.materials.push({ name: 'Распознано с фото', text }); await batchSaveNow(B); drawMats(); batchSteps(); });
  $('#b-find').onclick = async () => {
    if (!B.materials.length) { toast('Загрузи методичку', 'warn'); return; }
    await batchSaveNow(B);
    if (!B.items.length) S.autoList = true;
    location.hash = `#/batch/${B.id}/list`;
  };
}
function batchList() {
  const B = S.B, root = $('#tab');
  root.innerHTML = `<div class="card">
      <div class="row wrap"><button class="btn primary" id="bl-go">${ic('search')}${B.items.length ? 'Найти заново' : 'Найти лабораторные'}</button>
        <label class="row small" style="gap:6px">не больше <select class="in" id="bl-lim" style="width:80px;padding:6px 8px">${[10, 15, 20, 30, 40].map(n => `<option ${n === 30 ? 'selected' : ''}>${n}</option>`).join('')}</select> работ</label>
        <span class="spacer"></span><button class="btn sm ghost" data-all="1">Выбрать все</button><button class="btn sm ghost" data-all="0">Снять все</button>
        <button class="btn sm" id="bl-add">${ic('plus', 15)}Добавить вручную</button></div>
      <div id="bl-live"></div></div>
    <div id="bl-items" style="margin-top:14px"></div>
    <div class="row" style="justify-content:flex-end;margin-top:18px"><span class="small muted" id="bl-sum"></span>
      <button class="btn primary big" id="bl-run">${ic('play')}Перейти к выполнению ${ic('arrow')}</button></div>`;
  const draw = () => {
    const box = $('#bl-items'); if (!box) return;
    box.innerHTML = B.items.length ? B.items.map((it, i) => `<div class="bi ${it.selected ? '' : 'off'}" data-bi="${i}">
      <input type="checkbox" data-bf="selected" ${it.selected ? 'checked' : ''} style="width:18px;height:18px;margin-top:10px;accent-color:var(--accent)">
      <input class="in" data-bf="number" value="${esc(it.number)}" placeholder="№">
      <div class="grid" style="gap:8px"><input class="in" data-bf="title" value="${esc(it.title)}" placeholder="Тема работы"><textarea class="ta" data-bf="task" placeholder="Задание">${esc(it.task)}</textarea></div>
      <div class="grid" style="gap:6px;justify-items:end">${it.status ? `<span class="chip-st ${it.status === 'done' ? 'done' : it.status === 'error' ? 'err' : 'work'}">${ST_LABEL[it.status] || it.status}</span>` : ''}
        <button class="btn sm ghost danger" data-brm="${i}">${ic('trash', 15)}</button></div></div>`).join('')
      : `<div class="card empty"><div class="big-ico">${ic('list')}</div><h2>Список пуст</h2><p class="sub">Нажми «Найти лабораторные»: приложение прочитает методичку и выпишет работы с заданиями твоего варианта.</p></div>`;
    const sel = B.items.filter(i => i.selected).length;
    $('#bl-sum').textContent = B.items.length ? `Выбрано ${sel} из ${B.items.length}` : '';
    batchSteps();
  };
  draw();
  const items = $('#bl-items');
  items.addEventListener('input', e => {
    const row = e.target.closest('[data-bi]'), k = e.target.dataset.bf; if (!row || !k) return;
    const it = B.items[+row.dataset.bi];
    it[k] = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    if (k === 'selected') { row.classList.toggle('off', !it.selected); $('#bl-sum').textContent = `Выбрано ${B.items.filter(i => i.selected).length} из ${B.items.length}`; batchSteps(); }
    batchSave(B);
  });
  items.addEventListener('click', e => { const rm = e.target.closest('[data-brm]'); if (rm) { B.items.splice(+rm.dataset.brm, 1); batchSave(B); draw(); } });
  root.addEventListener('click', e => { const a = e.target.closest('[data-all]'); if (a) { B.items.forEach(i => i.selected = a.dataset.all === '1'); batchSave(B); draw(); } });
  $('#bl-add').onclick = () => { B.items.push({ number: String(B.items.length + 1), title: '', task: '', selected: true, lab_id: '', status: '', error: '' }); batchSave(B); draw(); };
  $('#bl-run').onclick = async () => { if (!B.items.some(i => i.selected)) { toast('Отметь хотя бы одну работу', 'warn'); return; } await batchSaveNow(B); location.hash = `#/batch/${B.id}/run`; };
  const find = async () => {
    if (S.batch && S.batch.B.id === B.id) { toast('Сначала останови выполнение', 'warn'); return; }
    if (B.items.some(i => i.lab_id) && !(await confirmBox('Найти заново?', 'Список заменится. Уже выполненные лабораторные останутся в разделе «Лабораторные».', 'Найти'))) return;
    const btn = $('#bl-go'); btn.disabled = true; btn.innerHTML = '<span class="spin"></span>Читаю методичку...';
    $('#bl-live').innerHTML = `<div class="live" id="bl-raw">Ищу работы...</div>`;
    try {
      await batchSaveNow(B);
      const raw = await streamPost('/api/stream/batch_list', { batch_id: B.id, limit: +$('#bl-lim').value }, t => { const r = $('#bl-raw'); if (r) { r.textContent = t; r.scrollTop = r.scrollHeight; } });
      const r = await api.post('/api/parse_batch_list', { raw });
      if (!r.items.length) throw new Error('Не нашёл лабораторных в методичке. Проверь, что файл читается, или добавь работы вручную.');
      B.items = r.items; await batchSaveNow(B); draw();
      toast(`Найдено работ: ${r.items.length}. Проверь задания и сними лишние галочки.`, 'ok', 5000);
      $('#bl-live').innerHTML = '';
    } catch (e) { toast(esc(e.message), 'err', 8000); }
    finally { btn.disabled = false; btn.innerHTML = ic('search') + 'Найти заново'; refreshFoot(); }
  };
  $('#bl-go').onclick = find;
  if (S.autoList) { S.autoList = false; find(); }
}
function batchRun() {
  const B = S.B, root = $('#tab');
  root.innerHTML = `<div class="grid" style="grid-template-columns:1.5fr 1fr;align-items:start">
    <div class="card"><div id="br-head"></div><div id="br-list" style="margin-top:14px"></div></div>
    <div><div class="card"><h2>Сейчас</h2><div id="br-now" class="small muted" style="margin-top:6px">Ничего не выполняется.</div><div class="live" id="br-live" style="display:none"></div></div>
      <div class="card" id="zipcard-labs"><div class="card-h" style="margin-bottom:12px"><div><h2>${ic('zip')} Скачать готовое</h2><p>Все выполненные работы пакета одним архивом или раздельно.</p></div></div>
        ${zipControls('labs', zipState('labs'))}
        <button class="btn primary" id="br-zip" style="width:100%;margin-top:16px">${ic('zip')}Собрать архив</button><div id="br-zip-res"></div></div></div></div>`;
  drawRun();
  const card = $('#zipcard-labs');
  card.addEventListener('click', openHandler);
  $('#br-zip').onclick = async () => {
    const ids = B.items.filter(i => i.status === 'done' && i.lab_id).map(i => i.lab_id);
    if (!ids.length) { toast('Пока нет готовых работ', 'warn'); return; }
    const z = readZip(card, 'labs'), b = $('#br-zip'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Собираю...';
    try { const r = await api.post('/api/labs_zip', { ids, ...z }); $('#br-zip-res').innerHTML = zipRes(r.archives); }
    catch (e) { toast(esc(e.message), 'err'); } finally { b.disabled = false; b.innerHTML = ic('zip') + 'Собрать архив'; }
  };
}
function drawRun() {
  const B = S.B, head = $('#br-head'), list = $('#br-list'); if (!head || !list) return;
  const running = S.batch && S.batch.B.id === B.id;
  const sel = B.items.filter(i => i.selected && !i.skip), done = sel.filter(i => i.status === 'done').length, err = sel.filter(i => i.status === 'error').length;
  head.innerHTML = `<div class="row wrap"><div style="flex:1"><h2>Готово ${done} из ${sel.length}${err ? ` · ошибок ${err}` : ''}</h2>
      <div class="bar" style="margin-top:8px"><i style="width:${sel.length ? done / sel.length * 100 : 0}%"></i></div></div>
    ${running ? `<button class="btn" id="br-after" ${S.batch.stopAfter ? 'disabled' : ''}>${S.batch.stopAfter ? 'Остановлюсь…' : 'Стоп после текущей'}</button><button class="btn stop" id="br-stop">${ic('stop')}Стоп</button>`
      : `<button class="btn primary" id="br-start" ${S.batch ? 'disabled' : ''}>${ic('play')}${done ? 'Продолжить' : 'Выполнить'}</button>`}</div>
    <div class="small muted" style="margin-top:6px" id="br-est"></div>
    <div class="small muted" style="margin-top:10px">Пока идёт выполнение, можно открывать готовые лабы и править их, менять задания и снимать галочки у работ в очереди. Можно даже уйти в другой раздел: выполнение продолжится, прогресс виден слева в меню.</div>`;
  list.innerHTML = B.items.map((it, i) => {
    if (!it.selected) return '';
    const cur = running && S.batch.idx === i;
    const cls = it.status === 'done' ? 'done' : it.status === 'error' ? 'err' : cur ? 'work' : '';
    return `<div class="run-row ${cur ? 'cur' : ''}" style="${it.skip ? 'opacity:.5' : ''}">
      <span class="badge">${esc(it.number || i + 1)}</span><div style="flex:1;min-width:0"><b>${esc(it.title || 'Без темы')}</b>${it.error ? `<div class="small" style="color:var(--err)">${esc(it.error)}</div>` : ''}</div>
      <span class="chip-st ${cls}">${it.skip ? 'пропуск' : cur ? ST_LABEL[S.batch.stage] : ST_LABEL[it.status] || it.status}</span>
      ${it.lab_id && (it.status === 'done' || it.status === 'error') ? `<a class="btn sm" href="#/lab/${it.lab_id}/code" title="Открыть и поправить">${ic('open', 15)}</a>` : ''}
      ${it.status === 'done' || it.status === 'error' ? `<button class="btn sm ghost" data-redo="${i}" title="Сделать заново">${ic('refresh', 15)}</button>` : ''}
      ${!cur && it.status !== 'done' ? `<button class="btn sm ghost" data-skip="${i}">${it.skip ? 'вернуть' : 'пропустить'}</button>` : ''}</div>`;
  }).join('');
  if (!running && sel.length > done) batchSaveNow(B).then(() => api.post('/api/estimate', { kind: 'batch', id: B.id })).then(r => { const e = $('#br-est'); if (e) e.textContent = 'Оставшиеся работы: ' + estLabel(r); }).catch(() => {});
  const s1 = $('#br-start'), s2 = $('#br-stop'), s3 = $('#br-after');
  if (s1) s1.onclick = () => runBatch(B);
  if (s2) s2.onclick = () => { S.batch.stop = true; S.batch.abort && S.batch.abort.abort(); };
  if (s3) s3.onclick = () => { S.batch.stopAfter = true; drawRun(); };
  list.onclick = e => {
    const sk = e.target.closest('[data-skip]'), rd = e.target.closest('[data-redo]');
    if (sk) { const it = B.items[+sk.dataset.skip]; it.skip = !it.skip; batchSave(B); drawRun(); renderActivity(); }
    if (rd) { const it = B.items[+rd.dataset.redo]; it.status = ''; it.error = ''; it.skip = false; batchSave(B); drawRun(); }
  };
  batchSteps();
}
function batchLive(text, stage, it) {
  const now = $('#br-now'), live = $('#br-live');
  if (now && it) now.innerHTML = `<b>ЛР ${esc(it.number)}. ${esc(it.title)}</b><br>${ST_LABEL[stage]}`;
  if (live) { live.style.display = text ? 'block' : 'none'; live.textContent = text.slice(-3000); live.scrollTop = live.scrollHeight; }
}
async function runBatch(B) {
  if (S.batch) return;
  B.items.forEach(it => { if (it.status === 'error') { it.status = ''; it.error = ''; } });  // упавшие в прошлый раз пробуем снова
  await batchSaveNow(B);
  S.batch = { B, stop: false, stopAfter: false, abort: null, idx: -1, stage: '' };
  renderActivity(); drawRun();
  let errorsInRow = 0, n = 0;
  while (true) {
    const R = S.batch;
    if (R.stop || R.stopAfter) break;
    const idx = B.items.findIndex(it => it.selected && !it.skip && it.status !== 'done' && it.status !== 'error');
    if (idx < 0) break;
    const it = B.items[idx];
    R.idx = idx; R.abort = new AbortController();
    const stage = async (name, url, body) => withRetry(() => {
      R.stage = name; drawRun(); batchLive('', name, it);
      return streamPost(url, body, t => batchLive(t, name, it), R.abort.signal);
    }, { label: name, stopRef: R, log: m => batchLive(m, name, it), tries: 3 });
    try {
      await batchSaveNow(B);  // свежие правки задания уходят на сервер до старта работы
      const { lab_id } = await api.post(`/api/batches/${B.id}/make_lab/${idx}`);
      it.lab_id = lab_id;
      if (B.options.code !== false) {  // офисные лабы без программы: код не пишем
        const raw = await stage('code', '/api/stream/lab_code', { lab_id });
        const { files, notes } = await filesOrRepair(raw, parseFiles(raw));
        if (!files.length) throw new Error('модель ответила без кода');
        await api.put('/api/labs/' + lab_id, { files, notes, code_raw: raw });
        if (files.some(f => f.name.endsWith('.py'))) {  // запуск и скриншот, чтобы в отчёте был настоящий вывод
          try {
            R.stage = 'run'; drawRun(); batchLive('Запускаю программу...', 'run', it);
            let stdin = await genTestInput(lab_id), r = await runLabOnce(lab_id, stdin);
            if (r.missing_module) { await api.post(`/api/labs/${lab_id}/pip`, { module: r.missing_module }).catch(() => {}); r = await runLabOnce(lab_id, stdin); }
            if (r.ok) await api.put('/api/labs/' + lab_id, { shots: [{ file: r.shot, caption: 'Результат работы программы' }, ...(r.plot_shots || []).map(p => ({ file: p, caption: 'График, построенный программой' }))] });
          } catch (er) { if (er.name === 'AbortError') throw er; }
        }
      }
      if (B.options.report) {
        const rep = await stage('report', '/api/stream/lab_report', { lab_id });
        await api.put('/api/labs/' + lab_id, { report: await cleanText(rep.trim()) });
      }
      if (B.options.explain) {
        const ex = await stage('explain', '/api/stream/lab_explain', { lab_id });
        await api.put('/api/labs/' + lab_id, { explain: ex.trim() });
      }
      it.status = 'done'; it.error = ''; errorsInRow = 0; n++;
    } catch (e) {
      if (e.name === 'AbortError') { it.status = ''; break; }
      it.status = 'error'; it.error = e.message; errorsInRow++;
      if (errorsInRow >= 3) { toast('Три ошибки подряд, выполнение остановлено: ' + esc(e.message), 'err', 9000); break; }
    }
    await batchSaveNow(B); drawRun(); renderActivity(); refreshFoot();
  }
  S.batch = null;
  await batchSaveNow(B);
  renderActivity(); drawRun(); batchLive('', '', null);
  const now = $('#br-now'); if (now) now.textContent = 'Ничего не выполняется.';
  toast(`Лабы extra: выполнено ${n}`, n ? 'ok' : '', 5000); notifyDone('Лабы extra готовы', `Выполнено лабораторных: ${n}`, true);
}
