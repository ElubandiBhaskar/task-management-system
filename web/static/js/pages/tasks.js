import { api, describeError } from '../lib/api.js';
import { $, clear, el, show } from '../lib/dom.js';
import { describeDue, isOverdueNow, PRIORITIES, STATUSES } from '../lib/format.js';
import { validateTask } from '../lib/validate.js';
import { debounce, readUrlState, urlFor } from '../lib/util.js';
import {
  clearErrors, fillSelect, priorityBadge, renderPagination, setBusy, showAlert, showErrors, wireDialog,
} from '../lib/ui.js';

// Everything the list shows is driven by the address bar
// (?search=…&status=…&priority=…&overdue=true&hide_done=1&ordering=…&page=2),
// so refresh, the Back button and a copied link all give the same view.
const KEYS = ['search', 'status', 'priority', 'overdue', 'hide_done', 'ordering', 'page'];
const DEFAULTS = { ordering: '-created_at', page: '1' };
const PAGE_SIZE = 10;
const OPEN_STATUSES = ['todo', 'in_progress'];

const searchBox = $('#search');
const statusSelect = $('#status-filter');
const prioritySelect = $('#priority-filter');
const orderSelect = $('#ordering');
const overdueBox = $('#overdue-filter');
const hideDoneBox = $('#hide-done');
const clearButton = $('#clear-filters');
const list = $('#task-list');
const actionError = $('#action-error'); // separate from the list error: it must survive the reload that follows an action
const dialog = $('#task-dialog');
const form = $('#task-form');

let state = readState();
let controller = null;
let editingId = null;
const busy = new Set();

function readState() {
  const s = readUrlState(window.location.search, KEYS);
  return { ...s, ordering: s.ordering || DEFAULTS.ordering, page: s.page || DEFAULTS.page };
}

function writeUrl(replace = false) {
  const url = urlFor(window.location.pathname, state, DEFAULTS);
  window.history[replace ? 'replaceState' : 'pushState'](null, '', url);
}

const hasFilters = () => Boolean(state.search || state.status || state.priority || state.overdue || state.hide_done);

function syncControls() {
  searchBox.value = state.search;
  statusSelect.value = state.status;
  prioritySelect.value = state.priority;
  orderSelect.value = state.ordering;
  overdueBox.checked = state.overdue === 'true';
  hideDoneBox.checked = state.hide_done === '1';
  hideDoneBox.disabled = Boolean(state.status); // a chosen status already decides what is shown
  show(clearButton, hasFilters());
}

function queryParams() {
  const status = state.status ? [state.status] : state.hide_done === '1' ? OPEN_STATUSES : '';
  return {
    search: state.search,
    status,
    priority: state.priority,
    overdue: state.overdue === 'true' ? 'true' : '',
    ordering: state.ordering,
    page: state.page,
    page_size: PAGE_SIZE,
  };
}

// ---- loading ------------------------------------------------------------------------

async function load() {
  controller?.abort(); // an older, slower response must never overwrite a newer one
  controller = new AbortController();
  const mine = controller;
  list.parentElement.classList.add('is-loading');
  show($('#list-error'), false);
  try {
    const data = await api.tasks.list(queryParams(), mine.signal);
    if (mine !== controller) return;
    render(data);
  } catch (err) {
    if (err.name === 'AbortError') return;
    if (err.status === 404 && Number(state.page) > 1) {
      // we were on a page that no longer exists (finished the last task of the last page)
      state.page = String(Number(state.page) - 1);
      writeUrl(true);
      load();
      return;
    }
    $('[data-message]', $('#list-error')).textContent = describeError(err).message;
    show($('#list-error'), true);
    show($('#list-loading'), false);
  } finally {
    if (mine === controller) list.parentElement.classList.remove('is-loading');
  }
}

function render(data) {
  show($('#list-loading'), false);
  const empty = $('#list-empty');
  const card = $('#list-card');

  if (data.count === 0) {
    clear(empty);
    if (hasFilters()) {
      empty.append(
        el('h2', { text: 'No matches' }),
        el('p', { class: 'muted', text: 'Nothing fits those filters. Try loosening them.' }),
      );
    } else {
      empty.append(
        el('h2', { text: 'No tasks yet' }),
        el('p', { class: 'muted', text: 'Add the first thing you need to get done.' }),
        el('button', { type: 'button', class: 'btn btn-primary', text: 'Add task', onclick: () => openDialog() }),
      );
    }
    show(empty, true);
    show(card, false);
    return;
  }

  show(empty, false);
  show(card, true);
  clear(list);
  for (const task of data.results) list.append(renderRow(task));
  renderPagination($('#pagination'), data, (page) => {
    state.page = String(page);
    writeUrl();
    load();
    window.scrollTo({ top: 0 });
  });
}

function renderRow(task) {
  const done = task.status === 'completed';
  const statusSelectEl = el('select', { class: 'status-select', 'aria-label': `Status of "${task.title}"`, disabled: busy.has(task.id) });
  fillSelect(statusSelectEl, STATUSES, { value: task.status });
  statusSelectEl.addEventListener('change', () => changeStatus(task, statusSelectEl.value));

  return el(
    'li',
    { class: `task-row${done ? ' is-done' : ''}`, dataset: { id: task.id } },
    el('input', {
      type: 'checkbox',
      class: 'task-check',
      'aria-label': `Mark "${task.title}" ${done ? 'not completed' : 'completed'}`,
      checked: done,
      disabled: busy.has(task.id),
      onchange: () => changeStatus(task, done ? 'todo' : 'completed'),
    }),
    el(
      'div',
      { class: 'task-main' },
      el('button', { type: 'button', class: 'task-title', text: task.title, onclick: () => openDialog(task) }),
      el(
        'div',
        { class: 'task-meta' },
        priorityBadge(task.priority),
        task.due_date ? el('span', { class: task.is_overdue ? 'due overdue' : 'due', text: describeDue(task.due_date, done) }) : null,
      ),
    ),
    statusSelectEl,
    el(
      'div',
      { class: 'row-actions' },
      el('button', { type: 'button', class: 'btn btn-ghost', text: 'Edit', onclick: () => openDialog(task) }),
      el('button', { type: 'button', class: 'btn btn-ghost danger', text: 'Delete', disabled: busy.has(task.id), onclick: () => remove(task) }),
    ),
  );
}

// ---- actions ------------------------------------------------------------------------

function replaceRow(task) {
  const old = list.querySelector(`[data-id="${task.id}"]`);
  if (!old) return;
  const hadFocus = old.contains(document.activeElement);
  const fresh = renderRow(task);
  old.replaceWith(fresh);
  if (hadFocus) fresh.querySelector('.task-check')?.focus();
}

// Optimistic: the row changes straight away so the checkbox feels instant, then the server
// confirms. The reload afterwards puts the row where the current filters say it belongs
// (or restores it if the request failed).
async function changeStatus(task, next) {
  if (next === task.status || busy.has(task.id)) return;
  busy.add(task.id);
  showAlert(actionError, '');
  replaceRow({ ...task, status: next, is_overdue: isOverdueNow(task.due_date, next) });
  try {
    await api.tasks.update(task.id, { status: next });
  } catch (err) {
    showAlert(actionError, describeError(err).message);
  } finally {
    busy.delete(task.id);
    load();
  }
}

async function remove(task) {
  showAlert(actionError, '');
  if (!window.confirm(`Delete "${task.title}"?`)) return;
  busy.add(task.id);
  try {
    await api.tasks.remove(task.id);
  } catch (err) {
    showAlert(actionError, describeError(err).message);
  } finally {
    busy.delete(task.id);
    load();
  }
}

// ---- dialog -------------------------------------------------------------------------

wireDialog(dialog);
fillSelect(form.elements.status, STATUSES, { value: 'todo' });
fillSelect(form.elements.priority, PRIORITIES, { value: 'medium' });

function openDialog(task = null) {
  editingId = task ? task.id : null;
  $('#task-title').textContent = task ? 'Edit task' : 'New task';
  clearErrors(form);
  form.elements.title.value = task?.title ?? '';
  form.elements.description.value = task?.description ?? '';
  form.elements.status.value = task?.status ?? 'todo';
  form.elements.priority.value = task?.priority ?? 'medium';
  form.elements.due_date.value = task?.due_date ?? '';
  dialog.showModal();
  form.elements.title.focus();
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (form.dataset.sending) return;
  clearErrors(form);
  const values = Object.fromEntries(new FormData(form));

  const fields = validateTask(values);
  if (Object.keys(fields).length) {
    showErrors(form, { fields });
    return;
  }

  const payload = {
    title: values.title.trim(),
    description: values.description,
    status: values.status,
    priority: values.priority,
    due_date: values.due_date || null, // an empty date box must go out as null, not ""
  };
  form.dataset.sending = '1';
  setBusy(form, true);
  try {
    if (editingId) await api.tasks.update(editingId, payload);
    else await api.tasks.create(payload);
    dialog.close();
    load();
  } catch (err) {
    showErrors(form, describeError(err));
  } finally {
    delete form.dataset.sending;
    setBusy(form, false);
  }
});

// ---- filters ------------------------------------------------------------------------

function change(patch, { replace = false } = {}) {
  state = { ...state, ...patch, page: '1' };
  syncControls();
  writeUrl(replace);
  load();
}

function clearFilters() {
  state = { search: '', status: '', priority: '', overdue: '', hide_done: '', ordering: state.ordering, page: '1' };
  syncControls();
  writeUrl();
  load();
}

fillSelect(statusSelect, STATUSES, { blank: 'All statuses' });
fillSelect(prioritySelect, PRIORITIES, { blank: 'Any priority' });

searchBox.addEventListener('input', debounce(() => change({ search: searchBox.value.trim() }, { replace: true }), 300));
statusSelect.addEventListener('change', () => change({ status: statusSelect.value }));
prioritySelect.addEventListener('change', () => change({ priority: prioritySelect.value }));
orderSelect.addEventListener('change', () => change({ ordering: orderSelect.value }));
overdueBox.addEventListener('change', () => change({ overdue: overdueBox.checked ? 'true' : '' }));
hideDoneBox.addEventListener('change', () => change({ hide_done: hideDoneBox.checked ? '1' : '' }));
clearButton.addEventListener('click', clearFilters);
$('#list-retry').addEventListener('click', load);
$('#new-task').addEventListener('click', () => openDialog());

window.addEventListener('popstate', () => {
  state = readState();
  syncControls();
  load();
});

// ?new=1 (from the dashboard button) opens the dialog once, then is removed from the address
const params = new URLSearchParams(window.location.search);
const wantsNew = params.get('new') === '1';
if (wantsNew) {
  params.delete('new');
  const rest = params.toString();
  window.history.replaceState(null, '', window.location.pathname + (rest ? `?${rest}` : ''));
}

syncControls();
load();
if (wantsNew) openDialog();
