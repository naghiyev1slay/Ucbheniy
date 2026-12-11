'use strict';
// Учебный писатель: 02-works. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- мои работы ----------
async function renderWorks() {
  S.P = null;
  const list = await api.get('/api/projects');
  if (!list.length) {
    main().innerHTML = `<div class="page"><div class="card empty">
      <div class="big-ico">${ic('sparkles')}</div>
      <h1>Здесь будут твои работы</h1>
      <p class="sub">Укажи тему, пожелания и методичку. Приложение составит план, напишет разделы и соберёт Word по ГОСТу.</p>
      <div class="row" style="justify-content:center"><a class="btn primary big" href="#/new">${ic('plus')}Создать первую работу</a>
      <button class="btn big" id="imp-btn">${ic('upload')}Импорт из Word</button><input type="file" id="imp-file" accept=".docx" hidden></div></div></div>`;
    bindImport();
    return;
  }
  main().innerHTML = `<div class="page">
    <div class="row" style="margin-bottom:22px"><div><h1>Курсовые и рефераты</h1><p class="sub" style="margin:0">${list.length} ${plural(list.length, 'работа', 'работы', 'работ')} сохранено на этом компьютере</p></div>
    <div class="spacer"></div><button class="btn ghost" data-trash>${ic('trash')}Корзина</button><button class="btn" id="imp-btn">${ic('upload')}Импорт из Word</button><a class="btn primary" href="#/new">${ic('plus')}Новая работа</a></div>
    <input type="file" id="imp-file" accept=".docx" hidden>
    <div class="works">${list.map(w => `
      <div class="card work" data-open="${w.id}">
        <div class="row wrap" style="gap:6px"><span class="badge accent">${esc(w.work_type)}</span>${statusBadge(w)}${w.cost ? `<span class="badge">${money(w.cost)}</span>` : ''}<span class="spacer"></span><span class="small muted">${when(w.updated)}</span></div>
        <h3>${esc(w.name)}</h3>
        ${w.topic && w.topic !== w.name ? `<div class="small muted">${esc(w.topic)}</div>` : ''}
        <div><div class="row small muted" style="justify-content:space-between;margin-bottom:6px">
          <span>${w.total ? `Разделов ${w.done} из ${w.total}` : 'План не составлен'}</span><span>${fmt(w.words)} слов</span></div>
          <div class="bar"><i style="width:${w.total ? Math.round(w.done / w.total * 100) : 0}%"></i></div></div>
        <div class="acts"><button class="btn sm ghost" data-dup="${w.id}">${ic('copy', 15)}Копия</button>
          <span class="spacer"></span><button class="btn sm ghost danger" data-del="${w.id}">${ic('trash', 15)}</button></div>
      </div>`).join('')}</div></div>`;
  bindImport();
  main().onclick = async e => {
    const del = e.target.closest('[data-del]'), dup = e.target.closest('[data-dup]'), op = e.target.closest('[data-open]');
    if (del) {
      e.stopPropagation();
      if (await confirmBox('Удалить работу?', 'Работа уйдёт в корзину на 30 дней, её можно будет вернуть.', 'Удалить', true)) {
        await api.del('/api/projects/' + del.dataset.del); renderWorks();
      }
    } else if (dup) { e.stopPropagation(); await api.post(`/api/projects/${dup.dataset.dup}/duplicate`); toast('Копия создана', 'ok'); renderWorks(); }
    else if (op) location.hash = `#/p/${op.dataset.open}/${'text'}`;
  };
}

// ---------- поля проекта (общие для «новой» и «параметров») ----------
function paramsFields(d, isNew) {
  return `
  <div class="card">
    <label class="f"><span>Тема работы</span>
      <input class="in big" data-bind="topic" value="${esc(d.topic)}" placeholder="Например: Разработка программного обеспечения для учёта сведений о телефонных абонентах"></label>
    <div style="margin-top:18px"><label class="f"><span>Тип работы</span></label>
      <div class="chips">${WORK_TYPES.map(([t, em]) => `<button class="chip ${d.work_type === t ? 'on' : ''}" data-type="${esc(t)}"><span class="em">${em}</span>${esc(t)}</button>`).join('')}</div></div>
    <div class="grid g3" style="margin-top:18px">
      <label class="f"><span>Дисциплина <em>необязательно</em></span><input class="in" data-bind="discipline" value="${esc(d.discipline)}" placeholder="Например: Технологии программирования"></label>
      <label class="f"><span>Объём, страниц</span><div class="range"><input type="range" min="3" max="120" value="${d.pages}" data-bind="pages" data-num><input class="in" type="number" min="3" max="150" value="${d.pages}" data-bind="pages" data-num></div></label>
      <label class="f"><span>Уровень текста</span><select class="in" data-bind="level">${LEVELS.map(l => `<option ${d.level === l ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
    </div>
    <label class="f" style="margin-top:12px"><span>Стиль текста <em>научный подходит курсовым, ВКР и отчётам; живой для эссе, статей в блог и рефератов попроще</em></span>
      <select class="in" data-bind="style_mode"><option value="academic" ${(d.style_mode || 'academic') === 'academic' ? 'selected' : ''}>Научный: без штампов ИИ, но с принятыми оборотами</option><option value="live" ${d.style_mode === 'live' ? 'selected' : ''}>Живой: инфостиль, короче и проще</option></select></label>
    <div id="pages-cost"></div>
  </div>
  ${vkrCard(d)}
  ${articleCard(d)}
  <div class="card">
    <div class="card-h"><div><h2>Твои пожелания</h2><p>Пиши своими словами: модель учтёт это в плане и в каждом разделе.</p></div></div>
    <div class="grid g2">
      <label class="f"><span>К содержанию</span><textarea class="ta" rows="6" data-bind="wishes" placeholder="Например: практическая часть на C# и WinForms, база данных SQLite. Нужны схема БД, описание классов и листинги кода. Упор на поиск абонентов по номеру и фамилии.">${esc(d.wishes)}</textarea></label>
      <label class="f"><span>К стилю текста</span><textarea class="ta" rows="6" data-bind="style_wishes" placeholder="Например: пиши проще, без сложных оборотов. Больше конкретики и примеров из практики. Абзацы короче.">${esc(d.style_wishes)}</textarea></label>
    </div>
  </div>
  <div class="card">
    <div class="card-h"><div><h2>Методичка</h2><p>PDF, DOCX или TXT. Модель возьмёт из неё структуру и требования.</p></div></div>
    <div id="manual-box">${manualBox(d, isNew)}</div>
    <input type="file" id="manual-file" accept=".pdf,.docx,.txt" hidden>
    ${isNew ? '' : `<div class="row" style="margin-top:12px"><button class="btn sm" data-ocr="manual">📷 Из фото</button><button class="btn sm" data-act="manual-search">${ic('globe', 15)}Найти методичку в интернете</button>
      <span class="small muted">Claude поищет методичку твоего вуза по теме и дисциплине и выпишет требования. Стоит дороже обычного запроса.</span></div>
      <input class="in" id="manual-url" style="margin-top:8px" placeholder="Есть ссылка на методичку на сайте кафедры? Вставь её, Claude прочитает страницу целиком">
      <div id="manual-search"></div>`}
  </div>
  <div class="card">
    <div class="card-h"><div><h2>Что должно быть в работе</h2><p>Отметь, что нужно. Это добавится в требования ко всем разделам.</p></div></div>
    <div class="grid g3" style="gap:14px">${WORK_OPTS.map(([k, t]) => `<label class="switch"><input type="checkbox" data-bind="options.${k}" ${(d.options || {})[k] ? 'checked' : ''}><i></i>${t}</label>`).join('')}</div>
  </div>`;
}
function pdfToggle(d, isNew) {
  const mp = !isNew && d.manual_pdf;
  if (!mp) return '';
  if (!mp.fits) return `<div class="small muted" style="margin-top:8px">PDF целиком отправить нельзя: в нём ${mp.pages || '?'} страниц, а Claude принимает до 100. Работаем с текстом.</div>`;
  return `<label class="switch" style="margin-top:10px" data-btip="Claude увидит методичку как картинки страниц: схемы, таблицы, формулы и сканы. Дороже текста примерно в 2-3 раза, но методичка кэшируется."><input type="checkbox" data-bind="manual_pdf_on" ${d.manual_pdf_on ? 'checked' : ''}><i></i>Отправлять PDF целиком (${mp.pages} стр.): видны схемы, таблицы и формулы</label>`;
}
function manualBox(d, isNew) {
  const name = isNew ? (S.newFile && S.newFile.name) : d.manual_name;
  if (name) {
    const chars = isNew ? '' : ` · ${fmt((d.manual || '').length)} символов`;
    return `<div class="row"><div class="export-res" style="flex:1;background:var(--accent-soft);border-color:color-mix(in srgb,var(--accent) 25%,transparent)">
      <div class="ico" style="color:var(--accent)">${ic('book', 22)}</div><div><b>${esc(name)}</b><div class="small muted">Методичка подключена${chars}</div></div>
      <span class="spacer"></span><button class="btn sm" data-act="manual-pick">Заменить</button><button class="btn sm ghost danger" data-act="manual-rm">${ic('x', 15)}</button></div></div>${pdfToggle(d, isNew)}`;
  }
  return `<div class="drop" data-act="manual-pick">${ic('upload', 22)}<div style="margin-top:6px"><b>Перетащи файл сюда</b> или нажми, чтобы выбрать</div></div>`;
}
// ---------- предупреждение о расходе при большом объёме (правка 8) ----------
let pagesCostT = null;
function pagesCost(root, d) {
  const box = $('#pages-cost', root); if (!box) return;
  clearTimeout(pagesCostT);
  pagesCostT = setTimeout(async () => {
    let r; try { r = await api.post('/api/estimate_pages', { pages: d.pages, work_type: d.work_type }); } catch { return; }
    const money_ = r.units != null ? `≈ ${fmtTok(r.units)} с ключа` : `≈ ${money(r.cost)}`;
    const base = `≈ ${fmtTok(r.input + r.output)} токенов, ${money_} за всю работу`;
    if (r.level === 'low') { box.innerHTML = `<div class="small muted" style="margin-top:10px">Примерный расход: ${base}.</div>`; return; }
    const high = r.level === 'high';
    box.innerHTML = `<div class="note cost-warn ${high ? 'high' : ''}" style="margin-top:12px">${ic('alert', 16)}<div><b>${high ? 'Очень большой объём' : 'Большой объём'}: ${r.pages} стр.</b> Примерно ${base}.
      ${high ? 'Каждая глава пишется отдельным запросом, а проверка и правки добавят ещё. Проверь баланс и, если можно, раздели работу на части или уменьши объём.' : 'Расход растёт вместе с числом страниц: проверь баланс ключа перед генерацией.'}
      <span class="small muted">Оценка грубая: точная появится после плана.</span></div></div>`;
  }, 350);
}
function bindFields(root, target, onChange) {
  pagesCost(root, target);
  root.addEventListener('input', e => {
    const el = e.target, key = el.dataset.bind;
    if (!key) return;
    let v = el.type === 'checkbox' ? el.checked : el.value;
    if (el.dataset.num !== undefined) { v = Math.max(3, Math.min(150, parseInt(v || '0', 10) || 3)); $$(`[data-bind="${key}"]`, root).forEach(x => { if (x !== el) x.value = v; }); }
    const path = key.split('.');
    let o = target; while (path.length > 1) o = o[path.shift()];
    o[path[0]] = v;
    if (key === 'pages') pagesCost(root, target);
    onChange && onChange(key, v);
  });
  root.addEventListener('click', e => {
    const chip = e.target.closest('[data-type]');
    if (!chip) return;
    target.work_type = chip.dataset.type;
    $$('[data-type]', root).forEach(c => c.classList.toggle('on', c === chip));
    if (target.work_type === 'Научная статья' && +target.pages >= 20) { target.pages = 8; $$('[data-bind="pages"]', root).forEach(x => x.value = 8); }
    const ac = $('#article-card', root); if (ac) ac.style.display = target.work_type === 'Научная статья' ? '' : 'none';
    const vc = $('#vkr-card', root); if (vc) vc.style.display = isVkr(target.work_type) ? '' : 'none';
    if (isVkr(target.work_type) && +target.pages < 50) { target.pages = 70; $$('[data-bind="pages"]', root).forEach(x => x.value = 70); }
    pagesCost(root, target);
    onChange && onChange('work_type', target.work_type);
  });
}
function bindManual(root, isNew) {
  const inp = $('#manual-file', root);
  const take = async file => {
    if (!file) return;
    if (isNew) { S.newFile = file; $('#manual-box', root).innerHTML = manualBox(S.newDraft, true); return; }
    const t = toast('Читаю методичку...');
    try {
      const r = await api.upload(`/api/projects/${S.P.id}/manual`, file);
      S.P.manual_name = r.manual_name; S.P = await api.get('/api/projects/' + S.P.id); S.Psnap = snapOf(S.P);
      $('#manual-box', root).innerHTML = manualBox(S.P, false);
      if (r.empty) toast('Из файла почти не извлёкся текст. Если это скан, сохрани методичку как DOCX или TXT.', 'warn', 7000);
      else if (r.cut || r.warning) toast(r.warning || 'Методичка очень длинная: сохранены первые 400 тыс. символов.', 'warn', 8000);
      else toast('Методичка подключена', 'ok');
    } catch (e) { toast(esc(e.message), 'err'); } finally { t.remove(); }
  };
  inp.onchange = () => { take(inp.files[0]); inp.value = ''; };
  root.addEventListener('click', async e => {
    const a = e.target.closest('[data-act]');
    if (!a) return;
    if (a.dataset.act === 'manual-pick') inp.click();
    if (a.dataset.act === 'manual-search') {
      await saveNow();
      const box = $('#manual-search', root);
      box.innerHTML = `<textarea class="ta" rows="10" style="margin-top:12px" readonly placeholder="Ищу..."></textarea>`;
      const out = $('textarea', box);
      a.disabled = true; a.innerHTML = '<span class="spin"></span>Ищу в интернете...';
      try {
        const txt = await streamPost('/api/stream/search', { kind: 'search_manual', id: S.P.id, url: ($('#manual-url', root) || {}).value || '' }, t => { out.value = t; out.scrollTop = out.scrollHeight; });
        const foreign = /ИСТОЧНИК:\s*ЧУЖОЙ ВУЗ/i.test(txt);
        if (foreign && !(await confirmBox('Методичка чужого вуза', 'Своей методички не нашлось, найдена методичка другого вуза. Её структура и требования могут отличаться от твоих. Всё равно добавить?', 'Добавить'))) { box.innerHTML = ''; return; }
        S.P.manual = (S.P.manual ? S.P.manual + '\n\n' : '') + (foreign ? 'Найдено в интернете (ЧУЖОЙ ВУЗ, используй только общую структуру):\n' : 'Найдено в интернете:\n') + txt;
        S.P.manual_name = S.P.manual_name ? S.P.manual_name + ' + найдено в интернете' : 'Найдено в интернете';
        await saveNow();
        $('#manual-box', root).innerHTML = manualBox(S.P, false);
        out.readOnly = false;
        toast('Найденное добавлено к методичке и будет учитываться при написании', 'ok', 5000);
      } catch (e) { toast(esc(e.message), 'err', 9000); box.innerHTML = ''; }
      finally { a.disabled = false; a.innerHTML = ic('globe', 15) + 'Найти методичку в интернете'; refreshFoot(); }
    }
    if (a.dataset.act === 'manual-rm') {
      if (isNew) S.newFile = null;
      else { S.P.manual = ''; S.P.manual_name = ''; await saveNow(); }
      $('#manual-box', root).innerHTML = manualBox(isNew ? S.newDraft : S.P, isNew);
    }
  });
  root.addEventListener('dragover', e => { const d = e.target.closest('.drop'); if (d) { e.preventDefault(); d.classList.add('over'); } });
  root.addEventListener('dragleave', e => { const d = e.target.closest('.drop'); if (d) d.classList.remove('over'); });
  root.addEventListener('drop', e => { const d = e.target.closest('.drop'); if (d) { e.preventDefault(); d.classList.remove('over'); take(e.dataTransfer.files[0]); } });
}

// ---------- новая работа ----------
function renderNew() {
  S.P = null;
  const PER = (S.settings && S.settings.persona) || {};
  S.newDraft = S.newDraft || { topic: '', work_type: PER.work_type || 'Курсовой проект', discipline: PER.discipline || '', pages: PER.pages || 30, level: PER.level || 'студент бакалавриата', wishes: '', style_wishes: '',
    options: { listings: false, appendix_code: false, tables: false, figures: false, examples: true, formulas: false },
    article: { authors: '', journal: '', journal_req: '', udk: '', title: '' },
    style_mode: 'academic',
    vkr: { degree: '', assignment: '', base: '', goal_tasks: '', object_subject: '', methods: '', novelty: '', approbation: '', economics: false, safety: false } };
  const d = S.newDraft;
  if (!d.vkr) d.vkr = {};
  main().innerHTML = `<div class="page" style="max-width:1000px">
    <div class="hero"><h1>Что будем <span class="grad">писать</span>?</h1>
      <p class="sub">Заполни тему и пожелания. Дальше будет план, который можно поправить, потом текст по разделам.</p></div>
    <div class="new-kinds"><button class="nk on">${ic('file', 18)}<b>Текстовая работа</b><span>курсовая, реферат, статья, ВКР</span></button>
      <button class="nk" id="nk-lab">${ic('flask', 18)}<b>Лабораторная</b><span>код, запуск, отчёт</span></button>
      <button class="nk" id="nk-deck">${ic('slides', 18)}<b>Презентация</b><span>слайды и заметки</span></button></div>
    <div class="small muted" id="nk-prof" style="margin:-4px 0 14px"></div>
    <div id="nf">${paramsFields(d, true)}</div>
    <div class="row" style="justify-content:flex-end;margin-top:20px">
      <span class="muted small">${S.settings && !S.settings.has_key ? 'Сначала добавь API-ключ в настройках' : ''}</span>
      <button class="btn primary big" id="create">${ic('sparkles')}Создать и составить план</button></div></div>`;
  const root = $('#nf');
  bindFields(root, d);
  bindManual(root, true);
  $('#nk-lab').onclick = async () => { const l = await api.post('/api/labs', {}); location.hash = `#/lab/${l.id}/task`; };
  $('#nk-deck').onclick = async () => { const x = await api.post('/api/decks', {}); location.hash = `#/deck/${x.id}`; };
  // одна строка вместо повторных вопросов: профиль и образец титульника из «Моих данных»
  Promise.all([api.get('/api/profile/missing?kind=project'), api.get('/api/samples')]).then(([m, sm]) => {
    const tit = sm.slots.find(s => s.slot === 'title' || s.slot === 'course' && s.sample && s.sample.has_title);
    const el = $('#nk-prof'); if (!el) return;
    el.innerHTML = (m.missing.length ? `Профиль: не хватает ${m.missing.map(x => esc(x.label)).join(', ')}` : 'Профиль подключён')
      + (tit && tit.sample ? ' · образец титульника подключён' : ' · титульник по встроенному шаблону') + ' · <a href="#/mydata">изменить</a>';
  }).catch(() => {});
  $('#create').onclick = async () => {
    if (!d.topic.trim()) { toast('Укажи тему работы', 'warn'); $('[data-bind="topic"]').focus(); return; }
    const btn = $('#create'); btn.disabled = true; btn.innerHTML = '<span class="spin"></span>Создаю...';
    try {
      const p = await api.post('/api/projects', { ...d, name: d.topic.slice(0, 80) });
      if (S.newFile) await api.upload(`/api/projects/${p.id}/manual`, S.newFile);
      S.newDraft = null; S.newFile = null; S.autoPlan = true;
      location.hash = `#/p/${p.id}/plan`;
    } catch (e) { toast(esc(e.message), 'err'); btn.disabled = false; btn.innerHTML = ic('sparkles') + 'Создать и составить план'; }
  };
}
