import { api, describeError } from '../lib/api.js';
import { $, clear, el, show } from '../lib/dom.js';
import { describeDue, PRIORITIES, STATUSES } from '../lib/format.js';
import { priorityBadge } from '../lib/ui.js';

const sections = {
  loading: $('#dash-loading'),
  error: $('#dash-error'),
  empty: $('#dash-empty'),
  content: $('#dash-content'),
};

function showOnly(name) {
  for (const [key, node] of Object.entries(sections)) show(node, key === name);
}

function statCard(label, value, { tone, href } = {}) {
  const children = [
    el('span', { class: 'stat-value', text: String(value) }),
    el('span', { class: 'stat-label', text: label }),
  ];
  const cls = `stat${href ? ' stat-link' : ''}${tone ? ` stat-${tone}` : ''}`;
  return href ? el('a', { class: cls, href }, ...children) : el('div', { class: cls }, ...children);
}

function bars(list, values, { href, fillClass, scale }) {
  const ul = clear(list);
  for (const { value, label } of PRIORITIES.concat(STATUSES).filter((i) => i.value in values)) {
    ul.append(
      el(
        'li',
        {},
        el('a', { class: 'bar-label', href: href(value), text: label }),
        el('div', { class: 'bar-track', 'aria-hidden': 'true' }, el('div', { class: `bar-fill ${fillClass(value)}`, style: `width:${(values[value] / scale) * 100}%` })),
        el('span', { class: 'bar-count', text: String(values[value]) }),
      ),
    );
  }
}

function render(stats) {
  const grid = clear($('#dash-stats'));
  grid.append(
    statCard('Total tasks', stats.total),
    statCard('Still open', stats.open),
    statCard(`Completed (${stats.completion_rate}%)`, stats.completed, { tone: 'good' }),
    statCard('Overdue', stats.overdue, { tone: stats.overdue ? 'bad' : undefined, href: '/tasks/?overdue=true' }),
  );

  bars($('#dash-status'), stats.by_status, {
    href: (v) => `/tasks/?status=${v}`,
    fillClass: (v) => `badge-${v}`,
    scale: stats.total,
  });
  $('#dash-progress').setAttribute('aria-label', `${stats.completion_rate}% complete`);
  $('#dash-progress-fill').style.width = `${stats.completion_rate}%`;
  $('#dash-progress-text').textContent = `${stats.completion_rate}% of all tasks are done`;

  bars($('#dash-priority'), stats.open_by_priority, {
    href: (v) => `/tasks/?priority=${v}&hide_done=1`,
    fillClass: (v) => `priority-${v}`,
    scale: Math.max(1, ...Object.values(stats.open_by_priority)),
  });
  $('#dash-today').textContent = String(stats.due_today);
  $('#dash-week').textContent = String(stats.due_this_week);

  const list = clear($('#dash-upcoming'));
  show($('#dash-no-upcoming'), stats.upcoming.length === 0);
  for (const task of stats.upcoming) {
    list.append(
      el(
        'li',
        {},
        el('strong', { text: task.title }),
        priorityBadge(task.priority),
        el('span', { class: task.is_overdue ? 'due overdue' : 'due', text: describeDue(task.due_date) }),
      ),
    );
  }
}

async function load() {
  showOnly('loading');
  try {
    const stats = await api.stats.get();
    if (stats.total === 0) {
      showOnly('empty');
      return;
    }
    render(stats);
    showOnly('content');
  } catch (err) {
    $('[data-message]', sections.error).textContent = describeError(err).message;
    showOnly('error');
  }
}

$('#dash-retry').addEventListener('click', load);
load();
