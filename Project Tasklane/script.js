'use strict';
/* =====================================================================
   Tasklane frontend logic.
   Sections: 1 helpers, 2 demo data layer (the ONLY place that touches
   localStorage), 3 state, 4 authentication, 5 views, 6 interactions,
   7 dialogs, 8 navigation/search, 9 start-up.

   DEMO ONLY: localStorage is not secure authentication, is not shared between
   devices and gives no server-side data protection. No passwords are stored or
   verified here. Section 2 is the seam to replace with real API calls.
   ===================================================================== */

/* ---------- 1. HELPERS ---------- */
const $ = (sel, root = document) => root.querySelector(sel);
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); // always escape user text before innerHTML
const uid = () => Math.random().toString(36).slice(2, 10);
const ico = n => `<svg class="ico" aria-hidden="true"><use href="#i-${n}"/></svg>`;
const initials = n => n.split(/\s+/).map(w => w[0]).slice(0, 2).join('').toUpperCase();
let toastTimer;
function toast(msg) { // brief success/info feedback
  const t = $('#toast'); t.textContent = msg; t.classList.add('show');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('show'), 2600);
}

/* ---------- 2. DEMO DATA LAYER ----------
   BACKEND MIGRATION: replace each method with fetch() to your REST API and make
   callers `await` them, e.g.
     login:    POST /api/auth/login      (server sets an httpOnly session cookie)
     register: POST /api/auth/register
     lists:    GET/POST/PATCH/DELETE /api/lists[/:id]
     tasks:    GET/POST/PATCH/DELETE /api/lists/:id/tasks[/:taskId]
   The data shape ({lists:[{id,name}], tasks:[{id,listId,text,done,created}]}) maps directly to JSON. */
const DEMO_EMAIL = 'demo@tasklane.app';
const read = (store, key, fallback) => { try { return JSON.parse(store.getItem(key)) ?? fallback; } catch { return fallback; } };
const api = {
  users: () => read(localStorage, 'tasklane.users', [{ name: 'Alex Morgan', email: DEMO_EMAIL }]),
  saveUsers: u => localStorage.setItem('tasklane.users', JSON.stringify(u)),
  getSession: () => read(sessionStorage, 'tasklane.session', null) || read(localStorage, 'tasklane.session', null),
  setSession(email, remember) { // "keep me signed in" = localStorage, otherwise tab-only sessionStorage
    this.clearSession(); (remember ? localStorage : sessionStorage).setItem('tasklane.session', JSON.stringify(email));
  },
  clearSession() { sessionStorage.removeItem('tasklane.session'); localStorage.removeItem('tasklane.session'); },
  loadData: email => read(localStorage, 'tasklane.data.' + email, null) || seed(email === DEMO_EMAIL),
  saveData: (email, d) => localStorage.setItem('tasklane.data.' + email, JSON.stringify(d)),
};

/* Realistic starter content: full sample set for the demo user, a short guide for new accounts. */
function seed(demo) {
  const make = (name, items) => {
    const id = uid();
    return { list: { id, name }, tasks: items.map(([text, done], i) => ({ id: uid(), listId: id, text, done: !!done, created: Date.now() - i * 36e5 })) };
  };
  const sets = demo ? [
    make('Work Projects', [['Review Q1 roadmap with the design team'], ['Send invoice to Northwind Ltd', 1], ['Prepare sprint demo slides'], ['Reply to onboarding feedback emails']]),
    make('Personal', [['Book dentist appointment'], ['Renew gym membership', 1], ['Plan weekend hike']]),
    make('Groceries', [['Oat milk, eggs and spinach'], ['Coffee beans', 1]]),
  ] : [make('Getting Started', [['Add your first task above'], ['Tick a task to mark it complete'], ['Rename or delete this list from the lists page']])];
  return { lists: sets.map(s => s.list), tasks: sets.flatMap(s => s.tasks) };
}

/* ---------- 3. STATE ----------
   One object drives the UI; render() redraws from it. Change state, call save() + render(). */
const state = { user: null, data: null, view: 'dashboard', listId: null, filter: 'all', query: '', editingId: null, pop: null, rearrange: false };
const save = () => api.saveData(state.user.email, state.data);
const tasksOf = id => state.data.tasks.filter(t => t.listId === id);
const stats = ts => { const done = ts.filter(t => t.done).length; return { total: ts.length, done, open: ts.length - done, pct: ts.length ? Math.round(done / ts.length * 100) : 0 }; };

/* ---------- 4. AUTHENTICATION ---------- */
const PW_RULES = { len: v => v.length >= 8, num: v => /\d/.test(v), case: v => /[a-z]/.test(v) && /[A-Z]/.test(v), sym: v => /[^A-Za-z0-9\s]/.test(v) }; // extend to match server policy
const validEmail = v => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v);

function showSplash() { // very first screen: "Welcome to Tasklane"
  document.body.classList.remove('is-auth', 'is-welcome'); document.body.classList.add('is-splash');
  ['#welcome-view', '#auth-view', '#app-view'].forEach(id => $(id).hidden = true); $('#splash-view').hidden = false;
}
function showWelcome() { // landing page; its Sign in / Get started buttons (data-auth) call showAuth()
  document.body.classList.remove('is-auth'); document.body.classList.add('is-welcome');
  document.body.classList.remove('is-splash'); $('#splash-view').hidden = true;
  $('#auth-view').hidden = true; $('#welcome-view').hidden = false; window.scrollTo(0, 0);
}
function showAuth(mode) { // swap between the login and registration forms
  document.body.classList.add('is-auth'); document.body.classList.remove('is-welcome');
  document.body.classList.remove('is-splash'); $('#splash-view').hidden = true;
  $('#welcome-view').hidden = true; $('#auth-view').hidden = false; // welcome -> sign-in/registration
  $('#login-form').hidden = mode !== 'login'; $('#register-form').hidden = mode !== 'register';
  document.querySelectorAll('.form-msg').forEach(m => m.textContent = '');
  $(`#${mode}-form input`).focus();
}
function updateRules() {
  const f = $('#register-form'), v = f.password.value;
  const ok = { ...Object.fromEntries(Object.entries(PW_RULES).map(([k, fn]) => [k, fn(v)])), match: !!v && v === f.confirm.value };
  document.querySelectorAll('.rules li').forEach(li => li.classList.toggle('ok', ok[li.dataset.rule]));
  return Object.values(ok).every(Boolean);
}
$('#register-form').addEventListener('input', updateRules);
document.addEventListener('click', e => {
  const sw = e.target.closest('[data-auth]'); if (sw) showAuth(sw.dataset.auth);
  if (e.target.closest('[data-home], [data-enter]')) showWelcome();
  const pw = e.target.closest('[data-toggle-pw]'); // show/hide password
  if (pw) { const i = pw.previousElementSibling, show = i.type === 'password'; i.type = show ? 'text' : 'password'; pw.setAttribute('aria-label', show ? 'Hide password' : 'Show password'); }
});

$('#login-form').addEventListener('submit', e => {
  e.preventDefault(); const f = e.target, msg = $('#login-msg'), email = f.email.value.trim().toLowerCase();
  if (!validEmail(email)) return void (msg.textContent = 'Enter a valid email address.');
  if (!f.password.value) return void (msg.textContent = 'Enter your password.');
  const user = api.users().find(u => u.email === email); // real app: the server checks the password
  if (!user) return void (msg.textContent = 'No account found for that email. Create an account first.');
  api.setSession(email, f.remember.checked); f.reset(); enterApp(user);
});
$('#register-form').addEventListener('submit', e => {
  e.preventDefault(); const f = e.target, msg = $('#register-msg');
  const name = f.fullname.value.trim(), email = f.email.value.trim().toLowerCase(), users = api.users();
  if (name.length < 2) return void (msg.textContent = 'Enter your full name.');
  if (!validEmail(email)) return void (msg.textContent = 'Enter a valid email address.');
  if (users.some(u => u.email === email)) return void (msg.textContent = 'That email is already registered. Sign in instead.');
  if (!updateRules()) return void (msg.textContent = 'Choose a password that meets every rule below, and confirm it.');
  const user = { name, email }; api.saveUsers([...users, user]); api.setSession(email, false);
  f.reset(); updateRules(); enterApp(user); toast('Account created. Welcome to Tasklane!'); $('#notify-dialog').showModal(); // offer notifications
});

function enterApp(user) {
  Object.assign(state, { user, data: api.loadData(user.email), view: 'dashboard', listId: null, filter: 'all', query: '', editingId: null, rearrange: false });
  state.data.settings = { push: false, email: true, ...state.data.settings }; // notification preferences
  document.body.classList.remove('is-auth', 'is-welcome', 'is-splash'); $('#welcome-view').hidden = true; $('#splash-view').hidden = true;
  save(); $('#search').value = '';
  $('#auth-view').hidden = true; $('#app-view').hidden = false; render();
}
function logout() { api.clearSession(); setNav(false); $('#app-view').hidden = true; showWelcome(); }

/* ---------- 5. VIEWS ----------
   Each view returns an HTML string for #content. Add a view: write a function, add it to `views`,
   add a nav button with data-nav="yourview". */
const empty = (icon, title, text, action = '') => `<div class="card empty">${ico(icon)}<h3>${title}</h3><p>${text}</p>${action}</div>`;
const newListBtn = `<button type="button" class="btn primary" data-action="new-list">${ico('plus')}Create new list</button>`;

const LIST_COLORS = ['var(--brand)', '#0d9488', '#7c3aed', '#ea580c', '#db2777', '#4f46e5']; // accent per list, cycles
const fmtWhen = ms => new Date(ms).toLocaleString(undefined, { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const rearrangeBtn = () => state.data.lists.length > 1 ? `<button type="button" class="btn" data-action="toggle-rearrange" aria-pressed="${state.rearrange}">${ico('grip')}${state.rearrange ? 'Done' : 'Rearrange'}</button>` : '';

function listCards() { // shared by dashboard and My Lists; in rearrange mode cards get move buttons and become draggable
  const ls = state.data.lists, re = state.rearrange;
  if (!ls.length) return empty('list', 'No lists yet', 'Create a list to start organising your tasks.', newListBtn);
  return `<div class="grid${re ? ' rearranging' : ''}">${ls.map((l, i) => {
    const s = stats(tasksOf(l.id)), n = esc(l.name);
    const head = re
      ? `<span class="grip" aria-hidden="true">${ico('grip')}</span><span class="list-open">${n}</span>
         <button type="button" class="icon-btn" data-action="move-up" aria-label="Move ${n} earlier" ${i === 0 ? 'disabled' : ''}>${ico('up')}</button>
         <button type="button" class="icon-btn" data-action="move-down" aria-label="Move ${n} later" ${i === ls.length - 1 ? 'disabled' : ''}>${ico('down')}</button>`
      : `<span class="list-badge">${ico('list')}</span><button type="button" class="list-open" data-action="open-list" data-id="${l.id}">${n}</button>
         <button type="button" class="icon-btn" data-action="rename-list" data-id="${l.id}" aria-label="Rename ${n}">${ico('edit')}</button>
         <button type="button" class="icon-btn del" data-action="delete-list" data-id="${l.id}" aria-label="Delete ${n}">${ico('trash')}</button>`;
    return `<article class="card list-card" data-id="${l.id}" ${re ? 'draggable="true"' : ''} style="--c:${LIST_COLORS[i % LIST_COLORS.length]}"><header>${head}</header>
      <div class="bar" role="progressbar" aria-label="${n} progress" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${s.pct}"><i style="width:${s.pct}%"></i></div>
      <div class="meta"><span>${s.total} tasks, ${s.open} open</span><span>${s.pct}% done</span></div></article>`;
  }).join('')}</div>`;
}

function taskItem(t, showList) { // tick | text + badges | actions (priority, reminder, edit, delete); inline editor when editingId matches
  const editing = state.editingId === t.id, list = state.data.lists.find(l => l.id === t.listId), txt = esc(t.text);
  const meta = (t.priority ? `<span class="badge prio">${ico('star')}Priority</span>` : '')
    + (t.remindAt ? `<span class="badge${t.reminded ? ' sent' : ''}">${ico('bell')}${t.reminded ? 'Reminded ' : ''}${fmtWhen(t.remindAt)}${t.remindEmail ? ' + email' : ''}</span>` : '')
    + (showList && list ? `<span class="chip">${esc(list.name)}</span>` : '');
  return `<li class="card task${t.done ? ' done' : ''}${t.priority ? ' is-prio' : ''}${state.pop === t.id ? ' pop' : ''}" data-id="${t.id}">
    <input class="tick" type="checkbox" data-action="toggle" ${t.done ? 'checked' : ''} aria-label="${t.done ? 'Mark incomplete' : 'Mark complete'}: ${txt}">
    <div class="task-body">${editing ? `<input type="text" class="edit-input" value="${txt}" maxlength="120" aria-label="Edit task">` : `<span class="task-text">${txt}</span>`}${meta && !editing ? `<span class="task-meta">${meta}</span>` : ''}</div>
    <span class="task-actions">${editing
      ? `<button type="button" class="icon-btn" data-action="save-task" aria-label="Save task">${ico('check')}</button><button type="button" class="icon-btn" data-action="cancel-edit" aria-label="Cancel editing">${ico('x')}</button>`
      : `<button type="button" class="icon-btn prio-btn" data-action="priority" aria-pressed="${!!t.priority}" aria-label="${t.priority ? 'Remove priority' : 'Mark as priority'}">${ico('star')}</button>
         <button type="button" class="icon-btn" data-action="remind" aria-label="${t.remindAt ? 'Change reminder' : 'Set reminder'}">${ico('bell')}</button>
         <button type="button" class="icon-btn" data-action="edit-task" aria-label="Edit task">${ico('edit')}</button>
         <button type="button" class="icon-btn del" data-action="delete-task" aria-label="Delete task">${ico('trash')}</button>`}</span>
  </li>`;
}

function taskPanel({ title, tasks, listId = null, showList = false, tabs = true, back = false }) { // list / all / completed share this
  const q = state.query.toLowerCase(), s = stats(tasks), f = state.filter, pri = tasks.filter(t => t.priority && !t.done).length;
  const keep = t => f === 'all' || (f === 'done' ? t.done : f === 'priority' ? t.priority : !t.done);
  const shown = tasks.filter(t => keep(t) && t.text.toLowerCase().includes(q))
    .sort((a, b) => a.done - b.done || !!b.priority - !!a.priority || b.created - a.created); // open first, priority first
  const tab = (v, label) => `<button type="button" class="tab" data-action="filter" data-value="${v}" aria-pressed="${f === v}">${label}</button>`;
  const emptyMsg = !tasks.length && !q
    ? (listId ? empty('check', 'This list is empty', 'Add your first task using the field above.') : empty('check', 'Nothing here yet', 'Tasks you complete will appear on this page.'))
    : empty('search', 'No matching tasks', 'Try a different filter or search term.');
  return `${back ? `<button type="button" class="link" data-action="go-lists">${ico('back')}Back to lists</button>` : ''}
    <header class="page-head"><div><h1>${title}</h1><p class="muted" aria-live="polite">${s.open} open, ${s.done} completed${pri ? `, ${pri} priority` : ''}</p></div></header>
    ${listId ? `<form class="add-task" data-form="add-task"><input type="text" id="new-task" maxlength="120" placeholder="Add a task" aria-label="New task"><button type="submit" class="btn primary">${ico('plus')}Add task</button></form><p class="form-msg" id="task-msg" role="alert"></p>` : ''}
    ${tabs ? `<div class="tabs" role="group" aria-label="Filter tasks">${tab('all', 'All')}${tab('open', 'Open')}${tab('priority', 'Priority')}${tab('done', 'Completed')}</div>` : '<div class="tabs"></div>'}
    ${shown.length ? `<ul class="tasks">${shown.map(t => taskItem(t, showList)).join('')}</ul>` : emptyMsg}`;
}

const views = {
  dashboard() { // hero with overall progress, summary cards, then lists beside "Up next" (priority tasks first)
    const s = stats(state.data.tasks), h = new Date().getHours(), greet = h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening';
    const next = state.data.tasks.filter(t => !t.done).sort((a, b) => !!b.priority - !!a.priority || b.created - a.created).slice(0, 5);
    const sub = s.open ? `You have ${s.open} open task${s.open === 1 ? '' : 's'} across ${state.data.lists.length} list${state.data.lists.length === 1 ? '' : 's'}.` : 'Everything is done. Nice work.';
    return `<section class="card hero"><div><h1>${greet}, ${esc(state.user.name.split(' ')[0])}</h1>
      <p>${new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}</p>
      <p class="hero-sub">${sub}</p>${newListBtn}</div>
      <div class="ring" style="--p:${s.pct}" role="img" aria-label="${s.pct}% of tasks completed"><b>${s.pct}%</b><span>complete</span></div></section>
      <div class="stats">${[['Total tasks', s.total, 'all'], ['Open tasks', s.open, 'list'], ['Completed tasks', s.done, 'check']].map(([l, n, i]) => `<div class="card stat"><span class="stat-ico">${ico(i)}</span><div><b>${n}</b><small>${l}</small></div></div>`).join('')}</div>
      <div class="split"><section><div class="sec-head"><h2>My Lists</h2>${rearrangeBtn()}</div>${listCards()}</section>
      <section><div class="sec-head"><h2>Up next</h2></div>${next.length ? `<ul class="tasks">${next.map(t => taskItem(t, true)).join('')}</ul>` : empty('check', 'All caught up', 'You have no open tasks.')}</section></div>`;
  },
  lists: () => `<header class="page-head"><div><h1>My Lists</h1><p class="muted">${state.data.lists.length} lists${state.rearrange ? '. Drag cards or use the arrows to reorder.' : ''}</p></div><div class="head-actions">${rearrangeBtn()}${newListBtn}</div></header>${listCards()}`,
  all: () => taskPanel({ title: state.query ? `Results for “${esc(state.query)}”` : 'All tasks', tasks: state.data.tasks, showList: true }),
  completed: () => taskPanel({ title: 'Completed tasks', tasks: state.data.tasks.filter(t => t.done), showList: true, tabs: false }),
  list() {
    const l = state.data.lists.find(x => x.id === state.listId);
    if (!l) { state.view = 'lists'; return views.lists(); } // list was deleted
    return taskPanel({ title: esc(l.name), tasks: tasksOf(l.id), listId: l.id, back: true });
  },
  preferences() {
    const cur = (accent || '#0284c7').toLowerCase(), dark = document.documentElement.dataset.theme === 'dark';
    return `<header class="page-head"><div><h1>Preferences</h1><p class="muted">Make Tasklane look the way you like</p></div></header>
    <div class="card settings-card"><h2>Colour theme</h2>
      <p class="muted">Pick a preset or any colour you like. Buttons, backgrounds, cards and accents across the whole app adapt to it, in light and dark mode.</p>
      <div class="swatches" role="group" aria-label="Preset colours">${PRESETS.map(([name, hex]) => `<button type="button" class="swatch" style="--sw:${hex}" data-action="set-color" data-color="${hex}" aria-label="${name}" title="${name}" aria-pressed="${hex === cur}"></button>`).join('')}</div>
      <label class="color-pick">Custom colour <span><input type="color" id="pref-color" value="${cur}"><code id="pref-hex">${cur}</code></span></label>
      <label class="check"><input type="checkbox" data-action="pref-dark" ${dark ? 'checked' : ''}> Dark mode</label>
      <div><button type="button" class="btn" data-action="reset-color">Reset to default blue</button></div>
      <div class="notice">Your colour is saved in this browser. The welcome-page photo and feature illustrations keep their original colours.</div></div>`;
  },
  settings() {
    const st = state.data.settings, u = state.user, perm = 'Notification' in window ? Notification.permission : 'unsupported';
    return `<header class="page-head"><div><h1>Settings</h1><p class="muted">Account, notifications and demo data</p></div></header>
    <div class="card settings-card"><h2>${esc(u.name)}</h2><p class="muted">${esc(u.email)}</p></div>
    <div class="card settings-card"><h2>Notifications and reminders</h2>
      <label class="check"><input type="checkbox" data-action="toggle-push" ${st.push ? 'checked' : ''}> Browser push notifications</label>
      ${perm === 'denied' ? '<p class="muted">Notifications are blocked for this site in your browser settings.</p>' : perm === 'unsupported' ? '<p class="muted">This browser does not support notifications.</p>' : ''}
      <label class="check"><input type="checkbox" data-action="toggle-email" ${st.email ? 'checked' : ''}> Email reminders to ${esc(u.email)} (default for new reminders)</label>
      <div><button type="button" class="btn" data-action="test-email">Send a test reminder email</button></div>
      <div class="notice">Demo limits: browser alerts appear while Tasklane is open. Alerts when the app is closed (a service worker plus Push API) and real emails need a server, so email reminders are recorded and the test button opens your email app.</div></div>
    <div class="card settings-card"><h2>Demo data</h2>
      <div class="notice">Your lists are stored in this browser's localStorage only. This is not secure authentication, does not sync between devices and is not server-side storage.</div>
      <div><button type="button" class="btn danger" data-action="reset">Reset demo data</button></div></div>`;
  },
};

function render() { // redraw chrome + current view from state
  const u = state.user, html = views[state.view](); // run first: a view may adjust state.view (e.g. deleted list)
  document.querySelectorAll('[data-initials]').forEach(e => e.textContent = initials(u.name));
  $('[data-user-name]').textContent = u.name; $('[data-user-email]').textContent = u.email;
  document.querySelectorAll('[data-nav]').forEach(b => b.classList.toggle('active', b.dataset.nav === state.view || (state.view === 'list' && b.dataset.nav === 'lists')));
  $('#content').innerHTML = html;
  if (state.editingId) { const i = $('.edit-input'); if (i) { i.focus(); i.select(); } }
}

/* ---------- 6. TASK & LIST INTERACTIONS (event delegation on #content) ---------- */
function saveEdit(task) {
  const text = $('.edit-input').value.trim();
  if (!text) return toast('A task needs a description.');
  task.text = text; state.editingId = null; save(); render(); toast('Task updated');
}
$('#content').addEventListener('click', e => {
  const el = e.target.closest('[data-action]'); if (!el) return;
  const id = el.dataset.id || el.closest('[data-id]')?.dataset.id;
  const task = state.data.tasks.find(t => t.id === id), list = state.data.lists.find(l => l.id === id);
  switch (el.dataset.action) {
    case 'new-list': return openListDialog();
    case 'open-list': return go('list', id);
    case 'go-lists': return go('lists');
    case 'rename-list': return openListDialog(list);
    case 'delete-list': return askConfirm('Delete this list?', `“${list.name}” and its ${tasksOf(id).length} tasks will be permanently deleted.`, 'Delete list', () => {
      state.data.lists = state.data.lists.filter(l => l.id !== id); state.data.tasks = state.data.tasks.filter(t => t.listId !== id); save(); render(); toast('List deleted'); });
    case 'filter': state.filter = el.dataset.value; return render();
    case 'toggle': task.done = el.checked; state.pop = id; save(); render(); state.pop = null; $(`[data-id="${id}"] .tick`)?.focus(); return; // counters refresh via render()
    case 'edit-task': state.editingId = id; return render();
    case 'cancel-edit': state.editingId = null; return render();
    case 'save-task': return saveEdit(task);
    case 'delete-task': state.data.tasks = state.data.tasks.filter(t => t.id !== id); save(); render(); return toast('Task deleted');
    case 'priority': task.priority = !task.priority; save(); render(); $(`[data-id="${id}"] [data-action="priority"]`)?.focus(); return toast(task.priority ? 'Marked as priority' : 'Priority removed');
    case 'remind': return openRemind(task);
    case 'toggle-rearrange': state.rearrange = !state.rearrange; return render();
    case 'move-up': return moveList(id, -1);
    case 'move-down': return moveList(id, 1);
    case 'toggle-push': if (el.checked) return void enablePush().then(render); state.data.settings.push = false; save(); return toast('Notifications are off');
    case 'toggle-email': state.data.settings.email = el.checked; save(); return toast(el.checked ? 'Email reminders on by default' : 'Email reminders off by default');
    case 'test-email': return sendTestEmail();
    case 'set-color': setAccent(el.dataset.color); return render();
    case 'reset-color': setAccent(null); return render();
    case 'pref-dark': { const t = el.checked ? 'dark' : 'light'; applyTheme(t); try { localStorage.setItem('tasklane.theme', JSON.stringify(t)); } catch { /* storage blocked */ } return; }
    case 'reset': return askConfirm('Reset demo data?', 'Your lists and tasks will be replaced with the starter content.', 'Reset data', () => { state.data = { ...seed(state.user.email === DEMO_EMAIL), settings: state.data.settings }; save(); render(); toast('Demo data reset'); });
  }
});
$('#content').addEventListener('submit', e => { // add-task form
  e.preventDefault(); if (e.target.dataset.form !== 'add-task') return;
  const input = $('#new-task'), text = input.value.trim();
  if (!text) return void ($('#task-msg').textContent = 'Type a task before adding it.');
  state.data.tasks.push({ id: uid(), listId: state.listId, text, done: false, created: Date.now() });
  save(); render(); $('#new-task').focus();
});
$('#content').addEventListener('keydown', e => { // Enter saves, Esc cancels the inline editor
  if (!e.target.classList.contains('edit-input')) return;
  if (e.key === 'Enter') saveEdit(state.data.tasks.find(t => t.id === state.editingId));
  if (e.key === 'Escape') { state.editingId = null; render(); }
});

/* ---------- 7. DIALOGS ---------- */
const listDialog = $('#list-dialog'), confirmDialog = $('#confirm-dialog');
let editingList = null, onConfirm = null;
function openListDialog(list = null) { // one dialog serves both "create" and "rename"
  editingList = list;
  $('#list-dialog-title').textContent = list ? 'Rename list' : 'Create new list';
  $('#list-submit').textContent = list ? 'Save name' : 'Create list';
  $('#list-name').value = list ? list.name : ''; $('#list-msg').textContent = '';
  listDialog.showModal(); $('#list-name').select();
}
$('#list-form').addEventListener('submit', e => {
  e.preventDefault(); const name = $('#list-name').value.trim(), msg = $('#list-msg');
  if (!name) return void (msg.textContent = 'Give your list a name.');
  if (state.data.lists.some(l => l !== editingList && l.name.toLowerCase() === name.toLowerCase())) return void (msg.textContent = 'You already have a list with that name.');
  if (editingList) { editingList.name = name; toast('List renamed'); } else { state.data.lists.push({ id: uid(), name }); toast('List created'); }
  save(); listDialog.close(); render();
});
function askConfirm(title, text, label, fn) { // generic confirmation, reused for deletes and reset
  onConfirm = fn; $('#confirm-title').textContent = title; $('#confirm-text').textContent = text; $('#confirm-yes').textContent = label; confirmDialog.showModal();
}
$('#confirm-yes').addEventListener('click', () => { confirmDialog.close(); onConfirm && onConfirm(); });
document.querySelectorAll('dialog').forEach(d => d.addEventListener('click', e => { // Cancel buttons and backdrop click
  if (e.target === d || e.target.closest('[data-close]')) d.close();
}));

/* ---------- 8. NAVIGATION, MOBILE MENU, SEARCH ---------- */
function setNav(open) { document.body.classList.toggle('nav-open', open); $('#menu-btn').setAttribute('aria-expanded', open); $('#scrim').hidden = !open; }
function go(view, listId = null) {
  Object.assign(state, { view, listId, filter: 'all', query: '', editingId: null, rearrange: false }); $('#search').value = '';
  setNav(false); render(); window.scrollTo(0, 0); $('#content').focus({ preventScroll: true });
}
$('#sidebar').addEventListener('click', e => { const b = e.target.closest('[data-nav]'); if (b) go(b.dataset.nav); if (e.target.closest('#logout')) logout(); });
$('#menu-btn').addEventListener('click', () => setNav(!document.body.classList.contains('nav-open')));
$('#scrim').addEventListener('click', () => setNav(false));
document.addEventListener('keydown', e => { if (e.key === 'Escape') setNav(false); });
$('#search-form').addEventListener('submit', e => e.preventDefault());
$('#search').addEventListener('input', e => { // searching from any page jumps to a task view
  state.query = e.target.value.trim();
  if (state.query && !['all', 'list', 'completed'].includes(state.view)) Object.assign(state, { view: 'all', listId: null, filter: 'all' });
  render();
});
$('#bell').addEventListener('click', () => toast('You are all caught up. Notifications arrive with the backend.'));

/* ---------- 7b. NOTIFICATIONS, REMINDERS, LIST ORDER ----------
   BACKEND MIGRATION: enablePush -> register a service worker, subscribe via the Push API and POST the subscription to
   /api/push/subscribe. openRemind/#remind-form -> PUT /api/tasks/:id/reminder {remindAt, channels:['push','email']};
   the server (not the browser) then sends the push and the email at remindAt. moveList/drop -> PATCH /api/lists/order {ids:[...]}. */
async function enablePush() { // must run from a click so the browser may show its permission prompt
  if (!('Notification' in window)) { toast('This browser does not support notifications.'); return false; }
  const perm = Notification.permission === 'granted' ? 'granted' : await Notification.requestPermission();
  state.data.settings.push = perm === 'granted'; save();
  toast(perm === 'granted' ? 'Notifications are on' : 'Notifications were not allowed by the browser');
  return perm === 'granted';
}
$('#notify-yes').addEventListener('click', async () => { $('#notify-dialog').close(); await enablePush(); render(); });

const toLocalInput = ms => new Date(ms - new Date(ms).getTimezoneOffset() * 6e4).toISOString().slice(0, 16); // value for <input type=datetime-local>
const remindDialog = $('#remind-dialog'); let remindTask = null;
function openRemind(t) {
  remindTask = t; $('#remind-task').textContent = t.text;
  const at = $('#remind-at'); at.min = toLocalInput(Date.now()); at.value = t.remindAt ? toLocalInput(t.remindAt) : '';
  $('#remind-push').checked = t.remindPush ?? state.data.settings.push; $('#remind-email').checked = t.remindEmail ?? state.data.settings.email;
  $('#remind-clear').hidden = !t.remindAt; $('#remind-msg').textContent = ''; remindDialog.showModal();
}
$('#remind-form').addEventListener('submit', async e => {
  e.preventDefault(); const msg = $('#remind-msg'), v = $('#remind-at').value, ts = v ? new Date(v).getTime() : NaN;
  if (!ts) return void (msg.textContent = 'Choose a date and time.');
  if (ts <= Date.now()) return void (msg.textContent = 'Pick a time in the future.');
  const push = $('#remind-push').checked, email = $('#remind-email').checked;
  if (!push && !email) return void (msg.textContent = 'Choose at least one way to be reminded.');
  Object.assign(remindTask, { remindAt: ts, remindPush: push, remindEmail: email, reminded: false });
  if (push && !state.data.settings.push) await enablePush();
  save(); remindDialog.close(); render(); toast('Reminder set for ' + fmtWhen(ts));
});
$('#remind-clear').addEventListener('click', () => {
  Object.assign(remindTask, { remindAt: null, reminded: false }); save(); remindDialog.close(); render(); toast('Reminder removed');
});

function checkReminders() { // runs every 20s while the app is open; fires due, unfinished reminders once
  if (!state.user) return; let fired = false;
  state.data.tasks.forEach(t => {
    if (!t.remindAt || t.reminded || t.done || t.remindAt > Date.now()) return;
    t.reminded = fired = true;
    if (t.remindPush !== false && state.data.settings.push && 'Notification' in window && Notification.permission === 'granted') new Notification('Task reminder', { body: t.text });
    toast(`Reminder: ${t.text}${t.remindEmail ? ` (email to ${state.user.email} needs the backend)` : ''}`);
  });
  if (fired) { save(); render(); }
}
function sendTestEmail() { // demo only: opens the user's email app; a server would send real reminder emails
  const q = `subject=${encodeURIComponent('Tasklane reminder (test)')}&body=${encodeURIComponent('This is a test reminder from Tasklane. Real reminder emails are sent by the server once a backend is connected.')}`;
  location.href = `mailto:${state.user.email}?${q}`;
}

function moveList(id, dir) { // arrow buttons (keyboard friendly) in rearrange mode
  const a = state.data.lists, i = a.findIndex(l => l.id === id), j = i + dir; if (j < 0 || j >= a.length) return;
  [a[i], a[j]] = [a[j], a[i]]; save(); render();
  (document.querySelector(`[data-id="${id}"] [data-action="${dir < 0 ? 'move-up' : 'move-down'}"]:not(:disabled)`) || document.querySelector(`[data-id="${id}"] [data-action]:not(:disabled)`))?.focus();
}
let dragId = null; // drag and drop as an extra way to reorder
$('#content').addEventListener('dragstart', e => { const c = e.target.closest('.list-card[draggable]'); if (!c) return; dragId = c.dataset.id; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', dragId); c.classList.add('dragging'); });
$('#content').addEventListener('dragover', e => { if (dragId && e.target.closest('.list-card')) e.preventDefault(); });
$('#content').addEventListener('drop', e => {
  const t = e.target.closest('.list-card'); if (!dragId || !t || t.dataset.id === dragId) return; e.preventDefault();
  const a = state.data.lists, from = a.findIndex(l => l.id === dragId), to = a.findIndex(l => l.id === t.dataset.id);
  a.splice(to, 0, a.splice(from, 1)[0]); dragId = null; save(); render();
});
$('#content').addEventListener('dragend', () => { dragId = null; document.querySelectorAll('.dragging').forEach(x => x.classList.remove('dragging')); });

/* ---------- 7c. COLOUR CUSTOMISATION ----------
   One chosen colour becomes a full palette (brand, tints, backgrounds, borders) for light or dark mode. The palette is
   written as CSS variables on <html>, which style.css already uses everywhere, so the whole app re-themes instantly.
   Saved in localStorage ('tasklane.accent'); with a backend, keep it on the user's profile. */
const PRESETS = [['Sky blue', '#0284c7'], ['Teal', '#0d9488'], ['Green', '#16a34a'], ['Violet', '#7c3aed'], ['Rose', '#e11d48'], ['Orange', '#ea580c'], ['Slate', '#475569']];
let accent = read(localStorage, 'tasklane.accent', null), appliedVars = [];
function hexToHsl(hex) {
  const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255), mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn, l = (mx + mn) / 2;
  let h = 0; if (d) { h = (mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4) * 60; if (h < 0) h += 360; }
  return [Math.round(h), d ? d / (1 - Math.abs(2 * l - 1)) : 0, l];
}
const hsl = (h, s, l) => `hsl(${h} ${Math.round(s * 100)}% ${Math.round(l * 100)}%)`;
const rgbOf = (h, s, l) => { const a = s * Math.min(l, 1 - l), f = n => { const k = (n + h / 30) % 12; return l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)); }; return [f(0), f(8), f(4)].map(v => Math.round(v * 255)).join(','); };
function paletteFor(hex, dark) {
  const [h, s0, l0] = hexToHsl(hex), st = (lo, hi) => (lo + (hi - lo) * Math.min(1, s0 / .8)) / 100; // tint saturation: greys stay grey
  const bl = dark ? Math.min(.55, Math.max(.4, l0)) : Math.min(.44, Math.max(.12, l0)); // keep white button text readable
  const brand = { '--brand': hsl(h, s0, bl), '--c-deep': hsl(h, s0, bl * .8), '--c-light': hsl(h, s0, Math.min(.72, bl + .2)), '--c-darkest': hsl(h, s0, Math.max(.1, bl * .55)) };
  if (!dark) return { ...brand, '--brand-dark': hsl(h, s0, Math.max(.12, bl * .7)), '--brand-soft': hsl(h, st(10, 75), .93), '--bg': hsl(h, st(8, 70), .92), '--bg-rgb': rgbOf(h, st(8, 70), .92),
    '--line': hsl(h, st(10, 55), .85), '--ink': hsl(h, st(10, 40), .14), '--muted': hsl(h, st(6, 20), .4), '--edge': hsl(h, st(8, 50), .8), '--track': hsl(h, st(8, 60), .9), '--track2': hsl(h, st(8, 60), .87),
    '--tick-edge': hsl(h, st(8, 45), .62), '--hover-edge': hsl(h, st(8, 50), .72), '--sky-top': hsl(h, st(10, 70), .84), '--text-soft': hsl(h, st(6, 22), .33),
    '--shadow': `0 1px 2px hsl(${h} 70% 25% / .06), 0 8px 24px hsl(${h} 70% 25% / .08)` };
  return { ...brand, '--brand-dark': hsl(h, st(10, 85), .78), '--brand-soft': hsl(h, st(8, 40), .2), '--bg': hsl(h, st(8, 45), .08), '--bg-rgb': rgbOf(h, st(8, 45), .08),
    '--surface': hsl(h, st(8, 38), .14), '--surface-rgb': rgbOf(h, st(8, 38), .14), '--ink': hsl(h, st(8, 40), .93), '--muted': hsl(h, st(6, 22), .7), '--line': hsl(h, st(8, 35), .24),
    '--d-input': hsl(h, st(8, 40), .1), '--d-edge': hsl(h, st(8, 32), .28), '--d-track': hsl(h, st(8, 35), .22), '--d-track2': hsl(h, st(8, 35), .19), '--d-top': hsl(h, st(8, 48), .16),
    '--d-tick': hsl(h, st(8, 30), .42), '--d-hover': hsl(h, st(8, 35), .34) };
}
function applyAccent(hex) { // called on start-up, on colour change and whenever light/dark changes
  const root = document.documentElement.style; appliedVars.forEach(k => root.removeProperty(k)); appliedVars = [];
  if (!hex) return;
  for (const [k, v] of Object.entries(paletteFor(hex, document.documentElement.dataset.theme === 'dark'))) { root.setProperty(k, v); appliedVars.push(k); }
}
function setAccent(hex) {
  accent = hex; try { hex ? localStorage.setItem('tasklane.accent', JSON.stringify(hex)) : localStorage.removeItem('tasklane.accent'); } catch { /* storage blocked: lasts this visit */ }
  applyAccent(hex);
  const shown = (hex || '#0284c7').toLowerCase(), pick = $('#pref-color'), code = $('#pref-hex');
  if (pick) pick.value = shown; if (code) code.textContent = shown;
  document.querySelectorAll('.swatch').forEach(b => b.setAttribute('aria-pressed', b.dataset.color === shown));
}
$('#content').addEventListener('input', e => { if (e.target.id === 'pref-color') setAccent(e.target.value); }); // live preview while dragging the picker

/* ---------- 8b. THEME (light / dark) ----------
   <html data-theme> drives the CSS. The choice is a UI preference saved in localStorage ('tasklane.theme');
   index.html's <head> script applies it before first paint. With a backend, store it on the user profile instead. */
function applyTheme(theme) {
  document.documentElement.dataset.theme = theme; const dark = theme === 'dark'; applyAccent(accent); // re-derive the palette for light/dark
  document.querySelectorAll('[data-theme-toggle]').forEach(b => { b.setAttribute('aria-label', dark ? 'Switch to light mode' : 'Switch to dark mode'); b.title = dark ? 'Light mode' : 'Dark mode'; });
}
document.addEventListener('click', e => {
  if (!e.target.closest('[data-theme-toggle]')) return;
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  applyTheme(next); try { localStorage.setItem('tasklane.theme', JSON.stringify(next)); } catch { /* storage blocked: choice lasts for this visit */ }
});

/* ---------- 9. START-UP ---------- */
(function init() {
  applyTheme(document.documentElement.dataset.theme || 'light');
  api.saveUsers(api.users()); // persist the demo account on first run
  const email = api.getSession(), user = email && api.users().find(u => u.email === email);
  user ? (enterApp(user), checkReminders()) : showSplash();
  setInterval(checkReminders, 20000);
})();
