'use strict';
// Учебный писатель: 01-shell. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- оболочка ----------
// 2.5: основные разделы сверху, личное ниже. Остальные страницы живут вкладками внутри разделов
// [ключ раздела, адрес, значок, подпись, группа]
const NAV = [
  ['#/new', '#/new', 'plus', 'Создать', 'create'],
  ['#/home', '#/home', 'home', 'Главная', 'main'],
  ['#/works', '#/works', 'folder', 'Мои работы', 'main'],
  ['#/tools', '#/toolkit', 'tool', 'Инструменты', 'main'],
  ['#/quality', '#/quality', 'shield', 'Качество', 'main'],
  ['#/mydata', '#/mydata', 'user', 'Мои данные', 'me'],
  ['#/knowledge', '#/knowledge', 'library', 'База знаний', 'me'],
  ['#/settings', '#/settings', 'gear', 'Настройки', 'me'],
];
const NAV_GROUPS = { me: 'Личное' };
const HUBS = {
  '#/new': [['#/new', 'Новая работа']],
  '#/home': [['#/home', 'Сводка']],
  '#/works': [['#/works', 'Работы'], ['#/labs', 'Лабораторные'], ['#/decks', 'Презентации'], ['#/planner', 'Доска задач'],
    ['#/deadlines', 'Дедлайны'], ['#/archive', 'Сданные'], ['#/archive/trash', 'Корзина']],
  '#/tools': [['#/toolkit', 'Учебные инструменты'], ['#/rewrite', 'Переписать и перевести'], ['#/batches', 'Пакет лаб из методички'], ['#/queue', 'Очередь на ночь'], ['#/format', 'Оформление .docx'], ['#/check', 'Штампы']],
  '#/quality': [['#/quality', 'Проверка']],
  '#/mydata': [['#/mydata', 'Профиль и образцы']],
  '#/knowledge': [['#/knowledge', 'Память и стиль'], ['#/refs', 'Сданные и эталоны'], ['#/templates', 'Шаблоны'], ['#/prompts', 'Промпты']],
  '#/settings': [['#/settings', 'Настройки'], ['#/ailab', 'AI-лаборатория'], ['#/archive/backups', 'Резервные копии']],
};
// самая длинная подходящая вкладка: «#/archive/backups» относится к настройкам, а не к «Сданным»
function hubTab(h) {
  const base = h.split('?')[0]; let best = null;
  for (const [hub, tabs] of Object.entries(HUBS)) for (const [t] of tabs)
    if ((base === t || base.startsWith(t + '/')) && (!best || t.length > best.tab.length)) best = { hub, tab: t };
  return best;
}
const hubOf = h => { const b = hubTab(h); if (b) return b.hub;
  if (/^#\/(p|new)\//.test(h) || h.startsWith('#/lab/') || h.startsWith('#/deck/')) return '#/works';
  if (h.startsWith('#/batch/')) return '#/tools'; return null; };
function addHubTabs(h) {
  const b = hubTab(h); if (!b) return;
  const tabs = HUBS[b.hub]; if (!tabs || tabs.length < 2) return;
  const page = $('#main .page'); if (!page || $('.hub-tabs', page)) return;
  page.insertAdjacentHTML('afterbegin', `<nav class="hub-tabs" aria-label="Вкладки раздела">${tabs.map(([t, n]) => `<a href="${t}" class="${b.tab === t ? 'on' : ''}">${n}</a>`).join('')}</nav>`);
}
function applyThemeIcon() {
  const b = $('#theme-toggle'); if (!b) return;
  const dark = isDark();
  b.innerHTML = ic(dark ? 'sun' : 'moon', 16);
  b.dataset.ntip = dark ? 'Светлая тема' : 'Тёмная тема';
  b.setAttribute('aria-label', b.dataset.ntip);
}
function sideMini() { return document.documentElement.dataset.side === 'mini' || (innerWidth <= 900 && document.documentElement.dataset.side !== 'full'); }
function applySideIcon() {
  const b = $('#side-collapse'); if (!b) return;
  const mini = sideMini();
  b.innerHTML = ic(mini ? 'panelOpen' : 'panelClose', 17);
  b.dataset.ntip = mini ? 'Развернуть панель' : 'Свернуть панель';
  b.setAttribute('aria-label', b.dataset.ntip);
}
function toggleSide() {
  const d = document.documentElement.dataset, mini = sideMini();
  if (mini) { if (innerWidth <= 900) d.side = 'full'; else delete d.side; }
  else d.side = 'mini';
  try { localStorage.setItem('side', d.side || ''); } catch {}
  applySideIcon();
}
function renderShell() {
  applyThemeIcon(); applySideIcon();
  $('#theme-toggle').onclick = () => toggleScheme();
  $('#side-collapse').onclick = toggleSide;
  addEventListener('resize', debounce(applySideIcon, 150));
  $('#logo').innerHTML = ic('pen', 18);
  $('#search-btn').innerHTML = `${ic('search', 16)}<span>Поиск и команды</span><kbd>Ctrl K</kbd>`;
  $('#search-btn').onclick = () => searchModal();
  $('#search-btn').dataset.ntip = 'Поиск и команды (Ctrl+K)';
  let grp = null;
  $('#nav').innerHTML = NAV.map(([key, href, icon, label, g]) => {
    let pre = '';
    if (g !== grp) { if (NAV_GROUPS[g]) pre = `<div class="nav-label">${NAV_GROUPS[g]}</div>`; grp = g; }
    return pre + `<a href="${href}" data-nav="${key}" data-ntip="${label}" class="${g === 'create' ? 'nav-create' : ''}">${ic(icon)}<span class="lbl">${label}</span></a>`;
  }).join('');
}
function setActiveNav(h) {
  const hub = hubOf(h);
  $$('#nav a').forEach(a => a.classList.toggle('active', hub ? a.dataset.nav === hub : h.split('?')[0].startsWith(a.dataset.nav)));
}
async function refreshFoot() {
  renderActivity && renderActivity();
  try { S.settings = await api.get('/api/settings'); } catch { return; }
  const s = S.settings, m0 = s.models.find(x => x.id === s.model);
  const ms = $('#side-mini-status');
  if (ms) { ms.innerHTML = `<span class="dot ${s.has_key ? 'on' : 'off'}" style="margin:0"></span>`; ms.dataset.ntip = s.has_key ? 'Ключ подключён' : 'Нет API-ключа'; }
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
    else if (parts[1] === 'mydata') await renderMyData();
    else if (parts[1] === 'toolkit') await renderToolkit(parts[2] || '');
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
