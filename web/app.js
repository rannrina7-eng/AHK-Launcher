/* AHK Launcher - 画面の動き(Modrinth 風)
   Python(裏方)とは window.pywebview.api.○○() でお話しします。 */
(() => {
'use strict';

// ------------------------------------------------------------ 小さな道具
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const api = () => window.pywebview.api;

const FONT_DEFAULT = 'Yu Gothic UI';
const FONT_CANDIDATES = ['Yu Gothic UI', 'Meiryo UI', 'Meiryo', 'Yu Gothic', 'BIZ UDPGothic', 'BIZ UDGothic', 'MS UI Gothic',
  'MS PGothic', 'Noto Sans JP', 'Noto Sans CJK JP', 'M PLUS Rounded 1c', 'Zen Maru Gothic', 'Kosugi Maru',
  'Segoe UI', 'Tahoma', 'Verdana', 'Arial', 'Comic Sans MS'];
const TILE_COLORS = ['#e0457b', '#3b82f6', '#22c55e', '#f59e0b', '#a855f7', '#14b8a6', '#ef4444'];
const ALL = 'すべて';

// ------------------------------------------------------------ アイコン(線の絵)
const PATHS = {
  play: '<path d="M8 5.5v13l10.5-6.5z"/>',
  stop: '<rect x="6.5" y="6.5" width="11" height="11" rx="2"/>',
  code: '<path d="M8 7l-5 5 5 5M16 7l5 5-5 5M13.5 5l-3 14"/>',
  more: '<circle cx="12" cy="5.5" r="1.5" fill="currentColor"/><circle cx="12" cy="12" r="1.5" fill="currentColor"/><circle cx="12" cy="18.5" r="1.5" fill="currentColor"/>',
  compass: '<circle cx="12" cy="12" r="9.5"/><path d="M15.8 8.2l-2.2 5.4-5.4 2.2 2.2-5.4z"/>',
  chevL: '<path d="M15 5l-7 7 7 7"/>',
  chevR: '<path d="M9 5l7 7-7 7"/>',
  arrowL: '<path d="M19 12H5M11 6l-6 6 6 6"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>',
  save: '<path d="M5 4h11l3 3v13H5z"/><path d="M8 4v5h7V4M8 20v-6h8v6"/>',
  undo: '<path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
  sparkle: '<path d="M12 3l2.2 6.3L21 12l-6.8 2.7L12 21l-2.2-6.3L3 12l6.8-2.7z"/>',
  globe: '<circle cx="12" cy="12" r="9.5"/><path d="M2.5 12h19M12 2.5c3 3 3 16 0 19M12 2.5c-3 3-3 16 0 19"/>',
  file: '<path d="M6 3h8l5 5v13H6z"/><path d="M14 3v5h5"/>',
  palette: '<path d="M12 3a9 9 0 1 0 0 18c1.1 0 1.8-.9 1.5-1.9-.3-1 .4-2.1 1.5-2.1H17a4 4 0 0 0 4-4c0-5-4-10-9-10z"/><circle cx="7.5" cy="11.5" r="1" fill="currentColor"/><circle cx="10" cy="7.5" r="1" fill="currentColor"/><circle cx="15" cy="7.5" r="1" fill="currentColor"/>',
  sliders: '<path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/>',
  terminal: '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M7 9.5l3 2.5-3 2.5M12.5 15h4.5"/>',
  info: '<circle cx="12" cy="12" r="9.5"/><path d="M12 11v5.5M12 7.6v.01"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  moon: '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2.5 12h2M19.5 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
  key: '<rect x="2.5" y="6" width="19" height="12" rx="2.5"/><path d="M6.5 10h.01M10 10h.01M13.5 10h.01M17 10h.01M8 14h8"/>',
  share: '<path d="M7 4v14M3.5 14.5L7 18l3.5-3.5M17 20V6M13.5 9.5L17 6l3.5 3.5"/>',
  up: '<path d="M12 19V5M6 11l6-6 6 6"/>',
  download: '<path d="M12 4v11M6 10l6 6 6-6M5 20h14"/>',
  star: '<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
  history: '<path d="M3 12a9 9 0 1 0 3-6.7M3 4v5h5M12 7v5l3 2"/>',
  pin: '<path d="M9 4h6l-1 6 3 3H7l3-3-1-6zM12 13v7"/>',
  warn: '<path d="M12 4l9.5 16.5h-19zM12 10v4.5M12 17.5v.5"/>',
  gear: '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
};
const ic = (name, size = 18) =>
  `<svg class="ic" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${PATHS[name] || ''}</svg>`;
const hydrate = (root = document) => $$('[data-ic]', root).forEach(el => { el.innerHTML = ic(el.dataset.ic, +el.dataset.size || 18); });

// ------------------------------------------------------------ いまの状態
let S = { macros: [], settings: {}, macro_dir: '', running: 0, rev: '' };
let current = { page: 'home', id: null };
const H = { stack: [{ page: 'home', id: null }], idx: 0 };      // もどる / すすむ の履歴
let detail = null;                                              // 詳細画面の状態
const iconCache = new Map();
const iconLoading = new Set();
const macroById = id => S.macros.find(m => m.id === id);
const verLabel = m => 'AHK ' + (m.version === 'auto' ? (m.resolved || '自動') : m.version);
const same = (a, b) => a && b && a.page === b.page && (a.id || null) === (b.id || null);
const perf = () => document.documentElement.classList.contains('perf');
const sleep = ms => new Promise(r => setTimeout(r, ms));

// ------------------------------------------------------------ 設定を、見た目に反映
const mqLight = window.matchMedia ? window.matchMedia('(prefers-color-scheme: light)') : null;
const ACCENT_KEYS = ['green', 'blue', 'purple', 'pink', 'orange'];
function resolveTheme(t) {
  if (t === 'system') return mqLight && mqLight.matches ? 'light' : 'dark';
  return ['dark', 'light', 'oled'].includes(t) ? t : 'dark';
}
function applySettings() {
  const st = S.settings || {};
  const root = document.documentElement;
  root.classList.toggle('perf', !!st.performance);
  root.dataset.theme = resolveTheme(st.theme || 'dark');
  root.dataset.accent = ACCENT_KEYS.includes(st.accent) ? st.accent : 'green';
  const f = (st.font || '').trim().replace(/["\\]/g, '');
  const base = `"${FONT_DEFAULT}", "Meiryo UI", "Segoe UI", sans-serif`;
  document.documentElement.style.setProperty('--font', f && f !== FONT_DEFAULT ? `"${f}", ${base}` : base);
  positionPill(false);
}

if (mqLight && mqLight.addEventListener) {
  mqLight.addEventListener('change', () => { if ((S.settings || {}).theme === 'system') applySettings(); });
}

function fontInstalled(name) {
  try {
    const c = document.createElement('canvas').getContext('2d');
    if (!c) return true;
    const text = 'mmmmmmmmmmlli あいうえお漢字';
    const w = f => { c.font = `72px ${f}`; return c.measureText(text).width; };
    return ['monospace', 'serif', 'sans-serif'].some(b => w(`"${name}", ${b}`) !== w(b));
  } catch (e) { return true; }
}

// ------------------------------------------------------------ トースト
function toast(msg, { err = false } = {}) {
  const el = document.createElement('div');
  el.className = 'toast' + (err ? ' err' : '');
  el.textContent = msg;
  $('#toasts').append(el);
  setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), perf() ? 0 : 260); }, 2600);
}

// ------------------------------------------------------------ ダイアログ
const dialogStack = [];
function openDialog({ title, bodyHtml, buttons = [], width = 560, onMount, cls = '', bare = false }) {
  return new Promise(resolve => {
    const ov = document.createElement('div');
    ov.className = 'ov';
    ov.innerHTML = bare
      ? `<div class="dlg ${cls}" role="dialog">${bodyHtml}</div>`
      : `<div class="dlg ${cls}" style="width:min(${width}px,92vw)" role="dialog"><div class="dlg-title">${esc(title)}</div><div class="dlg-body">${bodyHtml}</div><div class="dlg-foot"></div></div>`;
    let closed = false;
    const ctx = {
      el: ov,
      $: s => $(s, ov),
      close: val => {
        if (closed) return;
        closed = true;
        dialogStack.splice(dialogStack.indexOf(ctx), 1);
        ov.classList.remove('show');
        setTimeout(() => ov.remove(), perf() ? 0 : 240);
        resolve(val);
      },
    };
    const foot = $('.dlg-foot', ov) || document.createElement('div');
    buttons.forEach(b => {
      const el = document.createElement('button');
      el.className = 'btn ' + (b.cls || '');
      el.innerHTML = b.html || esc(b.label);
      if (b.left) el.style.marginRight = 'auto';
      if (b.primary) ctx.primary = el;
      el.onclick = async () => {
        if (el.disabled) return;
        if (b.onClick) {
          el.disabled = true;
          let r;
          try { r = await b.onClick(ctx); } finally { el.disabled = false; }
          if (r === false) return;
          ctx.close(r !== undefined ? r : b.value);
        } else ctx.close(b.value);
      };
      foot.append(el);
    });
    ov.addEventListener('mousedown', e => { if (e.target === ov) ctx.close(null); });
    $('#dialogs').append(ov);
    dialogStack.push(ctx);
    hydrate(ov);
    if (onMount) onMount(ctx);
    requestAnimationFrame(() => requestAnimationFrame(() => ov.classList.add('show')));
    const first = bare ? null : $('input:not([type=checkbox])', ov);
    if (first) setTimeout(() => first.focus(), perf() ? 0 : 150);
  });
}

async function confirmBox(message, { title = '確認', ok = 'はい', cancel = 'キャンセル', danger = false, extra = null } = {}) {
  const buttons = [{ label: cancel, value: 'cancel' }];
  if (extra) buttons.push({ label: extra, value: 'extra' });
  buttons.push({ label: ok, cls: danger ? 'red' : 'green', value: 'ok', primary: true });
  const r = await openDialog({ title, width: 440, bodyHtml: `<p class="msg">${esc(message).replace(/\n/g, '<br>')}</p>`, buttons });
  return r || 'cancel';
}
const alertBox = message => openDialog({
  title: 'お知らせ', width: 440, bodyHtml: `<p class="msg">${esc(message).replace(/\n/g, '<br>')}</p>`,
  buttons: [{ label: 'OK', cls: 'green', value: 'ok', primary: true }],
});

// 選ぶボタン(ファイル/フォルダを選ぶ窓)を、ダイアログの中でつなぐ
function wirePickers(ctx, after) {
  $$('[data-pick]', ctx.el).forEach(b => {
    b.onclick = async () => {
      const [kind, target] = b.dataset.pick.split(':');
      const p = await api().pick(kind);
      if (!p) return;
      const input = ctx.$('#' + target);
      input.value = p;
      if (after) after(target, p);
    };
  });
}

// ------------------------------------------------------------ ライブラリ(ホーム)
function tileHtml(m, badge = false) {
  const data = m.icon ? iconCache.get(m.icon) : null;
  if (m.icon && !iconCache.has(m.icon)) loadIcon(m.icon);
  const b = badge ? '<i class="badge"></i>' : '';
  if (data) return `<div class="tile"><img src="${data}" alt="">${b}</div>`;
  const color = TILE_COLORS[[...m.name].reduce((a, ch) => a + ch.codePointAt(0), 0) % TILE_COLORS.length];
  const letter = esc(([...m.name][0] || '?').toUpperCase());
  return `<div class="tile" style="--c:${color}"><span>${letter}</span>${b}</div>`;
}

async function loadIcon(path) {
  if (iconCache.has(path) || iconLoading.has(path)) return;
  iconLoading.add(path);
  try { iconCache.set(path, (await api().get_icon(path)) || ''); } catch (e) { iconCache.set(path, ''); }
  iconLoading.delete(path);
  if (current.page === 'home') renderLibrary();
  else if (current.page === 'detail') updateDetailHead();
}

const DAYS = ['月', '火', '水', '木', '金', '土', '日'];
function schedText(s) {
  const d = s.days.join('');
  return `${d === '0123456' ? '毎日' : d === '01234' ? '平日' : d === '56' ? '土日' : s.days.map(x => DAYS[x]).join('')} ${s.time}`;
}

function cardHtml(m, i) {
  const sub = [verLabel(m), m.group].filter(Boolean).join(' ・ ');
  const run = m.running;
  return `<div class="card${run ? ' running' : ''}" data-id="${m.id}" style="--i:${i}">
    <button class="c-fav${m.fav ? ' on' : ''}" data-act="fav" data-tip="${m.fav ? 'お気に入りをやめる' : 'お気に入りにする'}" data-tip-pos="bottom">${ic('star', 16)}</button>
    ${tileHtml(m, run)}
    <div class="c-name">${esc(m.name)}</div>
    <div class="c-sub">${esc(sub)}${m.error ? '<span class="c-err">エラー</span>' : ''}</div>
    ${m.hotkey || (m.schedule && m.schedule.on) ? `<div class="c-auto">${m.hotkey ? `<span${m.hotkey_ok ? '' : ' class="bad"'}>${ic('key', 13)}${esc(m.hotkey)}</span>` : ''}${m.schedule && m.schedule.on ? `<span>${ic('clock', 13)}${esc(schedText(m.schedule))}</span>` : ''}</div>` : ''}
    <div class="c-actions">
      <button class="btn play ${run ? 'red' : 'green'}" data-act="toggle">${ic(run ? 'stop' : 'play', 14)}${run ? 'ストップ' : 'プレイ'}</button>
      <button class="btn sq" data-act="code" data-tip="中身を見る・変える" data-tip-pos="top">${ic('code', 16)}</button>
      <button class="btn sq" data-act="more" data-tip="名前やバージョンを変える" data-tip-pos="top">${ic('more', 16)}</button>
    </div>
  </div>`;
}

function updateGroups() {
  const sel = $('#group');
  const groups = [...new Set(S.macros.map(m => m.group).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'ja'));
  const sig = groups.join('\u0001');
  if (sel.dataset.sig === sig) return;
  const cur = sel.value;
  const all = [ALL, ...groups];
  sel.innerHTML = all.map(g => `<option value="${esc(g)}">${esc(g)}</option>`).join('');
  sel.value = all.includes(cur) ? cur : ALL;
  sel.dataset.sig = sig;
}

let enterTimer = null;
let favOnly = false;
function renderLibrary({ animate = false } = {}) {
  updateGroups();
  renderAhkBanner();
  const dir = $('#dir-label');
  if (dir.textContent !== S.macro_dir) dir.textContent = S.macro_dir;

  const q = $('#search').value.trim().toLowerCase();
  const g = $('#group').value || ALL;
  const sortSel = $('#sort');
  const sortKey = (S.settings && S.settings.sort) || 'name';
  if (sortSel.value !== sortKey && document.activeElement !== sortSel) sortSel.value = sortKey;
  $('#favonly').classList.toggle('on', favOnly);
  const byName = (a, b) => a.name.localeCompare(b.name, 'ja');
  const cmp = {
    name: byName,
    added: (a, b) => (b.added || 0) - (a.added || 0) || byName(a, b),
    recent: (a, b) => (b.last_run || 0) - (a.last_run || 0) || byName(a, b),
    fav: (a, b) => (b.fav ? 1 : 0) - (a.fav ? 1 : 0) || byName(a, b),
  }[sortKey] || byName;
  const items = S.macros
    .filter(m => (!q || [m.name, m.group, m.filename].some(t => (t || '').toLowerCase().includes(q)))
      && (g === ALL || m.group === g) && (!favOnly || m.fav))
    .sort(cmp);

  const grid = $('#grid');
  $$('.empty', grid).forEach(n => n.remove());
  if (animate) {                       // 入ってきたとき:カードが、順番にふわっと上がってくる
    grid.innerHTML = '';
    grid.classList.add('enter');
    clearTimeout(enterTimer);
    enterTimer = setTimeout(() => grid.classList.remove('enter'), 1800);
  }
  if (!items.length) {
    grid.innerHTML = '';
    const msg = S.macros.length
      ? (favOnly && !q ? 'お気に入りは、まだありません。カードの☆を押すと入ります。' : '見つかりませんでした。')
      : 'マクロがまだありません。<br>「新しいマクロ」で作るか、「フォルダを開く」で開いたフォルダに .ahk を入れてね!';
    grid.insertAdjacentHTML('beforeend', `<div class="empty">${msg}</div>`);
    return;
  }

  // 変わったカードだけ入れかえる(ほかは、さわらない=ちらつかない)
  const existing = new Map($$('.card', grid).map(n => [n.dataset.id, n]));
  let prev = null;
  items.forEach((m, i) => {
    const sig = JSON.stringify([m.name, m.version, m.resolved, m.group, m.icon, iconCache.get(m.icon) ? 1 : 0, m.running, m.fav, m.error ? 1 : 0, m.hotkey, m.hotkey_ok, m.schedule]);
    let node = existing.get(m.id);
    existing.delete(m.id);
    if (!node || node.dataset.sig !== sig) {
      const t = document.createElement('template');
      t.innerHTML = cardHtml(m, i).trim();
      const fresh = t.content.firstElementChild;
      fresh.dataset.sig = sig;
      if (node) { fresh.classList.add('pop'); node.replaceWith(fresh); }
      node = fresh;
    }
    const want = prev ? prev.nextElementSibling : grid.firstElementChild;
    if (node !== want) grid.insertBefore(node, want);
    prev = node;
  });
  existing.forEach(n => n.remove());
}

// ------------------------------------------------------------ AutoHotkey が入っていないときの案内
function renderAhkBanner() {
  const b = $('#ahk-banner');
  const a = S.ahk || { v1: true, v2: true };
  const show = !a.v1 && !a.v2;
  if (b.hidden !== show) return;               // 変わっていない
  b.hidden = !show;
  b.innerHTML = show ? `<div><h4>${ic('info', 18)}はじめに、AutoHotkey を入れてね</h4>
      <p>マクロを動かすには、無料のソフト「AutoHotkey」が必要です。公式ページの Download から入れてください。入れたら、この案内は自動で消えます。</p></div>
    <div class="acts"><button class="btn green" data-ahk="site">${ic('download', 16)}公式ページを開く</button><button class="btn" data-ahk="pick">場所を自分で選ぶ</button></div>` : '';
}

async function openAhkSite() {
  const r = await api().open_ahk_site();
  if (r && !r.ok) alertBox(r.error);
}

async function ahkGuideDialog(ver) {
  const num = ver === 'v1' ? 'v1.1' : 'v2.0';
  const r = await openDialog({
    title: `AutoHotkey ${ver} が必要です`, width: 540,
    bodyHtml: `<p class="msg">このマクロを動かすには、無料のソフト「AutoHotkey ${ver}」が必要です。</p>
      <ol class="steps"><li>公式ページ(autohotkey.com)を開く</li><li>「Download」から <b>${num}</b> をえらんで入れる</li><li>ここにもどって、もう一度プレイを押す</li></ol>
      <p class="hint">もう入れてあるのに出るときは、「場所を自分で選ぶ」で exe をえらんでね。</p>`,
    buttons: [{ label: '場所を自分で選ぶ', cls: 'ghost', left: true, value: 'pick' }, { label: 'とじる', value: null },
      { label: '公式ページを開く', cls: 'green', primary: true, value: 'site' }],
  });
  if (r === 'site') await openAhkSite();
  else if (r === 'pick') { stTab = 'ahk'; await settingsDialog(); }
}

// ------------------------------------------------------------ 書き出しと読みこみ
async function packDialog() {
  const r = await openDialog({
    title: '書き出し・読みこみ', width: 520,
    bodyHtml: `<p class="lead">マクロを1つのファイル(.zip)にまとめて、友だちに渡したり、ほかのパソコンに移したりできます。</p>
      <div class="pack-pick"><button data-go="out">${ic('up', 26)}<b>書き出す</b><span>えらんだマクロを、ファイルにする</span></button>
      <button data-go="in">${ic('download', 26)}<b>読みこむ</b><span>.zip や .ahk から、マクロを入れる</span></button></div>`,
    buttons: [{ label: 'とじる', value: null }],
    onMount: ctx => ctx.el.addEventListener('click', e => { const b = e.target.closest('[data-go]'); if (b) ctx.close(b.dataset.go); }),
  });
  if (r === 'out') exportDialog();
  else if (r === 'in') importDialog();
}

function checkList(rows) {
  return `<label class="chk pack-all"><input type="checkbox" checked data-all> ぜんぶえらぶ</label><div class="pack-list">${rows}</div>`;
}
function wireCheckList(ctx) {
  const boxes = () => $$('.pack-list input[type=checkbox]', ctx.el);
  ctx.el.addEventListener('change', e => {
    if (e.target.matches('[data-all]')) boxes().forEach(b => { b.checked = e.target.checked; });
    else ctx.$('[data-all]').checked = boxes().every(b => b.checked);
  });
}
const checkedOf = ctx => $$('.pack-list input[type=checkbox]', ctx.el).filter(b => b.checked).map(b => b.value);

async function exportDialog() {
  if (!S.macros.length) { alertBox('書き出すマクロが、まだありません。'); return; }
  const list = [...S.macros].sort((a, b) => a.name.localeCompare(b.name, 'ja'));
  await openDialog({
    title: 'マクロを書き出す', width: 520,
    bodyHtml: `${checkList(list.map(m => `<label class="chk"><input type="checkbox" checked value="${esc(m.id)}"><b>${esc(m.name)}</b><span>${esc([verLabel(m), m.group].filter(Boolean).join(' ・ '))}</span></label>`).join(''))}
      <p class="hint">コード・名前・グループ・アイコンが入ります。起動キーと自動スタート、APIキーなどの設定は入りません。<br>人に渡すときは、コードの中にパスワードなどを書いていないか、確かめてね。</p>`,
    buttons: [{ label: 'キャンセル', value: null }, {
      label: '書き出す', cls: 'green', primary: true,
      onClick: async ctx => {
        const r = await api().export_macros(checkedOf(ctx));
        if (!r.ok) { await alertBox(r.error); return false; }
        if (r.canceled) return false;
        toast(`${r.count}個を「${r.file}」に書き出しました`);
        if (r.missing.length) await alertBox('ファイルが見つからなくて、書き出せなかったマクロ:\n' + r.missing.join('\n'));
        return 'done';
      },
    }],
    onMount: wireCheckList,
  });
}

async function importDialog() {
  const p = await api().import_pick();
  if (!p.ok) { alertBox(p.error); return; }
  if (p.canceled) return;
  await openDialog({
    title: `「${p.file}」から読みこむ`, width: 620,
    bodyHtml: `<div class="pack-warn">${ic('warn', 18)}<span>マクロは、パソコンを自由に動かせるプログラムです。<b>知らない人のマクロは入れないでね。</b>「中身を見る」で確かめてから入れてください。</span></div>
      ${checkList(p.items.map((m, i) => `<div class="pack-item"><label class="chk"><input type="checkbox" checked value="${i}"><b>${esc(m.name)}</b><span>${esc([m.version === 'auto' ? '自動' : m.version, m.group].filter(Boolean).join(' ・ '))}</span></label>
        <details><summary>中身を見る</summary><pre>${esc(m.text)}${m.cut ? '\n…(長いので、ここまで)' : ''}</pre></details></div>`).join(''))}
      <p class="hint">入れるだけで、勝手に動きだすことはありません。</p>`,
    buttons: [{ label: 'キャンセル', value: null }, {
      label: '入れる', cls: 'green', primary: true,
      onClick: async ctx => {
        const ids = checkedOf(ctx).map(Number);
        if (!ids.length) { await alertBox('入れるマクロを、えらんでね。'); return false; }
        const r = await api().import_apply(ids);
        await refreshState(true);
        if (!r.ok) { await alertBox(r.error); return 'error'; }
        toast(`${r.count}個のマクロを入れました`);
        return 'done';
      },
    }],
    onMount: wireCheckList,
  });
}

// ------------------------------------------------------------ 起動キーと、自動スタート
const KEY_NAMES = { ' ': 'Space', ArrowLeft: 'Left', ArrowRight: 'Right', ArrowUp: 'Up', ArrowDown: 'Down', Escape: 'Esc' };
function keySpec(e) {                               // 押したキー → 'Ctrl+Alt+F1'(まだ途中なら null)
  const code = e.code || '';
  let k = /^Key[A-Z]$/.test(code) ? code.slice(3) : /^Digit\d$/.test(code) ? code.slice(5) : (KEY_NAMES[e.key] || e.key);
  if (['Control', 'Alt', 'Shift', 'Meta', 'Process', 'Dead', 'Unidentified'].includes(k)) return null;
  return [e.ctrlKey && 'Ctrl', e.altKey && 'Alt', e.shiftKey && 'Shift', e.metaKey && 'Win', k].filter(Boolean).join('+');
}

async function launchDialog(m) {
  const s = m.schedule || { on: false, time: '09:00', days: [0, 1, 2, 3, 4, 5, 6] };
  const stay = S.settings.tray && S.settings.autostart;
  await openDialog({
    title: `起動キー・自動スタート`, width: 540,
    bodyHtml: `<p class="lead">「${esc(m.name)}」を、画面を開かずに動かす方法です。</p>
      <h3 class="st-h">${ic('key', 17)}起動キー</h3>
      <p class="hint">押すたびに、動く・止まるが切りかわります。Roblox などの画面からでも使えます。<br>下のわくを押してから、使いたいキーを押してね(Ctrl / Alt / Shift を1つ以上つける)。</p>
      <div class="frow"><input id="la-key" type="text" value="${esc(m.hotkey)}" placeholder="例: Ctrl+Alt+F1" autocomplete="off" readonly><button class="btn" id="la-clear">なしにする</button></div>
      <div class="st-hr"></div>
      <div class="srow"><h3 class="st-h">${ic('clock', 17)}時間で自動スタート</h3><label class="switch"><input type="checkbox" id="la-on"${s.on ? ' checked' : ''}><i></i></label></div>
      <div id="la-sched"><div class="frow"><input id="la-time" type="time" value="${esc(s.time)}"></div>
        <div class="days">${DAYS.map((d, i) => `<button type="button" data-day="${i}" aria-pressed="${s.days.includes(i)}">${d}</button>`).join('')}</div>
        <p class="hint">始めるだけで、自動では止まりません。</p></div>
      <p class="hint">どちらも、アプリが開いているか、裏で動いているあいだだけ使えます。${stay ? '' : '<br>いつでも使いたいときは、設定の「動作」で「裏で動く」と「パソコンをつけたら開く」を入れてね。'}</p>`,
    buttons: [{ label: 'キャンセル', value: null }, {
      label: '保存', cls: 'green', primary: true,
      onClick: async ctx => {
        const r = await api().set_launch(m.id, { hotkey: ctx.$('#la-key').value,
          schedule: { on: ctx.$('#la-on').checked, time: ctx.$('#la-time').value, days: $$('[data-day][aria-pressed=true]', ctx.el).map(b => +b.dataset.day) } });
        if (!r.ok) { await alertBox(r.error); return false; }
        await refreshState(true);
        if (r.warn) await alertBox(r.warn); else toast('保存しました');
        return 'saved';
      },
    }],
    onMount: ctx => {
      const key = ctx.$('#la-key'), on = ctx.$('#la-on');
      const dim = () => ctx.$('#la-sched').classList.toggle('off', !on.checked);
      on.onchange = dim; dim();
      ctx.$('#la-clear').onclick = () => { key.value = ''; };
      key.addEventListener('keydown', e => {
        if (e.key === 'Tab' || e.key === 'Escape' || (e.key === 'Enter' && !e.ctrlKey && !e.altKey)) return;
        e.preventDefault(); e.stopPropagation();
        const v = keySpec(e);
        if (v) key.value = v;
      });
      ctx.el.addEventListener('click', e => { const d = e.target.closest('[data-day]'); if (d) d.setAttribute('aria-pressed', String(d.getAttribute('aria-pressed') !== 'true')); });
    },
  });
}

async function toggleMacro(id) {
  const m = macroById(id);
  if (!m) return;
  const r = m.running ? await api().stop(id) : await api().start(id);
  if (r && r.no_ahk) await ahkGuideDialog(r.no_ahk);
  else if (r && !r.ok) await alertBox(r.error || 'できませんでした。');
  await refreshState(true);
}

// ------------------------------------------------------------ 詳細画面(中身を見る・書きかえる)
const ENC_NAMES = { 'utf-8-sig': 'UTF-8(BOM付き)', 'utf-8': 'UTF-8', cp932: 'Shift_JIS(ANSI)' };

function detailHeadHtml(m) {
  const run = m.running;
  const sub = [verLabel(m), m.group, m.filename, m.hotkey, m.schedule && m.schedule.on ? schedText(m.schedule) : ''].filter(Boolean).join('  ・  ');
  return `${tileHtml(m)}
    <div class="d-info"><h2>${esc(m.name)}</h2><div class="sub">${esc(sub)}</div></div>
    <div class="d-actions">
      <button class="btn big ${run ? 'red' : 'green'}" data-act="d-toggle">${ic(run ? 'stop' : 'play', 16)}${run ? 'ストップ' : 'プレイ'}</button>
      <button class="btn gear" data-act="d-launch" data-tip="起動キー・自動スタート" data-tip-pos="top">${ic('clock', 18)}</button>
      <button class="btn gear" data-act="d-edit" data-tip="名前やバージョンを変える" data-tip-pos="top">${ic('gear', 18)}</button>
    </div>`;
}

function updateDetailHead() {
  if (!detail) return;
  const m = macroById(detail.id);
  const head = $('#d-head');
  if (!m || !head) return;
  const html = detailHeadHtml(m);
  if (head.dataset.sig !== html) { head.innerHTML = html; head.dataset.sig = html; }
  renderDetailExtras(m);
}

function renderDetailExtras(m) {
  const sc = $('#d-sc');
  if (sc && document.activeElement !== sc && sc.checked !== !!m.shortcut) sc.checked = !!m.shortcut;
  const box = $('#d-err');
  if (!box) return;
  const sig = m.error || '';
  if (box.dataset.sig === sig) return;
  box.dataset.sig = sig;
  box.hidden = !sig;
  box.innerHTML = sig ? `<h4>${ic('warn', 18)}エラーで止まりました</h4><pre>${esc(sig)}</pre>
    <div class="acts"><button class="btn green" data-act="d-aifix">${ic('sparkle', 16)}AIに直してもらう</button>
    <button class="btn" data-act="d-trerr">${ic('globe', 16)}日本語で説明</button>
    <button class="btn" data-act="d-errclose">とじる</button></div>` : '';
}

async function toggleShortcut(on) {
  const r = await api().set_shortcut(detail.id, on);
  if (!r.ok) { toast(r.error || 'できませんでした。', { err: true }); }
  else toast(on ? 'スタートメニューに、ショートカットを作りました' : 'ショートカットを消しました');
  await refreshState(true);
}

async function historyDialog() {
  const r = await api().list_backups(detail.id);
  const items = (r && r.items) || [];
  const body = items.length
    ? `<p class="lead">保存するたびに、保存するまえの内容を残しています(新しい順)。えらぶと、エディタに入ります。</p>
       <div class="hist-list">${items.map(it => `<button class="hist-item" data-name="${esc(it.name)}"><b>${esc(it.time)}</b><span>${it.lines}行 ・ ${it.size}バイト</span></button>`).join('')}</div>`
    : '<p class="lead">まだ履歴がありません。<br>保存すると、そのまえの内容が自動で残ります。</p>';
  const name = await openDialog({
    title: '履歴(自動バックアップ)', width: 520, bodyHtml: body,
    buttons: [{ label: 'とじる', value: null }],
    onMount: ctx => { ctx.el.addEventListener('click', e => { const b = e.target.closest('.hist-item'); if (b) ctx.close(b.dataset.name); }); },
  });
  if (!name) return;
  const b = await api().read_backup(detail.id, name);
  if (!b || !b.ok) { await alertBox((b && b.error) || '読めませんでした。'); return; }
  await putIntoEditor(b.text, '昔の内容をエディタに入れました。まだ保存はされていません');
}

const soonPane = (name, icon, title, msg) => `
  <div class="pane" data-pane="${name}"><div class="soon">${ic(icon, 72)}<h2>${title}</h2><p>${msg}</p></div></div>`;

async function renderDetail(id) {
  const m = macroById(id);
  const el = $('#page-detail');
  detail = { id, path: m ? m.path : '', tab: 'code', dirty: false, loaded: false, enc: 'utf-8', crlf: false, wasAscii: true, original: '', msg: '' };
  el.innerHTML = `
    <button class="btn ghost back-link" data-act="d-back">${ic('arrowL', 16)}ライブラリにもどる</button>
    <div class="d-head" id="d-head"></div>
    <div class="d-err" id="d-err" hidden></div>
    <div class="hr"></div>
    <div class="tabs" id="tabs"><span class="tab-pill"></span>
      <button class="tab active" data-tab="code">${ic('code', 16)}コード</button>
      <button class="tab" data-tab="ai">${ic('sparkle', 16)}AIで作る</button>
      <button class="tab" data-tab="translate">${ic('globe', 16)}日本語に翻訳</button>
    </div>
    <div class="panes">
      <div class="pane active" data-pane="code">
        <div class="code-bar">
          <div class="state" id="d-state"></div>
          <label class="sc" data-tip="スタートメニューに、このマクロのショートカットを作ります" data-tip-pos="bottom">${ic('pin', 15)}ショートカット
            <label class="switch"><input type="checkbox" id="d-sc"><i></i></label></label>
          <button class="btn" data-act="d-sclock" data-tip="ショートカットの場所を開く" data-tip-pos="bottom">${ic('folder', 16)}</button>
          <button class="btn" data-act="d-hist">${ic('history', 16)}履歴</button>
          <button class="btn" data-act="d-loc">${ic('folder', 16)}ファイルの場所</button>
          <button class="btn" data-act="d-revert">${ic('undo', 16)}もとにもどす</button>
          <button class="btn green" data-act="d-save">${ic('save', 16)}保存</button>
        </div>
        <div class="editor"><div class="gutter" id="gutter">1</div><textarea class="code" id="code" spellcheck="false" wrap="off"></textarea></div>
      </div>
      <div class="pane" data-pane="ai" id="ai-pane"></div>
      <div class="pane" data-pane="translate" id="tr-pane"></div>
    </div>`;
  updateDetailHead();
  initAiPane();
  initTrPane();
  const ta = $('#code');
  ta.addEventListener('input', onCodeInput);
  ta.addEventListener('scroll', () => { $('#gutter').scrollTop = ta.scrollTop; });
  ta.addEventListener('keydown', onCodeKey);
  positionPill(false);
  await loadFile();
}

// ------------------------------------------------------------ AIで作る
let aiInfo = { has_key: false, model: '', hint: '' };

function initAiPane() {
  if (!detail) return;
  detail.ai = { busy: false, code: '', error: '', noKey: false, draft: '', useCur: false };
  const pane = $('#ai-pane');
  pane.onclick = async e => {
    const b = e.target.closest('[data-ai]');
    if (!b || !detail) return;
    const a = detail.ai;
    if (b.dataset.ai === 'make') return aiMake();
    if (b.dataset.ai === 'settings') { stTab = 'ai'; return settingsDialog(); }
    if (b.dataset.ai === 'retry') { a.code = ''; a.error = ''; return renderAiPane(); }
    if (b.dataset.ai === 'apply') return aiApply();
  };
  pane.oninput = e => {
    if (e.target.id === 'ai-ask') detail.ai.draft = e.target.value;
    if (e.target.id === 'ai-cur') detail.ai.useCur = e.target.checked;
  };
  renderAiPane();
}

async function renderAiPane() {
  const pane = $('#ai-pane');
  if (!pane || !detail) return;
  try { aiInfo = await api().get_ai_info(); } catch (e) { /* ignore */ }
  const a = detail.ai;
  const keyWarn = aiInfo.has_key ? '' : `<div class="warn">まだ「APIキー」(AIをつかうためのあいことば)が入っていません。<br>
      <button class="btn green" data-ai="settings" style="margin-top:8px">${ic('gear', 16)}設定で、キーを入れる</button></div>`;
  const result = a.code ? `
      <h3>できました!</h3>
      <pre class="out" id="ai-out">${esc(a.code)}</pre>
      <p class="note">まだ、あなたのファイルは変わっていません。中身を見て、よければ「エディタに入れる」を押してね。そのあと、保存ボタンで保存します。AIはまちがえることがあるので、かならず中身を見てから動かしてね。</p>
      <div class="ask-bar"><button class="btn green" data-ai="apply">${ic('code', 16)}エディタに入れる</button>
        <button class="btn" data-ai="retry">${ic('undo', 16)}もう一度つくる</button></div>` : '';
  pane.innerHTML = `<div class="ai">
      <h3>${ic('sparkle', 18)} AIで作る</h3>
      <p class="note">作りたいマクロを、ふつうの文章で書いてね。(例:「F1を押すと、1秒ごとにクリックする」)<br>
        ※ AIをつかうと、お金がかかります(つかった分だけ)。お家の人に相談してから、つかってね。</p>
      ${keyWarn}
      <textarea class="ask" id="ai-ask" placeholder="ここに、作りたいものを書いてね" ${a.busy ? 'disabled' : ''}>${esc(a.draft)}</textarea>
      <div class="ask-bar">
        <button class="btn green ${a.busy ? 'spin' : ''}" data-ai="make" ${a.busy ? 'disabled' : ''}>${ic(a.busy ? 'sparkle' : 'sparkle', 16)}${a.busy ? 'AIが考えています…' : 'AIに作ってもらう'}</button>
        <label><input type="checkbox" id="ai-cur" ${a.useCur ? 'checked' : ''}>いまのコードも、AIに見せる</label>
      </div>
      ${a.error ? `<div class="warn bad" id="ai-err">${esc(a.error).replace(/\n/g, '<br>')}${a.noKey ? `<br><button class="btn" data-ai="settings" style="margin-top:8px">設定をひらく</button>` : ''}</div>` : ''}
      ${result}
    </div>`;
}

async function aiMake() {
  const a = detail.ai;
  if (a.busy) return;
  const ask = $('#ai-ask');
  a.draft = ask ? ask.value : a.draft;
  a.busy = true; a.error = ''; a.noKey = false; a.code = '';
  const id = detail.id;
  renderAiPane();
  let r;
  try { r = await api().ai_generate(id, a.draft, !!a.useCur); } catch (e) { r = { ok: false, error: String(e) }; }
  if (!detail || detail.id !== id) return;
  a.busy = false;
  if (r && r.ok) a.code = r.code; else { a.error = (r && r.error) || 'うまくいきませんでした。'; a.noKey = !!(r && r.no_key); }
  renderAiPane();
}

async function aiApply() { await putIntoEditor(detail.ai.code, 'エディタに入れました。保存ボタンで保存してね'); }

async function putIntoEditor(text, msg) {
  if (!detail.loaded) { toast('ファイルを読めていないので、入れられません。', { err: true }); return; }
  if (detail.dirty) {
    const c = await confirmBox('いまのコードには、保存していない変更があります。\nおきかえますか?', { ok: 'おきかえる' });
    if (c !== 'ok') return;
  }
  const ta = $('#code');
  ta.value = text;
  onCodeInput();
  showTab('code');
  toast(msg);
}

async function aiFix() {
  const a = detail.ai;
  if (a.busy) return;
  showTab('ai');
  a.busy = true; a.error = ''; a.noKey = false; a.code = '';
  const id = detail.id;
  renderAiPane();
  let r;
  try { r = await api().ai_fix(id); } catch (e) { r = { ok: false, error: String(e) }; }
  if (!detail || detail.id !== id) return;
  a.busy = false;
  if (r && r.ok) a.code = r.code; else { a.error = (r && r.error) || 'うまくいきませんでした。'; a.noKey = !!(r && r.no_key); }
  renderAiPane();
}

// ------------------------------------------------------------ 日本語に翻訳(説明)
function initTrPane() {
  if (!detail) return;
  detail.tr = { busy: false, text: '', error: '', noKey: false, draft: '' };
  const pane = $('#tr-pane');
  pane.onclick = async e => {
    const b = e.target.closest('[data-tr]');
    if (!b || !detail) return;
    const t = detail.tr;
    if (b.dataset.tr === 'go') return trExplain(t.draft);
    if (b.dataset.tr === 'code') { t.draft = $('#code').value; t.text = ''; t.error = ''; return renderTrPane(); }
    if (b.dataset.tr === 'clear') { t.draft = ''; t.text = ''; t.error = ''; return renderTrPane(); }
    if (b.dataset.tr === 'settings') { stTab = 'ai'; return settingsDialog(); }
  };
  pane.oninput = e => { if (e.target.id === 'tr-in') detail.tr.draft = e.target.value; };
  renderTrPane();
}

async function renderTrPane() {
  const pane = $('#tr-pane');
  if (!pane || !detail || !detail.tr) return;
  try { aiInfo = await api().get_ai_info(); } catch (e) { /* ignore */ }
  const t = detail.tr;
  const keyWarn = aiInfo.has_key ? '' : `<div class="warn">まだ「APIキー」(AIをつかうためのあいことば)が入っていません。<br>
      <button class="btn green" data-tr="settings" style="margin-top:8px">${ic('gear', 16)}設定で、キーを入れる</button></div>`;
  pane.innerHTML = `<div class="ai">
      <h3>${ic('globe', 20)}日本語に翻訳</h3>
      <p class="note">英語のエラーや、わからない .ahk のコードを、下にはりつけてね。やさしい日本語で説明します。(つかうAI: ${esc((aiInfo.providers || []).find(p => p.id === aiInfo.provider)?.label || '')} / つかった分だけお金がかかります)</p>
      ${keyWarn}
      <textarea class="ask" id="tr-in" placeholder="ここに、エラーやコードをはりつけてね" ${t.busy ? 'disabled' : ''}>${esc(t.draft)}</textarea>
      <div class="ask-bar">
        <button class="btn green ${t.busy ? 'spin' : ''}" data-tr="go" ${t.busy ? 'disabled' : ''}>${ic('globe', 16)}${t.busy ? 'AIが考えています…' : '日本語で説明する'}</button>
        <button class="btn" data-tr="code" ${t.busy ? 'disabled' : ''}>${ic('code', 16)}いまのコードを入れる</button>
        <button class="btn ghost" data-tr="clear" ${t.busy ? 'disabled' : ''}>からにする</button>
      </div>
      ${t.error ? `<div class="warn bad" id="tr-err">${esc(t.error).replace(/\n/g, '<br>')}${t.noKey ? `<br><button class="btn" data-tr="settings" style="margin-top:8px">設定をひらく</button>` : ''}</div>` : ''}
      ${t.text ? `<h3>説明</h3><div class="expl" id="tr-out">${esc(t.text)}</div>` : ''}
    </div>`;
}

async function trExplain(text) {
  const t = detail.tr;
  if (t.busy) return;
  if (!String(text || '').trim()) { t.error = '説明してほしい文章を、はりつけてね。'; t.noKey = false; return renderTrPane(); }
  const id = detail.id;
  t.busy = true; t.error = ''; t.noKey = false; t.text = '';
  renderTrPane();
  let r;
  try { r = await api().ai_explain(text); } catch (e) { r = { ok: false, error: String(e) }; }
  if (!detail || detail.id !== id) return;
  t.busy = false;
  if (r && r.ok) t.text = r.text; else { t.error = (r && r.error) || 'うまくいきませんでした。'; t.noKey = !!(r && r.no_key); }
  renderTrPane();
}

async function trExplainError() {
  const m = macroById(detail.id);
  if (!m || !m.error) return;
  showTab('translate');
  detail.tr.draft = m.error;
  return trExplain(m.error);
}

function positionPill(animate = true) {
  const tabs = $('#tabs');
  if (!tabs) return;
  const act = $('.tab.active', tabs), pill = $('.tab-pill', tabs);
  if (!act || !act.offsetWidth) return;
  if (!animate) pill.style.transition = 'none';
  pill.style.width = act.offsetWidth + 'px';
  pill.style.transform = `translateX(${act.offsetLeft}px)`;
  if (!animate) { void pill.offsetWidth; pill.style.transition = ''; }
}

function showTab(name) {
  if (!detail || detail.tab === name) return;
  detail.tab = name;
  $$('#tabs .tab').forEach(t => t.classList.toggle('active', t.dataset.tab === name));
  $$('.pane', $('#page-detail')).forEach(p => p.classList.toggle('active', p.dataset.pane === name));
  positionPill(true);
  if (name === 'ai') renderAiPane();
  if (name === 'translate') renderTrPane();
}

function updateGutter() {
  const n = $('#code').value.split('\n').length;
  const g = $('#gutter');
  if (g.dataset.n !== String(n)) {
    g.textContent = Array.from({ length: n }, (_, i) => i + 1).join('\n');
    g.dataset.n = String(n);
  }
  g.scrollTop = $('#code').scrollTop;
}

function renderState() {
  const el = $('#d-state');
  if (!el || !detail) return;
  const enc = ENC_NAMES[detail.enc] || detail.enc;
  let text, cls = 'state';
  if (!detail.loaded) { text = 'ファイルを読めません'; cls += ' bad'; }
  else if (detail.msg) { text = detail.msg; cls += ' ok'; }
  else if (detail.dirty) { text = `● 未保存の変更があります   ・   文字コード: ${enc}`; cls += ' dirty'; }
  else text = `変更なし   ・   文字コード: ${enc}`;
  el.className = cls;
  el.textContent = text;
}

function setDirty(b) {
  detail.dirty = b;
  detail.msg = '';
  api().set_dirty(b);
  renderState();
}

function onCodeInput() {
  if (!detail || !detail.loaded) return;
  updateGutter();
  const d = $('#code').value !== detail.original;
  if (d !== detail.dirty) setDirty(d);
}

function onCodeKey(e) {
  if (e.key === 'Tab' && !e.ctrlKey && !e.altKey && !e.shiftKey) {
    e.preventDefault();
    if (!document.execCommand('insertText', false, '\t')) {
      const ta = e.target;
      ta.setRangeText('\t', ta.selectionStart, ta.selectionEnd, 'end');
      onCodeInput();
    }
  }
}

async function loadFile() {
  const r = await api().read_file(detail.id);
  const ta = $('#code');
  if (!ta) return;
  if (!r.ok) {
    ta.value = 'ファイルを読めませんでした。\n' + (r.error || '');
    ta.disabled = true;
    detail.loaded = false;
  } else {
    Object.assign(detail, { enc: r.enc, crlf: r.crlf, wasAscii: r.was_ascii, original: r.text, loaded: true });
    ta.disabled = false;
    ta.value = r.text;
  }
  detail.dirty = false;
  detail.msg = '';
  api().set_dirty(false);
  updateGutter();
  renderState();
}

async function saveCode() {
  if (!detail || !detail.loaded) return false;
  const text = $('#code').value;
  let r = await api().write_file(detail.id, text, detail.enc, detail.crlf, detail.wasAscii, false);
  if (!r.ok && r.code === 'encode') {
    const c = await confirmBox(r.error + '\nUTF-8(BOM付き)にして保存しますか?', { ok: '保存する' });
    if (c !== 'ok') return false;
    r = await api().write_file(detail.id, text, detail.enc, detail.crlf, detail.wasAscii, true);
  }
  if (!r.ok) { await alertBox(r.error || '保存できませんでした。'); return false; }
  detail.enc = r.enc;
  detail.wasAscii = r.was_ascii;
  detail.original = text;
  const now = $('#code') ? $('#code').value : text;
  detail.dirty = now !== text;
  api().set_dirty(detail.dirty);
  detail.msg = detail.dirty ? '' : '保存しました。' + (r.running ? '動いているマクロは、いちどストップして、もう一度プレイすると新しい内容になります。' : '');
  renderState();
  toast('保存しました');
  return true;
}

async function revertCode() {
  if (!detail) return;
  if (detail.dirty && (await confirmBox('変更をすてて、最後に保存した状態にもどしますか?', { ok: 'もどす' })) !== 'ok') return;
  await loadFile();
}

async function confirmLeave() {
  const r = await confirmBox('変更がまだ保存されていません。\n保存しますか?', { ok: '保存する', extra: '保存しない', cancel: 'キャンセル' });
  if (r === 'ok') return await saveCode();
  return r === 'extra';
}

// ------------------------------------------------------------ ページの移動(もどる / すすむ つき)
function valid(t) { return t.page !== 'detail' || !!macroById(t.id); }

async function show(target, { dir = 'fwd', force = false } = {}) {
  // 詳細画面から出る(べつのマクロへ移る)とき、保存していない変更を聞く
  if (current.page === 'detail' && (target.page !== 'detail' || target.id !== current.id)) {
    if (!force && detail && detail.dirty && !(await confirmLeave())) return false;
    detail = null;
    api().set_dirty(false);
  }
  current = target;
  $('#content').dataset.dir = dir;
  const pages = { home: '#page-home', explore: '#page-explore', detail: '#page-detail' };
  Object.entries(pages).forEach(([k, sel]) => {
    const el = $(sel);
    if (k === target.page) { el.classList.remove('active'); void el.offsetWidth; el.classList.add('active'); }
    else el.classList.remove('active');
  });
  $$('.nav-btn[data-page]').forEach(b => b.classList.toggle('active', b.dataset.page === (target.page === 'detail' ? 'home' : target.page)));
  updateCrumb();
  if (target.page === 'home') renderLibrary({ animate: true });
  else if (target.page === 'detail') await renderDetail(target.id);
  return true;
}

async function navigate(page, id = null, { force = false } = {}) {
  const t = { page, id };
  if (same(t, H.stack[H.idx])) return;
  if (!(await show(t, { dir: 'fwd', force }))) return;
  H.stack.splice(H.idx + 1);
  H.stack.push(t);
  if (H.stack.length > 60) H.stack.shift();
  H.idx = H.stack.length - 1;
  updateNavButtons();
}

function targetIndex(step) {
  let i = H.idx + step;
  while (i >= 0 && i < H.stack.length && !valid(H.stack[i])) i += step;
  return i >= 0 && i < H.stack.length ? i : null;
}

async function go(step) {
  if (dialogStack.length) return;
  const i = targetIndex(step);
  if (i === null) return;
  if (await show(H.stack[i], { dir: step < 0 ? 'back' : 'fwd' })) {
    H.idx = i;
    updateNavButtons();
  }
}

function updateNavButtons() {
  const b = $('#btn-back'), f = $('#btn-fwd');
  const cb = targetIndex(-1) !== null, cf = targetIndex(1) !== null;
  if (b.disabled === cb) b.disabled = !cb;
  if (f.disabled === cf) f.disabled = !cf;
}

function updateCrumb() {
  const c = $('#crumb');
  let html;
  if (current.page === 'home') html = '<b>ホーム</b>';
  else if (current.page === 'explore') html = '<b>マクロを探す</b>';
  else {
    const m = macroById(current.id);
    html = `<a href="#" data-go="home">ホーム</a><span>›</span><b>${esc(m ? m.name : '')}</b>`;
  }
  if (c.dataset.sig !== html) { c.innerHTML = html; c.dataset.sig = html; }
}

function renderPill() {
  const pill = $('#pill');
  const n = S.running;
  pill.classList.toggle('on', n > 0);
  const t = n ? `実行中 ${n}件` : '実行中のマクロはありません';
  if ($('#pill-text').textContent !== t) $('#pill-text').textContent = t;
  const sa = $('#stopall');
  sa.hidden = n === 0;
  const key = (S.settings && S.settings.stop_hotkey) || '';
  const lbl = `${ic('stop', 14)}ぜんぶ止める`;
  if (sa.dataset.sig !== lbl + key) {
    sa.innerHTML = lbl; sa.dataset.sig = lbl + key;
    sa.dataset.tip = key ? `キーでも止められます: ${key}` : ''; sa.dataset.tipPos = 'bottom';
  }
}

// ------------------------------------------------------------ アップデート(右上)
function renderUpdate() {
  const b = $('#upd');
  const u = S.update || {};
  const show = !!(u.available || u.state === 'downloading' || u.state === 'ready');
  b.hidden = !show;
  if (!show) return;
  let t = `${ic('up', 15)}アップデート v${esc(u.version)}`;
  if (u.state === 'downloading') t = `${ic('download', 15)}ダウンロード中 ${u.progress || 0}%`;
  else if (u.state === 'ready') t = `${ic('download', 15)}入れかえています…`;
  b.classList.toggle('busy', u.state === 'downloading' || u.state === 'ready');
  if (b.dataset.sig !== t) { b.innerHTML = t; b.dataset.sig = t; }
}

// GitHub のリリースメモ(Markdown)を、やさしい読める文字にする
function plainNotes(t) {
  return String(t || '').replace(/\r/g, '').split('\n').map(l =>
    l.replace(/^\s{0,3}#{1,6}\s*/, '■ ').replace(/^\s*[-*+]\s+/, '・').replace(/\*\*|__|`/g, '').replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
  ).join('\n').trim();
}
const notesHtml = t => `<div class="notes"><h4>この版の変更点</h4><pre>${esc(plainNotes(t) || 'くわしい変更点は、書かれていません。')}</pre></div>`;

let whatsNewShown = false;
async function whatsNewDialog() {
  const w = S.whats_new;
  if (!w || whatsNewShown) return;
  whatsNewShown = true;
  await openDialog({
    title: `アップデートできました! v${w.version}`, width: 520,
    bodyHtml: `<p class="msg">新しい版になりました。変わったところは、こちらです。</p>${notesHtml(w.notes)}`,
    buttons: [{ label: 'OK', cls: 'green', primary: true, value: 'ok' }],
  });
  try { await api().ack_whats_new(); } catch (e) { /* ignore */ }
}

let rollbackShown = false;
async function rollbackDialog() {
  const v = S.rolled_back;
  if (!v || rollbackShown) return;
  rollbackShown = true;
  await openDialog({
    title: '前の版にもどしました', width: 520,
    bodyHtml: `<p class="msg">新しい版 v${esc(v)} がうまく起動しなかったので、自動で前の版にもどしました。<br>マクロや設定は、そのままです。<br><br>次の新しい版が出たら、また右上でお知らせします。</p>`,
    buttons: [{ label: 'OK', cls: 'green', primary: true, value: 'ok' }],
  });
  try { await api().ack_rollback(); } catch (e) { /* ignore */ }
}

async function updateDialog() {
  const u = S.update || {};
  if (!u.available || u.state === 'downloading' || u.state === 'ready') return;
  const canAuto = u.frozen && u.verified;
  const msg = canAuto
    ? `新しい版 v${u.version} が出ています。\nいま入れかえますか?\n(アプリは一度とじて、自動で開きなおします。\n動いているマクロは止まります)`
    : `新しい版 v${u.version} が出ています。\n${u.frozen ? '安全の確認用データがないので、自動では入れかえません。' : 'いまはソースから動かしているので、自動では入れかえられません。'}\n配布ページを開きますか?`;
  const okLabel = canAuto ? 'いま入れかえる' : '配布ページを開く';
  const c = await openDialog({
    title: 'アップデート', width: 520,
    bodyHtml: `<p class="msg">${esc(msg).replace(/\n/g, '<br>')}</p>${notesHtml(u.notes)}`,
    buttons: [{ label: 'あとで', value: 'cancel' }, { label: okLabel, cls: 'green', primary: true, value: 'ok' }],
  });
  if (c !== 'ok') return;
  if (!canAuto) { await api().open_release_page(); return; }
  const r = await api().install_update();
  if (r && !r.ok) {
    if (r.page) await api().open_release_page();
    toast(r.error || 'アップデートできませんでした。', { err: true });
  }
  refreshState(true);
}

let lastUpdErr = '';
async function checkUpdate() {
  try { await api().check_update(); await refreshState(true); } catch (e) { /* ignore */ }
}

// ------------------------------------------------------------ Python から最新の状態をもらう
let refreshing = false;
async function refreshState(force = false) {
  if (refreshing && !force) return;
  refreshing = true;
  try {
    const st = await api().get_state();
    if (!force && st.rev === S.rev) return;
    const prevErr = S.update && S.update.error;
    S = st;
    if (st.update && st.update.state === 'error' && st.update.error && st.update.error !== prevErr && st.update.available) toast(st.update.error, { err: true });
    applySettings();
    renderPill();
    renderUpdate();
    if (S.whats_new && !whatsNewShown) whatsNewDialog();
    if (S.rolled_back && !rollbackShown) rollbackDialog();
    if (current.page === 'home') renderLibrary();
    else if (current.page === 'detail') {
      const m = macroById(current.id);
      if (!m) navigate('home', null, { force: true });
      else {
        updateDetailHead();
        if (detail && m.path !== detail.path) { detail.path = m.path; await loadFile(); }
      }
    }
    updateCrumb();
    updateNavButtons();
  } finally { refreshing = false; }
}

// ------------------------------------------------------------ ダイアログたち
async function newMacroDialog() {
  const v = (S.settings && S.settings.new_version) || 'v2';
  const r = await openDialog({
    title: '新しいマクロをつくる', width: 520,
    bodyHtml: `<p class="lead">ファイルがなくても、ここから作れます</p>
      <div class="row"><label>名前</label><input id="nm-name" type="text" placeholder="例: 連打" autocomplete="off"></div>
      <div class="row"><label>AHKのバージョン</label><select id="nm-ver"><option value="v2"${v === 'v2' ? ' selected' : ''}>v2</option><option value="v1"${v === 'v1' ? ' selected' : ''}>v1</option></select></div>
      <div class="row"><label>グループ(任意)</label><input id="nm-group" type="text" placeholder="例: Roblox" autocomplete="off"></div>
      <div class="row"><label>ショートカット</label><label class="chk"><input type="checkbox" id="nm-sc"> スタートメニューにも作る(右クリックで、タスクバーにピン留めできます)</label></div>
      <p class="hint">ファイル(.ahk)は、マクロの置き場所のフォルダに自動でつくります。<br>つくったら、そのままコードの画面が開きます。</p>`,
    buttons: [
      { html: `${ic('file', 16)}いまあるファイルを使う`, cls: 'ghost', left: true, value: 'existing' },
      { label: 'キャンセル', value: null },
      {
        label: 'つくる', cls: 'green', primary: true,
        onClick: async ctx => {
          const res = await api().create_macro(ctx.$('#nm-name').value, ctx.$('#nm-ver').value, ctx.$('#nm-group').value, ctx.$('#nm-sc').checked);
          if (!res.ok) { await alertBox(res.error || 'つくれませんでした。'); return false; }
          if (res.shortcut_error) toast(res.shortcut_error, { err: true });
          await refreshState(true);
          return { created: res.id };
        },
      },
    ],
  });
  if (r === 'existing') macroDialog(null);
  else if (r && r.created) navigate('detail', r.created);
}

async function macroDialog(m) {
  const edit = !!m;
  const d = m || { name: '', path: '', version: 'auto', group: '', icon: '' };
  const opt = (val, label) => `<option value="${val}"${d.version === val ? ' selected' : ''}>${label}</option>`;
  const buttons = [];
  if (edit) {
    buttons.push({
      label: '削除', cls: 'red', left: true,
      onClick: async () => {
        const msg = m.managed
          ? 'このマクロのファイルを、置き場所のフォルダから消します。\nもとにもどせません。いいですか?'
          : 'このマクロをリストから消しますか?\n(ファイル自体は消えません)';
        if ((await confirmBox(msg, { ok: '消す', danger: true })) !== 'ok') return false;
        const r = await api().delete_macro(m.id);
        if (!r.ok) { await alertBox(r.error || '消せませんでした。'); return false; }
        await refreshState(true);
        return 'deleted';
      },
    });
  }
  buttons.push({ label: 'キャンセル', value: null });
  buttons.push({
    label: edit ? '保存' : '登録', cls: 'green', primary: true,
    onClick: async ctx => {
      const fields = {
        name: ctx.$('#ed-name').value.trim(), path: ctx.$('#ed-path').value.trim(), version: ctx.$('#ed-ver').value,
        group: ctx.$('#ed-group').value.trim(), icon: ctx.$('#ed-icon').value.trim(),
      };
      const r = edit ? await api().update_macro(m.id, fields) : await api().add_existing(fields);
      if (!r.ok) { await alertBox(r.error || '保存できませんでした。'); return false; }
      await refreshState(true);
      return 'saved';
    },
  });
  await openDialog({
    title: edit ? 'マクロを編集' : 'いまあるファイルを登録', width: 560, buttons,
    bodyHtml: `
      <div class="row"><label>名前</label><input id="ed-name" type="text" value="${esc(d.name)}" autocomplete="off"></div>
      <div class="row"><label>ファイル(.ahk)</label><input id="ed-path" type="text" value="${esc(d.path)}" autocomplete="off"><button class="btn" data-pick="ahk:ed-path">選ぶ</button></div>
      <div class="row"><label>AHKのバージョン</label><select id="ed-ver">${opt('auto', '自動')}${opt('v1', 'v1')}${opt('v2', 'v2')}</select></div>
      <div class="row"><label>グループ</label><input id="ed-group" type="text" value="${esc(d.group)}" placeholder="例: Roblox" autocomplete="off"></div>
      <div class="row"><label>アイコン(任意)</label><input id="ed-icon" type="text" value="${esc(d.icon)}" autocomplete="off"><button class="btn" data-pick="icon:ed-icon">選ぶ</button></div>`,
    onMount: ctx => wirePickers(ctx, (target, p) => {
      if (target === 'ed-path' && !ctx.$('#ed-name').value.trim()) ctx.$('#ed-name').value = p.split(/[\\/]/).pop().replace(/\.ahk$/i, '');
    }),
  });
}

// ------------------------------------------------------------ 設定(Modrinth 風:左にメニュー、右に中身)
const THEMES = [
  { key: 'dark', label: 'ダーク', icon: 'moon' },
  { key: 'light', label: 'ライト', icon: 'sun' },
  { key: 'oled', label: 'OLED', icon: null },
  { key: 'system', label: 'システムと同期', icon: null },
];
const ACCENTS = [
  { key: 'green', c: '#1bd96a', name: 'グリーン' }, { key: 'blue', c: '#3b82f6', name: 'ブルー' },
  { key: 'purple', c: '#a855f7', name: 'パープル' }, { key: 'pink', c: '#ec4899', name: 'ピンク' },
  { key: 'orange', c: '#f59e0b', name: 'オレンジ' },
];
const SETTINGS_NAV = [
  { group: 'ディスプレイ', items: [{ k: 'display', label: '表示設定', icon: 'palette' }, { k: 'motion', label: '動作', icon: 'sliders' }] },
  { group: 'マクロ', items: [{ k: 'folder', label: '置き場所', icon: 'folder' }, { k: 'ahk', label: 'AutoHotkey', icon: 'terminal' }] },
  { group: 'アプリ', items: [{ k: 'ai', label: 'AI・翻訳', icon: 'sparkle' }, { k: 'about', label: 'このアプリについて', icon: 'info' }] },
];
let stTab = 'display';

// 設定は、変えた瞬間に反映して、そのまま保存する
async function setSetting(patch) {
  Object.assign(S.settings, patch);
  applySettings();
  let r;
  try { r = await api().save_settings(patch); } catch (e) { r = { ok: false, error: String(e) }; }
  if (!r || !r.ok) toast((r && r.error) || '保存できませんでした。', { err: true });
  await refreshState(true);
  return r;
}

async function commitFont(input) {
  const f = input.value.trim();
  if (!f || f === FONT_DEFAULT) { input.value = FONT_DEFAULT; await setSetting({ font: '' }); return; }
  if (!fontInstalled(f)) {
    const c = await confirmBox(`「${f}」は、このパソコンに入っていないかもしれません。\nそれでも使いますか?`, { ok: '使う' });
    if (c !== 'ok') { input.value = S.settings.font || FONT_DEFAULT; return; }
  }
  await setSetting({ font: f });
  toast('フォントを変えました');
}

function paneHtml(k, env) {
  const st = S.settings || {};
  if (k === 'display') {
    const theme = st.theme || 'dark', accent = ACCENT_KEYS.includes(st.accent) ? st.accent : 'green';
    const curFont = (st.font || '').trim() || FONT_DEFAULT;
    const fonts = env.fonts.includes(curFont) ? env.fonts : [curFont, ...env.fonts];
    return `<div class="st-pane">
      <h3 class="st-h">カラーテーマ</h3>
      <p class="st-p">AHK Launcher 全体のカラーテーマを選んでください。</p>
      <div class="themes">${THEMES.map(t => `
        <button class="theme" data-theme-pick="${t.key}" aria-pressed="${t.key === theme}">
          <div class="prev" data-prev="${t.key}"><div class="mini"><i class="sq"></i><div class="ln"><b></b><b class="s"></b></div></div></div>
          <div class="lab"><span class="radio"></span>${t.label}${t.icon ? ic(t.icon, 15) : ''}</div>
        </button>`).join('')}</div>
      <div class="st-hr"></div>
      <h3 class="st-h">アクセントカラー</h3>
      <p class="st-p">ボタンや、選んでいる場所の色です。</p>
      <div class="swatches">${ACCENTS.map(a => `<button class="sw" data-accent-pick="${a.key}" style="--c:${a.c}" aria-pressed="${a.key === accent}" data-tip="${a.name}" data-tip-pos="top" aria-label="${a.name}"></button>`).join('')}</div>
      <div class="st-hr"></div>
      <h3 class="st-h">フォント</h3>
      <p class="st-p">画面全体の文字の形です。リストから選ぶか、フォントの名前を入れて Enter を押します。</p>
      <div class="frow"><input id="st-font" type="text" list="fontlist" value="${esc(curFont)}" autocomplete="off"><datalist id="fontlist">${fonts.map(f => `<option value="${esc(f)}">`).join('')}</datalist><button class="btn" id="st-font-reset">初期にもどす</button></div>
    </div>`;
  }
  if (k === 'motion') {
    return `<div class="st-pane">
      <h3 class="st-h">動き</h3>
      <p class="st-p">アニメーション(画面がスッと動く動き)についての設定です。</p>
      <div class="srow"><div><h4>パフォーマンスモード</h4><p>アニメーションを全部止めて、パソコンへの負担を軽くします。<br>スイッチを切りかえた瞬間に反映されます。</p></div>
        <label class="switch"><input type="checkbox" id="st-perf"${st.performance ? ' checked' : ''}><i></i></label></div>
      <div class="st-hr"></div>
      <h3 class="st-h">裏で動く</h3>
      <div class="srow"><div><h4>× を押しても、裏で動きつづける</h4><p>画面右下の小さなアイコンにかくれます。起動キーと自動スタートも、そのまま使えます。<br>終わらせるときは、アイコンを右クリックして「終了」。</p></div>
        <label class="switch"><input type="checkbox" id="st-tray"${st.tray ? ' checked' : ''}><i></i></label></div>
      <div class="srow"><div><h4>パソコンをつけたら、自動で開く</h4><p>「裏で動きつづける」も入れておくと、画面は出さずに、裏で始まります。</p></div>
        <label class="switch"><input type="checkbox" id="st-auto"${st.autostart ? ' checked' : ''}><i></i></label></div>
      <div class="st-hr"></div>
      <h3 class="st-h">ぜんぶ止めるキー</h3>
      <p class="st-p">マクロが暴走したときに、どの画面にいても、このキーを押すと、動いているマクロを<b>ぜんぶ止めます</b>。<br>
        書き方の例: <b>Ctrl+Alt+F12</b>(Ctrl / Alt / Shift / Win を1つ以上 + キー)。空っぽにすると、キーでは止められません(ボタンはつかえます)。</p>
      <div class="frow"><input id="st-hotkey" type="text" value="${esc(st.stop_hotkey || '')}" placeholder="Ctrl+Alt+F12" autocomplete="off"></div>
      ${st.stop_hotkey && S.hotkey_ok === false ? '<p class="st-p" style="color:var(--red)">このキーは、いま使えません。ほかのアプリが使っているかもしれません。ちがうキーにしてみてね。</p>' : ''}
    </div>`;
  }
  if (k === 'folder') {
    return `<div class="st-pane">
      <h3 class="st-h">マクロの置き場所</h3>
      <p class="st-p">このフォルダに .ahk を入れると、自動でライブラリに出ます。<br>フォルダの中にフォルダを作ると、その名前が「グループ」になります。</p>
      <div class="frow"><input id="st-dir" type="text" value="${esc(S.macro_dir)}" autocomplete="off"><button class="btn" data-pick="dir:st-dir">${ic('folder', 16)}選ぶ</button></div>
      <div class="frow"><button class="btn" id="st-open">${ic('folder', 16)}フォルダを開く</button></div>
    </div>`;
  }
  if (k === 'ahk') {
    const ph = arr => (arr && arr[0]) ? esc(arr[0]) : '(見つかりませんでした)';
    return `<div class="st-pane">
      <h3 class="st-h">AutoHotkey の場所</h3>
      <p class="st-p">空っぽなら、自動で探します。</p>
      <div class="flabel">v1 の exe</div>
      <div class="frow"><input id="st-v1" type="text" value="${esc(st.v1 || '')}" placeholder="${ph(env.found.v1)}" autocomplete="off"><button class="btn" data-pick="exe:st-v1">選ぶ</button></div>
      <div class="flabel">v2 の exe</div>
      <div class="frow"><input id="st-v2" type="text" value="${esc(st.v2 || '')}" placeholder="${ph(env.found.v2)}" autocomplete="off"><button class="btn" data-pick="exe:st-v2">選ぶ</button></div>
      <div class="st-hr"></div>
      <div class="srow"><div><h4>判定できないとき</h4><p>.ahk の中身から v1 か v2 かわからないとき、どちらで動かすかです。</p></div>
        <select id="st-def"><option value="v1"${st.default_version !== 'v2' ? ' selected' : ''}>v1</option><option value="v2"${st.default_version === 'v2' ? ' selected' : ''}>v2</option></select></div>
    </div>`;
  }
  if (k === 'ai') {
    const ai = env.ai || {};
    const provs = ai.providers || [];
    const cur = provs.find(p => p.id === ai.provider) || provs[0] || { label: 'Claude', key_hint: 'sk-ant-…', site: '' };
    return `<div class="st-pane">
      <h2>AI・翻訳</h2>
      <div class="warn" style="padding:12px 14px;border-radius:12px;background:rgba(var(--accent-rgb),.12);line-height:1.8;font-size:13px">
        「AIで作る」と「日本語に翻訳」は、AIのサービスにつなぎます。<br>
        ・つかった分だけ、<b>お金がかかります</b>(サービスごとにちがいます)。お家の人に、かならず相談してね。<br>
        ・APIキー(あいことば)は、<b>だれにも見せないでね</b>。このパソコンの中にだけ、かくして保存します。</div>
      <div class="flabel">つかうAIサービス</div>
      <div class="frow"><select id="st-aiprov">${provs.map(p => `<option value="${p.id}"${p.id === ai.provider ? ' selected' : ''}>${esc(p.label)}${p.has_key ? ' ・キーあり' : ''}</option>`).join('')}</select></div>
      <div class="flabel">${esc(cur.label)} のAPIキー ${ai.has_key ? `<span class="tag" style="margin-left:8px">設定ずみ ${esc(ai.hint)}</span>` : ''}</div>
      <div class="frow"><input id="st-aikey" class="secret" type="password" autocomplete="off" placeholder="${ai.has_key ? '新しいキーを入れると、おきかわります' : esc(cur.key_hint) + ' をはりつけて、Enter'}">
        ${ai.has_key ? '<button class="btn red" id="st-aikey-clear">けす</button>' : ''}</div>
      <div class="flabel">つかうモデル</div>
      <div class="frow"><input id="st-aimodel" type="text" value="${esc(ai.model || '')}" autocomplete="off"></div>
      <p class="hint" style="color:var(--sub);font-size:12px;line-height:1.8">キーは、${esc(cur.site)} のサイトで作れます。<br>モデルの名前は古くなることがあります。「モデルの名前がちがう」と出たら、そのサイトで新しい名前を調べて、ここに入れてね。<br>キーはサービスごとに、べつべつに保存されます。</p>
    </div>`;
  }
  const i = env.info || {};
  return `<div class="st-pane">
    <div class="about"><div class="logo">${ic('play', 32)}</div><div><h4>${esc(i.app || 'AHK Launcher')}</h4><p>バージョン ${esc(i.version || '')}</p></div></div>
    <dl class="kv">
      <dt>OS</dt><dd>${esc(i.os || '')}</dd>
      <dt>マクロの置き場所</dt><dd class="selectable">${esc(S.macro_dir)}</dd>
      <dt>設定データの場所</dt><dd class="selectable">${esc(i.data_dir || '')}</dd>
    </dl>
    <button class="btn" id="st-open-data">${ic('folder', 16)}設定データの場所を開く</button>
    <div class="st-hr"></div>
    <h2 style="margin:0 0 6px">アップデート</h2>
    <p class="hint" style="color:var(--sub);font-size:12px;line-height:1.8;margin:0">新しい版をくばっている場所(GitHub)の名前です。<br>例: <b>ユーザー名/リポジトリ名</b>。からっぽにすると、初めの場所(rannrina7-eng/AHK-Launcher)にもどります。</p>
    <div class="frow"><input id="st-repo" type="text" value="${esc(st.update_repo || '')}" placeholder="ユーザー名/リポジトリ名" autocomplete="off"><button class="btn" id="st-upcheck">${ic('download', 16)}いま調べる</button></div>
    <p class="hint" id="st-upmsg" style="color:var(--sub);font-size:12px;line-height:1.8;margin:0"></p>
  </div>`;
}

function showSettingsPane(ctx, k) {
  stTab = k;
  $$('.st-item', ctx.el).forEach(b => b.classList.toggle('active', b.dataset.k === k));
  const main = ctx.$('#st-main');
  main.innerHTML = paneHtml(k, ctx.env);
  main.scrollTop = 0;
}

async function settingsDialog() {
  const env = { found: { v1: [], v2: [] }, info: {}, fonts: [] };
  try { env.found = await api().get_detected_ahk(); } catch (e) { /* ignore */ }
  try { env.info = await api().get_info(); } catch (e) { /* ignore */ }
  try { env.ai = await api().get_ai_info(); } catch (e) { /* ignore */ }
  env.fonts = FONT_CANDIDATES.filter(fontInstalled);
  const nav = SETTINGS_NAV.map(g => `<div class="st-group">${g.group}</div>${g.items.map(i =>
    `<button class="st-item" data-k="${i.k}">${ic(i.icon, 19)}${i.label}${i.badge ? `<span class="tag">${i.badge}</span>` : ''}</button>`).join('')}`).join('');
  await openDialog({
    bare: true, cls: 'settings',
    bodyHtml: `
      <div class="st-head"><h2>設定</h2><button class="round" data-close aria-label="閉じる">${ic('x', 18)}</button></div>
      <div class="st-body">
        <nav class="st-nav">${nav}<div class="st-foot">${esc(env.info.app || 'AHK Launcher')} ${esc(env.info.version || '')}<br>${esc(env.info.os || '')}</div></nav>
        <div class="st-main" id="st-main"></div>
      </div>`,
    onMount: ctx => {
      ctx.env = env;
      ctx.$('[data-close]').onclick = () => ctx.close(null);
      $$('.st-item', ctx.el).forEach(b => { b.onclick = () => { if (stTab !== b.dataset.k) showSettingsPane(ctx, b.dataset.k); }; });
      showSettingsPane(ctx, stTab);
      const main = ctx.$('#st-main');
      main.onclick = async e => {
        const th = e.target.closest('[data-theme-pick]');
        if (th) {
          $$('[data-theme-pick]', main).forEach(x => x.setAttribute('aria-pressed', String(x === th)));
          return setSetting({ theme: th.dataset.themePick });
        }
        const ac = e.target.closest('[data-accent-pick]');
        if (ac) {
          $$('[data-accent-pick]', main).forEach(x => x.setAttribute('aria-pressed', String(x === ac)));
          return setSetting({ accent: ac.dataset.accentPick });
        }
        const pk = e.target.closest('[data-pick]');
        if (pk) {
          const [kind, target] = pk.dataset.pick.split(':');
          const p = await api().pick(kind);
          if (p) { const inp = $('#' + target, main); inp.value = p; inp.dispatchEvent(new Event('change', { bubbles: true })); }
          return;
        }
        if (e.target.closest('#st-open')) { const r = await api().open_macro_dir(); if (r && !r.ok) alertBox(r.error); }
        else if (e.target.closest('#st-open-data')) api().open_data_dir();
        else if (e.target.closest('#st-aikey-clear')) { await api().save_ai_settings({ clear_key: true }); env.ai = await api().get_ai_info(); showSettingsPane(ctx, 'ai'); toast('キーを けしました'); }
        else if (e.target.closest('#st-upcheck')) {
          const msg = $('#st-upmsg', main);
          msg.textContent = '調べています…';
          const u = await api().check_update(true); await refreshState(true);
          msg.textContent = u.error ? u.error : (u.available ? `新しい版 v${u.version} があります!(右上のボタンから入れかえできます)` : (S.settings.update_repo ? 'いまが、いちばん新しい版です。' : '更新元の名前を入れてね。'));
        }
        else if (e.target.closest('#st-font-reset')) { $('#st-font', main).value = FONT_DEFAULT; setSetting({ font: '' }); }
      };
      main.onchange = async e => {
        const t = e.target;
        if (t.id === 'st-font') commitFont(t);
        else if (t.id === 'st-perf') setSetting({ performance: t.checked });
        else if (t.id === 'st-tray') setSetting({ tray: t.checked });
        else if (t.id === 'st-auto') { await setSetting({ autostart: t.checked }); t.checked = !!S.settings.autostart; }
        else if (t.id === 'st-hotkey') {
          const r = await setSetting({ stop_hotkey: t.value.trim() });
          if (r && r.ok) { t.value = S.settings.stop_hotkey || ''; showSettingsPane(ctx, 'motion'); } else t.value = S.settings.stop_hotkey || '';
        }
        else if (t.id === 'st-dir') {
          const r = await setSetting({ macro_dir: t.value.trim() });
          if (r && r.ok) toast('置き場所を変えました'); else t.value = S.macro_dir;
        }
        else if (t.id === 'st-aikey') {
          if (t.value.trim()) { await api().save_ai_settings({ api_key: t.value.trim() }); t.value = ''; ctx.env.ai = await api().get_ai_info(); showSettingsPane(ctx, 'ai'); toast('キーを保存しました'); }
        }
        else if (t.id === 'st-aiprov') { await api().save_ai_settings({ provider: t.value }); ctx.env.ai = await api().get_ai_info(); showSettingsPane(ctx, 'ai'); }
        else if (t.id === 'st-aimodel') { await api().save_ai_settings({ model: t.value.trim() }); ctx.env.ai = await api().get_ai_info(); t.value = ctx.env.ai.model; }
        else if (t.id === 'st-repo') {
          const r = await setSetting({ update_repo: t.value.trim() });
          if (r && r.ok) checkUpdate(); else t.value = S.settings.update_repo || '';
        }
        else if (t.id === 'st-v1') setSetting({ v1: t.value.trim() });
        else if (t.id === 'st-v2') setSetting({ v2: t.value.trim() });
        else if (t.id === 'st-def') setSetting({ default_version: t.value });
      };
    },
  });
}

// ------------------------------------------------------------ つなぐ
function bind() {
  $('#btn-back').onclick = () => go(-1);
  $('#btn-fwd').onclick = () => go(1);
  $('#upd').onclick = () => updateDialog();
  $$('.nav-btn[data-page]').forEach(b => { b.onclick = () => navigate(b.dataset.page); });
  $('#btn-settings').onclick = settingsDialog;
  $('#btn-new').onclick = newMacroDialog;
  $('#btn-pack').onclick = packDialog;
  $('#ahk-banner').onclick = e => {
    const b = e.target.closest('[data-ahk]');
    if (!b) return;
    if (b.dataset.ahk === 'site') openAhkSite();
    else { stTab = 'ahk'; settingsDialog(); }
  };
  $('#btn-open-dir').onclick = async () => { const r = await api().open_macro_dir(); if (r && !r.ok) alertBox(r.error); };
  $('#dir-label').onclick = e => { e.preventDefault(); $('#btn-open-dir').click(); };
  $('#search').oninput = () => renderLibrary();
  $('#group').onchange = () => renderLibrary();
  $('#sort').onchange = e => setSetting({ sort: e.target.value });
  $('#favonly').onclick = () => { favOnly = !favOnly; renderLibrary(); };
  $('#stopall').onclick = async () => {
    const r = await api().stop_all();
    await refreshState(true);
    toast(r && r.count ? `${r.count}件を、ぜんぶ止めました` : '動いているマクロはありません');
  };
  $('#crumb').onclick = e => { const a = e.target.closest('[data-go]'); if (a) { e.preventDefault(); navigate(a.dataset.go); } };

  $('#grid').addEventListener('click', e => {
    const card = e.target.closest('.card');
    if (!card) return;
    const id = card.dataset.id;
    const act = (e.target.closest('[data-act]') || {}).dataset?.act;
    if (act === 'fav') { const m = macroById(id); api().set_favorite(id, !(m && m.fav)).then(() => refreshState(true)); }
    else if (act === 'toggle') toggleMacro(id);
    else if (act === 'more') macroDialog(macroById(id));
    else navigate('detail', id);       // 「</>」ボタン・カードそのもの → 詳細画面
  });

  $('#page-detail').addEventListener('change', e => { if (e.target.id === 'd-sc' && detail) toggleShortcut(e.target.checked); });
  $('#page-detail').addEventListener('click', e => {
    const tab = e.target.closest('.tab');
    if (tab) return showTab(tab.dataset.tab);
    const act = (e.target.closest('[data-act]') || {}).dataset?.act;
    if (!act || !detail) return;
    if (act === 'd-back') navigate('home');
    else if (act === 'd-toggle') toggleMacro(detail.id);
    else if (act === 'd-launch') launchDialog(macroById(detail.id));
    else if (act === 'd-edit') macroDialog(macroById(detail.id));
    else if (act === 'd-save') saveCode();
    else if (act === 'd-revert') revertCode();
    else if (act === 'd-hist') historyDialog();
    else if (act === 'd-aifix') aiFix();
    else if (act === 'd-trerr') trExplainError();
    else if (act === 'd-errclose') api().clear_error(detail.id).then(() => refreshState(true));
    else if (act === 'd-sclock') api().open_shortcut_dir().then(r => { if (r && !r.ok) alertBox(r.error); });
    else if (act === 'd-loc') api().open_location(detail.id).then(r => { if (r && !r.ok) alertBox(r.error); });
  });

  // マウスのサイドボタン(もどる / すすむ)
  window.addEventListener('mousedown', e => { if (e.button === 3 || e.button === 4) e.preventDefault(); });
  window.addEventListener('mouseup', e => {
    if (e.button === 3) { e.preventDefault(); lastSide = Date.now(); go(-1); }
    else if (e.button === 4) { e.preventDefault(); lastSide = Date.now(); go(1); }
  });
  window.addEventListener('auxclick', e => { if (e.button === 3 || e.button === 4) e.preventDefault(); });

  // キーボード
  document.addEventListener('keydown', e => {
    const top = dialogStack[dialogStack.length - 1];
    if (top) {
      if (e.key === 'Escape') { e.preventDefault(); top.close(null); }
      else if (e.key === 'Enter' && top.primary && !(e.target.tagName === 'TEXTAREA') && !(e.target.tagName === 'BUTTON')) { e.preventDefault(); top.primary.click(); }
      return;
    }
    if (e.altKey && e.key === 'ArrowLeft') { e.preventDefault(); go(-1); }
    else if (e.altKey && e.key === 'ArrowRight') { e.preventDefault(); go(1); }
    else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
      e.preventDefault();
      if (current.page === 'detail' && detail && detail.tab === 'code') saveCode();
    } else if (e.key === 'F5' || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'r')) e.preventDefault();
  });
  document.addEventListener('contextmenu', e => { if (!e.target.closest('input, textarea')) e.preventDefault(); });

  window.addEventListener('error', e => toast('エラー: ' + (e.message || ''), { err: true }));
  window.addEventListener('unhandledrejection', e => toast('エラー: ' + ((e.reason && e.reason.message) || e.reason || ''), { err: true }));
}

// ブラウザの「戻る/進む」が、アプリの外に出てしまわないように、見えない足場(3つ)を作っておく
let lastSide = 0;
function initHistoryGuard() {
  try {
    history.replaceState({ ahk: 'back' }, '');
    history.pushState({ ahk: 'mid' }, '');
    history.pushState({ ahk: 'fwd' }, '');
    history.go(-1);
  } catch (e) { return; }
  window.addEventListener('popstate', e => {
    const k = e.state && e.state.ahk;
    if (!k || k === 'mid') return;
    const handled = Date.now() - lastSide < 800;      // サイドボタンで、すでに動かしたあとなら、二重に動かさない
    if (k === 'back') { if (!handled) go(-1); history.go(1); }
    else if (k === 'fwd') { if (!handled) go(1); history.go(-1); }
  });
}

let booted = false;
async function boot() {
  if (booted) return;
  booted = true;
  hydrate();
  bind();
  initHistoryGuard();
  await refreshState(true);
  await show({ page: 'home', id: null });
  updateNavButtons();
  document.body.classList.add('ready');
  try { await api().boot_ok(); } catch (e) { /* ignore */ }
  setInterval(() => { refreshState().catch(() => {}); }, 1000);
  checkUpdate();
  setInterval(checkUpdate, 3600 * 1000);
}

// テスト用に、中をのぞけるようにしておく(ふだんは使いません)
window.__ahk = { get detail() { return detail; }, get S() { return S; }, get H() { return H; }, get current() { return current; }, dialogs: dialogStack };
window.__isDirty = () => !!(detail && detail.dirty);

window.addEventListener('pywebviewready', boot);
if (window.pywebview && window.pywebview.api) boot();
})();
