'use strict';
// Учебный писатель: 00b-look. Темы, стекло, эффекты. Все файлы делят одно глобальное пространство, порядок задан в index.html
// ---------- темы ----------
// у каждой темы своя полная палитра в style.css; здесь только список для выбора и пары «светлая ↔ тёмная»
const THEMES = [
  { id: 'pure', name: 'Pure Light', scheme: 'light', desc: 'Чистая и нейтральная', pair: 'midnight' },
  { id: 'emerald', name: 'Emerald Light', scheme: 'light', desc: 'Светлая с изумрудом', pair: 'emerald-dark' },
  { id: 'amber', name: 'Amber Light', scheme: 'light', desc: 'Тёплая, янтарные акценты', pair: 'amber-dark' },
  { id: 'lavender', name: 'Lavender Light', scheme: 'light', desc: 'Мягкая сиреневая', pair: 'midnight' },
  { id: 'midnight', name: 'Midnight', scheme: 'dark', desc: 'Глубокая тёмная', pair: 'pure' },
  { id: 'emerald-dark', name: 'Emerald Dark', scheme: 'dark', desc: 'Тёмная с изумрудом', pair: 'emerald' },
  { id: 'amber-dark', name: 'Amber Dark', scheme: 'dark', desc: 'Графит и янтарь', pair: 'amber' },
  { id: 'ocean', name: 'Ocean Dark', scheme: 'dark', desc: 'Ночное море, бирюза', pair: 'pure' },
  // премиальная коллекция 2.3.1
  { id: 'ruby', name: 'Ruby Glass', scheme: 'dark', desc: 'Гранат и вино', pair: 'pearl', premium: true },
  { id: 'lapis', name: 'Lapis Lazuli', scheme: 'dark', desc: 'Сапфир и золото', pair: 'pearl', premium: true },
  { id: 'emerald-glass', name: 'Emerald Glass', scheme: 'dark', desc: 'Нефрит и шампань', pair: 'emerald', premium: true },
  { id: 'amethyst', name: 'Amethyst', scheme: 'dark', desc: 'Дымчатый аметист и серебро', pair: 'lavender', premium: true },
  { id: 'obsidian', name: 'Obsidian', scheme: 'dark', desc: 'Вулканическое стекло и металл', pair: 'pearl', premium: true },
  { id: 'pearl', name: 'Pearl Glass', scheme: 'light', desc: 'Матовое стекло, перламутр', pair: 'obsidian', premium: true },
];
const THEME_LEGACY = { light: 'pure', dark: 'midnight', '': 'pure' };
const themeById = id => THEMES.find(t => t.id === (THEME_LEGACY[id] ?? id)) || THEMES[0];
const isDark = () => document.documentElement.dataset.scheme === 'dark';
function curTheme() { return themeById(document.documentElement.dataset.theme || 'pure'); }
function setTheme(id, opt = {}) {
  const t = themeById(id), r = document.documentElement;
  if (opt.anim !== false && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    r.classList.add('theme-anim'); clearTimeout(setTheme.t); setTheme.t = setTimeout(() => r.classList.remove('theme-anim'), 420);
  }
  r.dataset.theme = t.id; r.dataset.scheme = t.scheme;
  if (opt.save !== false) { try { localStorage.setItem('theme', t.id); localStorage.setItem('theme_' + t.scheme, t.id); } catch {} }
  if (typeof applyThemeIcon === 'function') applyThemeIcon();
  $$('[data-theme-pick]').forEach(b => { const on = b.dataset.themePick === t.id; b.classList.toggle('on', on); b.setAttribute('aria-checked', on); });
  return t;
}
// кнопка в боковой панели: та же гамма, другая схема. Последняя выбранная тёмная (светлая) запоминается
function toggleScheme() {
  const t = curTheme(), want = t.scheme === 'dark' ? 'light' : 'dark';
  const direct = ['emerald', 'amber', 'emerald-dark', 'amber-dark', 'pearl', 'obsidian'].includes(t.id);  // у изумруда и янтаря есть прямая пара
  let next = t.pair;
  if (!direct) { try { next = localStorage.getItem('theme_' + want) || t.pair; } catch {} }
  if (themeById(next).scheme !== want) next = t.pair;
  setTheme(next);
}
// флаги внешнего вида на <html>: glass, fx (low = без размытия), motion (off), bgmove (1 = плавающий фон), compact
function setLookFlag(k, v) {
  const d = document.documentElement.dataset;
  if (v) d[k] = v; else delete d[k];
  try { localStorage.setItem(k, v || '0'); } catch {}
}
