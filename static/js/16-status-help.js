'use strict';
// Учебный писатель: 16-status-help. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- статусы и эталоны ----------
const STATUS = [
  ['', '✏️', 'Пишется', 'Работа ещё в процессе.'],
  ['ready', '📦', 'Готово к сдаче', 'Всё собрано, осталось отнести или отправить преподавателю.'],
  ['sent', '⏳', 'Сдано, жду ответа', 'Работа у преподавателя, результата пока нет.'],
  ['rework', '🔧', 'На доработке', 'Вернули с замечаниями. Вставь их в «Замечания преподавателя», а общие ошибки сохрани кнопкой «🧠 Запомнить на будущее», чтобы они не повторились.'],
  ['passed', '✅', 'Сдано успешно, без затруднений', 'Приняли без замечаний. Такую работу можно взять за основу: тогда в следующих работах приложение повторит её стиль.'],
  ['passed_hard', '☑️', 'Сдано, но с трудом', 'Приняли после доработок или со скрипом. За основу такая работа не берётся.'],
];
const BASE_TIP = 'Если включено, приложение берёт эту работу за образец для следующих: как написан и оформлен код, какие комментарии и сколько их, как устроен отчёт, каким языком написаны объяснения и выводы. Содержание не копируется. Для лаб берутся 2 эталона, сначала той же дисциплины и языка, для курсовых 1 эталон того же типа.';
const stInfo = v => STATUS.find(s => s[0] === (v || '')) || STATUS[0];
const help = (tip, down) => `<span class="help ${down ? 'down' : ''}" data-tip="${esc(tip)}">?</span>`;
function statusBadge(x) {
  if (!x.status && !x.grade) return '';
  const s = stInfo(x.status);
  return `<span class="badge ${x.status === 'passed' || x.status === 'passed_hard' ? 'ok' : x.status === 'rework' ? 'warn' : ''}" title="${esc(s[2])}">${s[1]} ${esc(s[2].split(',')[0])}${x.grade ? ' · ' + esc(x.grade) : ''}</span>${x.base ? '<span class="badge accent" title="Берётся за основу для следующих работ">★ основа</span>' : ''}`;
}
async function saveStatus(kind, id, patch) { return api.post('/api/status', Object.assign({ kind, id }, patch)); }
function statusSlot(kind, obj) {
  const slot = $('#st-slot'); if (!slot) return;
  const draw = () => {
    const s = stInfo(obj.status);
    slot.innerHTML = `<span class="st-wrap"><button class="st-btn" data-st-open>${s[1]} ${esc(s[2])}${obj.grade ? ' · ' + esc(obj.grade) : ''} <span style="opacity:.55">▾</span></button>${obj.base ? '<span class="badge accent">★ основа</span>' : ''}</span>`;
  };
  draw();
  slot.onclick = e => {
    if (!e.target.closest('[data-st-open]')) return;
    if ($('#st-pop')) { $('#st-pop').remove(); return; }
    const pop = document.createElement('div'); pop.id = 'st-pop'; pop.className = 'st-pop';
    const body = () => `<div class="small muted" style="margin-bottom:6px">Статус работы</div>
      ${STATUS.map(s => `<label class="st-opt ${(obj.status || '') === s[0] ? 'on' : ''}"><input type="radio" name="st" value="${s[0]}" ${(obj.status || '') === s[0] ? 'checked' : ''}><span>${s[1]}</span><span style="flex:1">${esc(s[2])}</span>${help(s[3], true)}</label>`).join('')}
      <div class="row" style="margin-top:10px;gap:8px"><span class="small muted">Оценка</span><input class="in" id="st-grade" value="${esc(obj.grade || '')}" placeholder="5, зачёт, 92 балла" style="flex:1"></div>
      <div class="row" style="margin-top:10px;gap:8px;${obj.status === 'passed' ? '' : 'opacity:.45'}"><label class="switch small"><input type="checkbox" id="st-base" ${obj.base ? 'checked' : ''} ${obj.status === 'passed' ? '' : 'disabled'}><i></i>Брать за основу</label>${help(BASE_TIP, true)}</div>
      ${obj.status === 'passed' ? '' : '<div class="small muted" style="margin-top:4px">За основу можно взять только работу со статусом «Сдано успешно».</div>'}`;
    pop.innerHTML = body();
    slot.querySelector('.st-wrap').appendChild(pop);
    const apply = r => { Object.assign(obj, r); draw(); slot.querySelector('.st-wrap').appendChild(pop); pop.innerHTML = body(); };
    pop.onchange = async ev => {
      if (ev.target.name === 'st') {
        apply(await saveStatus(kind, obj.id, { status: ev.target.value }));
        if (ev.target.value === 'passed') toast('Отмечено как сдано успешно. Работа будет основой для следующих, это можно выключить.', 'ok', 5000);
        if (ev.target.value === 'rework') toast('Вставь замечания преподавателя во вкладке сборки, приложение поправит нужное.', '', 5000);
      }
      if (ev.target.id === 'st-base') apply(await saveStatus(kind, obj.id, { base: ev.target.checked }));
    };
    pop.oninput = debounce(async ev => { if (ev.target.id === 'st-grade') { const r = await saveStatus(kind, obj.id, { grade: ev.target.value }); obj.grade = r.grade; const keep = $('#st-grade').selectionStart; draw(); slot.querySelector('.st-wrap').appendChild(pop); $('#st-grade').focus(); $('#st-grade').setSelectionRange(keep, keep); } }, 600);
    setTimeout(() => document.addEventListener('mousedown', function close(ev) { if (!pop.contains(ev.target) && !ev.target.closest('[data-st-open]')) { pop.remove(); document.removeEventListener('mousedown', close); } }), 0);
  };
}
async function renderRefs() {
  let items = await api.get('/api/refs');
  let filter = S.refsFilter || 'all';
  const draw = () => {
    const base = items.filter(x => x.base), passed = items.filter(x => x.status === 'passed' || x.status === 'passed_hard');
    const shown = items.filter(x => filter === 'all' ? true : filter === 'passed' ? (x.status === 'passed' || x.status === 'passed_hard') : x.base);
    const group = (kind, title) => {
      const g = shown.filter(x => x.kind === kind);
      if (!g.length) return '';
      return `<div class="card"><div class="card-h"><h2>${title}</h2><span class="small muted">${g.length}</span></div>
        <div class="ref-head small muted"><span>Работа</span><span>Статус ${help(STATUS.map(s => s[1] + ' ' + s[2] + ': ' + s[3]).join('\n\n'), true)}</span><span>Оценка</span><span>За основу ${help(BASE_TIP, true)}</span></div>
        ${g.map(x => `<div class="ref-row" data-k="${x.kind}" data-id="${x.id}">
          <a href="${x.kind === 'project' ? '#/p/' + x.id + '/text' : '#/lab/' + x.id + '/code'}" class="ref-name"><b>${esc(x.name)}</b><span class="small muted">${esc([x.discipline, x.sub].filter(Boolean).join(' · ') || '—')}</span></a>
          <select class="in" data-ref-st>${STATUS.map(s => `<option value="${s[0]}" ${(x.status || '') === s[0] ? 'selected' : ''}>${s[1]} ${s[2]}</option>`).join('')}</select>
          <input class="in" data-ref-grade value="${esc(x.grade || '')}" placeholder="—">
          <label class="switch" title="${x.status === 'passed' ? '' : 'Только для «Сдано успешно»'}" style="${x.status === 'passed' ? '' : 'opacity:.4'}"><input type="checkbox" data-ref-base ${x.base ? 'checked' : ''} ${x.status === 'passed' ? '' : 'disabled'}><i></i></label></div>`).join('')}</div>`;
    };
    main().innerHTML = `<div class="page">
      <div class="ph"><div><h1>Сданные и эталоны</h1><p class="muted" style="margin:0">Отмечай, как сдана каждая работа. Успешно сданные можно брать за основу: следующие работы будут написаны в том же стиле.</p></div></div>
      <div class="row wrap" style="gap:10px;margin-bottom:16px">
        <span class="badge">всего ${items.length}</span><span class="badge ok">сдано ${passed.length}</span><span class="badge accent">★ основа ${base.length}</span><span class="spacer"></span>
        <div class="seg" style="width:420px">${[['all', 'Все'], ['passed', 'Сданные'], ['base', 'Только основа']].map(([v, t]) => `<label><input type="radio" name="rf" value="${v}" ${filter === v ? 'checked' : ''}>${t}</label>`).join('')}</div></div>
      ${base.length ? `<div class="note" style="margin-bottom:16px">Сейчас за основу берутся: ${base.map(x => '<b>' + esc(x.name) + '</b>').join(', ')}. Для лаб приложение выбирает 2 самых подходящих по дисциплине и языку, для курсовых 1 того же типа.</div>`
        : '<div class="note" style="margin-bottom:16px">Пока ни одна работа не берётся за основу. Поставь статус «✅ Сдано успешно, без затруднений», и переключатель «За основу» включится сам.</div>'}
      <div class="grid" style="gap:18px">${group('lab', '🧪 Лабораторные')}${group('project', '📘 Курсовые и рефераты')}</div>
      ${shown.length ? '' : '<div class="card small muted">Здесь пусто. Поменяй фильтр.</div>'}</div>`;
  };
  draw();
  const find = el => { const r = el.closest('.ref-row'); return [r, items.find(x => x.id === r.dataset.id && x.kind === r.dataset.k)]; };
  main().onchange = async e => {
    if (e.target.name === 'rf') { filter = S.refsFilter = e.target.value; return draw(); }
    if (e.target.matches('[data-ref-st]')) { const [, x] = find(e.target); Object.assign(x, await saveStatus(x.kind, x.id, { status: e.target.value })); draw(); }
    if (e.target.matches('[data-ref-base]')) { const [, x] = find(e.target); Object.assign(x, await saveStatus(x.kind, x.id, { base: e.target.checked })); draw(); }
  };
  main().oninput = debounce(async e => { if (e.target.matches('[data-ref-grade]')) { const [, x] = find(e.target); Object.assign(x, await saveStatus(x.kind, x.id, { grade: e.target.value })); } }, 600);
}


// ---------- справки «?» ----------
const HELP = {
  // параметры работы
  'Уровень текста': 'Насколько сложным языком писать. Для курсовой на 1-2 курсе лучше «студент бакалавриата»: слишком умный текст выглядит подозрительно.',
  'Объём, страниц': 'Примерный объём основного текста без титульника и приложений. Приложение делит его между разделами само.',
  'Пожелания к плану': 'Что обязательно должно быть в плане: например «глава про базу данных», «отдельный раздел про тестирование». Учтётся только при составлении плана.',
  'Пожелания к стилю': 'Как писать: проще, строже, больше примеров, меньше воды. Это действует на всю работу.',
  'Пожелания к этому разделу': 'Только для этого раздела. Пример: «добавь сравнение трёх СУБД таблицей». Учтётся при написании и стилизации.',
  'Реальные источники через поиск': 'Список литературы составляется по результатам поиска в интернете, а не по памяти модели. Дороже: поиск Claude оплачивается отдельно.',
  'Фрагменты кода в практической части': 'В текст практической главы вставятся короткие куски кода с пояснениями, как обычно требуют в курсовых по программированию.',
  'Приложение с полным кодом': 'В конце работы появится «Приложение А» с полным листингом программы моноширинным шрифтом.',
  'Места под рисунки и скриншоты': 'В тексте появятся заглушки «[Рисунок N. ...]». Схемы и графики приложение нарисует само, а на места скриншотов вставишь свои картинки.',
  'Программа: исходный код приложения': 'Сначала пишется сама программа, потом текст работы опирается на её реальный код. Для курсового проекта почти всегда нужно.',
  'Стилизовать после написания': 'Каждый раздел после написания сразу прогоняется через «Стилизовать». Текст живее, но запросов вдвое больше.',
  'Следить за написанием': 'Редактор сам переключается на раздел, который сейчас пишется.',
  // экспорт
  'Убрать длинные тире': 'Заменяет — и – на запятые и дефисы. Длинные тире часто выдают текст от нейросети. В списке источников тире остаются: их требует ГОСТ.',
  'Убрать длинные тире из текста': 'Заменяет — и – на запятые и дефисы. Длинные тире часто выдают текст от нейросети. В списке источников тире остаются: их требует ГОСТ.',
  'Содержание с номерами страниц': 'В Word вставится автоматическое содержание. Номера страниц появятся, когда откроешь файл и нажмёшь «Да» на вопрос об обновлении полей. В PDF через Word они проставляются сами.',
  'Материалы к защите': 'Текст выступления, вопросы с ответами и план презентации попадут в архив отдельными файлами.',
  // лабы
  'Листинг кода в отчёте': 'В конце отчёта будет полный код программы, как требуют в большинстве методичек.',
  'Места под скриншоты в отчёте': 'В отчёте появятся места «[Рисунок N. Результат работы программы]». После «Запустить» приложение само вставит туда скриншот консоли.',
  'Объяснение для Obsidian (.md)': 'Отдельный файл с очень простым объяснением, что делает программа и как ответить на вопросы. Открывается в Obsidian или любом редакторе Markdown.',
  'Описание алгоритма по шагам': 'В отчёт добавится словесное описание алгоритма по пунктам. Часто просят вместо блок-схемы или вместе с ней.',
  'Язык и технологии': 'Например «Python 3», «C++», «C# WinForms». Если оставить пустым, приложение возьмёт язык из методички.',
  'К решению': 'Пожелания к коду этой лабы: например «без классов», «только стандартная библиотека».',
  // стиль, память
  'Писать моим стилем': 'Описание твоей манеры добавляется к каждому запросу. Тексты становятся похожими на твои прошлые работы.',
  'Добавлять в запросы примеры абзацев': 'Кроме описания стиля модель видит 3-4 твоих настоящих абзаца. Похожесть выше, но каждый запрос чуть дороже.',
  'Штампов на 1000 слов не больше': 'Порог для проверки штампов. Если в тексте их больше, проверка подсветит раздел как подозрительный.',
  'Запрещённые слова и обороты': 'Модель не будет использовать эти слова. Если они всё равно проскочат, фильтр заменит или уберёт их после генерации.',
  'Замены': 'Формат строки: «было => стало». Пустая правая часть удаляет оборот. Применяется к каждому тексту после генерации.',
  'Брать за основу': 'Работа станет образцом для следующих: стиль кода, комментариев, отчёта и объяснений. Содержание не копируется.',
  // модели и деньги
  'Формат API': '«Anthropic» для ключа с console.anthropic.com. «OpenAI-совместимый» для шлюзов и посредников, у которых адрес заканчивается на /v1.',
  'Base URL API': 'Адрес сервера, куда уходят запросы. Пусто означает официальный api.anthropic.com. Для посредника вставь адрес из его инструкции.',
  'Прокси': 'Нужен, только если api.anthropic.com не открывается напрямую. Формат: http://логин:пароль@адрес:порт.',
  'Экономия: сжимать длинные методички': 'Длинная методичка один раз сжимается в выжимку на 1-2 страницы, дальше в запросы идёт только выжимка. Экономит много токенов, но мелкие детали методички могут потеряться.',
  'Баланс, токенов': 'Сколько токенов ты купил у посредника. Приложение вычитает расход с учётом множителей моделей и показывает остаток.',
  'Множитель выхода': 'Если посредник считает ответ модели дороже запроса, укажи во сколько раз. Обычно 1.',
  'Лимит на месяц, $': 'Сколько ты готов тратить в месяц. Приложение предупредит при приближении, а с галочкой «Блокировать» остановит запросы.',
  'Блокировать запросы сверх лимита': 'Когда месячный лимит исчерпан, новые запросы не отправляются. Защита от случайного большого расхода.',
  'Повторов при ошибке': 'Сколько раз очередь на ночь повторит шаг, если API ответил ошибкой. После этого шаг пропускается, а очередь идёт дальше.',
  // очередь, бэкапы
  'Не давать компьютеру уснуть': 'Пока идёт очередь, Windows не уйдёт в сон. Монитор при этом может погаснуть, это нормально.',
  'Утром собрать файлы': 'После очереди Word-файлы и архивы сразу соберутся в папку «Готовые работы».',
  'Автокопии': 'Копии всех работ, настроек и промптов сохраняются в отдельную папку. Если что-то сломается, можно вернуть.',
  'Поискать образец вуза в интернете': 'Приложение поищет на сайте вуза официальный образец, например титульный лист, и возьмёт оформление оттуда.',
  'Liquid Glass': 'Полупрозрачные панели с размытием, как в новых iPhone. На слабых ноутбуках может слегка подтормаживать.',
};
const BTN_HELP = {
  'Стилизовать': 'Переписывает текст раздела живым языком: убирает штампы, канцелярит и длинные тире. Смысл и факты остаются.',
  'Вариант Б': 'Пишет раздел заново в другом варианте и показывает рядом с текущим. Оставишь тот, что больше нравится.',
  'Дописать остальное': 'Пишет по очереди все пустые разделы. Уже готовые не трогает.',
  'Написать заново': 'Полностью заменяет текст. Старый вариант не пропадёт: он останется в «Истории».',
  'История': 'Все прошлые версии раздела. Можно сравнить с текущей и вернуть любую.',
  'Найти штампы': 'Проверка без интернета и без затрат: подсвечивает фразы, которые часто выдают текст от нейросети.',
  'Проверить и исправить': 'Модель проверяет код на ошибки и соответствие заданию, а потом сама его исправляет.',
  'Подобрать ввод': 'Модель придумывает входные данные для проверки программы по заданию.',
  'Запустить': 'Запускает Python-код прямо здесь. Скриншот консоли потом вставится в отчёт.',
  'Доработать': 'Напиши в поле, что изменить, и модель поправит код, не переписывая его целиком.',
  'Следующая ЛР': 'Создаёт новую лабораторную с той же методичкой, языком и настройками и номером на единицу больше.',
  'Из фото': 'Сфотографируй задание или страницу методички: приложение перепишет текст с фото.',
  'Разобрать замечания': 'Приложение поймёт, к каким разделам относятся замечания, покажет план правок и исправит только нужное.',
  'Подобрать автоматически': 'Проверяет, какие модели отвечают на твоём ключе, и расставляет их по задачам.',
  'Проверить связь': 'Отправляет крошечный запрос, чтобы убедиться, что ключ и адрес API работают. Стоит доли цента.',
  'Нарисовать все': 'Рисует все схемы по заглушкам в тексте. Скриншоты пропускаются, их вставишь сам.',
  'Импорт из Word': 'Загрузи готовую работу в .docx: приложение разберёт её на план и разделы, дальше можно править и дописывать.',
  'Собрать Word-файл': 'Собирает работу в Word по ГОСТ: титульник, содержание, нумерация, схемы и листинги.',
};
function ownText(el) {
  let t = '';
  el.childNodes.forEach(n => { if (n.nodeType === 3) t += n.textContent; });
  return t.replace(/\s+/g, ' ').trim();
}
function decorateHelp(root) {
  root.querySelectorAll('.switch, .f > span:first-child, h2').forEach(el => {
    if (el.dataset.hx) return; el.dataset.hx = '1';
    const tip = HELP[ownText(el)];
    if (tip && !el.querySelector('.help')) el.insertAdjacentHTML('beforeend', help(tip, true));
  });
  root.querySelectorAll('button.btn, a.btn').forEach(el => {
    if (el.dataset.hx) return; el.dataset.hx = '1';
    const tip = BTN_HELP[ownText(el)];
    if (tip && !el.dataset.btip) el.dataset.btip = tip;
  });
}
// одна всплывающая подсказка на всё приложение: не обрезается краями карточек
const TIP = document.createElement('div'); TIP.className = 'tipbox'; document.body.appendChild(TIP);
let tipTimer = null, tipFor = null;
function showTip(el, text, side) {
  if (document.documentElement.dataset.notips === '1' && !side) return;  // подсказки скрыты в «Персонализации»
  TIP.textContent = text; TIP.classList.add('on'); TIP.classList.toggle('side-tip', !!side);
  const r = el.getBoundingClientRect(), z = parseFloat(document.documentElement.dataset.zoom) || 1;
  const vw = innerWidth / z, vh = innerHeight / z;
  const tw = TIP.offsetWidth, th = TIP.offsetHeight;
  const rx = r.left / z, ry = r.top / z, rw = r.width / z, rh = r.height / z;
  let top = ry - th - 10, below = false;
  if (top < 8) { top = ry + rh + 10; below = true; }
  if (top + th > vh - 8) top = Math.max(8, vh - th - 8);
  let left = rx + rw / 2 - tw / 2;
  if (side) { left = rx + rw + 10; top = Math.max(8, Math.min(ry + rh / 2 - th / 2, vh - th - 8)); below = false; }
  left = Math.max(8, Math.min(left, vw - tw - 8));
  TIP.style.left = left + 'px'; TIP.style.top = top + 'px'; TIP.dataset.below = below ? '1' : '';
}
function hideTip() { clearTimeout(tipTimer); tipFor = null; TIP.classList.remove('on'); }
document.addEventListener('mouseover', e => {
  let h = e.target.closest('.help[data-tip], [data-btip], [data-ntip]');
  // подписи боковой панели нужны, только когда она свёрнута до значков (и у кнопок внизу панели всегда)
  if (h && h.dataset.ntip && !h.dataset.btip && !h.dataset.tip && !(h.closest('.side-bottom') || (h.closest('.side') && sideMini()))) h = null;
  if (h === tipFor) return;
  hideTip(); if (!h) return;
  tipFor = h;
  const nt = h.dataset.ntip && !h.dataset.btip && !h.dataset.tip;
  const text = h.dataset.tip || h.dataset.btip || h.dataset.ntip;
  tipTimer = setTimeout(() => showTip(h, text, nt && h.closest('.side') ? 'right' : ''), nt ? 90 : h.dataset.btip ? 650 : 120);
});
document.addEventListener('mousedown', hideTip, true);
document.addEventListener('scroll', hideTip, true);
document.addEventListener('click', e => { if (e.target.closest('.help')) { e.preventDefault(); e.stopPropagation(); const h = e.target.closest('.help'); if (TIP.classList.contains('on')) hideTip(); else { tipFor = h; showTip(h, h.dataset.tip); } } }, true);
new MutationObserver(() => { clearTimeout(decorateHelp.t); decorateHelp.t = setTimeout(() => decorateHelp(document.body), 60); })
  .observe(document.body, { childList: true, subtree: true });

async function restoreOneModal(name) {
  const docs = await api.get('/api/backups/docs?name=' + encodeURIComponent(name));
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  bg.innerHTML = `<div class="modal" style="width:min(620px,94vw)"><h2>Вернуть одну работу</h2>
    <p class="small muted">Выбранная работа вернётся в состояние из копии. Остальные работы, лабы и настройки не изменятся. Текущая версия сохранится рядом на всякий случай.</p>
    <div style="max-height:52vh;overflow:auto;margin-top:8px">${docs.length ? docs.map(d => `<div class="row" style="padding:8px 4px;border-bottom:1px solid var(--line2)"><span>${d.kind === 'lab' ? '🧪' : '📘'}</span>
      <div style="flex:1"><b>${esc(d.name)}</b><div class="small muted">изменена ${when(d.updated)}</div></div><button class="btn sm" data-ro="${esc(d.item)}">Вернуть</button></div>`).join('') : '<div class="small muted">В этой копии нет работ.</div>'}</div>
    <div class="row" style="justify-content:flex-end;margin-top:12px"><button class="btn" data-close>Закрыть</button></div></div>`;
  document.body.appendChild(bg);
  bg.addEventListener('click', async e => {
    if (e.target === bg || e.target.closest('[data-close]')) return bg.remove();
    const b = e.target.closest('[data-ro]'); if (!b) return;
    await api.post('/api/backups/restore_one', { name, item: b.dataset.ro });
    S.P = null; S.L = null; bg.remove(); toast('Работа возвращена из копии', 'ok', 3000);
  });
}

// ---------- корзина ----------
