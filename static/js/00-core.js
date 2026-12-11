'use strict';
// секрет этого запуска приложения: сервер принимает изменяющие запросы только с ним (защита от чужих сайтов)
const UW_TOKEN = (document.querySelector('meta[name="uw-token"]') || {}).content || '';
{
  const nativeFetch = window.fetch.bind(window);
  window.fetch = (input, init = {}) => {
    const url = typeof input === 'string' ? input : (input && input.url) || '';
    if (url.startsWith('/') || url.startsWith(location.origin)) {
      const headers = new Headers(init.headers || (typeof input !== 'string' && input.headers) || {});
      headers.set('X-UW-Token', UW_TOKEN);
      // AI-01: ручная модель на время работы; заголовок ASCII, ID моделей латиницей
      const mo = window.UW_MODEL || '';
      if (mo && /^[\w.\-:/]+$/.test(mo)) headers.set('X-UW-Model', mo);
      init = { ...init, headers };
    }
    return nativeFetch(input, init);
  };
}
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
  home: '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1Z"/>',
  tool: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76Z"/>',
  gear: '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
  panelClose: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18M16 15l-3-3 3-3"/>',
  panelOpen: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18M14 9l3 3-3 3"/>',
  palette: '<circle cx="13.5" cy="6.5" r="1.2"/><circle cx="17.5" cy="10.5" r="1.2"/><circle cx="8.5" cy="7.5" r="1.2"/><circle cx="6.5" cy="12.5" r="1.2"/><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.93 0 1.65-.75 1.65-1.69 0-.44-.18-.84-.44-1.13-.29-.29-.44-.65-.44-1.13a1.64 1.64 0 0 1 1.67-1.67h2c3.05 0 5.56-2.5 5.56-5.55C21.96 6 17.46 2 12 2Z"/>',
  wallet: '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>',
  database: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5M3 12a9 3 0 0 0 18 0"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
  cmd: '<path d="M15 6v12a3 3 0 1 0 3-3H6a3 3 0 1 0 3 3V6a3 3 0 1 0-3 3h12a3 3 0 1 0-3-3"/>',
  zap: '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
  activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
  type: '<path d="M4 7V4h16v3M9 20h6M12 4v16"/>',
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
  post: async (u, b, signal) => {
    const send = body => fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Req-Id': cancelOnAbort(signal) }, body: JSON.stringify(body || {}), signal });
    let r = await send(b);
    if (r.status === 428) {  // первый запуск кода: предупреждаем, что это не песочница
      const j = await r.clone().json().catch(() => ({}));
      const msg = String(j.detail || '').replace(/^RUN_ACK:\s*/, '');
      if (!(await confirmBox('Запуск кода на этом компьютере', msg, 'Понимаю, запустить'))) throw new Error('Запуск отменён');
      r = await send({ ...(b || {}), ack: true });
    }
    return handle(r);
  },
  put: (u, b) => fetch(u, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b || {}) }).then(handle),
  patch: (u, b) => fetch(u, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b || {}) }).then(handle),
  upload: async (u, file) => {
    // большой файл отправляется с прогрессом (XHR умеет показывать, сколько уже ушло, fetch нет)
    const send = url => {
      const f = new FormData(); f.append('file', file);
      if (!file || file.size < 5 * 1024 * 1024) return fetch(url, { method: 'POST', body: f });
      return new Promise((res, rej) => {
        const x = new XMLHttpRequest(), t = toast(`Загружаю «${file.name}»: 0%`, '', 600000), mb = (file.size / 1048576).toFixed(0);
        x.open('POST', url); x.setRequestHeader('X-UW-Token', UW_TOKEN); x.responseType = 'blob';
        x.upload.onprogress = e => { if (e.lengthComputable) t.lastChild.textContent = `Загружаю «${file.name}» (${mb} МБ): ${Math.round(e.loaded / e.total * 100)}%`; };
        x.upload.onload = () => { t.lastChild.textContent = `«${file.name}» загружен, обрабатываю...`; };
        x.onload = () => { t.remove(); res(new Response(x.response, { status: x.status, headers: { 'Content-Type': x.getResponseHeader('Content-Type') || 'application/json' } })); };
        x.onerror = () => { t.remove(); rej(new Error('Связь с приложением прервалась во время загрузки')); };
        x.send(f);
      });
    };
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
  const docKey = curDocKey();  // ушли на другую страницу: текст копится и сохраняется, но экран чужой работы не трогаем
  const show = onText;
  onText = t => { if (curDocKey() !== docKey) return; try { show(t); } catch (e) { console.warn('отрисовка', e); } };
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

// Уведомление всегда выводится как текст (P2-11 аудита): HTML внутри не исполняется. Строки, уже пропущенные через esc(),
// сначала раскодируются обратно, поэтому старые вызовы toast(esc(...)) показывают текст без &lt; и &amp;.
const unesc = s => String(s ?? '').replace(/&(amp|lt|gt|quot|#39);/g, (_, e) => ({ amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'" }[e]));
// ---------- фоновая работа: генерация продолжается, когда уходишь со страницы ----------
function curDocKey() { return S.P ? 'p:' + S.P.id : S.L ? 'l:' + S.L.id : S.D ? 'd:' + S.D.id : ''; }
function bgIsCurrent() { const b = S.bg; return !!b && ((b.kind === 'p' && S.P === b.doc) || (b.kind === 'l' && S.L === b.doc) || (b.kind === 'd' && S.D === b.doc)); }
async function saveBg() {
  const b = S.bg; if (!b || bgIsCurrent()) return;
  const body = diffDoc(b.doc, b.snap, b.kind === 'p' ? ['sections', 'extras'] : []);
  if (!Object.keys(body).length) return;
  const sent = snapOf(b.doc), url = { p: '/api/projects/', l: '/api/labs/', d: '/api/decks/' }[b.kind];
  try { await api.put(url + b.doc.id, body); b.snap = sent; } catch {}
}
function bgTitle(b) { const d = b.doc; return b.kind === 'l' ? (d.name || (d.number ? `ЛР ${d.number}` : 'Лабораторная')) : (d.name || d.topic || 'Работа'); }
function drawBg() {
  let el = $('#bg-job');
  if (!S.bg || bgIsCurrent()) { if (el) el.remove(); return; }
  if (!el) { el = document.createElement('div'); el.id = 'bg-job'; document.body.appendChild(el); }
  const what = { all: 'пишу разделы', one: 'пишу раздел', plan: 'составляю план', code: 'пишу код', report: 'пишу отчёт', explain: 'пишу объяснение', slides: 'делаю слайды', fix: 'исправляю', rw: 'переписываю', extra: 'готовлю материалы' }[S.bg.busy] || 'работаю';
  el.innerHTML = `<span class="spin"></span><div style="min-width:0"><b>В фоне: ${esc(bgTitle(S.bg))}</b><div class="small">${what}${S.running ? ': ' + esc(S.running) : ''}</div></div>
    <a class="btn sm" href="${esc(S.bg.href)}">Открыть</a><button class="btn sm ghost" id="bg-stop" title="Остановить">${ic('stop', 14)}</button>`;
  $('#bg-stop', el).onclick = () => { S.stopAll = true; if (S.abort) S.abort.abort(); };
}
setInterval(async () => {
  if (!S.bg) return;
  if (S.busy) { drawBg(); return; }
  const b = S.bg;
  await saveBg(); S.bg = null; drawBg();
  if (!bgIsCurrent() && curDocKey() !== b.key) toast(`Готово в фоне: «${bgTitle(b)}». Всё сохранено.`, 'ok', 6000);
}, 1000);
function toast(msg, kind = '', ms = 4200) {
  const el = document.createElement('div');
  el.className = 'toast ' + kind;
  el.setAttribute('role', kind === 'err' ? 'alert' : 'status');
  el.insertAdjacentHTML('afterbegin', `<span class="t-ic">${ic({ ok: 'check', warn: 'alert', err: 'x' }[kind] || 'info')}</span>`);
  const body = document.createElement('div');
  body.style.flex = '1';
  body.textContent = unesc(msg);
  el.appendChild(body);
  $('#toasts').appendChild(el);
  // firstChild раньше был текстом; старые вызовы правят t.lastChild.textContent, поэтому отдаём прокси на тело
  Object.defineProperty(el, 'firstChild', { get: () => body, configurable: true });
  setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 260); }, ms);
  return el;
}
// Esc закрывает верхнее модальное окно так же, как щелчок по затемнению
document.addEventListener('keydown', e => {
  if (e.key !== 'Escape' || e.defaultPrevented) return;
  const bgs = $$('.modal-bg'); const bg = bgs[bgs.length - 1]; if (!bg) return;
  e.preventDefault();
  bg.dispatchEvent(new MouseEvent('click', { bubbles: true }));
});

function confirmBox(title, text, okLabel = 'Да', danger = false) {
  return new Promise(res => {
    const bg = document.createElement('div');
    bg.className = 'modal-bg';
    bg.innerHTML = `<div class="modal"><h2>${esc(title)}</h2><p style="white-space:pre-line">${esc(text)}</p>
      <div class="row" style="justify-content:flex-end"><button class="btn" data-r="0">Отмена</button>
      <button class="btn ${danger ? 'stop' : 'primary'}" data-r="1">${esc(okLabel)}</button></div></div>`;
    bg.addEventListener('click', e => { const r = e.target.dataset.r; if (r !== undefined || e.target === bg) { bg.remove(); res(r === '1'); } });
    document.body.appendChild(bg);
    $('[data-r="1"]', bg).focus();
  });
}

// выбор из трёх: «Заполнить», «Продолжить так», крестик (отмена). Возвращает 'go', 'fill' или null
function choiceBox(title, text, fillLabel, goLabel) {
  return new Promise(res => {
    const bg = document.createElement('div');
    bg.className = 'modal-bg';
    bg.innerHTML = `<div class="modal"><h2>${esc(title)}</h2><p>${esc(text)}</p>
      <div class="row" style="justify-content:flex-end;gap:8px"><button class="btn ghost" data-r="x">Отмена</button><button class="btn" data-r="go">${esc(goLabel)}</button>
      <button class="btn primary" data-r="fill">${esc(fillLabel)}</button></div></div>`;
    bg.addEventListener('click', e => { const r = e.target.closest('[data-r]'); if (r || e.target === bg) { bg.remove(); res(r && r.dataset.r !== 'x' ? r.dataset.r : null); } });
    document.body.appendChild(bg);
    $('[data-r="fill"]', bg).focus();
  });
}
// перед генерацией: обязательные поля профиля «Мои данные». Пустые поля не превращаются в заглушки в тексте
async function profileGate(kind) {
  let r; try { r = await api.get('/api/profile/missing?kind=' + encodeURIComponent(kind)); } catch { return true; }
  if (!r.missing.length) return true;
  const a = await choiceBox('Не хватает данных для титульника', `Не заполнено: ${r.missing.map(x => x.label).join(', ')}. Без них в работе останутся пустые места.`, 'Заполнить', 'Продолжить так');
  if (a === 'fill') { location.hash = '#/mydata'; return false; }
  return a === 'go';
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
  ['code', 'Код программы'], ['tests', 'Примеры запуска и тесты'], ['howto', 'Инструкция по запуску (README)'],
  ['report', 'Отчёт в Word'], ['auto_shots', 'Снимки запуска в отчёт сами'], ['questions', 'Ответы на контрольные вопросы'], ['screenshots', 'Места под скриншоты в отчёте'],
  ['algorithm', 'Описание алгоритма по шагам'], ['listing', 'Листинг кода в отчёте'],
  ['explain', 'Лёгкое объяснение для Obsidian (.md)'],
];
// уровни комментариев в коде лабы (правка 10): слайдер 0-4
// LAB-06: смысловые уровни с живым примером. Меняются только комментарии, сам алгоритм остаётся тем же
const COMMENT_LEVELS = [
  ['без комментариев', 'Чистый код без комментариев.', 'total = sum(nums)\nprint(total)'],
  ['кратко', 'Короткая пометка у важных строк, остальное без комментариев.', 'total = sum(nums)  # сумма чисел\nprint(total)'],
  ['по блокам', 'Подписан каждый блок: ввод, проверка, расчёт, вывод. Удобно ориентироваться в длинной программе.', '# --- Расчёт ---\ntotal = sum(nums)  # сумма чисел\n# --- Вывод ---\nprint(total)'],
  ['с объяснением логики', 'Каждый шаг алгоритма объяснён: что делается и зачем. По комментариям можно пересказать программу преподавателю.', '# --- Расчёт суммы ---\n# складываем все введённые числа\ntotal = sum(nums)\n# показываем результат пользователю\nprint(total)'],
  ['подробно, учебно', 'Как «с объяснением логики», и у непростых мест сказано, почему сделано так, а не иначе. Для подготовки к защите.', '# --- Расчёт суммы ---\n# складываем все введённые числа;\n# sum() короче ручного цикла, цикл нужен,\n# если часть чисел надо пропускать\ntotal = sum(nums)\nprint(total)'],
];
const commentLevelOf = o => { const v = parseInt(o.comment_level, 10); return Number.isNaN(v) ? (o.comments === false ? 0 : 1) : Math.max(0, Math.min(4, v)); };
function commentBox(o) {
  const v = commentLevelOf(o);
  return `<div class="cmt-box"><div class="row" style="gap:10px"><b>Сколько объяснять в комментариях:</b><span class="badge accent" data-cl-name>${COMMENT_LEVELS[v][0]}</span></div>
    <input type="range" class="cmt-range" min="0" max="4" step="1" value="${v}" data-bind="options.comment_level" aria-label="Уровень комментариев">
    <div class="cmt-scale">${COMMENT_LEVELS.map(([n]) => `<span>${n}</span>`).join('')}</div>
    <div class="cmt-demo"><div class="small muted" data-cl-hint>${COMMENT_LEVELS[v][1]}</div><pre class="cmt-ex" data-cl-ex>${esc(COMMENT_LEVELS[v][2])}</pre></div>
    <p class="small muted" style="margin:4px 0 0">Код и алгоритм от уровня не меняются, только комментарии.</p>
    <label class="switch" style="margin-top:8px" data-btip="В подписи блока появится пометка, насколько он сложный, а у сложных ещё и что про него обычно спрашивают. Например: «# --- Поиск по ключу --- [сложно: почему словарь, а не список]»"><input type="checkbox" data-bind="options.comment_marks" ${o.comment_marks ? 'checked' : ''} ${v ? '' : 'disabled'}><i></i>Подсказки к защите: пометить сложные блоки и что про них спросят</label></div>`;
}
function bindCommentBox(root, o) {
  root.addEventListener('input', e => {
    if (e.target.dataset.bind !== 'options.comment_level') return;
    const v = Math.max(0, Math.min(4, parseInt(e.target.value, 10) || 0));
    o.comment_level = v; o.comments = v > 0;
    const n = $('[data-cl-name]', root), h = $('[data-cl-hint]', root), ex = $('[data-cl-ex]', root), mk = $('[data-bind="options.comment_marks"]', root);
    if (n) n.textContent = COMMENT_LEVELS[v][0]; if (h) h.textContent = COMMENT_LEVELS[v][1]; if (ex) ex.textContent = COMMENT_LEVELS[v][2];
    if (mk) mk.disabled = !v;
  });
}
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
  busy: null, abort: null, newDraft: null, newFile: null, rw: { src: '', out: '', wishes: '', mode: 'rewrite', style_mode: 'academic' }, chk: '',
  styleAfter: localStorage.getItem('styleAfter') === '1', lastExport: null,
  skip: new Set(), failed: new Set(), follow: true, themes: null, batch: null,
};
