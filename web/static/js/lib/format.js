// Small helpers shared by the pages. No DOM in here, so they are easy to unit test.

export const STATUSES = [
  { value: 'todo', label: 'To-do' },
  { value: 'in_progress', label: 'In Progress' },
  { value: 'completed', label: 'Completed' },
];

export const PRIORITIES = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
];

export function labelFor(list, value) {
  const hit = list.find((item) => item.value === value);
  return hit ? hit.label : value || '';
}

const pad = (n) => String(n).padStart(2, '0');

// Today's date as YYYY-MM-DD in the visitor's own time zone (not UTC).
export function todayLocal() {
  const d = new Date();
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

// "2026-03-05" -> "5 Mar 2026". Parsed by hand because new Date('2026-03-05') is read as
// UTC and shows the previous day for anyone west of Greenwich.
export function formatDate(value) {
  if (!value) return '—';
  const [y, m, d] = String(value).split('-').map(Number);
  if (!y || !m || !d) return value;
  return new Date(y, m - 1, d).toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

// Whole days from a to b (both YYYY-MM-DD). UTC midnights are used so daylight saving
// can't skew the answer.
export function daysBetween(a, b) {
  const [ay, am, ad] = a.split('-').map(Number);
  const [by, bm, bd] = b.split('-').map(Number);
  return Math.round((Date.UTC(by, bm - 1, bd) - Date.UTC(ay, am - 1, ad)) / 86400000);
}

// "2 days overdue", "Due today", "Due tomorrow", "Due in 4 days", "Due 5 Mar 2026".
// A completed task just shows its date.
export function describeDue(value, completed = false, today = todayLocal()) {
  if (!value) return '';
  if (completed) return formatDate(value);
  const days = daysBetween(today, value);
  if (days < 0) return `${-days} day${days === -1 ? '' : 's'} overdue`;
  if (days === 0) return 'Due today';
  if (days === 1) return 'Due tomorrow';
  if (days <= 7) return `Due in ${days} days`;
  return `Due ${formatDate(value)}`;
}

// What the screen should say while a status change is still on its way to the server.
export function isOverdueNow(dueDate, status, today = todayLocal()) {
  return Boolean(dueDate) && status !== 'completed' && daysBetween(today, dueDate) < 0;
}
