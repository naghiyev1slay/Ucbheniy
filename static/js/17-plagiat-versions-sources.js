'use strict';
// Учебный писатель: 17-plagiat-versions-sources. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- отчёт Антиплагиата ----------
const PLAG_NAMES = { quote: 'корректные цитаты', term: 'термины', biblio: 'библиография', boilerplate: 'шаблонные фразы', borrow: 'вероятные заимствования', manual: 'нужна оценка человека' };
// разделы, где есть что перерабатывать: без классов (старый отчёт) берём все отмеченные
function plagBorrowHeads(R) {
  const marks = (R && R.marks) || {}, cls = (R && R.classes) || null;
  return Object.keys(marks).filter(h => (marks[h] || []).length && (!cls || !cls[h] || Object.values(cls[h]).includes('borrow')));
}
function plagCard() {
  const R = S.P.plagiat;
  const list = R ? Object.entries(R.marks || {}) : [];
  return `<div class="card" id="plag-card"><div class="card-h"><div><h2>${ic('search')} Отчёт Антиплагиата</h2>
    <p>Загрузи отчёт из вуза (PDF или Word с цветной разметкой): приложение найдёт отмеченные абзацы, и переписываться будут только они.</p></div>
    <div class="row" style="gap:6px"><button class="btn" id="plag-tr" data-btip="Проверка уникальности через text.ru со своим ключом. Найденные совпадения отметятся в абзацах.">${ic('search')}Проверить в text.ru</button>
    <button class="btn" id="plag-up">${ic('upload')}Загрузить отчёт</button><input type="file" id="plag-file" accept=".pdf,.docx" hidden></div></div>
    ${R ? `<div class="row wrap" style="gap:6px">${R.originality != null ? `<span class="badge ${R.originality >= 70 ? 'ok' : 'warn'}">оригинальность ${R.originality}%</span>` : ''}
      <span class="badge">отмечено кусков ${R.fragments}</span><span class="badge accent">абзацев в работе ${list.reduce((a, [, v]) => a + v.length, 0)}</span>${R.lost ? `<span class="badge warn">не нашли место: ${R.lost}</span>` : ''}</div>
      ${(R.urls || []).length ? `<div class="small muted" style="margin-top:6px">Совпадения: ${R.urls.slice(0, 5).map(u => `<a href="${esc(u.url)}" target="_blank">${esc(u.url.replace(/^https?:\/\//, '').slice(0, 40))}</a> ${u.plagiat}%`).join(', ')}</div>` : ''}
      <div style="margin-top:8px">${list.map(([h, v]) => `<div class="row small" style="padding:3px 0"><span style="flex:1">${esc(h)}</span><span class="muted">абзацев: ${v.length}</span></div>`).join('') || '<div class="small muted">Отмеченные куски не совпали с текстом работы. Возможно, отчёт к другой версии.</div>'}</div>
      ${R.counts ? `<div class="row wrap" style="gap:6px;margin-top:8px">${Object.entries(R.counts).filter(([, n]) => n).map(([k, n]) => `<span class="badge ${k === 'borrow' ? 'warn' : k === 'manual' ? 'accent' : 'ok'}">${esc(PLAG_NAMES[k] || k)}: ${n}</span>`).join('')}</div>
        <div class="small muted" style="margin-top:6px">Цитаты со ссылкой, термины, библиография и шаблонные фразы совпадают законно и не переписываются. «Нужна оценка человека»: реши сам, обычно хватает добавить ссылку.</div>` : ''}
      ${plagBorrowHeads(R).length ? `<button class="btn primary" id="plag-go" style="margin-top:10px">${ic('wand')}Переработать вероятные заимствования (${(R.counts || {}).borrow ?? list.reduce((a, [, v]) => a + v.length, 0)})</button>` : ''}` : ''}
    <div class="note" style="display:block;margin-top:12px"><b>Процент совпадений не равен плагиату.</b> Результат зависит от правил конкретной системы, и оценивает его человек. Программа не обещает процент и не обходит проверку: никаких подмен букв и невидимых символов, только переработка своими словами с сохранением ссылок.<br><b>Важно про Антиплагиат.</b> В 2026 году система стала находить признаки ИИ заметно чаще, а версия 2.0 смотрит, как текст менялся от черновика до финала. Надёжнее всего, когда ты перерабатываешь текст сам и можешь его защитить: для этого есть «Тренажёр защиты».</div></div>`;
}
function bindPlag() {
  const up = $('#plag-up'); if (!up) return;
  up.onclick = () => $('#plag-file').click();
  $('#plag-file').onchange = async e => {
    const f = e.target.files[0]; e.target.value = ''; if (!f) return;
    try { await saveNow(); const r = await api.upload(`/api/projects/${S.P.id}/plagiat_report`, f); S.P.plagiat = r; S.Psnap = snapOf(S.P);
      $('#plag-card').outerHTML = plagCard(); bindPlag(); toast(`Найдено абзацев: ${r.paragraphs}`, 'ok', 3000); }
    catch (er) { toast(esc(er.message), 'err', 7000); }
  };
  $('#plag-tr').onclick = async () => {
    if (!(S.settings && S.settings.has_textru)) { toast('Нужен ключ text.ru: «Настройки», блок «Проверка уникальности»', 'warn', 6000); return; }
    const b = $('#plag-tr'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Отправляю...';
    try {
      await saveNow();
      const r = await api.post(`/api/projects/${S.P.id}/textru_check`);
      for (let i = 0; i < 60; i++) {  // text.ru проверяет от минуты до нескольких минут
        await new Promise(res => setTimeout(res, 10000));
        const x = await api.get(`/api/projects/${S.P.id}/textru_result`);
        if (!x.pending) { S.P.plagiat = x; S.Psnap = snapOf(S.P); $('#plag-card').outerHTML = plagCard(); bindPlag(); toast(`Уникальность ${x.originality}%, отмечено абзацев: ${x.paragraphs}`, 'ok', 6000); return; }
        b.innerHTML = `<span class="spin"></span>text.ru проверяет${r.parts > 1 ? ` (${r.parts} части)` : ''}... ${Math.round(x.since / 60)} мин`;
      }
      toast('text.ru долго не отвечает. Нажми ещё раз позже: результат заберётся.', 'warn', 7000);
    } catch (er) { toast(esc(er.message), 'err', 7000); }
    b.disabled = false; b.innerHTML = ic('search') + 'Проверить в text.ru';
  };
  const go = $('#plag-go'); if (!go) return;
  go.onclick = async () => {
    const heads = plagBorrowHeads(S.P.plagiat); go.disabled = true;
    const report = [];
    try { await api.post(`/api/versions/project/${S.P.id}`, { label: 'перед переписыванием по отчёту Антиплагиата', auto: true }); } catch (er) { /* не обязательно */ }
    for (const [i, h] of heads.entries()) {
      go.innerHTML = `<span class="spin"></span>${i + 1} из ${heads.length}: ${esc(h.slice(0, 30))}...`;
      try {
        const t = await streamPost('/api/stream/plagiat_section', { project_id: S.P.id, heading: h }, () => {});
        if (t.trim().length > (S.P.sections[h] || '').length * 0.5) {
          const before = S.P.sections[h] || '';
          snap('project', S.P.id, 'sections:' + h, before, 'до переписывания по Антиплагиату'); S.P.sections[h] = t.trim(); await saveNow();
          try { const c = await api.post('/api/plagiat/paraphrase_check', { before, after: t.trim() }); if (c.issues.length) report.push([h, c.issues]); } catch (er) { /* проверка не обязательна */ }
        }
      } catch (er) { toast(`${esc(h)}: ${esc(er.message)}`, 'err', 6000); }
    }
    delete S.P.plagiat.marks; S.P.plagiat.marks = {}; await saveNow();
    $('#plag-card').outerHTML = plagCard(); bindPlag();
    if (report.length) {
      const bg = document.createElement('div'); bg.className = 'modal-bg';
      bg.innerHTML = `<div class="modal" style="width:min(680px,94vw);max-height:calc(var(--vh)*88);overflow:auto"><h2>${ic('alert')} Проверь пересказ</h2>
        <p class="small muted">Текст переработан, прошлая версия каждого раздела сохранена в «Версиях». В этих разделах пересказ стоит перечитать:</p>
        ${report.map(([h, xs]) => `<div style="margin-top:10px"><b>${esc(h)}</b>${xs.map(x => `<div class="small" style="margin-top:3px">• ${esc(x.text)}</div>`).join('')}</div>`).join('')}
        <div class="row" style="justify-content:flex-end;gap:8px;margin-top:14px"><button class="btn" data-ver>Открыть «Версии»</button><button class="btn primary" data-x>Понятно</button></div></div>`;
      document.body.appendChild(bg);
      bg.onclick = ev => { if (ev.target === bg || ev.target.closest('[data-x]')) bg.remove(); if (ev.target.closest('[data-ver]')) { bg.remove(); versionsModal('project', S.P.id); } };
    }
    toast('Готово. Сравни с прошлой версией в «Версиях» и проверь отчёт заново.', 'ok', 6000);
  };
}

// ---------- метки версий и умное сравнение ----------
async function versionsModal(kind, id) {
  if (kind === 'project') await saveNow(); else if (typeof labSaveNow === 'function') await labSaveNow();
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  let items = [];
  const ST = { same: ['без изменений', ''], new: ['новый', 'ok'], removed: ['стал пустым', 'err'], shrunk: ['сократился', 'warn'], grown: ['вырос', 'accent'], changed: ['изменён', ''] };
  const opts = sel => `<option value="current" ${sel === 'current' ? 'selected' : ''}>Сейчас</option>` + items.map(v => `<option value="${v.id}" ${sel === v.id ? 'selected' : ''}>${esc(v.label)} · ${when(v.ts)}</option>`).join('');
  const draw = async () => {
    items = (await api.get(`/api/versions/${kind}/${id}`)).items;
    bg.innerHTML = `<div class="modal" style="width:min(940px,95vw);max-height:calc(var(--vh)*92);overflow:auto">
      <div class="row"><h2>${ic('history')} Версии</h2><span class="spacer"></span><button class="btn ghost sm" data-close>${ic('x', 16)}</button></div>
      <p class="small muted">Сохрани версию с понятным именем. Перед большими правками это делается само.</p>
      <div class="row" style="gap:8px"><input class="in" id="vr-name" placeholder="Например: сдал руководителю 5 декабря" style="flex:1"><button class="btn primary" id="vr-add">${ic('check')}Сохранить версию</button></div>
      <div style="margin-top:12px;max-height:30vh;overflow:auto">${items.length ? items.map(v => `<div class="row" style="padding:7px 4px;border-bottom:1px solid var(--line2);gap:8px">
        <div style="flex:1;min-width:0"><b>${esc(v.label)}</b>${v.auto ? ' <span class="badge">авто</span>' : ''}<div class="small muted">${when(v.ts)} · ${fmt(v.words)} слов</div></div>
        <button class="btn sm ghost" data-vr-ren="${v.id}" title="Переименовать">${ic('pen', 13)}</button>
        <button class="btn sm" data-vr-res="${v.id}">${ic('refresh', 13)}Вернуть</button>
        <button class="btn sm ghost danger" data-vr-del="${v.id}">${ic('trash', 13)}</button></div>`).join('') : '<div class="small muted">Версий пока нет.</div>'}</div>
      <h3 style="margin-top:16px">Сравнить</h3>
      <div class="row wrap" style="gap:8px"><select class="in" id="vr-a" style="flex:1">${opts(items[0] ? items[0].id : 'current')}</select><span>→</span><select class="in" id="vr-b" style="flex:1">${opts('current')}</select>
        <button class="btn" id="vr-cmp">${ic('search')}Сравнить</button><button class="btn" id="vr-smart" data-btip="Claude посмотрит на отличия и скажет, что стало лучше, что хуже, какие требования выполнены и не пропало ли важное">${ic('sparkles')}Умное сравнение</button></div>
      <div id="vr-out" style="margin-top:12px"></div></div>`;
  };
  document.body.appendChild(bg); await draw();
  bg.addEventListener('click', async e => {
    if (e.target === bg || e.target.closest('[data-close]')) { bg.remove(); return; }
    if (e.target.closest('#vr-add')) { await api.post(`/api/versions/${kind}/${id}`, { label: $('#vr-name', bg).value.trim() || 'без названия' }); toast('Версия сохранена', 'ok', 2000); return draw(); }
    const ren = e.target.closest('[data-vr-ren]'), res = e.target.closest('[data-vr-res]'), del = e.target.closest('[data-vr-del]');
    if (ren) { const v = items.find(x => x.id === ren.dataset.vrRen); const n = prompt('Название версии', v.label); if (n) { await api.patch(`/api/versions/${kind}/${id}/${v.id}`, { label: n }); draw(); } return; }
    if (del && await confirmBox('Удалить версию?', 'Сама работа не изменится.', 'Удалить', true)) { await api.patch(`/api/versions/${kind}/${id}/${del.dataset.vrDel}`, { delete: true }); return draw(); }
    if (res && await confirmBox('Вернуть эту версию?', 'Текущее состояние сначала сохранится отдельной версией «перед восстановлением».', 'Вернуть')) {
      await api.post(`/api/versions/${kind}/${id}/${res.dataset.vrRes}/restore`);
      bg.remove(); toast('Версия возвращена', 'ok', 2500);
      if (kind === 'project') { S.P = await api.get('/api/projects/' + id); S.Psnap = snapOf(S.P); } else { S.L = null; }
      route(); return;
    }
    const a = () => $('#vr-a', bg).value, b = () => $('#vr-b', bg).value;
    if (e.target.closest('#vr-cmp')) {
      const r = await api.post(`/api/versions/${kind}/${id}/compare`, { a: a(), b: b() });
      const rows = r.rows.filter(x => x.status !== 'same');
      $('#vr-out', bg).innerHTML = `<div class="row wrap" style="gap:6px"><span class="badge">слов ${fmt(r.words_before)} → ${fmt(r.words_after)}</span>
        ${r.refs_before !== undefined ? `<span class="badge ${r.refs_after > r.refs_before ? 'warn' : ''}">замечаний по ссылкам ${r.refs_before} → ${r.refs_after}</span>` : ''}
        ${r.stamps_before !== undefined ? `<span class="badge ${r.stamps_after > r.stamps_before ? 'warn' : 'ok'}">штампов на 1000 слов ${r.stamps_before} → ${r.stamps_after}</span>` : ''}
        ${r.plan_changed ? '<span class="badge warn">план изменился</span>' : ''}</div>
        ${r.warnings.length ? `<div class="note warn" style="display:block;margin-top:10px"><b>Могло потеряться</b><ul style="margin:6px 0 0 18px">${r.warnings.map(w => `<li class="small">${esc(w)}</li>`).join('')}</ul></div>` : ''}
        <div style="margin-top:10px">${rows.length ? rows.map(x => `<div class="row" style="padding:5px 2px;border-bottom:1px solid var(--line2)"><span style="flex:1">${esc(x.heading)}</span><span class="small muted">${x.before} → ${x.after} сл.</span><span class="badge ${ST[x.status][1]}">${ST[x.status][0]}</span></div>`).join('') : '<div class="small muted">Версии одинаковые.</div>'}</div>`;
    }
    if (e.target.closest('#vr-smart')) {
      const out = $('#vr-out', bg); out.innerHTML = '<pre class="hl" style="white-space:pre-wrap;max-height:46vh;overflow:auto" id="vr-txt">Сравниваю...</pre>';
      try { await streamPost('/api/stream/versions_smart', { kind, id, a: a(), b: b() }, t => { $('#vr-txt', bg).textContent = t; }); }
      catch (er) { toast(esc(er.message), 'err', 6000); }
    }
  });
}
document.addEventListener('click', e => {
  const v = e.target.closest('[data-versions]'); if (!v) return;
  if (v.dataset.versions === 'project' && S.P) versionsModal('project', S.P.id);
  if (v.dataset.versions === 'lab' && S.L) versionsModal('lab', S.L.id);
});

// ---------- источники из научных баз ----------
async function sourcesDbModal(h) {
  await saveNow();
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  let items = [];
  const year = new Date().getFullYear();
  bg.innerHTML = `<div class="modal" style="width:min(820px,95vw)"><h2>${ic('book')} Источники из научных баз</h2>
    <p class="small muted">Поиск в OpenAlex и КиберЛенинке. Это бесплатно и без модели, у каждой статьи настоящая ссылка или DOI. Запись по ГОСТ Р 7.0.100 собирается сама.</p>
    <div class="grid g2" style="gap:10px"><label class="f"><span>Запросы <em>по одному в строке, пусто: тема и главы</em></span><textarea class="ta" id="sdb-q" rows="3" placeholder="${esc(S.P.topic)}"></textarea></label>
      <label class="f"><span>Не старше</span><select class="in" id="sdb-since">${[5, 7, 10, 20].map(n => `<option value="${year - n}" ${n === 7 ? 'selected' : ''}>${n} лет (с ${year - n} года)</option>`).join('')}</select></label></div>
    <div class="row"><button class="btn primary" id="sdb-go">${ic('search')}Искать</button><span class="small muted" id="sdb-info"></span></div>
    <div id="sdb-list" style="max-height:48vh;overflow:auto;margin-top:10px"></div>
    <div class="row" style="justify-content:flex-end;gap:8px;margin-top:12px"><button class="btn" data-close>Закрыть</button>
      <button class="btn" id="sdb-add" disabled>Добавить к списку</button><button class="btn primary" id="sdb-put" disabled>Заменить список выбранными</button></div></div>`;
  document.body.appendChild(bg);
  const draw = () => {
    $('#sdb-list', bg).innerHTML = items.length ? items.map((w, i) => `<label class="row" style="align-items:flex-start;gap:8px;padding:8px 4px;border-bottom:1px solid var(--line2);cursor:pointer">
      <input type="checkbox" data-sdb="${i}" ${i < 15 ? 'checked' : ''} style="margin-top:4px"><div style="flex:1;min-width:0">
      <div><b>${esc(w.title)}</b></div><div class="small muted">${esc((w.authors || []).slice(0, 3).join(', '))}${w.year ? ' · ' + w.year : ''}${w.journal ? ' · ' + esc(w.journal) : ''} · <span class="badge">${esc(w.base)}</span>${w.url ? ` · <a href="${esc(w.url)}" target="_blank">ссылка</a>` : ''}</div>
      ${w.annotation ? `<div class="small muted" style="margin-top:3px">${esc(w.annotation)}</div>` : ''}</div></label>`).join('') : '';
    const any = items.length > 0; $('#sdb-add', bg).disabled = $('#sdb-put', bg).disabled = !any;
  };
  const chosen = () => $$('[data-sdb]', bg).filter(x => x.checked).map(x => items[+x.dataset.sdb].gost);
  bg.addEventListener('click', async e => {
    if (e.target === bg || e.target.closest('[data-close]')) { bg.remove(); return; }
    if (e.target.closest('#sdb-go')) {
      const b = $('#sdb-go', bg); b.disabled = true; b.innerHTML = '<span class="spin"></span>Ищу...';
      try {
        const r = await api.post(`/api/projects/${S.P.id}/sources_db`, { queries: $('#sdb-q', bg).value.split('\n'), since: +$('#sdb-since', bg).value });
        items = r.items; draw();
        $('#sdb-info', bg).textContent = items.length ? `Найдено ${items.length}. Отмечены первые 15.` + (r.errors.length ? ` Не ответили: ${r.errors.join(', ')}` : '')
          : 'Ничего не нашлось' + (r.errors.length ? `: базы не ответили (${r.errors.join(', ')}). Проверь интернет или прокси.` : '. Попробуй запросы короче.');
      } catch (er) { toast(esc(er.message), 'err', 6000); }
      b.disabled = false; b.innerHTML = ic('search') + 'Искать';
    }
    const put = e.target.closest('#sdb-put'), add = e.target.closest('#sdb-add');
    if (put || add) {
      const entries = chosen(); if (!entries.length) { toast('Отметь хотя бы один источник', 'warn'); return; }
      const r = await api.post(`/api/projects/${S.P.id}/sources_apply`, { entries, append: !!add });
      S.P.sections[r.heading] = r.text; S.Psnap = snapOf(S.P); bg.remove(); renderEditor(); renderToc();
      toast('Список обновлён. Теперь проверь ссылки [n] в тексте: кнопка «Проверить ссылки».', 'ok', 6000);
    }
  });
}
async function refsModal() {
  await saveNow();
  const r = await api.get(`/api/projects/${S.P.id}/refs_check`);
  const probs = r.problems.concat(r.numbering || []);
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(640px,94vw)"><h2>${ic('check2')} Ссылки и нумерация</h2>
    <div class="row" style="gap:6px;margin:8px 0"><span class="badge">источников ${r.entries}</span><span class="badge">упомянуто ${r.refs}</span>${probs.length ? `<span class="badge warn">замечаний ${probs.length}</span>` : '<span class="badge ok">всё в порядке</span>'}</div>
    ${probs.length ? `<ul style="margin:6px 0 0 18px">${probs.map(x => `<li class="small" style="margin-bottom:4px">${esc(x)}</li>`).join('')}</ul>` : '<p class="small">Каждая ссылка ведёт на источник из списка, все источники упомянуты, порядок верный.</p>'}
    <div class="row" style="justify-content:flex-end;gap:8px;margin-top:14px"><button class="btn" data-close>Закрыть</button>
      <button class="btn" id="rf-verify" data-btip="Каждая запись ищется в Crossref, Google Книгах, Open Library и OpenAlex по DOI, ISBN и названию. Бесплатно, без модели.">${ic('search')}Сверить с каталогами</button>
      ${r.can_renumber ? `<button class="btn primary" id="rf-fix">${ic('wand')}Перенумеровать по порядку упоминания</button>` : ''}</div>
    <div id="rf-ver"></div></div>`;
  document.body.appendChild(bg);
  bg.addEventListener('click', async e => {
    if (e.target === bg || e.target.closest('[data-close]')) { bg.remove(); return; }
    const vb = e.target.closest('#rf-verify, #rf-mark');
    if (vb) {
      const mark = vb.id === 'rf-mark'; vb.disabled = true; vb.innerHTML = '<span class="spin"></span>Сверяю...';
      try {
        const v = await api.post(`/api/projects/${S.P.id}/sources_verify`, { mark });
        if (mark) { S.P = await api.get('/api/projects/' + S.P.id); S.Psnap = snapOf(S.P); renderEditor(); renderToc(); }
        const ST = { ok: ['ok', 'найдено'], partial: ['warn', 'расхождение'], url: ['', 'сайт открывается'], missing: ['err', 'не найдено'], offline: ['', 'каталоги недоступны'] };
        $('#rf-ver', bg).innerHTML = `<div class="row wrap" style="gap:6px;margin-top:12px">${Object.entries(v.counts).filter(([, n]) => n).map(([k, n]) => `<span class="badge ${ST[k][0]}">${ST[k][1]}: ${n}</span>`).join('')}</div>
          <div style="max-height:38vh;overflow:auto;margin-top:8px">${v.items.map(it => `<div class="small" style="padding:6px 0;border-bottom:1px solid var(--line2)">
            <span class="badge ${ST[it.status][0]}">${ST[it.status][1]}</span> ${esc(it.entry.slice(0, 160))}
            ${it.note ? `<div class="muted">${esc(it.note)}</div>` : ''}${it.link ? `<div><a href="${esc(it.link)}" target="_blank">${esc(it.source || 'ссылка')}</a></div>` : ''}</div>`).join('')}</div>
          ${v.counts.missing ? `<div class="row" style="justify-content:flex-end;margin-top:10px"><button class="btn sm" id="rf-mark">${ic('alert', 14)}Пометить неподтверждённые в тексте</button></div>` : ''}`;
        if (mark) toast('Неподтверждённые записи помечены в списке. Исправь или замени их перед сдачей.', 'warn', 6000);
      } catch (er) { toast(er.message, 'err', 6000); }
      finally { vb.disabled = false; vb.innerHTML = mark ? 'Пометить неподтверждённые в тексте' : 'Сверить с каталогами'; }
      return;
    }
    if (e.target.closest('#rf-fix')) {
      const x = await api.post(`/api/projects/${S.P.id}/refs_renumber`);
      S.P = await api.get('/api/projects/' + S.P.id); S.Psnap = snapOf(S.P); bg.remove(); renderEditor(); renderToc();
      toast(`Готово: список перенумерован, ссылки исправлены в ${x.changed} разделах. Старые версии в «Истории».`, 'ok', 6000);
    }
  });
}

async function trashModal() {
  const KIND = { project: '📘 работа', lab: '🧪 лаба', deck: '🖥 презентация', batch: '📚 пакет лаб' };
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  const draw = async () => {
    const items = await api.get('/api/trash');
    bg.innerHTML = `<div class="modal" style="width:min(640px,94vw)"><h2>${ic('trash')} Корзина</h2>
      <p class="small muted">Удалённое хранится 30 дней, потом стирается вместе со схемами, скриншотами и историей.</p>
      <div style="max-height:56vh;overflow:auto;margin-top:10px">${items.length ? items.map(t => `<div class="row" style="padding:8px 4px;border-bottom:1px solid var(--line2);gap:8px">
        <div style="flex:1;min-width:0"><b>${esc(t.name)}</b><div class="small muted">${KIND[t.kind] || t.kind} · осталось ${t.left_days} дн.</div></div>
        <button class="btn sm" data-tr-restore="${esc(t.file)}">${ic('refresh', 13)}Вернуть</button>
        <button class="btn sm ghost danger" data-tr-del="${esc(t.file)}">${ic('trash', 13)}</button></div>`).join('') : '<div class="small muted" style="padding:10px">Корзина пуста.</div>'}</div>
      <div class="row" style="justify-content:flex-end;margin-top:12px;gap:8px">${items.length ? '<button class="btn ghost danger" data-tr-all>Очистить всё</button>' : ''}<button class="btn" data-close>Закрыть</button></div></div>`;
  };
  document.body.appendChild(bg); await draw();
  bg.addEventListener('click', async e => {
    if (e.target === bg || e.target.closest('[data-close]')) { bg.remove(); route(); return; }
    const r = e.target.closest('[data-tr-restore]'), d = e.target.closest('[data-tr-del]');
    if (r) { await api.post('/api/trash/restore', { file: r.dataset.trRestore }); toast('Возвращено', 'ok', 2000); draw(); }
    if (d && await confirmBox('Удалить навсегда?', 'Вернуть будет нельзя.', 'Удалить', true)) { await api.post('/api/trash/purge', { file: d.dataset.trDel }); draw(); }
    if (e.target.closest('[data-tr-all]') && await confirmBox('Очистить корзину?', 'Всё удалённое сотрётся навсегда.', 'Очистить', true)) { await api.post('/api/trash/purge', { all: true }); draw(); }
  });
}
document.addEventListener('click', e => { if (e.target.closest('[data-trash]')) trashModal(); });
