'use strict';
// Учебный писатель: 23-toolkit. «Учебные инструменты» 2.3.3: каталог модулей и их страницы.
const TK_CATS = { research: 'Исследования', knowledge: 'Материалы', study: 'Учёба', visual: 'Схемы и графики', lab: 'Лаборатория', workspace: 'Рабочее место' };
const TK_ST = { available: ['работает', 'ok'], disabled: ['выключен', ''], missing_dependency: ['не установлен', 'warn'], configuration_required: ['нужна настройка', 'warn'],
  unavailable: ['не отвечает', 'err'], blocked_by_compliance: ['заблокирован лицензией', 'err'] };
const TK_NET = { none: 'работает без интернета', optional: 'сеть по желанию', required: 'нужен интернет' };
const TK_KIND = { builtin: 'встроенный', local: 'программа на компьютере', service: 'внешний сервер', api: 'внешний API' };
const TK_ICON = { research: 'search', library: 'library', study: 'bulb', exam: 'grad', mermaid: 'layers', charts: 'activity', bib: 'book', workspace: 'folder', jupyter: 'terminal', pandoc: 'file', grobid: 'globe' };

async function renderToolkit(sub) {
  S.P = null; S.L = null; S.D = null;
  const pages = { research: tkResearch, library: tkLibrary, study: tkStudy, exam: tkExam, diagram: tkDiagram, charts: tkCharts, subjects: tkSubjects };
  if (pages[sub]) return pages[sub]();
  main().innerHTML = '<div class="page"><span class="spin"></span></div>';
  const d = await api.get('/api/toolkit');
  S.tk = d;
  const f = S.tkf || (S.tkf = { q: '', cat: '' });
  main().innerHTML = `<div class="page tk-page">
    <div class="page-head"><div><h1>Учебные инструменты</h1><div class="sub" style="margin:0">Исследования, материалы, повторение к экзамену, схемы и графики. Каждый модуль можно выключить.</div></div></div>
    <div class="tk-bar"><div class="set-search" style="margin:0;max-width:none">${ic('search', 16)}<input class="in" id="tk-q" placeholder="Найти инструмент" value="${esc(f.q)}"></div>
      <div class="seg tk-cats"><label><input type="radio" name="tkc" value="" ${!f.cat ? 'checked' : ''}>Все</label>${Object.entries(TK_CATS).map(([k, n]) => `<label><input type="radio" name="tkc" value="${k}" ${f.cat === k ? 'checked' : ''}>${n}</label>`).join('')}</div></div>
    <div class="tk-grid" id="tk-grid"></div>
    <details class="card tk-oss" style="margin-top:18px"><summary><b>Проверенные open-source проекты</b> <span class="small muted">лицензии по файлам LICENSE на конкретных коммитах</span></summary>
      <table class="tbl" style="margin-top:10px"><tr><th>Проект</th><th>Лицензия</th><th>Как используется</th><th>Решение</th></tr>
      ${d.candidates.map(c => `<tr><td><a href="${esc(c.repository_url)}" target="_blank">${esc(c.component_name)}</a><div class="muted mono" style="font-size:11px">${esc((c.version_or_commit || '').slice(0, 10))} · ${esc(c.checked_at)}</div></td>
        <td>${esc(c.license_expression)}${c.evidence_url && c.evidence_url.startsWith('https') ? ` <a href="${esc(c.evidence_url)}" target="_blank" class="small">файл</a>` : ''}</td><td class="small">${esc(c.integration)}</td>
        <td><span class="badge ${c.compatibility_status === 'GO' ? 'ok' : c.compatibility_status === 'CONDITIONAL' ? 'accent' : 'warn'}">${esc(c.compatibility_status)}</span><div class="small muted">${esc(c.notes)}</div></td></tr>`).join('')}</table>
      <div class="small muted" style="margin-top:8px">Компоненты под AGPL и GPL в приложение не встроены. С Zotero и Anki работаем через открытые форматы (RIS, BibTeX, текст для импорта), их код не используется. Автоматическая проверка лицензий это подсказка, а не юридическое заключение.</div></details></div>`;
  const draw = () => {
    const q = normq(f.q);
    const list = d.tools.filter(t => (!f.cat || t.category === f.cat) && (!q || normq(`${t.name} ${t.description} ${TK_CATS[t.category]}`).includes(q)));
    $('#tk-grid').innerHTML = list.map(tkCard).join('') || '<div class="empty-line">Ничего не нашлось.</div>';
  };
  draw();
  $('#tk-q').oninput = e => { f.q = e.target.value; draw(); };
  $('.tk-cats').onchange = e => { f.cat = e.target.value; draw(); };
  $('#tk-grid').onclick = tkGridClick;
  $('#tk-grid').onchange = tkGridChange;
}

function tkCard(t) {
  const [stn, stc] = TK_ST[t.status] || [t.status, ''];
  const on = t.status !== 'disabled';
  const lic = t.license_detail;
  return `<div class="card tk-card ${t.status}" data-tid="${t.id}">
    <div class="row" style="gap:12px;align-items:flex-start"><span class="tk-ic">${ic(TK_ICON[t.id] || 'tool')}</span>
      <div style="flex:1;min-width:0"><h3 style="margin:0">${esc(t.name)}</h3><div class="small muted">${TK_CATS[t.category] || ''} · ${TK_KIND[t.kind] || ''}</div></div>
      <label class="switch" data-btip="${on ? 'Выключить модуль' : 'Включить модуль'}"><input type="checkbox" data-tk-on="${t.id}" ${on ? 'checked' : ''}><i></i></label></div>
    <p class="small" style="margin:10px 0 8px">${esc(t.description)}</p>
    <div class="tk-meta"><span class="badge ${stc}">${stn}</span><span class="badge">${TK_NET[t.network] || ''}</span>
      ${lic ? `<span class="badge ${lic.decision === 'GO' ? 'ok' : 'accent'}" data-btip="${esc(lic.name + ': ' + lic.license + '. ' + lic.notes)}">лицензия ${esc(lic.decision)}</span>` : ''}</div>
    <div class="small muted" style="margin-top:6px">В сеть уходит: ${esc(t.sends || 'ничего')}</div>
    ${t.status_note && t.status !== 'available' ? `<div class="small" style="margin-top:6px;color:var(--warn)">${esc(t.status_note)}</div>` : ''}
    ${t.install && t.status === 'missing_dependency' || t.install && t.status === 'configuration_required' ? `<div class="note" style="margin-top:8px;font-size:12.5px">${esc(t.install)}</div>` : ''}
    ${(t.settings || []).map(([k, n]) => `<label class="f" style="margin-top:8px"><span>${esc(n)}</span><div class="row"><input class="in" data-tk-set="${k}" value="${esc((S.tk.settings || {})[k] || '')}" placeholder="${k === 'grobid_url' ? 'http://localhost:8070' : 'C:\\\\Program Files\\\\Pandoc\\\\pandoc.exe'}"><button class="btn sm" data-tk-save="${k}">Сохранить</button></div></label>`).join('')}
    ${t.id === 'jupyter' ? `<div class="row wrap" style="margin-top:10px;gap:6px"><select class="in" id="tk-lab" style="flex:1;min-width:160px"></select><button class="btn sm" data-tk-ipynb>${ic('download', 14)}Тетрадь .ipynb</button>${t.status === 'available' ? `<button class="btn sm" data-tk-jlab>${ic('terminal', 14)}Открыть в JupyterLab</button>` : ''}</div>` : ''}
    <div class="row" style="margin-top:12px;gap:6px">${t.open && t.status === 'available' ? `<a class="btn sm primary" href="${t.open}">${ic('arrow', 14)}Открыть</a>` : ''}
      ${t.kind !== 'builtin' ? `<button class="btn sm ghost" data-tk-check="${t.id}">Проверить</button>` : ''}</div></div>`;
}

async function tkGridClick(e) {
  const chk = e.target.closest('[data-tk-check]');
  if (chk) { chk.innerHTML = '<span class="spin dark"></span>'; const r = await api.post(`/api/toolkit/${chk.dataset.tkCheck}/check`).catch(er => ({ status: 'unavailable', status_note: er.message }));
    toast(`${(TK_ST[r.status] || [r.status])[0]}${r.status_note ? ': ' + r.status_note : ''}`, r.status === 'available' ? 'ok' : 'warn', 4000); return renderToolkit(''); }
  const sv = e.target.closest('[data-tk-save]');
  if (sv) { const k = sv.dataset.tkSave, v = $(`[data-tk-set="${k}"]`).value;
    try { await api.put('/api/toolkit', { [k]: v }); toast('Сохранено', 'ok', 1500); renderToolkit(''); } catch (er) { toast(esc(er.message), 'err'); } return; }
  if (e.target.closest('[data-tk-ipynb]') || e.target.closest('[data-tk-jlab]')) {
    const lid = ($('#tk-lab') || {}).value; if (!lid) return toast('Выбери лабу на Python', 'warn');
    try {
      if (e.target.closest('[data-tk-jlab]')) {
        if (!(S.tk.settings || {}).jupyter_consent) {
          if (!await confirmBox('Запустить JupyterLab?', 'Приложение откроет установленный у тебя JupyterLab с тетрадью этой лабы. Это отдельная программа, она работает на твоём компьютере.', 'Запускать')) return;
          await api.put('/api/toolkit', { jupyter_consent: true }); S.tk.settings.jupyter_consent = true;
        }
        const r = await api.post(`/api/labs/${lid}/jupyter`); toast(`JupyterLab открывается: ${r.name}`, 'ok', 4000);
      } else { const r = await api.post(`/api/labs/${lid}/ipynb`); toast(`Тетрадь сохранена: Готовые работы/Jupyter/${r.name}`, 'ok', 5000); api.post('/api/open', { path: r.path }).catch(() => {}); }
    } catch (er) { toast(esc(er.message), 'err', 6000); }
  }
}
async function tkGridChange(e) {
  const t = e.target.closest('[data-tk-on]'); if (!t) return;
  await api.put('/api/toolkit', { toggle: { id: t.dataset.tkOn, on: t.checked } });
  toast(t.checked ? 'Модуль включён' : 'Модуль выключен', 'ok', 1500); renderToolkit('');
}
// список лаб для карточки Jupyter
document.addEventListener('focusin', async e => {
  if (e.target.id !== 'tk-lab' || e.target.options.length) return;
  const labs = await api.get('/api/labs');
  e.target.innerHTML = labs.filter(l => /python|py/i.test(l.language || '') || l.files).map(l => `<option value="${l.id}">${esc(l.name)}</option>`).join('');
});

const tkHead = (title, sub) => `<div class="page-head"><a class="btn sm ghost" href="#/toolkit">${ic('back', 14)}Инструменты</a></div><h1>${title}</h1><p class="sub">${sub}</p>`;

// ---------- поиск публикаций ----------
async function tkResearch() {
  const projects = await api.get('/api/projects');
  main().innerHTML = `<div class="page">${tkHead('Поиск публикаций', 'OpenAlex, КиберЛенинка и Semantic Scholar. Найденное можно добавить в список литературы работы по ГОСТ.')}
    <div class="card"><div class="row wrap" style="gap:8px"><input class="in" id="rs-q" placeholder="Например: нормализация реляционных баз данных" style="flex:2;min-width:260px">
      <input class="in" id="rs-since" placeholder="с года" style="width:110px"><button class="btn primary" id="rs-go">${ic('search')}Найти</button></div>
      <div class="row wrap" style="gap:14px;margin-top:10px">${[['openalex', 'OpenAlex', true], ['cyberleninka', 'КиберЛенинка', true], ['s2', 'Semantic Scholar', false]].map(([v, n, on]) => `<label class="pick"><input type="checkbox" data-rs-base="${v}" ${on ? 'checked' : ''}>${n}</label>`).join('')}
        <label class="pick"><input type="checkbox" id="rs-ru" checked>только на русском (OpenAlex)</label></div>
      <div class="small muted" style="margin-top:8px">В каталоги уходит только текст запроса. Найдены метаданные: перед ссылкой открой статью и проверь, что она про то же.</div></div>
    <div id="rs-out"></div>
    <div class="card" style="margin-top:16px"><div class="card-h"><div><h2>${ic('book')} Библиография работы</h2><p>Импорт из Zotero, Mendeley, eLibrary и экспорт обратно: RIS и BibTeX.</p></div></div>
      <div class="row wrap" style="gap:8px"><select class="in" id="rs-proj" style="flex:1;min-width:220px">${projects.map(p => `<option value="${p.id}">${esc(p.name || p.topic || 'без названия')}</option>`).join('')}</select>
        <button class="btn" id="rs-imp">${ic('upload', 15)}Импорт .ris / .bib</button><input type="file" id="rs-file" accept=".ris,.bib,.txt" hidden>
        <a class="btn" id="rs-ris">${ic('download', 15)}RIS</a><a class="btn" id="rs-bib">${ic('download', 15)}BibTeX</a></div></div></div>`;
  const proj = () => $('#rs-proj').value;
  const links = () => { $('#rs-ris').href = `/api/projects/${proj()}/bib?fmt=ris`; $('#rs-bib').href = `/api/projects/${proj()}/bib?fmt=bibtex`; };
  links(); $('#rs-proj').onchange = links;
  $('#rs-imp').onclick = () => $('#rs-file').click();
  $('#rs-file').onchange = async e => { const f = e.target.files[0]; e.target.value = ''; if (!f || !proj()) return;
    try { const r = await api.upload(`/api/projects/${proj()}/bib_import`, f); toast(`Найдено ${r.found}, добавлено ${r.added}, повторов ${r.skipped}`, 'ok', 5000); } catch (er) { toast(esc(er.message), 'err', 6000); } };
  const go = async () => {
    const q = $('#rs-q').value.trim(); if (q.length < 3) return;
    const bases = $$('[data-rs-base]').filter(x => x.checked).map(x => x.dataset.rsBase);
    if (bases.includes('s2') && !(S.tk && S.tk.settings && S.tk.settings.s2_consent)) {
      if (!await confirmBox('Искать в Semantic Scholar?', 'Текст запроса уйдёт на сервер Semantic Scholar (Allen Institute for AI). Тексты твоих работ туда не отправляются. Условия API требуют указывать источник данных.', 'Согласен')) return;
      S.tk = await api.put('/api/toolkit', { s2_consent: true });
    }
    const out = $('#rs-out'); out.innerHTML = '<div class="card" style="margin-top:16px"><span class="spin dark"></span> Ищу...</div>';
    try {
      const r = await api.get(`/api/research/search?q=${encodeURIComponent(q)}&bases=${bases.join(',')}&since=${encodeURIComponent($('#rs-since').value.trim())}&lang=${$('#rs-ru').checked ? 'ru' : 'any'}`);
      S.rs = r.items;
      out.innerHTML = `<div class="card" style="margin-top:16px"><div class="card-h"><div><h2>Найдено: ${r.items.length}</h2><p>${esc(r.note)}${r.errors.length ? ' Не ответили: ' + esc(r.errors.join(', ')) : ''}</p></div>
        <button class="btn primary" id="rs-add">${ic('plus', 15)}Добавить отмеченные в работу</button></div>
        ${r.items.map((w, i) => `<label class="rs-item"><input type="checkbox" data-rs="${i}"><div><b>${esc(w.title)}</b><div class="small muted">${esc((w.authors || []).slice(0, 3).join(', '))}${w.year ? ' · ' + w.year : ''}${w.journal ? ' · ' + esc(w.journal) : ''} · ${esc(w.base)}${w.doi ? ' · DOI ' + esc(w.doi) : ''}</div>
          ${w.annotation ? `<div class="small" style="margin-top:3px">${esc(w.annotation)}</div>` : ''}<div class="small mono muted" style="margin-top:3px">${esc(w.gost || '')}</div>${w.url ? `<a class="small" href="${esc(w.url)}" target="_blank">открыть</a>` : ''}</div></label>`).join('')}
        ${r.attribution ? `<div class="small muted" style="margin-top:8px">${esc(r.attribution)}</div>` : ''}</div>`;
      const add = $('#rs-add'); if (add) add.onclick = async () => {
        const items = $$('[data-rs]').filter(x => x.checked).map(x => S.rs[+x.dataset.rs]); if (!items.length) return toast('Отметь записи', 'warn');
        try { const a = await api.post('/api/research/add', { project_id: proj(), items }); toast(`Добавлено ${a.added}${a.skipped ? `, повторов ${a.skipped}` : ''}. Прошлая версия списка в «Истории»`, 'ok', 5000); } catch (er) { toast(esc(er.message), 'err', 6000); }
      };
    } catch (er) { out.innerHTML = `<div class="note warn" style="margin-top:16px">${esc(er.message)}</div>`; }
  };
  $('#rs-go').onclick = go; $('#rs-q').onkeydown = e => { if (e.key === 'Enter') go(); };
}

// ---------- библиотека материалов ----------
async function tkLibrary() {
  const d = await api.get('/api/library');
  main().innerHTML = `<div class="page">${tkHead('Библиотека материалов', 'Лекции, методички, статьи. Поиск по всем файлам с номером страницы и ответы по твоим материалам.')}
    <div class="grid g2"><div class="card"><div class="drop" id="lb-drop"><b>Перетащи файл</b> или нажми, чтобы выбрать<div class="small">PDF, DOCX, PPTX, TXT, MD · обработка на этом компьютере</div></div>
        <input type="file" id="lb-file" accept=".pdf,.docx,.pptx,.txt,.md,.odt,.rtf,.tex,.epub,.html" hidden multiple>
        <div class="row" style="gap:8px;margin-top:10px"><input class="in" id="lb-subj" list="lb-subjects" placeholder="Предмет"><input class="in" id="lb-tags" placeholder="Метки через запятую"></div>
        <datalist id="lb-subjects">${d.subjects.map(s => `<option value="${esc(s)}">`).join('')}</datalist></div>
      <div class="card"><h2>${ic('search')} Найти в материалах</h2><div class="row" style="gap:8px;margin-top:8px"><input class="in" id="lb-q" placeholder="Например: третья нормальная форма"><select class="in" id="lb-fs" style="width:auto"><option value="">Все предметы</option>${d.subjects.map(s => `<option>${esc(s)}</option>`).join('')}</select></div>
        <div class="row" style="gap:8px;margin-top:8px"><button class="btn" id="lb-find">${ic('search', 15)}Найти</button><button class="btn primary" id="lb-ask">${ic('sparkles', 15)}Спросить по материалам</button></div>
        <div class="small muted" style="margin-top:6px">«Спросить» отправляет в Claude до 8 найденных фрагментов, не весь файл. Ответ только по ним, со ссылками на страницы.</div></div></div>
    <div id="lb-res"></div>
    <div class="card" style="margin-top:16px"><div class="card-h"><div><h2>Материалы: ${d.items.length}</h2></div></div>
      ${d.items.length ? `<table class="tbl"><tr><th>Название</th><th>Предмет</th><th>Метки</th><th>Объём</th><th></th></tr>${d.items.map(x => `<tr><td>${esc(x.title)}<div class="muted small">${esc(x.file)}</div></td><td>${esc(x.subject || '')}</td><td>${(x.tags || []).map(t => `<span class="badge">${esc(t)}</span>`).join(' ')}</td>
        <td class="small">${x.pages_total} ${x.file.toLowerCase().endsWith('.pdf') ? 'стр.' : x.file.toLowerCase().endsWith('.pptx') ? 'слайдов' : 'фрагм.'}</td>
        <td style="white-space:nowrap"><button class="btn sm ghost icon" data-lb-edit="${x.id}" data-btip="Предмет, метки, заметки">${ic('pen', 14)}</button><button class="btn sm ghost icon danger" data-lb-del="${x.id}" data-btip="Удалить">${ic('trash', 14)}</button></td></tr>`).join('')}</table>`
      : '<div class="empty-line">Пока пусто. Добавь лекции или методичку.</div>'}</div></div>`;
  const up = async files => {
    for (const f of files) {
      const fd = new FormData(); fd.append('file', f); fd.append('subject', $('#lb-subj').value); fd.append('tags', $('#lb-tags').value);
      try { const r = await fetch('/api/library', { method: 'POST', body: fd }); const j = await r.json(); if (!r.ok) throw new Error(j.detail || r.status); toast(`Добавлено: ${j.title}, ${j.units} фрагм.`, 'ok', 3000); }
      catch (er) { toast(`${esc(f.name)}: ${esc(er.message)}`, 'err', 7000); }
    }
    tkLibrary();
  };
  const drop = $('#lb-drop');
  drop.onclick = () => $('#lb-file').click();
  $('#lb-file').onchange = e => up([...e.target.files]);
  drop.ondragover = e => { e.preventDefault(); drop.classList.add('over'); }; drop.ondragleave = () => drop.classList.remove('over');
  drop.ondrop = e => { e.preventDefault(); drop.classList.remove('over'); up([...e.dataTransfer.files]); };
  const find = async () => {
    const q = $('#lb-q').value.trim(); if (q.length < 2) return;
    const r = await api.get(`/api/library/search?q=${encodeURIComponent(q)}&subject=${encodeURIComponent($('#lb-fs').value)}`);
    $('#lb-res').innerHTML = `<div class="card" style="margin-top:16px"><h2>Найдено фрагментов: ${r.items.length}</h2>${r.items.map(x => `<div class="lb-hit"><div class="small"><b>${esc(x.title)}</b> · ${esc(x.label)}${x.subject ? ' · ' + esc(x.subject) : ''}</div><div class="small">${esc(x.snippet)}</div></div>`).join('') || '<div class="empty-line">Ничего не нашлось.</div>'}</div>`;
  };
  $('#lb-find').onclick = find; $('#lb-q').onkeydown = e => { if (e.key === 'Enter') find(); };
  $('#lb-ask').onclick = async () => {
    const q = $('#lb-q').value.trim(); if (q.length < 3) return toast('Напиши вопрос в строке поиска', 'warn');
    const b = $('#lb-ask'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Читаю фрагменты...';
    try {
      const r = await api.post('/api/library/ask', { q, subject: $('#lb-fs').value });
      $('#lb-res').innerHTML = `<div class="card" style="margin-top:16px"><h2>${ic('sparkles')} Ответ по материалам</h2><div style="white-space:pre-wrap;margin-top:8px">${esc(r.answer || '')}</div>
        ${r.gaps ? `<div class="note warn" style="margin-top:10px">Чего нет в материалах: ${esc(r.gaps)}</div>` : ''}
        ${r.fragments.length ? `<div class="small muted" style="margin-top:10px">Фрагменты: ${r.fragments.map(f => `[${f.n}] ${esc(f.ref)}`).join('; ')}</div>` : ''}</div>`;
    } catch (er) { toast(esc(er.message), 'err', 6000); }
    b.disabled = false; b.innerHTML = ic('sparkles', 15) + 'Спросить по материалам';
  };
  main().onclick = async e => {
    const del = e.target.closest('[data-lb-del]');
    if (del && await confirmBox('Удалить материал?', 'Файл уйдёт из библиотеки. Карточки, составленные по нему, останутся.', 'Удалить', true)) { await api.del(`/api/library/${del.dataset.lbDel}`); tkLibrary(); }
    const ed = e.target.closest('[data-lb-edit]'); if (!ed) return;
    const doc = await api.get(`/api/library/${ed.dataset.lbEdit}`);
    const bg = document.createElement('div'); bg.className = 'modal-bg';
    bg.innerHTML = `<div class="modal" style="width:min(520px,94vw)"><h2>${esc(doc.title)}</h2>
      <label class="f" style="margin-top:10px"><span>Название</span><input class="in" id="le-t" value="${esc(doc.title)}"></label>
      <label class="f" style="margin-top:10px"><span>Предмет</span><input class="in" id="le-s" value="${esc(doc.subject || '')}"></label>
      <label class="f" style="margin-top:10px"><span>Метки через запятую</span><input class="in" id="le-g" value="${esc((doc.tags || []).join(', '))}"></label>
      <label class="f" style="margin-top:10px"><span>Заметки</span><textarea class="ta" id="le-n">${esc(doc.notes || '')}</textarea></label>
      <div class="row" style="justify-content:flex-end;gap:8px;margin-top:14px"><button class="btn" data-x>Отмена</button><button class="btn primary" data-ok>Сохранить</button></div></div>`;
    document.body.appendChild(bg);
    bg.addEventListener('click', async ev => {
      if (ev.target === bg || ev.target.closest('[data-x]')) bg.remove();
      if (ev.target.closest('[data-ok]')) { await api.patch(`/api/library/${doc.id}`, { title: $('#le-t', bg).value, subject: $('#le-s', bg).value, tags: $('#le-g', bg).value.split(','), notes: $('#le-n', bg).value }); bg.remove(); tkLibrary(); }
    });
  };
}

// выбор материала для карточек, тестов и экзамена
async function tkMaterialPicker(id) {
  const [lib, projects] = await Promise.all([api.get('/api/library'), api.get('/api/projects')]);
  return `<select class="in" id="${id}">${lib.items.map(x => `<option value="doc:${x.id}">Материал: ${esc(x.title)}${x.subject ? ' (' + esc(x.subject) + ')' : ''}</option>`).join('')}
    ${projects.map(p => `<option value="project:${p.id}">Моя работа: ${esc(p.name || p.topic || '')}</option>`).join('')}<option value="text:">Свой текст</option></select>`;
}
function tkMaterialBody(sel, text) {
  const [k, v] = sel.split(':');
  return k === 'doc' ? { doc_id: v } : k === 'project' ? { project_id: v } : { text };
}

// ---------- карточки, тесты, план, объяснение ----------
async function tkStudy() {
  const [decks, picker] = await Promise.all([api.get('/api/study/decks'), tkMaterialPicker('st-mat')]);
  main().innerHTML = `<div class="page">${tkHead('Карточки и тесты', 'Активное вспоминание с интервальным повторением, тесты с разбором, план подготовки и объяснение темы.')}
    <div class="grid g2"><div class="card"><h2>${ic('bulb')} Новая колода</h2>
        <div style="margin-top:10px">${picker}</div><textarea class="ta" id="st-text" placeholder="Свой текст (если выбран «Свой текст»)" style="display:none;margin-top:8px"></textarea>
        <div class="row" style="gap:8px;margin-top:8px"><input class="in" id="st-n" type="number" min="5" max="60" value="20" style="width:90px"><span class="small muted">карточек</span><span class="spacer"></span>
          <button class="btn primary" id="st-make">${ic('sparkles', 15)}Составить</button></div>
        <div class="small muted" style="margin-top:6px">Материал уходит в Claude, чтобы составить карточки. Ответы берутся только из него.</div></div>
      <div class="card"><h2>${ic('check2')} Тест по материалу</h2><div class="row wrap" style="gap:8px;margin-top:10px"><select class="in" id="qz-level" style="width:auto"><option value="easy">простой</option><option value="mid" selected>средний</option><option value="hard">сложный</option></select>
        <input class="in" id="qz-n" type="number" min="3" max="30" value="10" style="width:90px"><span class="spacer"></span><button class="btn" id="qz-make">${ic('sparkles', 15)}Тест по выбранному</button></div>
        <div class="small muted" style="margin-top:6px">Материал тот же, что слева.</div></div></div>
    <div id="st-area"></div>
    <div class="card" style="margin-top:16px"><div class="card-h"><div><h2>Колоды</h2><p>Карточки к повторению по алгоритму SM-2: чем легче вспоминаешь, тем реже показываются.</p></div></div>
      ${decks.decks.length ? decks.decks.map(dk => `<div class="task-row"><span style="flex:1"><b>${esc(dk.title)}</b><span class="muted small">${dk.subject ? ' · ' + esc(dk.subject) : ''} · ${dk.total} карточек</span></span>
        ${dk.due ? `<span class="badge accent">к повтору ${dk.due}</span>` : '<span class="badge ok">на сегодня всё</span>'}
        <button class="btn sm" data-st-rev="${dk.id}" ${dk.due ? '' : 'disabled'}>Повторять</button><a class="btn sm ghost" href="/api/study/decks/${dk.id}/anki" data-btip="Текстовый файл для импорта в Anki: «Файл» → «Импорт»">Anki</a>
        <button class="btn sm ghost icon danger" data-st-del="${dk.id}">${ic('trash', 14)}</button></div>`).join('') : '<div class="empty-line">Колод пока нет.</div>'}</div>
    <div class="grid g2" style="margin-top:16px"><div class="card"><h2>${ic('calendar')} План подготовки к экзамену</h2>
        <div class="row" style="gap:8px;margin-top:10px"><input class="in" type="date" id="pl-date"><input class="in" id="pl-h" type="number" step="0.5" min="0.5" max="10" value="2" style="width:90px"><span class="small muted" style="white-space:nowrap">ч в день</span></div>
        <textarea class="ta" id="pl-topics" placeholder="Темы или билеты, по одной в строке" style="margin-top:8px"></textarea>
        <button class="btn" id="pl-go" style="margin-top:8px">${ic('calendar', 15)}Составить план</button><div id="pl-out"></div></div>
      <div class="card"><h2>${ic('info')} Объяснить тему</h2><input class="in" id="ex-topic" placeholder="Например: транзакции и ACID" style="margin-top:10px">
        <div class="seg" style="margin-top:8px"><label><input type="radio" name="exl" value="simple">Просто</label><label><input type="radio" name="exl" value="lecture" checked>Как на лекции</label><label><input type="radio" name="exl" value="deep">Углублённо</label></div>
        <button class="btn" id="ex-go" style="margin-top:8px">${ic('sparkles', 15)}Объяснить</button><div id="ex-out"></div></div></div></div>`;
  const mat = () => tkMaterialBody($('#st-mat').value, $('#st-text').value);
  $('#st-mat').onchange = () => { $('#st-text').style.display = $('#st-mat').value.startsWith('text') ? '' : 'none'; };
  $('#st-mat').onchange();
  $('#st-make').onclick = async () => {
    const b = $('#st-make'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Составляю...';
    try { const dk = await api.post('/api/study/cards', { ...mat(), n: +$('#st-n').value }); toast(`Колода «${dk.title}»: ${dk.cards.length} карточек`, 'ok', 4000); tkStudy(); }
    catch (er) { toast(esc(er.message), 'err', 6000); b.disabled = false; b.innerHTML = ic('sparkles', 15) + 'Составить'; }
  };
  $('#qz-make').onclick = async () => {
    const b = $('#qz-make'); b.disabled = true; b.innerHTML = '<span class="spin dark"></span>Составляю...';
    try { const r = await api.post('/api/study/quiz', { ...mat(), n: +$('#qz-n').value, level: $('#qz-level').value }); tkQuiz(r); }
    catch (er) { toast(esc(er.message), 'err', 6000); }
    b.disabled = false; b.innerHTML = ic('sparkles', 15) + 'Тест по выбранному';
  };
  $('#pl-go').onclick = async () => {
    try {
      const r = await api.post('/api/study/plan', { exam_date: $('#pl-date').value, topics: $('#pl-topics').value, hours: $('#pl-h').value });
      $('#pl-out').innerHTML = (r.warning ? `<div class="note warn" style="margin-top:8px">${esc(r.warning)}</div>` : '') + (r.days.length ? `<table class="tbl" style="margin-top:8px"><tr><th>День</th><th>Новое</th><th>Повтор</th><th>ч</th></tr>
        ${r.days.map(x => `<tr><td>${new Date(x.date).toLocaleDateString('ru-RU', { day: 'numeric', month: 'short', weekday: 'short' })}</td><td>${x.learn.map(esc).join('<br>')}</td><td class="muted">${x.review.map(esc).join(', ')}</td><td>${x.hours}</td></tr>`).join('')}</table>` : '');
    } catch (er) { toast(esc(er.message), 'err'); }
  };
  $('#ex-go').onclick = async () => {
    const b = $('#ex-go'); b.disabled = true; b.innerHTML = '<span class="spin dark"></span>Объясняю...';
    try { const r = await api.post('/api/study/explain', { topic: $('#ex-topic').value, level: $('input[name=exl]:checked').value });
      $('#ex-out').innerHTML = `<div style="white-space:pre-wrap;margin-top:10px">${esc(r.text)}</div>${r.fragments.length ? `<div class="small muted" style="margin-top:8px">Из твоих материалов: ${r.fragments.map(f => `[${f.n}] ${esc(f.ref)}`).join('; ')}</div>` : ''}`; }
    catch (er) { toast(esc(er.message), 'err', 6000); }
    b.disabled = false; b.innerHTML = ic('sparkles', 15) + 'Объяснить';
  };
  main().onclick = async e => {
    const del = e.target.closest('[data-st-del]');
    if (del && await confirmBox('Удалить колоду?', 'Карточки и прогресс повторения пропадут.', 'Удалить', true)) { await api.del(`/api/study/decks/${del.dataset.stDel}`); tkStudy(); }
    const rev = e.target.closest('[data-st-rev]'); if (rev) tkReview(rev.dataset.stRev);
  };
}

async function tkReview(did) {
  const dk = await api.get(`/api/study/decks/${did}`);
  let i = 0, shown = 0;
  const area = $('#st-area');
  const draw = () => {
    const c = dk.due_cards[i];
    if (!c) { area.innerHTML = `<div class="card" style="margin-top:16px;text-align:center"><h2 style="justify-content:center">${ic('check')} На сегодня всё</h2><p class="muted">Следующие карточки появятся по расписанию.</p></div>`; return; }
    area.innerHTML = `<div class="card tk-flash" style="margin-top:16px"><div class="small muted">${esc(dk.title)} · ${i + 1} из ${dk.due_cards.length}${c.source ? ' · ' + esc(c.source) : ''}</div>
      <div class="tk-front">${esc(c.front)}</div>
      ${shown >= 1 && c.hint ? `<div class="small muted">Подсказка: ${esc(c.hint)}</div>` : ''}
      ${shown >= 2 ? `<div class="tk-back">${esc(c.back)}</div><div class="row wrap" style="gap:6px;justify-content:center;margin-top:12px">${[[0, 'Не помню'], [3, 'Трудно'], [4, 'Нормально'], [5, 'Легко']].map(([q, n]) => `<button class="btn ${q === 4 ? 'primary' : ''}" data-q="${q}">${n}</button>`).join('')}</div>`
        : `<div class="row" style="gap:8px;justify-content:center;margin-top:12px">${c.hint && !shown ? '<button class="btn" data-hint>Подсказка</button>' : ''}<button class="btn primary" data-show>Показать ответ</button></div>`}</div>`;
  };
  area.onclick = async e => {
    if (e.target.closest('[data-hint]')) { shown = 1; draw(); }
    if (e.target.closest('[data-show]')) { shown = 2; draw(); }
    const q = e.target.closest('[data-q]');
    if (q) { await api.post(`/api/study/decks/${did}/grade`, { card: dk.due_cards[i].id, q: +q.dataset.q }); i++; shown = 0; draw(); }
  };
  draw(); area.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function tkQuiz(r) {
  const area = $('#st-area'), ans = {};
  const draw = (done) => {
    const score = r.questions.filter((q, i) => ans[i] === q.answer).length;
    area.innerHTML = `<div class="card" style="margin-top:16px"><div class="card-h"><div><h2>Тест: ${esc(r.title)}</h2>${done ? `<p>Верно ${score} из ${r.questions.length}</p>` : ''}</div>${done ? '' : '<button class="btn primary" data-qz-done>Проверить</button>'}</div>
      ${r.questions.map((q, i) => `<div class="qz-q"><b>${i + 1}. ${esc(q.q)}</b>${q.options.map((o, j) => `<label class="pick qz-o ${done ? (j === q.answer ? 'ok' : ans[i] === j ? 'bad' : '') : ''}"><input type="radio" name="qz${i}" value="${j}" ${ans[i] === j ? 'checked' : ''} ${done ? 'disabled' : ''}>${esc(o)}</label>`).join('')}
        ${done ? `<div class="small" style="margin-top:4px">${esc(q.why)}${q.source ? ` <span class="muted">· ${esc(q.source)}</span>` : ''}</div>` : ''}</div>`).join('')}</div>`;
  };
  area.onchange = e => { const m = e.target.name && e.target.name.match(/^qz(\d+)$/); if (m) ans[+m[1]] = +e.target.value; };
  area.onclick = e => { if (e.target.closest('[data-qz-done]')) draw(true); };
  draw(false); area.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ---------- тренажёр экзамена ----------
async function tkExam() {
  const lib = await api.get('/api/library');
  main().innerHTML = `<div class="page">${tkHead('Тренажёр экзамена', 'Вопрос по твоим материалам, твой ответ, разбор по критериям. Оценка только по материалам, пробелы называются прямо.')}
    <div class="card"><div class="row wrap" style="gap:8px"><select class="in" id="ex-subj" style="flex:1;min-width:200px"><option value="">Все предметы</option>${lib.subjects.map(s => `<option>${esc(s)}</option>`).join('')}</select>
      <button class="btn primary" id="ex-q">${ic('sparkles', 15)}Задать вопрос</button></div>
      ${lib.items.length ? '' : '<div class="note warn" style="margin-top:10px">Сначала добавь лекции или методичку в «Библиотеку материалов».</div>'}
      <div id="ex-box"></div></div>
    <p class="small muted" style="margin-top:10px">Для защиты курсовой есть отдельный «Тренажёр защиты» на странице работы: он задаёт вопросы по самой работе.</p></div>`;
  let cur = null;
  $('#ex-q').onclick = async () => {
    const b = $('#ex-q'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Готовлю вопрос...';
    try { cur = await api.post('/api/study/exam/question', { subject: $('#ex-subj').value });
      $('#ex-box').innerHTML = `<div class="tk-front" style="text-align:left;margin-top:14px">${esc(cur.question)}</div><div class="small muted">${esc(cur.source)}</div>
        <textarea class="ta" id="ex-ans" placeholder="Твой ответ, как на экзамене" style="margin-top:10px;min-height:140px"></textarea><button class="btn primary" id="ex-grade" style="margin-top:8px">Оценить ответ</button><div id="ex-res"></div>`;
      $('#ex-grade').onclick = async () => {
        const g = $('#ex-grade'); g.disabled = true; g.innerHTML = '<span class="spin"></span>Оцениваю...';
        try { const r = await api.post('/api/study/exam/grade', { ...cur, answer: $('#ex-ans').value, subject: $('#ex-subj').value });
          $('#ex-res').innerHTML = `<div class="tk-grade"><div class="qc-big" style="background:${r.score >= 4 ? 'var(--ok)' : r.score >= 3 ? 'var(--warn)' : 'var(--err)'}">${r.score}</div><div style="flex:1">
            ${r.good ? `<div><b>Верно:</b> ${esc(r.good)}</div>` : ''}${r.missing ? `<div><b>Упущено:</b> ${esc(r.missing)}</div>` : ''}${r.wrong ? `<div><b>Неверно:</b> ${esc(r.wrong)}</div>` : ''}
            <details style="margin-top:6px"><summary class="small">Эталонный ответ</summary><div class="small">${esc(r.model_answer)}</div></details></div></div>`; }
        catch (er) { toast(esc(er.message), 'err', 6000); }
        g.disabled = false; g.textContent = 'Оценить ответ';
      };
    } catch (er) { toast(esc(er.message), 'err', 6000); }
    b.disabled = false; b.innerHTML = ic('sparkles', 15) + 'Задать вопрос';
  };
}

// ---------- схемы Mermaid ----------
function tkMermaidLoad() {
  if (window.mermaid) return Promise.resolve(window.mermaid);
  return new Promise((res, rej) => { const s = document.createElement('script'); s.src = 'vendor/mermaid.tiny.js'; s.onload = () => res(window.mermaid); s.onerror = () => rej(new Error('Не загрузился mermaid.tiny.js')); document.head.appendChild(s); });
}
async function tkDiagram() {
  main().innerHTML = `<div class="page wide">${tkHead('Схемы из текста', 'Mermaid: блок-схемы, UML, ER, последовательности, диаграммы Ганта. Рисуется в окне, без интернета. Для ГОСТ-схем в работах остаётся свой рисовальщик.')}
    <div class="grid g2" style="align-items:start"><div class="card"><div class="row wrap" style="gap:8px"><select class="in" id="mm-kind" style="width:auto">${[['flow', 'Блок-схема'], ['sequence', 'Последовательность'], ['class', 'Классы UML'], ['er', 'ER-диаграмма'], ['state', 'Состояния'], ['gantt', 'Гант']].map(([v, n]) => `<option value="${v}">${n}</option>`).join('')}</select>
        <input class="in" id="mm-desc" placeholder="Опиши схему словами" style="flex:1;min-width:200px"><button class="btn" id="mm-gen">${ic('sparkles', 15)}Нарисовать по описанию</button></div>
        <textarea class="ta mono" id="mm-code" style="min-height:300px;margin-top:10px">flowchart TD
  A[Начало] --> B{Абонент найден?}
  B -- да --> C[Показать карточку]
  B -- нет --> D[Добавить абонента]
  C --> E[Конец]
  D --> E</textarea>
        <div class="small muted" style="margin-top:6px">«Нарисовать по описанию» отправляет описание в Claude. Код можно править руками, схема обновляется сама.</div></div>
      <div class="card"><div class="row" style="gap:6px"><b style="flex:1">Предпросмотр</b><button class="btn sm" id="mm-svg">${ic('download', 14)}SVG</button><button class="btn sm" id="mm-png">${ic('download', 14)}PNG</button></div>
        <div id="mm-view" class="mm-view"></div><div id="mm-err" class="small" style="color:var(--err)"></div></div></div></div>`;
  let m;
  try { m = await tkMermaidLoad(); m.initialize({ startOnLoad: false, securityLevel: 'strict', theme: isDark() ? 'dark' : 'default', fontFamily: 'Segoe UI, sans-serif' }); }
  catch (er) { $('#mm-err').textContent = er.message; return; }
  let n = 0;
  const draw = debounce(async () => {
    const code = $('#mm-code').value.trim(); if (!code) return;
    try { const { svg } = await m.render('mmd' + (++n), code); $('#mm-view').innerHTML = svg; $('#mm-err').textContent = ''; }
    catch (er) { $('#mm-err').textContent = 'Ошибка в коде схемы: ' + String(er.message || er).split('\n')[0]; $$('[id^="dmmd"]').forEach(x => x.remove()); }
  }, 350);
  $('#mm-code').oninput = draw; draw();
  $('#mm-gen').onclick = async () => {
    const b = $('#mm-gen'); b.disabled = true; b.innerHTML = '<span class="spin dark"></span>Рисую...';
    try { const r = await api.post('/api/diagram/mermaid', { description: $('#mm-desc').value, kind: $('#mm-kind').value }); $('#mm-code').value = r.code; draw(); }
    catch (er) { toast(esc(er.message), 'err', 6000); }
    b.disabled = false; b.innerHTML = ic('sparkles', 15) + 'Нарисовать по описанию';
  };
  const svgText = () => { const s = $('#mm-view svg'); return s ? new XMLSerializer().serializeToString(s) : ''; };
  const save = (blob, name) => { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); };
  $('#mm-svg').onclick = () => { const t = svgText(); if (t) save(new Blob([t], { type: 'image/svg+xml' }), 'схема.svg'); };
  $('#mm-png').onclick = () => {
    const s = $('#mm-view svg'); if (!s) return;
    const r = s.getBoundingClientRect(), k = 3, img = new Image();
    img.onload = () => { const c = document.createElement('canvas'); c.width = r.width * k; c.height = r.height * k; const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height); x.drawImage(img, 0, 0, c.width, c.height); c.toBlob(b => save(b, 'схема.png')); };
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svgText());
  };
}

// ---------- графики ----------
function tkCharts() {
  main().innerHTML = `<div class="page">${tkHead('Графики по данным', 'Вставь таблицу из Excel или результатов лабы: первая строка заголовки, первый столбец ось X.')}
    <div class="grid g2" style="align-items:start"><div class="card"><textarea class="ta mono" id="ch-data" style="min-height:200px">n;Время, мс
1000;12
5000;64
10000;139
50000;780</textarea>
      <div class="grid g2" style="gap:8px;margin-top:10px"><label class="f"><span>Вид</span><select class="in" id="ch-kind"><option value="line">Линия</option><option value="bar">Столбцы</option><option value="scatter">Точки</option></select></label>
        <label class="f"><span>Название</span><input class="in" id="ch-title" placeholder="Зависимость времени от размера"></label>
        <label class="f"><span>Подпись оси X</span><input class="in" id="ch-xl" placeholder="из заголовка"></label><label class="f"><span>Единицы X</span><input class="in" id="ch-xu" placeholder="шт."></label>
        <label class="f"><span>Подпись оси Y</span><input class="in" id="ch-yl" placeholder="из заголовка"></label><label class="f"><span>Единицы Y</span><input class="in" id="ch-yu" placeholder="мс"></label></div>
      <label class="f" style="margin-top:8px"><span>Источник данных</span><input class="in" id="ch-src" placeholder="Например: результаты запуска программы, таблица 2"></label>
      <button class="btn primary" id="ch-go" style="margin-top:10px">${ic('activity', 15)}Построить</button></div>
      <div class="card"><div class="row"><b style="flex:1" id="ch-cap">График</b><button class="btn sm" id="ch-dl" disabled>${ic('download', 14)}PNG</button></div><div id="ch-view" style="margin-top:10px"></div></div></div></div>`;
  $('#ch-go').onclick = async () => {
    try {
      const r = await api.post('/api/charts/plot', { data: $('#ch-data').value, kind: $('#ch-kind').value, title: $('#ch-title').value, x_label: $('#ch-xl').value, x_unit: $('#ch-xu').value,
        y_label: $('#ch-yl').value, y_unit: $('#ch-yu').value, source: $('#ch-src').value });
      $('#ch-view').innerHTML = `<img src="data:image/png;base64,${r.png}" style="width:100%;border-radius:8px;background:#fff;border:1px solid var(--line)">`;
      $('#ch-cap').textContent = r.caption; const dl = $('#ch-dl'); dl.disabled = false;
      dl.onclick = () => { const a = document.createElement('a'); a.href = 'data:image/png;base64,' + r.png; a.download = 'график.png'; a.click(); };
    } catch (er) { toast(esc(er.message), 'err', 6000); }
  };
}

// ---------- предметы ----------
async function tkSubjects() {
  const d = await api.get('/api/subjects');
  const list = (arr, href) => arr.slice(0, 6).map(x => href ? `<a class="small" href="${x.href}">${esc(x.name)}</a>` : `<span class="small">${esc(x.name)}</span>`).join('<br>') + (arr.length > 6 ? `<div class="small muted">и ещё ${arr.length - 6}</div>` : '');
  main().innerHTML = `<div class="page">${tkHead('Предметы', 'Всё по одному предмету рядом. Предмет берётся из поля «Дисциплина» работы или лабы и из предмета материала.')}
    <div class="works">${d.subjects.map(s => `<div class="card"><h3>${esc(s.name)}</h3><div class="tk-meta" style="margin:6px 0 10px">${s.works.length ? `<span class="badge">работ ${s.works.length}</span>` : ''}${s.labs.length ? `<span class="badge">лаб ${s.labs.length}</span>` : ''}${s.library.length ? `<span class="badge">материалов ${s.library.length}</span>` : ''}${s.decks.length ? `<span class="badge">колод ${s.decks.length}</span>` : ''}</div>
      ${s.works.length ? `<div class="small muted">Работы</div>${list(s.works, true)}` : ''}${s.labs.length ? `<div class="small muted" style="margin-top:6px">Лабораторные</div>${list(s.labs, true)}` : ''}
      ${s.library.length ? `<div class="small muted" style="margin-top:6px">Материалы</div>${list(s.library)}` : ''}${s.decks.length ? `<div class="small muted" style="margin-top:6px">Колоды</div>${list(s.decks)}` : ''}</div>`).join('') || '<div class="empty-line">Пока пусто.</div>'}</div></div>`;
}
