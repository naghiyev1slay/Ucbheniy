'use strict';
// Учебный писатель: 04-text-tools. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- переписать текст ----------
function renderRewrite() {
  S.P = null;
  const R = S.rw;
  main().innerHTML = `<div class="page wide">
    <h1>Переписать или перевести текст</h1><p class="sub">Вставь свой текст или текст от нейросети: приложение уберёт штампы, канцелярит и тире, сохранив смысл.</p>
    <div class="row wrap" style="gap:12px;margin-bottom:14px">
      <div class="seg" id="rw-mode"><label><input type="radio" name="rwm" value="rewrite" ${R.mode !== 'translate' ? 'checked' : ''}>Переписать</label><label><input type="radio" name="rwm" value="translate" ${R.mode === 'translate' ? 'checked' : ''}>Перевести с английского</label></div>
      <select class="in" id="rw-sm" style="width:auto"><option value="academic" ${R.style_mode !== 'live' ? 'selected' : ''}>Научный стиль</option><option value="live" ${R.style_mode === 'live' ? 'selected' : ''}>Живой стиль (инфостиль)</option></select>
      <span class="small muted" id="rw-skm"></span></div>
    <div class="card" style="margin-bottom:18px"><div class="grid g2">
      <label class="f"><span>Пожелания к переписыванию</span><input class="in" id="rw-w" value="${esc(R.wishes)}" placeholder="Например: сделай проще и короче на треть"></label>
      <label class="f"><span>Пожелания к стилю</span><input class="in" id="rw-s" value="${esc(R.style || '')}" placeholder="Например: как пишет студент второго курса, без пафоса"></label></div></div>
    <div class="grid g2" style="align-items:start">
      <div class="card editor" style="min-height:560px">
        <div class="card-h" style="margin:0"><h2>Исходный текст</h2><div class="row"><span id="rw-sstat"></span>
          <button class="btn sm" id="rw-up">${ic('upload', 15)}Из файла</button><input type="file" id="rw-file" accept=".docx,.txt,.pdf" hidden></div></div>
        <textarea class="ta body" id="rw-src" placeholder="Вставь текст сюда">${esc(R.src)}</textarea>
        <button class="btn primary big" id="rw-go">${ic('wand')}Переписать</button>
      </div>
      <div class="card editor" style="min-height:560px">
        <div class="card-h" style="margin:0"><h2>Результат</h2><span id="rw-ostat"></span></div>
        <textarea class="ta body" id="rw-out" placeholder="Здесь появится переписанный текст">${esc(R.out)}</textarea>
        <div class="row"><button class="btn" id="rw-copy">${ic('copy')}Копировать</button><button class="btn" id="rw-doc">${ic('file')}Сохранить в Word</button></div>
        <div id="rw-res"></div>
      </div></div></div>`;
  const src = $('#rw-src'), out = $('#rw-out');
  const stat = debounce(async () => {
    for (const [ta, id] of [[src, '#rw-sstat'], [out, '#rw-ostat']]) {
      if (!ta.value.trim()) { $(id).innerHTML = ''; continue; }
      const r = await api.post('/api/stamps', { text: ta.value });
      $(id).innerHTML = `<span class="badge ${r.per1k > 15 ? 'warn' : r.per1k <= 5 ? 'ok' : ''}">${fmt(r.words)} слов · штампов ${r.hits}</span>`;
    }
  }, 400);
  stat();
  src.oninput = () => { R.src = src.value; stat(); };
  out.oninput = () => { R.out = out.value; stat(); };
  const goLabel = () => R.mode === 'translate' ? 'Перевести' : 'Переписать';
  const setMode = () => { $('#rw-go').innerHTML = ic('wand') + goLabel(); src.placeholder = R.mode === 'translate' ? 'Вставь английский текст: статью, документацию, источник' : 'Вставь текст сюда'; };
  setMode();
  $('#rw-mode').onchange = e => { R.mode = e.target.value; setMode(); };
  $('#rw-sm').onchange = e => { R.style_mode = e.target.value; };
  api.get('/api/skillmat').then(r => { const have = r.items.filter(i => i.have).map(i => i.id);
    $('#rw-skm').textContent = have.length ? `Подключены материалы: ${have.join(', ')}` : 'Подробные материалы для редактуры и перевода можно подтянуть в «Настройки» → «Текст и стиль»'; }).catch(() => {});
  $('#rw-w').oninput = e => R.wishes = e.target.value;
  $('#rw-s').oninput = e => R.style = e.target.value;
  $('#rw-up').onclick = () => $('#rw-file').click();
  $('#rw-file').onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    try { const r = await api.upload('/api/extract', f); src.value = R.src = r.text; stat(); } catch (er) { toast(esc(er.message), 'err'); }
    e.target.value = '';
  };
  $('#rw-go').onclick = async () => {
    if (!src.value.trim()) { toast('Вставь текст', 'warn'); return; }
    const b = $('#rw-go');
    if (S.busy === 'rw') { S.abort && S.abort.abort(); return; }
    S.busy = 'rw'; S.abort = new AbortController();
    b.className = 'btn stop big'; b.innerHTML = ic('stop') + 'Остановить';
    try {
      R.out = await streamPost(R.mode === 'translate' ? '/api/stream/translate' : '/api/stream/rewrite', { text: src.value, wishes: R.wishes, style_wishes: R.style || '', style_mode: R.style_mode || 'academic' },
        t => { out.value = t; out.scrollTop = out.scrollHeight; }, S.abort.signal);
      R.out = await cleanText(R.out); out.value = R.out; stat(); toast('Готово', 'ok', 2000);
    } catch (e) { if (e.name !== 'AbortError') toast(esc(e.message), 'err', 7000); }
    finally { S.busy = null; S.abort = null; b.className = 'btn primary big'; b.innerHTML = ic('wand') + goLabel(); refreshFoot(); }
  };
  $('#rw-copy').onclick = () => navigator.clipboard.writeText(out.value).then(() => toast('Скопировано', 'ok', 1800));
  $('#rw-doc').onclick = async () => {
    if (!out.value.trim()) return;
    const r = await api.post('/api/export_text', { text: out.value, name: 'Переписанный текст' });
    $('#rw-res').innerHTML = exportRes(r, false);
  };
  main().onclick = openHandler;
}

// ---------- проверка штампов ----------
function stampsView(text, r, compact) {
  if (!r.items.length) return `<div class="note" style="background:var(--ok-soft);color:var(--ok);margin-top:${compact ? 4 : 0}px">Штампов из списка не найдено.</div>`;
  let html = '', pos = 0;
  for (const [a, b, label] of r.spans) {
    html += esc(text.slice(pos, a)) + `<mark class="${label.includes('тире') ? 'dash' : ''}" title="${esc(label)}">${esc(text.slice(a, b))}</mark>`;
    pos = b;
  }
  html += esc(text.slice(pos));
  return `<div class="row wrap" style="gap:6px;margin:4px 0 10px">${r.items.map(i => `<span class="badge ${i.label.includes('тире') ? 'warn' : ''}">${esc(i.label)}: ${i.count}</span>`).join('')}</div>
    <div class="hl">${html}</div>`;
}
function renderCheck() {
  S.P = null;
  main().innerHTML = `<div class="page wide">
    <h1>Проверка штампов</h1><p class="sub">Работает без интернета и без расхода токенов. Подсвечивает канцелярит, ИИ-штампы и тире.</p>
    <div class="grid" style="grid-template-columns:1fr 1fr;align-items:start">
      <div class="card editor" style="min-height:560px"><h2>Текст</h2>
        <textarea class="ta body" id="chk" placeholder="Вставь текст для проверки">${esc(S.chk)}</textarea>
        <div class="row"><button class="btn" id="chk-fix">${ic('wand')}Заменить тире автоматически</button><span class="spacer"></span><a class="btn" href="#/rewrite" id="chk-rw">${ic('sparkles')}Переписать через Claude</a></div></div>
      <div class="card"><div class="row" style="align-items:flex-end;margin-bottom:14px">
        <div><div class="small muted" id="chk-ml">Штампов на 1000 слов</div><div class="metric" id="chk-m">0</div></div><span class="spacer"></span>
        <div class="small muted" style="text-align:right">до 5: хорошо<br>больше 15: звучит шаблонно</div></div>
        <div id="chk-res"><div class="note">Вставь текст слева, результат появится здесь.</div></div></div></div></div>`;
  const ta = $('#chk');
  let last = null;
  const run = debounce(async () => {
    S.chk = ta.value;
    if (!ta.value.trim()) { $('#chk-m').textContent = '0'; $('#chk-res').innerHTML = '<div class="note">Вставь текст слева, результат появится здесь.</div>'; return; }
    last = await api.post('/api/stamps', { text: ta.value });
    const fewWords = last.words < 150;
    $('#chk-ml').textContent = fewWords ? 'Найдено штампов и тире' : 'Штампов на 1000 слов';
    $('#chk-m').textContent = fewWords ? last.hits : last.per1k;
    $('#chk-m').style.color = fewWords ? (last.hits ? 'var(--warn)' : 'var(--ok)') : last.per1k > 15 ? 'var(--err)' : last.per1k <= 5 ? 'var(--ok)' : 'var(--warn)';
    $('#chk-res').innerHTML = stampsView(ta.value, last);
  }, 350);
  ta.oninput = run; run();
  $('#chk-fix').onclick = () => { if (last) { ta.value = last.fixed; run(); toast('Тире заменены', 'ok', 1800); } };
  $('#chk-rw').onclick = () => { S.rw.src = ta.value; };
}

// ---------- промпты ----------
async function renderPrompts() {
  S.P = null;
  const list = await api.get('/api/prompts');
  main().innerHTML = `<div class="page">
    <div class="row" style="margin-bottom:6px"><h1>Промпты</h1><span class="spacer"></span><button class="btn primary" id="pr-save">${ic('check')}Сохранить промпты</button></div>
    <p class="sub">Это инструкции, по которым Claude пишет и переписывает текст. Меняй их как хочешь: изменения сохранятся на этом компьютере.</p>
    <div class="note" style="margin-bottom:18px">Переменные в фигурных скобках подставляются сами:
      <b>{topic}</b> тема, <b>{work_type}</b> тип работы, <b>{discipline}</b>, <b>{pages}</b> страниц, <b>{words}</b> слов на раздел,
      <b>{heading}</b> название раздела, <b>{chapter}</b> глава, <b>{wishes}</b> и <b>{style_wishes}</b> твои пожелания, <b>{section_wishes}</b> пожелания к разделу,
      <b>{prev_tail}</b> конец прошлого раздела, <b>{digest}</b> выжимка работы, <b>{text}</b> текст для переписывания.
      Пожелания, тема и методичка добавляются к запросу автоматически, даже если переменных в промпте нет.</div>
    <div id="pr-list">${list.map(p => `${p.group ? `<h2 style="margin:28px 0 12px;font-size:20px">${esc(p.group)}</h2>` : ''}
      <div class="card prompt-card" data-key="${p.key}">
        <div class="card-h"><div><h2>${esc(p.title)} ${p.custom ? '<span class="badge accent">изменён</span>' : ''} ${p.base_changed ? '<span class="badge warn" title="Ты менял этот промпт, а в новой версии приложения стандартный текст улучшили. Посмотри отличия и реши, что оставить.">в новой версии обновлён</span>' : ''}</h2>${p.hint ? `<p>${esc(p.hint)}</p>` : ''}</div>
          <div class="row">${p.base_changed ? `<button class="btn sm" data-prdiff="${p.key}">${ic('eye', 15)}Что изменилось</button>` : ''}<button class="btn sm ghost" data-reset="${p.key}">${ic('refresh', 15)}Стандартный</button></div></div>
        <textarea class="ta mono" rows="${Math.min(18, Math.max(5, p.text.split('\n').length + 1))}">${esc(p.text)}</textarea>
      </div>`).join('')}</div>
    <div class="row" style="justify-content:flex-end;margin-top:18px"><button class="btn primary big" id="pr-save2">${ic('check')}Сохранить промпты</button></div></div>`;
  const defaults = Object.fromEntries(list.map(p => [p.key, p.default]));
  const save = async () => {
    const body = Object.fromEntries($$('.prompt-card').map(c => [c.dataset.key, $('textarea', c).value]));
    await api.put('/api/prompts', body);
    toast('Промпты сохранены', 'ok'); renderPrompts();
  };
  $('#pr-save').onclick = save; $('#pr-save2').onclick = save;
  main().onclick = e => {
    const dfb = e.target.closest('[data-prdiff]');
    if (dfb) {
      const k = dfb.dataset.prdiff, cur = $(`.prompt-card[data-key="${k}"] textarea`).value;
      const bg = document.createElement('div'); bg.className = 'modal-bg';
      bg.innerHTML = `<div class="modal" style="width:min(900px,95vw)"><h2>Твой текст и новый стандартный</h2>
        <div class="diff-box" style="max-height:60vh;overflow:auto;margin-top:10px;white-space:pre-wrap;font-size:13px">${renderDiffInline(diffText(cur, defaults[k]))}</div>
        <div class="small muted" style="margin-top:6px">Зелёным то, что есть в новом стандартном, красным то, что есть только у тебя.</div>
        <div class="row" style="justify-content:flex-end;margin-top:12px"><button class="btn" data-close>Оставить свой</button><button class="btn primary" id="pr-take">Взять новый стандартный</button></div></div>`;
      document.body.appendChild(bg);
      bg.addEventListener('click', ev => { if (ev.target === bg || ev.target.closest('[data-close]')) bg.remove(); });
      $('#pr-take', bg).onclick = () => { $(`.prompt-card[data-key="${k}"] textarea`).value = defaults[k]; bg.remove(); toast('Нажми «Сохранить промпты», чтобы применить', '', 3500); };
      return;
    }
    const r = e.target.closest('[data-reset]'); if (!r) return;
    $(`.prompt-card[data-key="${r.dataset.reset}"] textarea`).value = defaults[r.dataset.reset];
    toast('Вернул стандартный текст. Нажми «Сохранить», чтобы применить.', '', 3500);
  };
}

// ---------- профиль: поля титульника запоминаются для новых работ ----------
const PROFILE_FIELDS = ['student', 'group', 'university', 'faculty', 'specialty', 'department', 'city'];
const pushProfile = debounce(t => {
  const pr = {}; PROFILE_FIELDS.forEach(k => { if (t[k] !== undefined) pr[k] = t[k]; });
  api.put('/api/settings', { profile: pr }).catch(() => {});
}, 800);
function syncProfile() { /* титульник одной работы больше не переписывает общий профиль */ }
const TITLE_FROM_PROFILE = ['ministry', 'student', 'group', 'university', 'faculty', 'specialty', 'department', 'city', 'supervisor', 'gender'];
function titleTools(kind) {
  return `<div class="row wrap" style="gap:8px;margin-top:12px"><button class="btn sm" data-tt="pull-${kind}">${ic('download', 14)}Взять из профиля</button>
    <button class="btn sm" data-tt="push-${kind}">${ic('upload', 14)}Сохранить в профиль</button>
    <span class="small muted">Год можно не писать: подставится год сборки.</span></div>`;
}
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-tt]'); if (!b) return;
  const [act, kind] = b.dataset.tt.split('-');
  const obj = kind === 'project' ? S.P : S.L; const key = kind === 'project' ? 'title' : 'title_page';
  if (!obj) return;
  const s = await api.get('/api/settings'), pr = s.profile || {};
  if (act === 'pull') {
    TITLE_FROM_PROFILE.forEach(k => { if (pr[k] !== undefined && (pr[k] || '') !== '') obj[key][k] = pr[k]; });
    if (kind === 'project') { scheduleSave(); route(); } else { labSave(); route(); }
    toast('Титульник обновлён из профиля', 'ok', 2500);
  } else {
    const upd = {}; PROFILE_FIELDS.concat(['ministry', 'supervisor', 'gender']).forEach(k => { if ((obj[key][k] || '') !== '') upd[k] = obj[key][k]; });
    if (!(await confirmBox('Сохранить в профиль?', 'Эти данные подставятся во все новые работы и лабы.', 'Сохранить'))) return;
    await api.put('/api/settings', { profile: upd }); toast('Сохранено в профиль', 'ok', 2500);
  }
});

// ---------- материалы к защите ----------
const EXTRAS = [
  ['defense_speech', 'mic', 'Текст выступления', 'Речь по работе. Если презентация готова, речь идёт по её слайдам.'],
  ['defense_questions', 'list', 'Вопросы и ответы', 'Что вероятно спросят на защите'],
  ['slides_plan', 'file', 'План презентации', '10-12 слайдов с тезисами'],
];
function extrasCard() {
  const X = S.P.extras || {};
  return `<div class="card" style="margin-top:18px">
    <div class="card-h"><div><h2>Материалы к защите</h2><p>Генерируются по уже написанному тексту работы.</p></div></div>
    <div class="grid g3">${EXTRAS.map(([k, icn, t, d]) => `
      <div class="card" style="box-shadow:none;padding:16px" data-extra="${k}">
        <div class="row" style="margin-bottom:8px"><span class="badge accent">${ic(icn, 14)}</span><b>${t}</b><span class="spacer"></span>${(X[k] || '').trim() ? `<span class="badge ok">${fmt(words(X[k]))} сл.</span>` : ''}</div>
        <div class="small muted" style="margin-bottom:12px">${d}${k === 'defense_speech' ? ` <select class="in" id="speech-min" style="width:auto;padding:3px 8px;margin-top:6px">${[3, 5, 7, 10].map(m => `<option value="${m}" ${(+localStorage.getItem('speechMin') || 5) === m ? 'selected' : ''}>${m} мин</option>`).join('')}</select>` : ''}</div>
        <div class="row wrap"><button class="btn sm primary" data-xgen="${k}">${ic('sparkles', 15)}${(X[k] || '').trim() ? 'Заново' : 'Создать'}</button>
          <button class="btn sm" data-xshow="${k}" ${(X[k] || '').trim() ? '' : 'disabled'}>${ic('eye', 15)}Открыть</button>
          <button class="btn sm" data-xdoc="${k}" ${(X[k] || '').trim() ? '' : 'disabled'}>${ic('download', 15)}Word</button></div>
      </div>`).join('')}</div>
    <div id="extra-view" style="margin-top:14px"></div></div>`;
}
function bindExtras(root) {
  root.addEventListener('click', async e => {
    const g = e.target.closest('[data-xgen]'), sh = e.target.closest('[data-xshow]'), dc = e.target.closest('[data-xdoc]');
    if (!g && !sh && !dc) return;
    const k = (g || sh || dc).dataset.xgen || (g || sh || dc).dataset.xshow || (g || sh || dc).dataset.xdoc;
    const view = $('#extra-view');
    const showEditor = () => {
      view.innerHTML = `<label class="f"><span>${EXTRAS.find(x => x[0] === k)[2]}</span><textarea class="ta" id="xta" style="min-height:360px">${esc(S.P.extras[k] || '')}</textarea></label>`;
      $('#xta').oninput = ev => { S.P.extras[k] = ev.target.value; scheduleSave(); };
    };
    if (sh) { showEditor(); return; }
    if (dc) {
      await saveNow();
      try { const r = await api.post(`/api/projects/${S.P.id}/export_extra`, { kind: k }); view.innerHTML = exportRes(r, false); }
      catch (er) { toast(esc(er.message), 'err'); }
      return;
    }
    if (S.busy) return;
    await saveNow();
    S.busy = 'extra'; S.abort = new AbortController();
    showEditor();
    const ta = $('#xta');
    g.disabled = true; g.innerHTML = '<span class="spin"></span>Пишу...';
    try {
      const minutes = k === 'defense_speech' && $('#speech-min') ? +$('#speech-min').value : 0;
      if (minutes) localStorage.setItem('speechMin', minutes);
      S.P.extras[k] = await cleanText(await streamPost('/api/stream/extra', { project_id: S.P.id, kind: k, minutes }, t => { ta.value = t; }, S.abort.signal));
      ta.value = S.P.extras[k];
      await saveNow(); toast('Готово', 'ok', 2000);
    } catch (er) { if (er.name !== 'AbortError') toast(esc(er.message), 'err', 7000); }
    finally {
      S.busy = null; S.abort = null; refreshFoot();
      const card = $(`[data-extra="${k}"]`);
      if (card) { const tmp = document.createElement('div'); tmp.innerHTML = extrasCard(); card.replaceWith($(`[data-extra="${k}"]`, tmp)); }
    }
  });
}
