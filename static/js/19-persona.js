'use strict';
// Учебный писатель: 19-persona. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- персонализация ----------
function renderPersona(s) {
  const el = $('#persona-card'); if (!el) return;
  const P = s.persona || {};
  const sel = (k, opts) => `<select class="in" data-per="${k}">${opts.map(o => `<option ${String(P[k] ?? '') === o ? 'selected' : ''}>${esc(o)}</option>`).join('')}</select>`;
  const ap = $('#persona-app');
  if (ap) ap.innerHTML = `<div class="card" data-sk="имя обращение стартовая страница запуск подсказки"><div class="card-h"><div><h2>${ic('user')} Приложение под тебя</h2></div><span class="saved" id="per-saved2"></span></div>
    ${srow('Как к тебе обращаться', 'В приветствии на главной', `<input class="in" data-per="name" value="${esc(P.name || '')}" placeholder="Например: Илькин">`)}
    ${srow('Открывать при запуске', '', `<select class="in" data-per="start"><option value="home" ${P.start !== 'works' ? 'selected' : ''}>Главную</option><option value="works" ${P.start === 'works' ? 'selected' : ''}>Мои работы</option></select>`)}
    ${srow('Подсказки «?»', 'Значки с пояснениями возле настроек и кнопок', `<select class="in" data-per="tips"><option value="1" ${P.tips !== false ? 'selected' : ''}>Показывать</option><option value="0" ${P.tips === false ? 'selected' : ''}>Скрыть</option></select>`)}
    </div>`;
  el.innerHTML = `<div class="card" data-sk="умолчания тип работы объём страниц уровень дисциплина язык лаб среда разработки комментарии пожелания"><div class="card-h"><div><h2>${ic('book')} Умолчания для новых работ</h2><p>Что подставляется в новые работы и лабы: тип, объём, уровень, язык, стиль кода и объяснений.</p></div></div>
    <div class="grid g3" style="gap:12px">
      <label class="f"><span>Тип работы по умолчанию</span>${sel('work_type', ['Курсовой проект', 'Курсовая работа', 'Реферат', 'Доклад', 'Эссе', 'Отчёт по практике', 'Выпускная квалификационная работа', 'Научная статья'])}</label>
      <label class="f"><span>Объём по умолчанию, стр.</span><input class="in" type="number" data-per="pages" value="${esc(P.pages || 30)}"></label>
      <label class="f"><span>Уровень текста</span>${sel('level', ['студент колледжа', 'студент бакалавриата', 'студент старших курсов', 'магистрант'])}</label>
      <label class="f"><span>Дисциплина по умолчанию</span><input class="in" data-per="discipline" value="${esc(P.discipline || '')}" placeholder="пусто: спрашивать каждый раз"></label>
      <label class="f"><span>Язык лаб по умолчанию</span><select class="in" data-per="language"><option value="">не выбран</option>${LANGS.map(l => `<option ${P.language === l ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select></label>
      <label class="f"><span>Среда разработки</span>${sel('ide', ['', 'Visual Studio', 'VS Code', 'PyCharm', 'Rider', 'Code::Blocks', 'Qt Creator'])}</label>
      <label class="f"><span>Комментарии в коде</span>${sel('comments', ['нет', 'мало', 'средне', 'подробно'])}</label>
      <label class="f"><span>Сообщения и комментарии</span>${sel('naming', ['английские', 'русские'])}</label>
      <label class="f"><span>Объяснения лаб</span>${sel('explain', ['простыми словами', 'академично', 'кратко, по пунктам', 'с аналогиями из жизни'])}</label></div>
    <label class="f" style="margin-top:12px"><span>Постоянные пожелания ко всем работам и лабам <em>например: «пиши без английских терминов, где есть русские»</em></span><textarea class="ta" data-per="wishes" rows="2">${esc(P.wishes || '')}</textarea></label>
    <span class="saved" id="per-saved"></span></div>`;
  const save = debounce(async () => {
    const o = {}; $$('[data-per]').forEach(x => { o[x.dataset.per] = x.dataset.per === 'pages' ? (+x.value || 30) : x.dataset.per === 'tips' ? x.value === '1' : x.value; });
    await api.put('/api/settings', { persona: o }); S.settings.persona = Object.assign(S.settings.persona || {}, o); S.newDraft = null;
    document.documentElement.dataset.notips = o.tips === false ? '1' : '';
    ['#per-saved', '#per-saved2'].forEach(x => { if ($(x)) $(x).innerHTML = ic('check', 14) + 'Сохранено'; });
  }, 600);
  el.oninput = save; el.onchange = save; if (ap) { ap.oninput = save; ap.onchange = save; }
}
