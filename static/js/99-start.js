'use strict';
// Запуск: подключается последним, когда все функции уже объявлены
// ---------- сохранение при закрытии окна ----------
window.addEventListener('pagehide', () => {
  try {
    if (S.P) { const b = diffDoc(S.P, S.Psnap && S.Psnap.id === S.P.id ? S.Psnap : null, ['sections', 'extras']); if (Object.keys(b).length) navigator.sendBeacon(`/api/projects/${S.P.id}/patch`, new Blob([JSON.stringify(b)], { type: 'application/json' })); }
    if (S.L) { const b = diffDoc(S.L, S.Lsnap && S.Lsnap.id === S.L.id ? S.Lsnap : null, []); if (Object.keys(b).length) navigator.sendBeacon(`/api/labs/${S.L.id}/patch`, new Blob([JSON.stringify(b)], { type: 'application/json' })); }
  } catch {}
});

// ---------- старт ----------
renderShell();
window.addEventListener('hashchange', route);
window.addEventListener('beforeunload', () => { if (S.P) saveNow(); if (S.L) labSaveNow(); });
// сначала настройки (стартовая страница, имя, подсказки), потом первая страница. Без ключа тоже открывается главная:
// там есть заметная кнопка «Подключить ключ», а не переброс в настройки при каждом запуске
refreshFoot().finally(() => route());
loadDeadlines();
const isBusy = () => !!(S.busy || S.qRun || S.batch);
const pingNow = () => api.get('/api/ping?busy=' + (isBusy() ? 1 : 0)).catch(() => {});
pingNow();
setInterval(pingNow, 8000);
