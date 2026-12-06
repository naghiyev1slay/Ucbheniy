'use strict';
// Учебный писатель: 00-core. Все файлы делят одно глобальное пространство, порядок задан в index.html
/* Учебный писатель: интерфейс */

// ---------- иконки ----------
const IC = {
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/><path d="m9 12 2 2 4-4"/>',
  calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18M9 16l2 2 4-4"/>',
  archive: '<rect x="2" y="3" width="20" height="5" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8M10 12h4"/>',
  library: '<path d="M4 4v16M8 4v16M12 4l4 16M17 4l3 16"/>',
  bulb: '<path d="M9 18h6M10 22h4M12 2a7 7 0 0 0-4 12.7c.6.5 1 1.3 1 2.1V17h6v-.2c0-.8.4-1.6 1-2.1A7 7 0 0 0 12 2Z"/>',
  alert: '<circle cx="12" cy="12" r="10"/><path d="M12 8v4M12 16h.01"/>',
  beaker: '<path d="M9 3h6M10 3v6L4 20a1 1 0 0 0 .9 1.5h14.2A1 1 0 0 0 20 20l-6-11V3"/><path d="M7 15h10"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  folder: '<path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.7-.9l-.8-1.2A2 2 0 0 0 7.9 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z"/>',
  wand: '<path d="M15 4V2M15 16v-2M8 9h2M20 9h2M17.8 11.8 19 13M15 9h.01M17.8 6.2 19 5M3 21l9-9M12.2 6.2 11 5"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M16 13H8M16 17H8M10 9H8"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
  upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12"/>',
  trash: '<path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
  copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  refresh: '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
  sparkles: '<path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  key: '<circle cx="7.5" cy="15.5" r="5.5"/><path d="m21 2-9.6 9.6M15.5 7.5l3 3L22 7l-3-3"/>',
  pen: '<path d="M12 20h9M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
  open: '<path d="M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
  back: '<path d="M19 12H5M12 19l-7-7 7-7"/>',
  code: '<path d="m16 18 6-6-6-6M8 6l-6 6 6 6"/>',
  book: '<path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/>',
  arrow: '<path d="M5 12h14M12 5l7 7-7 7"/>',
  flask: '<path d="M9 3h6M10 3v6L4.2 19.5A1 1 0 0 0 5.1 21h13.8a1 1 0 0 0 .9-1.5L14 9V3"/><path d="M7 15h10"/>',
  terminal: '<path d="m4 17 6-6-6-6M12 19h8"/>',
  globe: '<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15 15 0 0 1 0 20M12 2a15 15 0 0 0 0 20"/>',
  zip: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M10 3v2M14 5v2M10 7v2M14 9v2M10 11v2M12 15v3"/>',
  layers: '<path d="m12 2 10 5-10 5L2 7Z"/><path d="m2 17 10 5 10-5M2 12l10 5 10-5"/>',
  slides: '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
  play: '<path d="m6 4 14 8-14 8Z"/>',
  up: '<path d="m18 15-6-6-6 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  moon: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  history: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/>',
  ruler: '<path d="M21.3 15.3a2.4 2.4 0 0 1 0 3.4l-2.6 2.6a2.4 2.4 0 0 1-3.4 0L2.7 8.7a2.4 2.4 0 0 1 0-3.4l2.6-2.6a2.4 2.4 0 0 1 3.4 0Z"/><path d="m7.5 10.5 2-2M10.5 13.5l2-2M13.5 16.5l2-2"/>',
  grad: '<path d="M22 10 12 5 2 10l10 5 10-5Z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/>',
  bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
  star: '<path d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z"/>',
  image: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/>',
  check2: '<path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  mic: '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v5"/>',
  eye: '<path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/>',
};
const ic = (n, s) => `<svg class="i" viewBox="0 0 24 24" ${s ? `style="width:${s}px;height:${s}px"` : ''}>${IC[n] || ''}</svg>`;

// ---------- утилиты ----------
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const words = t => (t || '').split(/\s+/).filter(Boolean).length;
const fmt = n => Number(n || 0).toLocaleString('ru-RU');
function money(usd, s) {
  const rate = +((s || S.settings || {}).budget || {}).rate_rub || 0;
  const v = Number(usd || 0);
  if (rate) return Math.round(v * rate).toLocaleString('ru-RU') + ' ₽';
  return '$' + (v < 10 ? v.toFixed(2) : v.toFixed(1));
}
const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
const plural = (n, a, b, c) => { const m = n % 10, h = n % 100; return m === 1 && h !== 11 ? a : m >= 2 && m <= 4 && (h < 10 || h >= 20) ? b : c; };
const when = ts => { const d = new Date(ts * 1000); return d.toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' }) + ', ' + d.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }); };

async function handle(r) {
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || (typeof j.detail === 'string' ? j.detail : j.detail ? 'Некорректный запрос' : '') || ('Ошибка ' + r.status));
  return j;
}
const api = {
  get: u => fetch(u).then(handle),
  del: u => fetch(u, { method: 'DELETE' }).then(handle),
  post: (u, b, signal) => fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Req-Id': cancelOnAbort(signal) }, body: JSON.stringify(b || {}), signal }).then(handle),
  put: (u, b) => fetch(u, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b || {}) }).then(handle),
  patch: (u, b) => fetch(u, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b || {}) }).then(handle),
  upload: async (u, file) => {
    const send = url => { const f = new FormData(); f.append('file', file); return fetch(url, { method: 'POST', body: f }); };
    const r = await send(u);
    if (r.status === 409) {  // скан PDF без текста: спрашиваем, читать ли его через Claude
      const j = await r.clone().json().catch(() => ({}));
      const msg = String(j.detail || j.error || '').replace(/^SCAN:\s*/, '');
      if (await confirmBox('Это скан', msg + ' Распознать?', 'Распознать')) {
        toast('Распознаю скан, это может занять минуту...', '', 6000);
        return send(u + (u.includes('?') ? '&' : '?') + 'ocr=1').then(handle);
      }
      throw new Error('Скан не загружен');
    }
    return handle(r);
  },
};

const newReqId = () => Math.random().toString(36).slice(2) + Date.now().toString(36);
function cancelOnAbort(signal) {
  // «Остановить» обрывает генерацию и на сервере: деньги за недописанный ответ не списываются дальше
  const id = newReqId();
  if (signal) signal.addEventListener('abort', () => { fetch('/api/cancel', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id }) }).catch(() => {}); }, { once: true });
  return id;
}
async function streamPost(url, body, onText, signal) {
  const rid = cancelOnAbort(signal);
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Req-Id': rid }, body: JSON.stringify(body), signal });
  if (!r.ok) { const j = await r.json().catch(() => ({})); throw new Error(j.error || j.detail || ('Ошибка ' + r.status)); }
  const reader = r.body.getReader(), dec = new TextDecoder();
  let acc = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    acc += dec.decode(value, { stream: true });
    onText(acc);
  }
  // служебные метки от сервера
  let warn = null, err = null, info = null;
  acc = acc.replace(/\n*\[\[ИНФО: ([\s\S]*?)\]\]/g, (_, m) => { info = m; return ''; });
  if (info) toast(esc(info), /Проверь/.test(info) ? 'warn' : 'ok', 9000);
  acc = acc.replace(/\n*\[\[ОБРЕЗАНО: ([\s\S]*?)\]\]/g, (_, m) => { warn = warn || m; return ''; });
  acc = acc.replace(/\n*\[\[ОШИБКА: ([\s\S]*?)\]\](?![\s\S]*\]\])/g, (_, m) => { err = m; return ''; });
  S.lastWarn = warn;
  if (warn) toast(warn, 'warn');
  if (err) { const e = new Error(err); e.partial = acc; throw e; }
  return acc;
}

function toast(msg, kind = '', ms = 4200) {
  const el = document.createElement('div');
  el.className = 'toast ' + kind;
  el.innerHTML = `<div style="flex:1">${msg}</div>`;
  $('#toasts').appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; el.style.transition = '.3s'; setTimeout(() => el.remove(), 300); }, ms);
  return el;
}

function confirmBox(title, text, okLabel = 'Да', danger = false) {
  return new Promise(res => {
    const bg = document.createElement('div');
    bg.className = 'modal-bg';
    bg.innerHTML = `<div class="modal"><h2>${esc(title)}</h2><p>${esc(text)}</p>
      <div class="row" style="justify-content:flex-end"><button class="btn" data-r="0">Отмена</button>
      <button class="btn ${danger ? 'stop' : 'primary'}" data-r="1">${esc(okLabel)}</button></div></div>`;
    bg.addEventListener('click', e => { const r = e.target.dataset.r; if (r !== undefined || e.target === bg) { bg.remove(); res(r === '1'); } });
    document.body.appendChild(bg);
    $('[data-r="1"]', bg).focus();
  });
}

function cleanSection(text, heading) {
  const lines = text.trim().split('\n');
  if (!lines.length) return '';
  const first = lines[0].replace(/[#*«»"]/g, '').trim().toLowerCase();
  const h = heading.toLowerCase(), t = h.replace(/^[\d.]+\s*/, '');
  if (first && (first === h || first === t || first.endsWith(t)) && first.length < h.length + 15) lines.shift();
  return lines.join('\n').trim();
}

// ---------- состояние ----------
const WORK_TYPES = [
  ['Курсовой проект', '🛠️'], ['Курсовая работа', '📘'], ['Реферат', '📄'], ['Доклад', '🎤'],
  ['Эссе', '✍️'], ['Отчёт по практике', '🏢'], ['Научная статья', '🔬'], ['Выпускная квалификационная работа', '🎓'],
];
const WORK_OPTS = [
  ['app', 'Программа: исходный код приложения'],
  ['real_sources', 'Реальные источники через поиск'],
  ['listings', 'Фрагменты кода в практической части'], ['appendix_code', 'Приложение с полным кодом'],
  ['tables', 'Таблицы и сравнения'], ['figures', 'Места под рисунки и скриншоты'],
  ['examples', 'Примеры из практики'], ['formulas', 'Формулы и расчёты'],
];
const LAB_OPTS = [
  ['code', 'Код программы'], ['comments', 'Комментарии в коде'], ['tests', 'Примеры запуска и тесты'], ['howto', 'Инструкция по запуску (README)'],
  ['report', 'Отчёт в Word'], ['questions', 'Ответы на контрольные вопросы'], ['screenshots', 'Места под скриншоты в отчёте'],
  ['algorithm', 'Описание алгоритма по шагам'], ['listing', 'Листинг кода в отчёте'],
  ['explain', 'Лёгкое объяснение для Obsidian (.md)'],
];
const TASK_MODELS = [
  ['plan', 'План и список лаб', 'короткие ответы'], ['text', 'Текст работы', 'разделы, правки'], ['code', 'Код', 'программы и лабы'],
  ['report', 'Отчёты по лабам', ''], ['explain', 'Объяснения Obsidian', ''], ['review', 'Проверка качества', 'очередь, выжимки'],
  ['slides', 'Презентации', ''], ['trainer', 'Тренажёр защиты', 'диалог'],
];
const MODEL_PRESETS = [
  { name: 'Всё на основной', set: {} },
  { name: 'Экономно (шлюз)', set: { plan: 'haiku-5.5', review: 'haiku-5.5', explain: 'haiku-5.5', trainer: 'haiku-5.5', slides: 'sonnet-5.5', text: 'sonnet-5.5', report: 'sonnet-5.5', code: 'sonnet-5.5' } },
  { name: 'Максимум качества (шлюз)', set: { text: 'opus-5.5', code: 'opus-5.5', report: 'opus-5.5', slides: 'sonnet-5.5', plan: 'sonnet-5.5', explain: 'sonnet-5.5', review: 'sonnet-5.5', trainer: 'sonnet-5.5' } },
];
const LANGS = ['Python', 'C++', 'C', 'C#', 'Java', 'JavaScript', 'TypeScript', 'Pascal', 'Assembler (MASM)', 'Assembler (NASM)', 'SQL', 'PHP', 'Go', 'Kotlin', 'HTML/CSS', 'Excel', 'Word', 'MATLAB'];
const LEVELS = ['школьник старших классов', 'студент колледжа', 'студент бакалавриата', 'магистрант'];
const S = {
  settings: null, P: null, parsed: { items: [], alloc: {}, order: [] }, tab: 'params', cur: null,
  busy: null, abort: null, newDraft: null, newFile: null, rw: { src: '', out: '', wishes: '' }, chk: '',
  styleAfter: localStorage.getItem('styleAfter') === '1', lastExport: null,
  skip: new Set(), failed: new Set(), follow: true, themes: null, batch: null,
};
