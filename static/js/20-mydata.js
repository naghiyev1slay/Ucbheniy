// «Мои данные»: профиль студента и образцы работ на одном экране, заполняются один раз.
// Отсюда берутся титульники, шапки статей, свойства файлов и оформление.
async function renderMyData() {
  const [F, SM] = await Promise.all([api.get('/api/profile/fields'), api.get('/api/samples')]);
  const pr = F.profile || {};
  const filled = F.fields.filter(f => f.required && String(pr[f.key] || '').trim()).length, req = F.fields.filter(f => f.required).length;
  main().innerHTML = `<div class="page"><div class="ph"><div class="name">Мои данные</div></div>
    <p class="muted" style="margin:-6px 0 18px">Заполняется один раз. Отсюда берутся титульники, шапки статей и свойства файлов.</p>
    <div class="card"><div class="card-h"><div><h2>Профиль студента</h2><p>Обязательные отмечены звёздочкой: без них приложение предупредит до генерации.</p></div>
      <span class="badge ${filled === req ? 'ok' : 'warn'}">${filled} из ${req} обязательных</span></div>
      <div class="grid g2" style="gap:10px">${F.fields.map(f => `<label class="f"><span>${esc(f.label)}${f.required ? ' <b style="color:var(--err)">*</b>' : ''}
        <em data-btip="${esc('Куда: ' + f.where)}">?</em></span><input class="in" data-pf="${f.key}" value="${esc(pr[f.key] || '')}"></label>`).join('')}</div>
      <div class="grid g2" style="gap:10px;margin-top:10px">
        <label class="f"><span>Как подписать</span><select class="in" data-pf="gender"><option value="" ${pr.gender !== 'f' ? 'selected' : ''}>Выполнил: студент</option><option value="f" ${pr.gender === 'f' ? 'selected' : ''}>Выполнила: студентка</option></select></label>
        <label class="f"><span>Город и год внизу титульника</span><select class="in" data-pf="city_comma"><option value="" ${!pr.city_comma ? 'selected' : ''}>«Краснодар 2026» (ГОСТ 7.32)</option><option value="1" ${pr.city_comma ? 'selected' : ''}>«Краснодар, 2026»</option></select></label></div>
      <div class="row" style="margin-top:12px"><span class="small muted" id="pf-msg"></span><span class="spacer"></span><button class="btn primary" id="pf-save">Сохранить</button></div></div>
    <div class="card"><div class="card-h"><div><h2>Образцы</h2><p>По одному на тип работы. Берётся форма, а не текст, иначе антиплагиат найдёт совпадения с твоей же работой.</p></div></div>
      <div class="sample-grid">${SM.slots.map(s => sampleCard(s)).join('')}</div></div></div>`;
  $('#pf-save').onclick = async () => {
    const profile = {}; $$('[data-pf]').forEach(x => { profile[x.dataset.pf] = x.dataset.pf === 'city_comma' ? !!x.value : x.value.trim(); });
    S.settings = await api.put('/api/settings', { profile });
    toast('Профиль сохранён', 'ok', 1800); renderMyData();
  };
  main().onclick = async e => {
    const up = e.target.closest('[data-sup]'), del = e.target.closest('[data-sdel]');
    if (up) {
      const inp = document.createElement('input'); inp.type = 'file'; inp.accept = up.dataset.ext;
      inp.onchange = async () => {
        if (!inp.files[0]) return;
        try { await api.upload(`/api/samples/${up.dataset.sup}`, inp.files[0]); toast('Образец загружен', 'ok', 1800); renderMyData(); }
        catch (er) { toast(esc(er.message), 'err'); }
      };
      inp.click();
    }
    if (del && await confirmBox('Убрать образец?', 'Приложение вернётся к встроенному шаблону.', 'Убрать')) { await api.del(`/api/samples/${del.dataset.sdel}`); renderMyData(); }
  };
}

function sampleCard(s) {
  const m = s.sample;
  const info = !m ? '' : [m.name, m.has_title ? 'есть титульник' : '', (m.structure || []).length ? `разделов: ${m.structure.length}` : '',
    m.design && m.design.slides ? `слайдов: ${m.design.slides}` : '', m.chars ? `${fmt(m.chars)} знаков` : ''].filter(Boolean).join(' · ');
  return `<div class="sample-card ${m ? 'on' : ''}"><div class="row"><b>${esc(s.label)}</b><span class="spacer"></span><span class="badge ${m ? 'ok' : ''}">${m ? 'загружен' : 'пусто'}</span></div>
    <div class="small muted" style="margin:4px 0 8px">${esc(s.takes)}</div>
    ${m ? `<div class="small" style="margin-bottom:8px">${esc(info)}</div>` : '<div class="small muted" style="margin-bottom:8px">Без образца берётся встроенный шаблон</div>'}
    <div class="row" style="gap:6px"><button class="btn sm" data-sup="${s.slot}" data-ext="${s.ext.join(',')}">${ic('upload', 14)}${m ? 'Заменить' : 'Загрузить'}</button>
      ${m ? `<button class="btn sm ghost" data-sdel="${s.slot}">${ic('x', 14)}</button>` : ''}</div></div>`;
}
