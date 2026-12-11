'use strict';
// Учебный писатель: 05-labs. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- лабораторные: список ----------
async function renderLabs() {
  S.P = null; S.L = null;
  const list = await api.get('/api/labs');
  const head = `<div class="row" style="margin-bottom:22px"><div><h1>Лабораторные</h1><p class="sub" style="margin:0">Задание, методичка, код по файлам и отчёт в Word</p></div>
    <div class="spacer"></div><button class="btn ghost" data-trash>${ic('trash')}Корзина</button>${list.length ? `<button class="btn" id="labs-zip">${ic('zip')}Архив из нескольких</button>` : ''}<button class="btn primary" id="new-lab">${ic('plus')}Новая лабораторная</button></div>`;
  if (!list.length) {
    main().innerHTML = `<div class="page">${head}<div class="card empty"><div class="big-ico">${ic('flask')}</div>
      <h1>Лабораторных пока нет</h1><p class="sub">Вставь задание или загрузи методичку, выбери язык и отметь, что нужно: код, отчёт, ответы на вопросы.</p>
      <button class="btn primary big" id="new-lab2">${ic('plus')}Создать лабораторную</button></div></div>`;
  } else {
    main().innerHTML = `<div class="page">${head}<div class="works">${list.map(l => `
      <div class="card work" data-lopen="${l.id}">
        <div class="row wrap" style="gap:6px">${l.language ? `<span class="badge accent">${esc(l.language)}</span>` : ''}${statusBadge(l)}${l.variant ? `<span class="badge">Вариант ${esc(l.variant)}</span>` : ''}${l.cost ? `<span class="badge">${money(l.cost)}</span>` : ''}<span class="spacer"></span><span class="small muted">${when(l.updated)}</span></div>
        <h3>${esc(l.name)}</h3>${l.discipline ? `<div class="small muted">${esc(l.discipline)}</div>` : ''}
        <div class="row small" style="gap:8px"><span class="badge ${l.files ? 'ok' : ''}">${ic('code', 13)}${l.files ? `${l.files} ${plural(l.files, 'файл', 'файла', 'файлов')}` : 'кода нет'}</span>
          ${l.need_report ? `<span class="badge ${l.report ? 'ok' : ''}">${ic('file', 13)}${l.report ? 'отчёт готов' : 'без отчёта'}</span>` : ''}</div>
        <div class="acts"><button class="btn sm ghost" data-lnext="${l.id}" title="Новая лабораторная с той же методичкой и настройками">${ic('plus', 15)}Следующая ЛР</button>
          <span class="spacer"></span><button class="btn sm ghost danger" data-ldel="${l.id}">${ic('trash', 15)}</button></div>
      </div>`).join('')}</div></div>`;
  }
  const create = async (body) => { const l = await api.post('/api/labs', body || {}); location.hash = `#/lab/${l.id}/task`; };
  ['#new-lab', '#new-lab2'].forEach(id => { const b = $(id); if (b) b.onclick = () => create(); });
  if ($('#labs-zip')) $('#labs-zip').onclick = () => labsZipModal(list);
  main().onclick = async e => {
    const del = e.target.closest('[data-ldel]'), nx = e.target.closest('[data-lnext]'), op = e.target.closest('[data-lopen]');
    if (del) {
      e.stopPropagation();
      if (await confirmBox('Удалить лабораторную?', 'Лаба уйдёт в корзину на 30 дней. Уже сохранённые файлы в папке останутся.', 'Удалить', true)) { await api.del('/api/labs/' + del.dataset.ldel); renderLabs(); }
    } else if (nx) { e.stopPropagation(); create({ copy_from: nx.dataset.lnext }); }
    else if (op) location.hash = `#/lab/${op.dataset.lopen}/${'code'}`;
  };
}

// ---------- лабораторная: рабочее место ----------
let labTimer = null;
function labSave() { setSaved('saving'); clearTimeout(labTimer); labTimer = setTimeout(labSaveNow, 600); }
async function labSaveNow() {
  clearTimeout(labTimer);
  await saveBg();
  if (!S.L) return;
  const L = S.L, body = diffDoc(L, S.Lsnap && S.Lsnap.id === L.id ? S.Lsnap : null, []);
  if (!Object.keys(body).length) { setSaved('ok'); return; }
  const sent = snapOf(L);
  try { await api.put('/api/labs/' + L.id, body); S.Lsnap = sent; setSaved('ok'); } catch { setSaved('err'); }
}
const labTitle = L => L.name || (L.number ? `ЛР ${L.number}` : 'Лабораторная') + (L.title ? `. ${L.title}` : '');

async function openLab(id, tab) {
  if (S.bg && S.bg.kind === 'l' && S.bg.doc.id === id && S.L !== S.bg.doc) { await labSaveNow(); S.L = S.bg.doc; S.Lsnap = S.bg.snap; }
  else if (!S.L || S.L.id !== id) { await labSaveNow(); S.L = await api.get('/api/labs/' + id); S.Lsnap = snapOf(S.L); S.curFile = 0; S.labExport = null; }
  S.P = null; S.ltab = tab;
  const L = S.L;
  main().innerHTML = `<div class="page wide">
    <div class="ph"><a class="btn ghost" href="#/labs">${ic('back')}</a>
      <input class="name" id="lname" value="${esc(labTitle(L))}" placeholder="Название">
      ${L.language ? `<span class="badge accent">${esc(L.language)}</span>` : ''}<span id="st-slot"></span><button class="btn sm" data-versions="lab">${ic('history', 15)}Версии</button><span class="saved" id="saved">${ic('check', 15)}Сохранено</span></div>
    <div class="steps" id="steps"></div><div id="tab"></div></div>`;
  $('#lname').oninput = e => { L.name = e.target.value; labSave(); };
  statusSlot('lab', L);
  S.ctx = 'lab';
  labSteps();
  ({ task: labTask, code: codeTab, report: labReport }[tab] || labTask)();
}
function labSteps() {
  const L = S.L, el = $('#steps'); if (!el) return;
  const st = [
    ['task', 'Задание и материалы', !!(L.task.trim() || L.materials.length)],
    ['code', `Код${L.files.length ? ` · ${L.files.length} ${plural(L.files.length, 'файл', 'файла', 'файлов')}` : ''}`, L.files.length > 0],
    ['report', L.options.report ? 'Отчёт и сохранение' : 'Сохранение', !!S.labExport],
  ];
  el.innerHTML = st.map(([k, t, ok], i) => `<a href="#/lab/${L.id}/${k}" class="${S.ltab === k ? 'active' : ''} ${ok && S.ltab !== k ? 'done' : ''}"><span class="n">${ok && S.ltab !== k ? ic('check', 13) : i + 1}</span>${t}</a>`).join('');
}

function labTask() {
  const L = S.L, root = $('#tab');
  root.innerHTML = `
  <div class="card"><div class="grid" style="grid-template-columns:2fr 0.7fr 0.7fr 1.2fr;gap:16px">
    <label class="f"><span>Дисциплина</span><input class="in" data-bind="discipline" value="${esc(L.discipline)}" placeholder="Архитектура ЭВМ и систем"></label>
    <label class="f"><span>Номер ЛР</span><input class="in" data-bind="number" value="${esc(L.number)}" placeholder="3"></label>
    <label class="f"><span>Вариант</span><input class="in" data-bind="variant" value="${esc(L.variant)}" placeholder="7"></label>
    <label class="f"><span>Язык и технологии</span><input class="in" data-bind="language" list="langs" value="${esc(L.language)}" placeholder="Python, C++, Assembler..."><datalist id="langs">${LANGS.map(x => `<option>${x}</option>`).join('')}</datalist></label>
    <label class="f" style="grid-column:1/-1"><span>Тема лабораторной <em>необязательно</em></span><input class="in" data-bind="title" value="${esc(L.title)}" placeholder="Например: Обработка одномерных массивов"></label>
  </div></div>
  <div class="grid g2 pair" style="margin-top:18px">
    <div class="card"><div class="card-h"><div><h2>Задание</h2><p>Вставь текст задания своего варианта. Можно оставить пустым, если задание есть в методичке.</p></div></div>
      <textarea class="ta" data-bind="task" style="min-height:260px" placeholder="Например: Дан массив из N целых чисел. Найти сумму элементов, расположенных между первым и последним отрицательными...">${esc(L.task)}</textarea>
      <div class="row" style="margin-top:10px"><button class="btn sm" data-ocr="task">📷 Из фото</button><span class="small muted">фото задания, страницы методички или доски, можно несколько</span></div></div>
    <div class="card"><div class="card-h"><div><h2>Методичка и материалы</h2><p>PDF, DOCX, TXT. Можно несколько файлов: методичка, задание, пример отчёта.</p></div></div>
      <div id="mats"></div>
      <div class="drop" data-act="mat-pick" style="margin-top:10px">${ic('upload', 22)}<div style="margin-top:6px"><b>Перетащи файлы</b> или нажми, чтобы выбрать</div></div>
      <input type="file" id="mat-file" accept=".pdf,.docx,.txt" multiple hidden>
      <div class="row" style="margin-top:12px"><button class="btn sm" data-act="mat-search">${ic('globe', 15)}Найти методичку в интернете</button><span class="small muted">по вузу, дисциплине и номеру ЛР</span></div>
      <div id="mat-search"></div></div>
  </div>
  <div class="card" id="lab-sample"></div>
  <div class="card"><div class="card-h"><div><h2>Что нужно получить</h2><p>Отметь, что требует преподаватель.</p></div></div>
    <div class="grid g4" style="gap:14px">${LAB_OPTS.map(([k, t]) => `<label class="switch"><input type="checkbox" data-bind="options.${k}" ${L.options[k] ? 'checked' : ''}><i></i>${t}</label>`).join('')}</div>
    ${commentBox(L.options)}</div>
  <div class="card"><div class="card-h"><div><h2>Твои пожелания</h2><p>Учитываются и в коде, и в отчёте.</p></div></div>
    <div class="grid g2">
      <label class="f"><span>К решению</span><textarea class="ta" rows="4" data-bind="wishes" placeholder="Например: без сторонних библиотек, ввод с клавиатуры, вывод в консоль. Код попроще, как у второкурсника.">${esc(L.wishes)}</textarea></label>
      <label class="f"><span>К тексту отчёта</span><textarea class="ta" rows="4" data-bind="style_wishes" placeholder="Например: коротко, выводы на 3-4 предложения.">${esc(L.style_wishes)}</textarea></label></div></div>
  <div class="row" style="justify-content:flex-end;margin-top:20px"><span class="small muted" id="lab-est"></span><button class="btn primary big" id="solve">${ic('sparkles')}${L.files.length ? 'К коду' : 'Решить лабораторную'} ${ic('arrow')}</button></div>`;
  renderMats();
  const est = debounce(async () => { await labSaveNow(); try { const r = await api.post('/api/estimate', { kind: 'lab', id: L.id }); $('#lab-est').textContent = 'Код, отчёт и объяснение: ' + estLabel(r); } catch {} }, 900);
  est();
  bindCommentBox(root, L.options);
  drawLabSample(L);
  bindFields(root, L, () => { labSave(); est(); });
  const inp = $('#mat-file');
  const take = async files => {
    await labSaveNow();
    for (const f of files) {
      const t = toast('Читаю ' + esc(f.name) + '...');
      try {
        const r = await api.upload(`/api/labs/${L.id}/material`, f);
        if (r.empty) toast(`Из «${esc(f.name)}» почти не извлёкся текст. Если это скан, сохрани как DOCX или вставь задание текстом.`, 'warn', 7000);
        else if (r.warning) toast(r.warning, 'warn', 9000);
      } catch (e) { toast(esc(e.message), 'err'); } finally { t.remove(); }
    }
    L.materials = (await api.get('/api/labs/' + L.id)).materials;
    S.Lsnap && (S.Lsnap.materials = L.materials);
    renderMats(); labSteps();
  };
  inp.onchange = () => { take([...inp.files]); inp.value = ''; };
  root.addEventListener('dragover', e => { const d = e.target.closest('.drop'); if (d) { e.preventDefault(); d.classList.add('over'); } });
  root.addEventListener('dragleave', e => { const d = e.target.closest('.drop'); if (d) d.classList.remove('over'); });
  root.addEventListener('drop', e => { const d = e.target.closest('.drop'); if (d) { e.preventDefault(); d.classList.remove('over'); take([...e.dataTransfer.files]); } });
  root.addEventListener('click', async e => {
    const a = e.target.closest('[data-act],[data-mrm]');
    if (!a) return;
    if (a.dataset.mrm !== undefined) { L.materials.splice(+a.dataset.mrm, 1); await labSaveNow(); renderMats(); return; }
    if (a.dataset.act === 'mat-pick') inp.click();
    if (a.dataset.act === 'mat-search') {
      await labSaveNow();
      const box = $('#mat-search');
      box.innerHTML = `<textarea class="ta" rows="10" style="margin-top:12px" readonly placeholder="Ищу..."></textarea>`;
      const out = $('textarea', box);
      a.disabled = true; a.innerHTML = '<span class="spin"></span>Ищу в интернете...';
      try {
        const txt = await streamPost('/api/stream/search', { kind: 'search_lab', id: L.id }, t => { out.value = t; out.scrollTop = out.scrollHeight; });
        const foreign = /ИСТОЧНИК:\s*ЧУЖОЙ ВУЗ/i.test(txt);
        if (foreign && !(await confirmBox('Материалы чужого вуза', 'Своей методички не нашлось, найдено похожее у другого вуза. Задание и вариант там могут быть другими. Всё равно добавить?', 'Добавить'))) { box.innerHTML = ''; return; }
        L.materials.push({ name: foreign ? 'Найдено в интернете (чужой вуз)' : 'Найдено в интернете', text: txt });
        await labSaveNow(); renderMats(); box.innerHTML = '';
        toast('Найденное добавлено в материалы', 'ok');
      } catch (er) { toast(esc(er.message), 'err', 9000); box.innerHTML = ''; }
      finally { a.disabled = false; a.innerHTML = ic('globe', 15) + 'Найти методичку в интернете'; refreshFoot(); }
    }
  });
  bindOcr(root, async text => { L.task = (L.task.trim() ? L.task.trim() + '\n\n' : '') + text; $('textarea[data-bind="task"]', root).value = L.task; await labSaveNow(); est(); });
  $('#solve').onclick = async () => {
    if (!S.busy && !(await profileGate('lab'))) return;
    await labSaveNow();
    if (!L.files.length) {
      if (!(L.task.trim() || L.materials.length || L.title.trim())) { toast('Добавь текст задания или методичку', 'warn'); return; }
      S.autoCode = true;
    }
    location.hash = `#/lab/${L.id}/code`;
  };
}
function matPdfToggle(x, i, kind) {
  if (!x.pdf) return '';
  if (!x.fits) return `<div class="small muted">PDF ${x.pages || '?'} стр.: больше 100, целиком не отправить</div>`;
  return `<label class="switch small" style="margin-top:4px" data-btip="Claude увидит методичку как страницы: схемы, таблицы, формулы, сканы. Дороже текста, но кэшируется для всех лаб пакета."><input type="checkbox" data-matpdf="${kind}:${i}" ${x.pdf_on ? 'checked' : ''}><i></i>PDF целиком (${x.pages} стр.)</label>`;
}
document.addEventListener('change', async e => {
  const t = e.target.closest && e.target.closest('[data-matpdf]'); if (!t) return;
  const [kind, i] = t.dataset.matpdf.split(':');
  const obj = kind === 'labs' ? S.L : S.B;
  try { const r = await api.post(`/api/${kind}/${obj.id}/material_pdf`, { i: +i, on: t.checked }); obj.materials[+i].pdf_on = r.materials[+i].pdf_on; toast(t.checked ? 'Методичка уйдёт PDF целиком' : 'Методичка уйдёт текстом', 'ok', 2000); }
  catch (er) { toast(esc(er.message), 'err'); t.checked = !t.checked; }
});
function renderMats() {
  const el = $('#mats'); if (!el) return;
  const m = S.L.materials;
  el.innerHTML = m.length ? m.map((x, i) => `<div class="row" style="padding:10px 12px;border:1px solid var(--line);border-radius:12px;margin-bottom:8px">
    ${ic(x.name.startsWith('Найдено') ? 'globe' : 'book')}<div style="flex:1;min-width:0"><b style="word-break:break-all">${esc(x.name)}</b><div class="small muted">${fmt(x.text.length)} символов</div>${matPdfToggle(x, i, 'labs')}</div>
    <button class="btn sm ghost danger" data-mrm="${i}">${ic('x', 15)}</button></div>`).join('') : '';
}

// --- код
function stripBanners(code, name = '') {
  // убираем строки-рамки вроде «# ==========» или «/*********/», сам код не трогаем; в README и текстах это разметка
  if (/\.(md|markdown|txt|rst|csv|json|ya?ml|xml|html?)$/i.test(name)) return code;
  return code.split('\n').filter(l => !/^\s*(#|\/\/|\/\*+|\*+\/?|--|;|')\s*[=*\-#~_+]{5,}\s*(\*\/)?\s*$/.test(l)).join('\n').replace(/^\n+/, '');
}
const LANG_EXT = { python: 'py', py: 'py', csharp: 'cs', cs: 'cs', 'c#': 'cs', cpp: 'cpp', 'c++': 'cpp', c: 'c', java: 'java', javascript: 'js', js: 'js',
  typescript: 'ts', ts: 'ts', html: 'html', css: 'css', sql: 'sql', bash: 'sh', sh: 'sh', powershell: 'ps1', json: 'json', xml: 'xml', xaml: 'xaml',
  pascal: 'pas', delphi: 'pas', kotlin: 'kt', go: 'go', rust: 'rs', php: 'php', ruby: 'rb', vb: 'vb', markdown: 'md', md: 'md', text: 'txt', txt: 'txt', asm: 'asm', nasm: 'asm' };
function parseFiles(raw) {
  // понимает «=== FILE: x ===», «**=== FILE: x ===**», «### x.py», «**x.py**», «Файл: x.py» и «// file: x.py» первой строкой блока
  const files = [], deletes = []; let notes = '';
  const text = raw.replace(/^[ \t]*\*\*\s*(===[^\n]*===)\s*\*\*[ \t]*$/gm, '$1');
  const marker = /^[ \t]*(?:===\s*(FILE:?\s*[^=\n]+?|NOTES|DELETE:?\s*[^=\n]+?)\s*===|#{1,4}\s*(?:Файл:?\s*)?`?([\w.\-\/\\]+\.[A-Za-z0-9]{1,6})`?\s*:?|\*\*\s*(?:Файл:?\s*)?`?([\w.\-\/\\]+\.[A-Za-z0-9]{1,6})`?\s*:?\s*\*\*|(?:Файл|File):\s*`?([\w.\-\/\\]+\.[A-Za-z0-9]{1,6})`?)[ \t]*$/gm;
  const marks = []; let m;
  while ((m = marker.exec(text))) marks.push({ i: m.index, end: marker.lastIndex, tag: m[1], name: m[2] || m[3] || m[4] });
  for (let k = 0; k < marks.length; k++) {
    const mk = marks[k], body = text.slice(mk.end, k + 1 < marks.length ? marks[k + 1].i : text.length);
    const tag = (mk.tag || '').trim();
    if (tag === 'NOTES') { notes = body.trim(); continue; }
    if (/^DELETE/i.test(tag)) { deletes.push(tag.replace(/^DELETE:?\s*/i, '').replace(/[`*]/g, '').trim()); continue; }
    const name = (mk.name || tag.replace(/^FILE:?\s*/i, '')).replace(/[`*]/g, '').trim();
    let content = body.replace(/^\s*\n/, ''), lang = '';
    const f = content.match(/^```([\w+#.\-]*)[ \t]*\n([\s\S]*?)(?:\n```[ \t]*(?:\n|$)|$)/);
    if (!f && !mk.tag) continue;  // «### что-то.py» без блока кода это просто заголовок
    if (f) { lang = f[1]; content = f[2]; }
    files.push({ name, lang, content: content.replace(/\n?```\s*$/, '') });
  }
  if (!files.length) {
    const re = /```([\w+#.\-]*)\n([\s\S]*?)(```|$)/g; let mm, n = 1;
    while ((mm = re.exec(raw))) {
      let content = mm[2], name = '';
      const first = content.match(/^\s*(?:\/\/|#|--|;|\/\*)\s*(?:file|файл)\s*:?\s*([\w.\-\/\\]+\.[A-Za-z0-9]{1,6})/i);
      if (first) { name = first[1]; content = content.replace(/^.*\n/, ''); }
      const ext = LANG_EXT[(mm[1] || '').toLowerCase()] || (mm[1] || 'txt');
      files.push({ name: name || `${n === 1 ? (ext === 'py' ? 'main' : ext === 'cs' ? 'Program' : 'main') : 'file' + n}.${ext}`, lang: mm[1], content });
      n++;
    }
  }
  files.forEach(f => { f.content = stripBanners(f.content, f.name); });
  return { files, notes, deletes };
}
function mergeFiles(old, fresh, deletes = []) {
  // доработка возвращает только изменённые файлы: остальные остаются как были
  const out = (old || []).filter(f => !deletes.includes(f.name)).map(f => ({ ...f }));
  for (const f of fresh) { const i = out.findIndex(o => o.name === f.name); if (i >= 0) out[i] = f; else out.push(f); }
  return out;
}
async function filesOrRepair(raw, parsed) {
  // метки «=== FILE» не нашлись: модель раскладывает свой же ответ по JSON-схеме, код не меняется
  if (parsed.files.length || !raw.trim()) return parsed;
  try { const r = await api.post('/api/repair/files', { raw }); if (r.files.length) return { files: r.files.map(f => ({ ...f, content: stripBanners(f.content, f.name) })), notes: r.notes || parsed.notes, deletes: r.delete || [] }; } catch (e) { /* не вышло: как было */ }
  return parsed;
}
function codeAnswer(raw, oldFiles, merge = true) {
  const r = parseFiles(raw);
  if (merge && oldFiles && oldFiles.length && (r.files.length || r.deletes.length)) r.files = mergeFiles(oldFiles, r.files, r.deletes);
  return r;
}
function CC() {
  return S.ctx === 'project'
    ? { o: S.P, save: scheduleSave, saveNow, steps: updateSteps, url: '/api/stream/project_code', body: r => ({ project_id: S.P.id, request: r }),
        empty: 'Нажми «Написать программу»: Claude напишет приложение по теме, плану и пожеланиям и разложит его по файлам.', go: 'Написать программу' }
    : { o: S.L, save: labSave, saveNow: labSaveNow, steps: labSteps, url: '/api/stream/lab_code', body: r => ({ lab_id: S.L.id, request: r }),
        empty: 'Приложение разложит решение по файлам. Их можно править прямо тут.', go: 'Написать код' };
}
function tabCode() {
  const P = S.P;
  if (!P.files) P.files = [];
  if (S.curFile === undefined || S.curFile >= P.files.length) S.curFile = 0;
  codeTab();
  const root = $('#tab');
  const hint = document.createElement('div');
  hint.className = 'note'; hint.style.marginBottom = '14px';
  hint.innerHTML = `Код программы попадёт в практическую часть: Claude будет описывать именно эти файлы, классы и функции. Полный листинг сам вставится в приложение с «листингом» в названии. Лучше сначала написать программу, а потом текст.`;
  root.prepend(hint);
}
function codeTab() {
  const C = CC(), L = C.o, root = $('#tab');
  root.innerHTML = `<div class="ws" style="grid-template-columns:290px 1fr">
    <div>
      <div class="card" style="padding:16px">
        <div class="row" style="margin-bottom:10px"><b>Файлы решения</b><span class="spacer"></span><button class="btn sm ghost" id="f-hist" title="История версий кода">${ic('history', 15)}</button><button class="btn sm ghost" id="f-add" title="Добавить файл">${ic('plus', 15)}</button></div>
        <div id="flist"></div>
        <div id="gen-box" style="margin-top:12px"></div>
      </div>
      <div class="card" style="padding:16px;margin-top:14px"><b>Как запустить</b><div class="small" id="notes" style="white-space:pre-wrap;margin-top:8px;color:var(--muted)"></div></div>
      <div id="run-box"></div>
      <div id="dev-box"></div>
    </div>
    <div class="card editor" id="feditor" style="min-height:calc(calc(var(--vh)*100) - 220px)"></div></div>`;
  renderFiles(); renderFileEditor(); renderGenBox(); renderRunBox(); renderDevBox();
  $('#f-hist').onclick = () => historyModal(S.ctx === 'project' ? 'project' : 'lab', L.id, 'files', 'Код', L.files, async v => { L.files = v; S.curFile = 0; await C.saveNow(); renderFiles(); renderFileEditor(); C.steps(); });
  $('#f-add').onclick = () => { L.files.push({ name: 'new_file.txt', lang: '', content: '' }); S.curFile = L.files.length - 1; C.save(); renderFiles(); renderFileEditor(); C.steps(); };
  if (S.autoCode) { S.autoCode = false; genCode(''); }
}
const isOffice = L => /^(excel|word)$/i.test(((L && L.language) || '').trim());
function renderGenBox() {
  const el = $('#gen-box'); if (!el) return;
  if (S.ctx === 'lab' && isOffice(S.L)) return officeBox(el);
  el.innerHTML = S.busy === 'code'
    ? `<button class="btn stop" style="width:100%" id="g-stop">${ic('stop')}Остановить</button>`
    : `<button class="btn primary" style="width:100%" id="g-go" ${S.busy ? 'disabled' : ''}>${ic('sparkles')}${CC().o.files.length ? 'Написать заново' : CC().go}</button>`;
  const go = $('#g-go'), stp = $('#g-stop');
  if (go) go.onclick = async () => {
    if (CC().o.files.length && !(await confirmBox('Написать заново?', 'Текущие файлы будут заменены новым кодом.', 'Написать заново'))) return;
    genCode('');
  };
  if (stp) stp.onclick = () => S.abort && S.abort.abort();
}
function officeBox(el) {
  const L = S.L, word = /word/i.test(L.language), has = L.files.some(f => /\.(xlsx|docx)\.json$/i.test(f.name));
  el.innerHTML = `<button class="btn primary" style="width:100%" id="of-go">${ic('sparkles')}${has ? 'Сделать заново' : word ? 'Создать документ Word' : 'Создать книгу Excel'}</button>
    <div class="small muted" style="margin-top:6px">${word ? 'Настоящий .docx с оформлением из задания.' : 'Настоящий .xlsx: формулы считает сам Excel, диаграммы строятся по ячейкам.'} Файл появится в папке «Код» при сохранении лабы.</div>
    <input class="in" id="of-wish" style="margin-top:6px" placeholder="Уточнение (необязательно)"><div id="of-out"></div>`;
  $('#of-go').onclick = async () => {
    const b = $('#of-go'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Делаю...';
    try {
      await labSaveNow();
      const r = await api.post(`/api/labs/${L.id}/office`, { request: $('#of-wish').value });
      L.files = r.files; if (S.Lsnap) S.Lsnap.files = snapOf(r.files); if (r.notes) L.notes = r.notes;
      renderFiles(); renderFileEditor(); labSteps();
      $('#of-out').innerHTML = `${r.shots.map(x => `<img src="/api/shots/${esc(x.file)}" style="width:100%;margin-top:8px;border:1px solid var(--line);border-radius:6px;background:#fff"><div class="small muted">${esc(x.caption)}</div>`).join('')}
        <div class="grid" style="gap:6px;margin-top:8px"><button class="btn sm" id="of-open">${ic('open', 14)}Открыть в ${r.kind === 'xlsx' ? 'Excel' : 'Word'}</button>
        ${r.shots.length && L.options.report ? `<button class="btn sm" id="of-shot">${ic('download', 14)}Картинки листа в отчёт</button>` : ''}</div>`;
      $('#of-open').onclick = () => api.post('/api/open', { path: r.preview_path }).catch(e => toast(esc(e.message), 'err'));
      const sh = $('#of-shot'); if (sh) sh.onclick = async () => { L.shots = (L.shots || []).concat(r.shots); await labSaveNow(); sh.disabled = true; sh.textContent = 'Добавлено в отчёт'; };
    } catch (er) { toast(esc(er.message), 'err', 7000); }
    b.disabled = false; b.innerHTML = ic('refresh') + 'Сделать заново';
  };
}
function renderFiles() {
  const L = CC().o, el = $('#flist'); if (!el) return;
  $('#notes').textContent = L.notes || 'Появится после генерации кода.';
  if (!L.files.length) { el.innerHTML = `<div class="small muted">Пока пусто. Нажми «${CC().go}».</div>`; return; }
  el.innerHTML = L.files.map((f, i) => `<div class="ti ${i === S.curFile ? 'on' : ''}" data-fi="${i}">${ic('code', 15)}<span style="word-break:break-all">${esc(f.name)}</span><span class="w">${f.content.split('\n').length}</span></div>`).join('');
  el.onclick = e => { const t = e.target.closest('[data-fi]'); if (t) { S.curFile = +t.dataset.fi; renderFiles(); renderFileEditor(); } };
}
function renderFileEditor() {
  const C = CC(), L = C.o, el = $('#feditor'); if (!el) return;
  const f = L.files[S.curFile];
  el.innerHTML = `
    ${f ? `<div class="row"><input class="in mono" id="fname" value="${esc(f.name)}" style="max-width:360px">
      <span class="spacer"></span><button class="btn sm" id="fcopy">${ic('copy', 15)}Копировать</button>
      <button class="btn sm ghost danger" id="fdel" ${S.busy ? 'disabled' : ''}>${ic('trash', 15)}</button></div>
    <textarea class="ta body mono" id="fbody" spellcheck="false" style="font-family:'Cascadia Code',Consolas,monospace;font-size:13.5px;line-height:1.55;white-space:pre;tab-size:4">${esc(f.content)}</textarea>`
    : `<div class="empty" style="flex:1"><div class="big-ico">${ic('code')}</div><h2>Здесь появится код</h2><p class="sub">${C.empty}</p></div>`}
    <div class="row"><input class="in" id="rev" placeholder="Что доработать? Например: добавь меню выбора действий и проверку ввода" ${!L.files.length ? 'disabled' : ''}>
      <button class="btn" id="rev-go" ${!L.files.length || S.busy ? 'disabled' : ''}>${ic('wand')}Доработать</button></div>`;
  if (!f) return;
  const body = $('#fbody');
  body.oninput = () => { f.content = body.value; C.save(); };
  body.onkeydown = e => {
    if (e.key === 'Tab') { e.preventDefault(); const st = body.selectionStart; body.setRangeText('    ', st, body.selectionEnd, 'end'); f.content = body.value; C.save(); }
  };
  $('#fname').oninput = e => { f.name = e.target.value; C.save(); const it = $(`#flist [data-fi="${S.curFile}"] span`); if (it) it.textContent = f.name; };
  $('#fcopy').onclick = () => navigator.clipboard.writeText(f.content).then(() => toast('Скопировано', 'ok', 1500));
  $('#fdel').onclick = async () => {
    if (await confirmBox('Удалить файл?', f.name, 'Удалить', true)) { L.files.splice(S.curFile, 1); S.curFile = Math.max(0, S.curFile - 1); await C.saveNow(); renderFiles(); renderFileEditor(); C.steps(); }
  };
  $('#rev-go').onclick = () => { const r = $('#rev').value.trim(); if (!r) { toast('Напиши, что доработать', 'warn'); return; } genCode(r); };
}
async function genCode(request) {
  const C = CC(), L = C.o;
  if (S.busy) return;
  await C.saveNow();
  S.busy = 'code'; S.abort = new AbortController();
  renderGenBox();
  const old = { files: L.files, notes: L.notes };
  const revise = !!request && (old.files || []).length > 0;
  snap(S.ctx === 'project' ? 'project' : 'lab', L.id, 'files', L.files, request ? 'до доработки' : 'до перегенерации');
  try {
    S.lastWarn = null;
    const raw = await streamPost(C.url, C.body(request), t => {
      const r = codeAnswer(t, old.files, revise);
      if (!r.files.length) return;
      L.files = r.files; L.notes = r.notes || old.notes;
      const cur = revise ? Math.max(0, L.files.findIndex(f => f.name === (parseFiles(t).files.slice(-1)[0] || {}).name)) : L.files.length - 1;
      if (S.curFile !== cur) { S.curFile = cur; renderFiles(); renderFileEditor(); }
      else {
        const b = $('#fbody');
        if (b && L.files[S.curFile]) { b.value = L.files[S.curFile].content; b.scrollTop = b.scrollHeight; }
        const it = $(`#flist [data-fi="${S.curFile}"] .w`); if (it && L.files[S.curFile]) it.textContent = L.files[S.curFile].content.split('\n').length;
      }
    }, S.abort.signal);
    let { files, notes } = codeAnswer(raw, old.files, revise);
    if (!files.length) { const fx = await filesOrRepair(raw, { files: [], notes: '' }); if (fx.files.length) ({ files, notes } = revise ? { files: mergeFiles(old.files, fx.files), notes: fx.notes } : fx); }
    if (!files.length) throw new Error('Модель ответила без кода. Уточни задание или пожелания и попробуй ещё раз.');
    if (S.lastWarn) {
      // ответ обрезан: последний файл, скорее всего, оборван. Полные файлы берём, оборванный оставляем старым
      const fresh = parseFiles(raw).files, cut = fresh[fresh.length - 1];
      if (revise && cut) files = mergeFiles(old.files, fresh.slice(0, -1));
      toast(revise ? `Ответ обрезан: файл ${esc(cut ? cut.name : '')} оставлен прежним, остальные изменения применены. Попроси доработать его отдельно.` : 'Ответ обрезан: последний файл может быть неполным. Попроси дописать его.', 'warn', 9000);
    }
    L.files = files; L.notes = notes || old.notes; L.code_raw = raw; S.curFile = Math.min(S.curFile || 0, files.length - 1);
    await C.saveNow();
    S.autoRunAfter = !request && S.ctx !== 'project';  // сначала код, потом текст: запуск и реальный вывод до отчёта
    toast(request ? 'Код доработан' : (S.ctx === 'project' ? 'Программа готова. Теперь можно писать текст работы.' : 'Код готов. Проверь его и переходи к отчёту.'), 'ok', 4000);
    notifyDone(request ? 'Код доработан' : 'Код готов', S.ctx === 'project' ? 'Программа для работы написана' : 'Код лабораторной написан');
  } catch (e) {
    L.files = old.files; L.notes = old.notes;  // остановили или ошибка: прежний код не затирается обрубком
    if (e.name !== 'AbortError') toast(esc(e.message), 'err', 8000);
    else toast('Остановлено. Код остался прежним.', '', 3500);
  } finally {
    S.busy = null; S.abort = null;
    if ($('#feditor')) { renderFiles(); renderFileEditor(); renderGenBox(); }
    C.steps(); refreshFoot();
    if (S.autoRunAfter && $('#run-fix')) { S.autoRunAfter = false; setTimeout(() => runLab(true), 400); }  // при ошибке сборки до трёх исправлений
    S.autoRunAfter = false;
  }
}

// --- отчёт и сохранение
function labReport() {
  const L = S.L, root = $('#tab'), T = L.title_page, needReport = L.options.report;
  root.innerHTML = `<div class="grid" style="grid-template-columns:${needReport ? '1fr 1.5fr' : '1fr'};align-items:start">
    <div>
      ${needReport ? `<div class="card"><div class="card-h"><div><h2>Титульный лист</h2><p>Изменения здесь касаются только этой лабы.</p></div></div>
        <div class="grid g2" style="gap:12px">
          <label class="f" style="grid-column:1/-1"><span>Учебное заведение</span><textarea class="ta" rows="2" style="min-height:60px" data-bind="title_page.university">${esc(T.university)}</textarea></label>
          <label class="f"><span>Факультет</span><input class="in" data-bind="title_page.faculty" value="${esc(T.faculty || '')}"></label>
          <label class="f"><span>Кафедра</span><input class="in" data-bind="title_page.department" value="${esc(T.department)}"></label>
          <label class="f"><span>Студент</span><input class="in" data-bind="title_page.student" value="${esc(T.student)}"></label>
          <label class="f"><span>Группа</span><input class="in" data-bind="title_page.group" value="${esc(T.group)}"></label>
          <label class="f"><span>Проверил</span><input class="in" data-bind="title_page.supervisor" value="${esc(T.supervisor)}" placeholder="доцент Иванов И.И."></label>
          <label class="f"><span>Город и год</span><div class="row" style="gap:8px"><input class="in" data-bind="title_page.city" value="${esc(T.city)}"><input class="in" style="width:90px" data-bind="title_page.year" value="${esc(T.year)}" placeholder="${new Date().getFullYear()}"></div></label>
          <label class="f"><span>Подпись</span><select class="in" data-bind="title_page.gender"><option value="" ${T.gender !== 'f' ? 'selected' : ''}>Выполнил</option><option value="f" ${T.gender === 'f' ? 'selected' : ''}>Выполнила</option></select></label>
        </div>${titleTools('lab')}
        <div class="grid" style="gap:10px;margin-top:16px">
          <label class="switch"><input type="checkbox" data-bind="export.title" ${L.export.title ? 'checked' : ''}><i></i>Титульный лист</label>
          <label class="switch"><input type="checkbox" data-bind="options.listing" ${L.options.listing ? 'checked' : ''}><i></i>Листинг кода в отчёте</label>
          <label class="switch"><input type="checkbox" data-bind="export.fix" ${L.export.fix ? 'checked' : ''}><i></i>Убрать длинные тире</label></div></div>` : ''}
      <div class="card">
        <h2>Сохранить в папку</h2>
        <p class="small muted" style="margin:4px 0 14px">В «Готовые работы» ляжет папка с кодом${needReport ? ' и отчётом в Word' : ''}.</p>
        <button class="btn primary big" id="lab-save" style="width:100%">${ic('download')}Сохранить ${needReport ? 'код и отчёт' : 'файлы кода'}</button>
        <div id="lab-res" style="margin-top:14px">${S.labExport ? labRes(S.labExport) : ''}</div>
      </div>
      ${zipCard('lab')}
    </div>
    ${!needReport && L.options.explain ? explainCard() : ''}
    ${needReport ? `<div><div class="card editor">
      <div class="ed-h"><div style="flex:1"><h2>Отчёт</h2><div class="small muted">Разделы начинаются с «## ». Листинг кода вставится в Word сам.</div></div>
        <div class="tools" id="rep-tools"></div></div>
      <input class="in" id="rep-w" placeholder="Пожелания к отчёту: например, выводы подробнее, ход работы короче">
      ${(L.shots || []).length ? `<div class="row wrap" style="gap:8px">${L.shots.map((s, i) => `<div style="position:relative"><img src="/api/shots/${esc(s.file)}" style="height:70px;border-radius:8px;border:1px solid var(--line)"><button class="btn sm ghost danger" data-shrm="${i}" style="position:absolute;top:-6px;right:-6px;padding:2px 5px;background:var(--panel)">${ic('x', 12)}</button></div>`).join('')}
        <span class="small muted">скриншоты запуска встанут в Word на места «[Рисунок N...]» или в «Результаты»</span></div>` : ''}
      <textarea class="ta body" id="rep" placeholder="## Цель работы&#10;...&#10;## Ход работы&#10;...&#10;## Вывод">${esc(L.report)}</textarea>
      <div class="row"><span class="badge" id="rep-stat"></span><span class="spacer"></span><button class="btn sm" id="rep-hist">${ic('history', 15)}История</button><button class="btn sm" id="rep-copy">${ic('copy', 15)}Копировать</button></div>
    </div>${L.options.explain ? explainCard() : ''}</div>` : ''}</div>`;
  bindExplain();
  bindFields(root, L, k => { labSave(); if (k.startsWith('title_page')) syncProfile(k.replace('title_page', 'title'), L.title_page); });
  const rep = $('#rep');
  const stat = () => { if ($('#rep-stat')) $('#rep-stat').textContent = `${fmt(words(rep.value))} слов`; };
  if (rep) {
    stat();
    rep.oninput = () => { L.report = rep.value; labSave(); stat(); };
    $('#rep-copy').onclick = () => navigator.clipboard.writeText(rep.value).then(() => toast('Скопировано', 'ok', 1500));
    $('#rep-hist').onclick = () => historyModal('lab', L.id, 'report', 'Отчёт', L.report, async v => { L.report = v; rep.value = v; await labSaveNow(); stat(); });
    renderRepTools();
  }
  $('#lab-save').onclick = async () => {
    const b = $('#lab-save'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Сохраняю...';
    try { await labSaveNow(); S.labExport = await api.post(`/api/labs/${L.id}/export`); $('#lab-res').innerHTML = labRes(S.labExport); labSteps(); }
    catch (e) { toast(esc(e.message), 'err'); }
    finally { b.disabled = false; b.innerHTML = ic('download') + 'Сохранить ' + (needReport ? 'код и отчёт' : 'файлы кода'); }
  };
  root.addEventListener('click', openHandler);
  root.insertAdjacentHTML('beforeend', `${needReport ? figuresCard('lab') : ''}<div class="grid g2 pair" style="margin-top:18px">${remarksCard('lab')}${trainerCard('lab')}</div>`);
  bindZip('lab'); bindRemarks('lab'); bindTrainer('lab'); if (needReport) bindFigures('lab');
  root.addEventListener('click', async e => { const b = e.target.closest('[data-shrm]'); if (!b) return; L.shots.splice(+b.dataset.shrm, 1); await labSaveNow(); labReport(); });
}
function renderRepTools() {
  const el = $('#rep-tools'); if (!el) return;
  const L = S.L;
  el.innerHTML = S.busy === 'report' ? `<button class="btn stop" id="rep-stop">${ic('stop')}Остановить</button>`
    : `<button class="btn primary" id="rep-go" ${S.busy ? 'disabled' : ''}>${ic(L.report.trim() ? 'refresh' : 'sparkles')}${L.report.trim() ? 'Написать заново' : 'Написать отчёт'}</button>
       <button class="btn" id="rep-style" ${!L.report.trim() || S.busy ? 'disabled' : ''}>${ic('wand')}Стилизовать</button>`;
  const go = $('#rep-go'), st = $('#rep-stop'), sty = $('#rep-style');
  if (st) st.onclick = () => S.abort && S.abort.abort();
  if (go) go.onclick = async () => {
    if (!L.files.length && !(await confirmBox('Кода ещё нет', 'Отчёт будет без описания программы. Продолжить?', 'Продолжить'))) return;
    if (L.report.trim() && !(await confirmBox('Написать отчёт заново?', 'Текущий текст отчёта будет заменён.', 'Написать заново'))) return;
    labStream('/api/stream/lab_report', { lab_id: L.id, wishes: $('#rep-w').value }, 'Отчёт готов. Сохрани его в Word.');
  };
  if (sty) sty.onclick = () => labStream('/api/stream/rewrite', { text: L.report, wishes: ($('#rep-w').value || '') + ' Сохрани строки, начинающиеся с «## », без изменений.', style_wishes: L.style_wishes }, 'Отчёт переписан');
}
async function labStream(url, body, okMsg) {
  const L = S.L, rep = $('#rep');
  if (S.busy) return;
  await labSaveNow();
  S.busy = 'report'; S.abort = new AbortController(); renderRepTools();
  const old = L.report;
  snap('lab', L.id, 'report', old, 'до перезаписи');
  try {
    L.report = await cleanText((await streamPost(url, body, t => { if (rep) { rep.value = t; rep.scrollTop = rep.scrollHeight; } }, S.abort.signal)).trim());
    await labSaveNow(); toast(okMsg, 'ok', 3000); notifyDone('Лабораторная', okMsg);
  } catch (e) {
    if (e.name !== 'AbortError') { toast(esc(e.message), 'err', 8000); L.report = old; } else await labSaveNow();
  } finally {
    S.busy = null; S.abort = null;
    if ($('#rep')) { $('#rep').value = L.report; $('#rep-stat').textContent = `${fmt(words(L.report))} слов`; renderRepTools(); }
    refreshFoot();
  }
}
function labRes(r) {
  return warnBox(r) + `<div class="export-res"><div class="ico">${ic('folder', 22)}</div>
    <div style="flex:1;min-width:0"><b style="word-break:break-all">${esc(r.rel)}</b><div class="small muted">${r.files.length} ${plural(r.files.length, 'файл', 'файла', 'файлов')} в «Готовых работах»</div></div></div>
    <div class="row wrap" style="margin-top:10px">
      <button class="btn sm primary" data-openpath="${esc(r.folder)}">${ic('folder', 15)}Открыть папку</button>
      ${r.report ? `<button class="btn sm" data-openpath="${esc(r.report)}">${ic('open', 15)}Открыть отчёт</button>
      <a class="btn sm" href="/api/download?name=${encodeURIComponent(r.rel + '/' + r.report_name)}" download>${ic('download', 15)}Скачать отчёт</a>
      <button class="btn sm" data-pdf="${esc(r.rel + '/' + r.report_name)}">${ic('file', 15)}PDF</button>` : ''}</div><div data-pdf-res></div>`;
}


// ---------- LAB-01, LAB-02: принятая преподавателем работа как образец ----------
function drawLabSample(L) {
  const box = $('#lab-sample'); if (!box) return;
  const S2 = L.sample, F = (S2 || {}).format || {};
  const num = (k, label, step = 0.5) => `<label class="f"><span>${label}</span><input class="in" type="number" step="${step}" data-smf="${k}" value="${esc(F[k] ?? '')}"></label>`;
  box.innerHTML = `<div class="card-h"><div><h2>📎 Образец принятой работы</h2><p>Принятый отчёт (.docx): возьму оформление, разделы и титульник, текст напишу свой.</p></div>
      ${S2 ? `<button class="btn sm ghost danger" data-smp="del">${ic('trash', 14)}Убрать</button>` : ''}</div>
    ${S2 ? `<div class="small muted" style="margin-bottom:10px">Файл: <b>${esc(S2.name)}</b>${(S2.notes || []).map(n => ' · ' + esc(n)).join('')}</div>
      <label class="switch"><input type="checkbox" data-smu="use_format" ${S2.use_format ? 'checked' : ''}><i></i>Оформление как в образце</label>
      <div class="grid g4" style="gap:10px;margin:10px 0 14px">
        <label class="f"><span>Шрифт</span><input class="in" data-smf="font" value="${esc(F.font || '')}"></label>${num('size', 'Кегль')}${num('spacing', 'Интервал', 0.05)}${num('indent', 'Отступ, см', 0.05)}
        ${num('left', 'Поле слева, мм', 1)}${num('right', 'Справа, мм', 1)}${num('top', 'Сверху, мм', 1)}${num('bottom', 'Снизу, мм', 1)}</div>
      <label class="switch"><input type="checkbox" data-smu="use_structure" ${S2.use_structure ? 'checked' : ''} ${(S2.structure || []).length ? '' : 'disabled'}><i></i>Разделы отчёта как в образце</label>
      <div class="small muted" style="margin:4px 0 12px 46px">${(S2.structure || []).length ? S2.structure.map(esc).join(' · ') : 'заголовков разделов в образце не нашлось'}</div>
      <label class="switch"><input type="checkbox" data-smu="use_title" ${S2.use_title ? 'checked' : ''} ${S2.has_title ? '' : 'disabled'}><i></i>Титульный лист из образца</label>
      <div class="small muted" style="margin:4px 0 0 46px">${S2.has_title ? 'Номер работы, тема, вариант и год подставятся новые. Строки титульника: ' + (S2.title_lines || []).slice(0, 8).map(esc).join(' / ') : 'титульник в образце не найден: будет стандартный'}</div>
      <div class="row" style="gap:8px;margin-top:14px"><button class="btn sm" data-smp="pick">${ic('upload', 14)}Заменить образец</button>
        ${L.discipline ? `<button class="btn sm ghost" data-smp="share">Использовать для всех лаб «${esc(L.discipline)}»</button>` : ''}</div>`
    : `<div class="drop" data-smp="pick">${ic('upload', 22)}<div style="margin-top:6px"><b>Выбери принятую работу</b> (.docx)</div><div class="small muted">Без образца используется оформление из «Настроек» и стандартный титульник</div></div>`}
    <input type="file" id="smp-file" accept=".docx" hidden>`;
  box.onclick = async e => {
    const a = e.target.closest('[data-smp]'); if (!a) return;
    if (a.dataset.smp === 'pick') $('#smp-file', box).click();
    if (a.dataset.smp === 'del' && await confirmBox('Убрать образец?', 'Отчёт будет оформлен по «Настройкам» со стандартным титульником.', 'Убрать', true)) {
      await api.del(`/api/labs/${L.id}/sample`); delete L.sample; S.Lsnap = snapOf(L); drawLabSample(L); }
    if (a.dataset.smp === 'share') { await labSaveNow(); const r = await api.post(`/api/labs/${L.id}/sample/share`, {}); toast(`Образец применён к лабам: ${r.labs}`, 'ok', 3000); }
  };
  box.onchange = async e => {
    if (e.target.id === 'smp-file' && e.target.files[0]) {
      try { L.sample = await api.upload(`/api/labs/${L.id}/sample`, e.target.files[0]); S.Lsnap = snapOf(L); drawLabSample(L);
        toast('Образец разобран: проверь параметры', 'ok', 3000); } catch (er) { toast(er.message, 'err', 7000); }
      return;
    }
    const u = e.target.dataset.smu; if (u) { L.sample[u] = e.target.checked; labSave(); }
  };
  box.oninput = e => {
    const k = e.target.dataset.smf; if (!k) return;
    L.sample.format = L.sample.format || {};
    L.sample.format[k] = k === 'font' ? e.target.value : (e.target.value === '' ? undefined : +e.target.value);
    labSave();
  };
}