// Паспорт проекта и форма «Нужно от тебя». Паспорт составляется одним запросом перед написанием и
// подкладывается в каждый промпт раздела, поэтому разделы не спорят: один стек, одни имена, один пример.
const PASS_FIELDS = [['stack', 'Стек'], ['entities', 'Сущности'], ['routes', 'Маршруты и экраны'], ['names', 'Имена в коде'],
  ['example', 'Сквозной пример'], ['numbers', 'Ожидаемые числа'], ['terms', 'Написание терминов']];

function drawPassport() {
  const el = $('#passport-line'); if (!el || !S.P) return;
  const ps = S.P.passport || {}, need = (ps.need || []).filter(f => !String(f.value || '').trim());
  el.innerHTML = ps.at
    ? `<button class="pass-line" id="pass-open"><span>${ic('list', 14)}Паспорт проекта</span>${need.length ? `<b class="w-warn">Нужно от тебя: ${need.length}</b>` : '<span class="muted">подключён</span>'}</button>`
    : `<button class="pass-line" id="pass-open"><span>${ic('list', 14)}Паспорт проекта</span><span class="muted">составлю перед написанием</span></button>`;
  $('#pass-open', el).onclick = () => ps.at ? passportModal() : ensurePassport(true);
}

async function ensurePassport(open = false) {
  if (!(S.P.plan || '').trim()) { toast('Сначала нужен план работы', 'warn'); return false; }
  const t = toast('Составляю паспорт проекта: стек, имена, сквозной пример...', '', 60000);
  try {
    await saveNow();
    S.P.passport = await api.post(`/api/projects/${S.P.id}/passport`, {});
    drawPassport(); renderToc();
    const need = (S.P.passport.need || []).length;
    if (t && t.remove) t.remove();
    if (need) toast(`Паспорт готов. Для ${need} ${plural(need, 'места', 'мест', 'мест')} нужны твои данные: эти разделы подождут, остальное пишу`, 'warn', 6000);
    if (open) passportModal();
    return true;
  } catch (e) {
    if (t && t.remove) t.remove();
    toast('Паспорт не составился: ' + esc(e.message) + '. Пишу без него', 'warn', 5000);
    return true;  // без паспорта работа всё равно пишется
  }
}

function passportModal(focusNeed = false) {
  const ps = JSON.parse(JSON.stringify(S.P.passport || {}));
  const bg = document.createElement('div');
  bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(760px,94vw);max-height:calc(var(--vh)*90);overflow:auto">
    <div class="row"><h2>Паспорт проекта</h2><span class="spacer"></span><button class="btn ghost sm" data-close>${ic('x', 16)}</button></div>
    <p class="small muted">Эти решения держатся во всех разделах. Поправь, если что-то не так.</p>
    ${(ps.need || []).length ? `<div class="card" style="margin:10px 0;border-color:var(--warn)"><h3 style="margin:0 0 8px">Нужно от тебя</h3>
      <p class="small muted" style="margin:0 0 8px">Только реальные данные: пока поле пустое, раздел ждёт и не пишется.</p>
      ${ps.need.map((f, i) => `<label class="f"><span>${esc(f.label)} <em>${esc(f.section)}</em></span>
        <textarea class="ta" rows="2" data-need="${i}" placeholder="${esc(f.hint || '')}">${esc(f.value || '')}</textarea></label>`).join('')}</div>` : ''}
    <div class="grid" style="gap:8px">${PASS_FIELDS.map(([k, n]) => `<label class="f"><span>${n}</span><textarea class="ta" rows="2" data-pk="${k}">${esc(ps[k] || '')}</textarea></label>`).join('')}</div>
    <details style="margin-top:10px"><summary class="small muted">Для продвинутых: JSON</summary><textarea class="ta mono" rows="10" id="pass-json">${esc(JSON.stringify(ps, null, 1))}</textarea></details>
    <div class="row" style="margin-top:12px;gap:8px"><button class="btn ghost" id="pass-redo">${ic('refresh', 15)}Составить заново</button><span class="spacer"></span>
      <button class="btn primary" id="pass-save">Сохранить</button></div></div>`;
  document.body.appendChild(bg);
  if (focusNeed) { const f = $('[data-need]', bg); if (f) f.focus(); }
  bg.addEventListener('click', async e => {
    if (e.target === bg || e.target.closest('[data-close]')) bg.remove();
    if (e.target.closest('#pass-redo')) { bg.remove(); await ensurePassport(true); }
    if (e.target.closest('#pass-save')) {
      let out = ps;
      const det = $('details', bg);
      if (det.open) { try { out = JSON.parse($('#pass-json', bg).value); } catch { toast('В JSON ошибка', 'err'); return; } }
      else {
        $$('[data-pk]', bg).forEach(x => { out[x.dataset.pk] = x.value; });
        $$('[data-need]', bg).forEach(x => { out.need[+x.dataset.need].value = x.value; });
      }
      S.P.passport = out; await saveNow(); bg.remove(); drawPassport(); renderToc();
      toast('Паспорт сохранён. Разделы с новыми данными можно писать', 'ok', 2500);
    }
  });
}
