'use strict';
// Учебный писатель: 11-diff-models. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- оценка стоимости ----------
function fmtTok(n) { n = Math.round(n || 0); return n >= 1e6 ? (n / 1e6).toFixed(1).replace('.', ',') + ' млн' : n >= 1000 ? Math.round(n / 1000) + ' тыс.' : String(n); }
function estLabel(r) {
  if (!r || !r.requests) return 'ничего не осталось';
  const base = `≈ ${fmtTok(r.input + r.output)} токенов за ${r.requests} ${plural(r.requests, 'запрос', 'запроса', 'запросов')}`;
  return r.units != null ? `${base}, ≈ ${fmtTok(r.units)} с ключа` : `${base}, ≈ ${money(r.cost)}`;
}

// ---------- отличия между текстами ----------
function lcsOps(a, b, eq = (x, y) => x === y) {
  const n = a.length, m = b.length;
  if (n * m > 4e6) return [...a.map(v => ({ t: '-', v })), ...b.map(v => ({ t: '+', v }))];
  const dp = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) dp[i][j] = eq(a[i], b[j]) ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
  const ops = []; let i = 0, j = 0;
  while (i < n && j < m) {
    if (eq(a[i], b[j])) { ops.push({ t: '=', v: a[i] }); i++; j++; }
    else if (dp[i + 1][j] >= dp[i][j + 1]) ops.push({ t: '-', v: a[i++] });
    else ops.push({ t: '+', v: b[j++] });
  }
  while (i < n) ops.push({ t: '-', v: a[i++] });
  while (j < m) ops.push({ t: '+', v: b[j++] });
  return ops;
}
function diffText(a, b) {
  // сначала по предложениям, потом внутри изменённых кусков по словам
  const sent = t => (t || '').match(/[^.!?\n]+[.!?]*\s*|\n+/g) || [];
  const sops = lcsOps(sent(a), sent(b), (x, y) => x.trim() === y.trim());
  const ops = []; let k = 0;
  while (k < sops.length) {
    if (sops[k].t === '=') { ops.push(sops[k]); k++; continue; }
    let del = '', add = '';
    while (k < sops.length && sops[k].t !== '=') { if (sops[k].t === '-') del += sops[k].v; else add += sops[k].v; k++; }
    if (del && add) lcsOps(del.split(/(\s+)/), add.split(/(\s+)/)).forEach(o => ops.push(o));
    else ops.push({ t: del ? '-' : '+', v: del || add });
  }
  const cnt = t => ops.filter(o => o.t === t).reduce((s, o) => s + words(o.v), 0);
  const same = cnt('='), removed = cnt('-'), added = cnt('+');
  return { ops, same, removed, added, changed: Math.round((removed + added) / Math.max(1, same * 2 + removed + added) * 100) };
}
function renderDiffInline(ops) { return ops.map(o => o.t === '=' ? esc(o.v) : `<span class="d-${o.t === '+' ? 'add' : 'del'}">${esc(o.v)}</span>`).join(''); }
function renderDiffSide(ops, side) { return ops.map(o => o.t === '=' ? esc(o.v) : (side === 'old' && o.t === '-') ? `<span class="d-del" style="text-decoration:none">${esc(o.v)}</span>` : (side === 'new' && o.t === '+') ? `<span class="d-add">${esc(o.v)}</span>` : '').join(''); }
function diffBadges(d) { return `<span class="badge">изменено ≈ ${d.changed}%</span> <span class="badge ok">+${fmt(d.added)} сл.</span> <span class="badge warn">−${fmt(d.removed)} сл.</span>`; }

// ---------- вариант Б ----------
async function variantModal(h) {
  const P = S.P, cur = P.sections[h] || '';
  if (S.busy) return;
  const bg = document.createElement('div');
  bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(1300px,97vw);max-height:calc(var(--vh)*94);display:flex;flex-direction:column;gap:12px">
    <div class="row"><h2>${ic('copy')} Вариант Б: ${esc(h)}</h2><span class="spacer"></span><span id="v-stat"></span><button class="btn ghost sm" data-close>${ic('x', 16)}</button></div>
    <div class="row"><input class="in" id="v-wish" placeholder="Чем вариант Б должен отличаться? Например: больше примеров, проще язык, другой порядок" style="flex:1"><button class="btn primary" id="v-go">${ic('sparkles')}Написать вариант Б</button>
      <label class="switch small"><input type="checkbox" id="v-diff" checked><i></i>Подсветить отличия</label></div>
    <div class="cmp"><div><div class="row small muted" style="margin-bottom:6px"><b>Сейчас</b><span class="spacer"></span><span id="v-a"></span></div><div class="hl" id="v-left"></div></div>
      <div><div class="row small muted" style="margin-bottom:6px"><b>Вариант Б</b><span class="spacer"></span><span id="v-b"></span></div><div class="hl" id="v-right"><span class="muted">Нажми «Написать вариант Б».</span></div></div></div>
    <div class="row"><span class="small muted">Текущий текст в любом случае сохранится в «Истории».</span><span class="spacer"></span>
      <button class="btn" data-close>Оставить текущий</button><button class="btn primary" id="v-take" disabled>${ic('check')}Взять вариант Б</button></div></div>`;
  document.body.appendChild(bg);
  let variant = '', ctrl = null;
  const left = $('#v-left', bg), right = $('#v-right', bg);
  const target = S.parsed.alloc[h];
  const info = async (t, el) => { if (!t.trim()) return; const r = await api.post('/api/stamps', { text: t }); el.innerHTML = `${fmt(words(t))}${target ? ' / ' + fmt(target) : ''} слов · штампов ${r.hits}`; };
  const draw = () => {
    if (variant && $('#v-diff', bg).checked) {
      const d = diffText(cur, variant);
      left.innerHTML = renderDiffSide(d.ops, 'old'); right.innerHTML = renderDiffSide(d.ops, 'new');
      $('#v-stat', bg).innerHTML = diffBadges(d);
    } else { left.textContent = cur; if (variant) right.textContent = variant; $('#v-stat', bg).innerHTML = ''; }
  };
  draw(); info(cur, $('#v-a', bg));
  $('#v-diff', bg).onchange = draw;
  $('#v-go', bg).onclick = async () => {
    const b = $('#v-go', bg);
    if (ctrl) { ctrl.abort(); return; }
    await saveNow();
    ctrl = new AbortController(); S.busy = 'variant';
    b.className = 'btn stop'; b.innerHTML = ic('stop') + 'Остановить';
    try {
      const wish = [$('#v-wish', bg).value, P.section_wishes[h]].filter(Boolean).join('. ');
      variant = await streamPost('/api/stream/section', { project_id: P.id, heading: h, variant: true, wishes: wish }, t => { right.textContent = t; }, ctrl.signal);
      variant = await cleanText(cleanSection(variant, h), ['sources', 'defs'].includes(it_kind(h)));
      draw(); info(variant, $('#v-b', bg)); $('#v-take', bg).disabled = false;
    } catch (e) { if (e.name !== 'AbortError') toast(esc(e.message), 'err', 6000); }
    finally { ctrl = null; S.busy = null; b.className = 'btn primary'; b.innerHTML = ic('sparkles') + 'Ещё вариант'; refreshFoot(); }
  };
  $('#v-take', bg).onclick = async () => {
    snap('project', P.id, 'sections:' + h, cur, 'до замены вариантом Б');
    P.sections[h] = variant; await saveNow(); bg.remove(); renderToc(); renderEditor(); toast('Взят вариант Б. Прошлый текст лежит в «Истории».', 'ok', 4000);
  };
  bg.addEventListener('click', e => { if (e.target === bg || e.target.closest('[data-close]')) { ctrl && ctrl.abort(); bg.remove(); } });
}


// ---------- модели ----------
function bindModels(s) {
  const card = $('#models-card'); if (!card) return;
  const msg = (t, ok) => { $('#m-msg').innerHTML = `<span style="color:${ok ? 'var(--ok)' : 'var(--err)'}">${esc(t)}</span>`; };
  const saveMain = debounce(async el => { if (!el.value.trim()) return; await api.put('/api/settings', { [el.dataset.mk]: el.value.trim() }); s[el.dataset.mk] = el.value.trim(); toast('Модель сохранена', 'ok', 1500); refreshFoot(); }, 700);
  const saveTasks = debounce(async () => {
    const tm = {}; $$('[data-tm]', card).forEach(x => tm[x.dataset.tm] = x.value.trim());
    await api.put('/api/settings', { task_models: tm }); s.task_models = tm; toast('Модели по задачам сохранены', 'ok', 1500);
  }, 700);
  card.addEventListener('input', e => { if (e.target.dataset.mk) saveMain(e.target); if (e.target.dataset.tm !== undefined) saveTasks(); });
  if ($('#m-auto')) $('#m-auto').onclick = async () => {
    const b = $('#m-auto'); b.disabled = true; b.innerHTML = '<span class="spin"></span>Проверяю модели...';
    try {
      const r = await api.post('/api/models/autodetect', {});
      msg(r.message, r.ok);
      if (r.ok) {
        const manual = Object.values(s.task_models || {}).some(Boolean);
        const lines = Object.entries(r.task_models).map(([k, v]) => `${k}: ${v}`).join(', ');
        const replace = manual ? await confirmBox('Заменить твой выбор?', `У тебя уже выбраны модели по задачам. Предложение: ${lines}. Заменить всё или заполнить только пустые?`, 'Заменить всё') : true;
        const r2 = await api.post('/api/models/autodetect', { apply: true, replace_all: replace });
        const st = await api.get('/api/settings'); s.task_models = st.task_models; s.model = st.model; s.style_model = st.style_model;
        $$('[data-tm]', card).forEach(x => x.value = s.task_models[x.dataset.tm] || ''); $('#m1').value = s.model; $('#m2').value = s.style_model;
        msg(replace ? 'Модели заменены' : 'Заполнены только пустые задачи, твой выбор сохранён', true); refreshFoot(); void r2;
      }
    } catch (e) { msg(e.message, false); }
    finally { b.disabled = false; b.innerHTML = ic('sparkles', 14) + 'Подобрать автоматически'; }
  };
  card.addEventListener('click', async e => {
    const pr = e.target.closest('[data-preset]');
    if (pr) { const p = MODEL_PRESETS[+pr.dataset.preset]; $$('[data-tm]', card).forEach(x => x.value = p.set[x.dataset.tm] || ''); saveTasks(); return; }
    const t = e.target.closest('[data-mtest],[data-mtest-task]'); if (!t) return;
    const inp = t.dataset.mtest ? $('#' + t.dataset.mtest) : $(`[data-tm="${t.dataset.mtestTask}"]`, card);
    const model = inp.value.trim() || s.model;
    t.disabled = true; t.innerHTML = '<span class="spin"></span>';
    const r = await api.post('/api/settings/test', { model });
    msg(r.message, r.ok); t.disabled = false; t.innerHTML = ic('check', 14); refreshFoot();
  });
}
