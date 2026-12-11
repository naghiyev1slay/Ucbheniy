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

// 2.3.4: всё, что нажимается мышью, доступно и с клавиатуры: Tab до элемента, Enter или пробел нажимают его.
// Карточки работ, зоны загрузки, список разделов и кликабельные значки сделаны не кнопками, поэтому получают роль и фокус здесь.
(() => {
  const SEL = '.card.work, .drop, .ti, .badge[data-go], .badge[onclick], [data-click]';
  const mark = root => (root.querySelectorAll ? root.querySelectorAll(SEL) : []).forEach(el => {
    if (el.hasAttribute('tabindex')) return;
    el.setAttribute('tabindex', '0');
    if (!el.getAttribute('role')) el.setAttribute('role', 'button');
  });
  new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => { if (n.nodeType === 1) { if (n.matches && n.matches(SEL)) mark(n.parentNode || n); mark(n); } })))
    .observe(document.body, { childList: true, subtree: true });
  mark(document);
  document.addEventListener('keydown', e => {
    if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches(SEL)) {
      e.preventDefault();
      const inp = e.target.querySelector('input[type=file]');
      (inp && e.target.classList.contains('drop') ? inp : e.target).click();
    }
  });
})();
