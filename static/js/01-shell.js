'use strict';
// Учебный писатель: 01-shell. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- оболочка ----------
const NAV = [
  ['#/home', 'grid', 'Главная'],
  ['#/works', 'folder', 'Мои работы'],
  ['#/labs', 'flask', 'Лабораторные'],
  ['#/decks', 'slides', 'Презентации'],
  ['#/knowledge', 'library', 'База знаний'],
  ['#/quality', 'shield', 'Проверка качества'],
  ['#/planner', 'calendar', 'Планировщик'],
  ['#/archive', 'archive', 'Архив'],
  ['sep'],
  ['#/settings', 'sliders', 'Настройки'],
];
// редкие разделы не удалены, а собраны во вкладки внутри своих страниц: из постоянного поля зрения они ушли
const HUBS = {
  '#/labs': [['#/labs', 'Лабораторные'], ['#/batches', 'Лабы extra: пакет из методички']],
  '#/knowledge': [['#/knowledge', 'Мышечная память и мой стиль'], ['#/refs', 'Сданные и эталоны'], ['#/templates', 'Шаблоны']],
  '#/quality': [['#/quality', 'Центр качества'], ['#/format', 'Оформление .docx'], ['#/check', 'Штампы'], ['#/rewrite', 'Переписать и перевести']],
  '#/planner': [['#/planner', 'Центр задач'], ['#/deadlines', 'Дедлайны'], ['#/queue', 'Очередь на ночь']],
  '#/archive': [['#/archive', 'Сданные работы'], ['#/archive/trash', 'Корзина'], ['#/archive/backups', 'Резервные копии']],
  '#/settings': [['#/settings', 'Основные'], ['#/prompts', 'Промпты'], ['#/ailab', 'AI-лаборатория']],
};
const hubOf = h => { const base = h.split('?')[0]; for (const [k, tabs] of Object.entries(HUBS)) if (tabs.some(([t]) => base === t || base.startsWith(t + '/'))) return k;
  if (/^#\/(p|new)\//.test(h) || h.startsWith('#/new')) return '#/works'; if (h.startsWith('#/lab/') || h.startsWith('#/batch/')) return '#/labs'; if (h.startsWith('#/deck/')) return '#/decks'; return null; };
function addHubTabs(h) {
  const hub = hubOf(h), tabs = HUBS[hub]; if (!tabs) return;
  const base = h.split('?')[0];
  if (!tabs.some(([t]) => base === t || (t !== hub && base.startsWith(t)) || base.startsWith(t + '/'))) return;
  const page = $('#main .page'); if (!page || $('.hub-tabs', page)) return;
  const cur = [...tabs].reverse().find(([t]) => base === t || base.startsWith(t + '/')) || tabs[0];
  page.insertAdjacentHTML('afterbegin', `<div class="hub-tabs">${tabs.map(([t, n]) => `<a href="${t}" class="${cur[0] === t ? 'on' : ''}">${n}</a>`).join('')}</div>`);
}
function applyThemeIcon() {
  const dark = document.documentElement.dataset.theme === 'dark';
  const b = $('#theme-toggle'); if (b) b.innerHTML = ic(dark ? 'sun' : 'moon', 16);
}
function renderShell() {
  applyThemeIcon();
  $('#theme-toggle').onclick = () => {
    const dark = document.documentElement.dataset.theme !== 'dark';
    if (dark) document.documentElement.dataset.theme = 'dark'; else delete document.documentElement.dataset.theme;
    try { localStorage.setItem('theme', dark ? 'dark' : 'light'); } catch {}
    applyThemeIcon();
  };
  $('#logo').innerHTML = ic('pen', 19);
  $('#nav-new').innerHTML = ic('plus') + 'Новая работа';
  if (!$('#search-btn')) $('#nav-new').insertAdjacentHTML('afterend', `<button class="btn ghost" id="search-btn" style="margin-top:8px;justify-content:flex-start;color:var(--muted)">${ic('search')}Поиск <span class="small" style="margin-left:auto;opacity:.7">Ctrl+K</span></button>`);
  $('#search-btn').onclick = searchModal;
  $('#nav').innerHTML = NAV.map(n => n[0] === 'sep' ? '<div class="sep"></div>' :
    `<a href="${n[0]}" data-nav="${n[0]}">${ic(n[1])}${n[2]}</a>`).join('');
}
function setActiveNav(h) {
  const hub = hubOf(h);
  $$('#nav a').forEach(a => a.classList.toggle('active', hub ? a.dataset.nav === hub : h.split('?')[0].startsWith(a.dataset.nav)));
}
async function refreshFoot() {
  renderActivity && renderActivity();
  try { S.settings = await api.get('/api/settings'); } catch { return; }
  const s = S.settings, m0 = s.models.find(x => x.id === s.model);
  const m = { label: (s.provider === 'octava' ? 'OctavApi · ' : '') + (m0 ? m0.label : /opus/i.test(s.model) ? 'Claude Opus 5.5' : s.model) };
  let sp = null; try { sp = await api.get('/api/usage'); } catch {}
  const lim = +(s.budget.limit_usd || 0), mon = sp ? sp.month : 0;
  const R = s.reseller || {};
  if (R.enabled && sp) {
    const used = sp.units_used || 0, bal = +R.balance || 0, left = Math.max(0, bal - used);
    $('#side-foot').innerHTML = `
    <div class="row" style="margin-bottom:6px"><span><span class="dot ${s.has_key ? 'on' : 'off'}"></span>${s.has_key ? 'Ключ посредника' : 'Нет API-ключа'}</span></div>
    <div style="margin-bottom:8px">${esc(m ? m.label.split(' (')[0] : s.model)}</div>
    <a href="#/settings" style="color:inherit;display:block">
    <div class="row"><span>Потрачено</span><b>${fmt(Math.round(used))}</b></div>
    <div class="row"><span>Осталось</span><b style="color:${left < bal * 0.1 ? 'var(--err)' : 'inherit'}">${fmt(Math.round(left))}</b></div>
    ${bal ? `<div class="bar" style="margin-top:6px"><i style="width:${Math.min(100, used / bal * 100)}%;${used / bal > 0.9 ? 'background:var(--err)' : used / bal > 0.7 ? 'background:var(--warn)' : ''}"></i></div>` : ''}</a>`;
    return;
  }
  const RT = s.routing || {}, auto = s.provider === 'octava' && RT.on && (RT.catalog || []).length;
  if (!auto) window.UW_MODEL = '';
  const modelLine = auto
    ? `<label class="foot-model" data-btip="Автоподбор: модель выбирается по типу задачи. Здесь можно на время закрепить одну модель для всех операций"><span>Модель</span><select id="foot-model">${['', ...RT.catalog].map(v => `<option value="${esc(v)}" ${v === (window.UW_MODEL || '') ? 'selected' : ''}>${esc(v || 'авто по задаче')}</option>`).join('')}</select></label>`
    : esc(m ? m.label.split(' (')[0] : s.model);
  $('#side-foot').innerHTML = `
    <div class="row" style="margin-bottom:6px"><span><span class="dot ${s.has_key ? 'on' : 'off'}"></span>${s.has_key ? 'Ключ подключён' : 'Нет API-ключа'}</span></div>
    <div style="margin-bottom:8px">${modelLine}</div>
    <a href="#/settings" style="color:inherit;display:block">
    <div class="row"><span>Сегодня</span><b>${money(sp ? sp.today : 0, s)}</b></div>
    <div class="row"><span>За месяц</span><b>${money(mon, s)}${lim ? ` / ${money(lim, s)}` : ''}</b></div>
    ${lim ? `<div class="bar" style="margin-top:6px"><i style="width:${Math.min(100, mon / lim * 100)}%;${mon >= lim ? 'background:var(--err)' : mon / lim > 0.8 ? 'background:var(--warn)' : ''}"></i></div>` : ''}</a>`;
  const fm = $('#foot-model');
  if (fm) fm.onchange = e => { window.UW_MODEL = e.target.value; toast(e.target.value ? `Все операции идут через ${esc(e.target.value)}, пока не вернёшь «авто»` : 'Снова автоподбор по задаче', 'ok', 3500); };
}

const main = () => $('#main');

// ---------- маршрутизация ----------
async function route() {
  const h = location.hash || (((S.settings && S.settings.persona) || {}).start === 'works' ? '#/works' : '#/home');
  document.documentElement.dataset.notips = ((S.settings && S.settings.persona) || {}).tips === false ? '1' : '';
  setActiveNav(h);
  const parts = h.split('/');
  const sameDoc = (parts[1] === 'p' && S.P && parts[2] === S.P.id) || (parts[1] === 'lab' && S.L && parts[2] === S.L.id) ||
    (parts[1] === 'deck' && S.D && parts[2] === S.D.id);
  if (S.busy && !sameDoc) {
    const cur = S.P ? { kind: 'p', doc: S.P, snap: S.Psnap } : S.L ? { kind: 'l', doc: S.L, snap: S.Lsnap } : S.D ? { kind: 'd', doc: S.D, snap: null } : null;
    if (cur && (!S.bg || S.bg.doc !== cur.doc)) {
      S.bg = { ...cur, key: cur.kind + ':' + cur.doc.id, href: S.lastHash || '#/home', busy: S.busy };
      toast('Работа продолжается в фоне и сохранится сама. Вернуться можно кнопкой внизу.', '', 4000);
    } else if (cur && S.bg && S.bg.doc === cur.doc) S.bg.snap = cur.snap;
  }
  S.lastHash = h;
  main().onclick = null; main().ondragstart = null; main().ondragend = null;
  setTimeout(drawBg, 0);
  try {
    if (parts[1] !== 'lab') S.L = null;
    if (parts[1] !== 'deck') S.D = null;
    if (parts[1] === 'p') await openProject(parts[2], parts[3] || 'params');
    else if (parts[1] === 'labs') await renderLabs();
    else if (parts[1] === 'batches') await renderBatches();
    else if (parts[1] === 'batch') await openBatch(parts[2], parts[3] || 'setup');
    else if (parts[1] === 'decks') await renderDecks();
    else if (parts[1] === 'templates') await renderTemplates();
    else if (parts[1] === 'refs') await renderRefs();
    else if (parts[1] === 'queue') await renderQueue();
    else if (parts[1] === 'format') renderFormat();
    else if (parts[1] === 'deadlines') await renderDeadlines();
    else if (parts[1] === 'deck') await openDeck(parts[2]);
    else if (parts[1] === 'lab') await openLab(parts[2], parts[3] || 'task');
    else if (parts[1] === 'new') renderNew();
    else if (parts[1] === 'rewrite') renderRewrite();
    else if (parts[1] === 'check') renderCheck();
    else if (parts[1] === 'prompts') await renderPrompts();
    else if (parts[1] === 'settings') await renderSettings();
    else if (parts[1].startsWith('works')) await renderWorks();
    else if (parts[1].startsWith('planner')) await renderPlanner();
    else if (parts[1].startsWith('quality')) await renderQuality();
    else if (parts[1].startsWith('knowledge')) await renderKnowledge();
    else if (parts[1].startsWith('archive')) await renderArchive(parts[2] || '');
    else if (parts[1].startsWith('ailab')) await renderAiLab();
    else await renderHome();
    addHubTabs(h);
  } catch (e) { toast(esc(e.message), 'err'); }
}
