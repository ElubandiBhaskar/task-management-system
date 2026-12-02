import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  daysBetween, describeDue, formatDate, isOverdueNow, labelFor, PRIORITIES, STATUSES, todayLocal,
} from '../web/static/js/lib/format.js';

test('labelFor finds the label, falls back to the raw value, and copes with empty', () => {
  assert.equal(labelFor(STATUSES, 'in_progress'), 'In Progress');
  assert.equal(labelFor(PRIORITIES, 'high'), 'High');
  assert.equal(labelFor(STATUSES, 'mystery'), 'mystery');
  assert.equal(labelFor(STATUSES, ''), '');
  assert.equal(labelFor(STATUSES, undefined), '');
});

test('there are exactly three statuses and three priorities', () => {
  assert.deepEqual(STATUSES.map((s) => s.value), ['todo', 'in_progress', 'completed']);
  assert.deepEqual(PRIORITIES.map((p) => p.value), ['low', 'medium', 'high']);
});

test('todayLocal is YYYY-MM-DD for the local calendar day', () => {
  const d = new Date();
  assert.equal(todayLocal(), `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`);
});

test('formatDate keeps the calendar day whatever the time zone', () => {
  assert.match(formatDate('2026-03-05'), /5/);
  assert.match(formatDate('2026-01-01'), /1/); // never slips to 31 Dec
  assert.equal(formatDate(null), '—');
  assert.equal(formatDate('garbage'), 'garbage');
});

test('daysBetween counts whole days, across month ends, leap days and clock changes', () => {
  assert.equal(daysBetween('2026-03-05', '2026-03-05'), 0);
  assert.equal(daysBetween('2026-03-05', '2026-03-06'), 1);
  assert.equal(daysBetween('2026-03-05', '2026-03-04'), -1);
  assert.equal(daysBetween('2026-01-31', '2026-03-01'), 29);
  assert.equal(daysBetween('2028-02-28', '2028-03-01'), 2); // leap year
  assert.equal(daysBetween('2026-03-07', '2026-03-09'), 2); // a typical daylight-saving weekend
  assert.equal(daysBetween('2026-12-31', '2027-01-01'), 1);
});

test('describeDue words', () => {
  const today = '2026-06-10';
  assert.equal(describeDue('', false, today), '');
  assert.equal(describeDue(null, false, today), '');
  assert.equal(describeDue('2026-06-09', false, today), '1 day overdue');
  assert.equal(describeDue('2026-06-07', false, today), '3 days overdue');
  assert.equal(describeDue('2026-06-10', false, today), 'Due today');
  assert.equal(describeDue('2026-06-11', false, today), 'Due tomorrow');
  assert.equal(describeDue('2026-06-14', false, today), 'Due in 4 days');
  assert.equal(describeDue('2026-06-17', false, today), 'Due in 7 days');
  assert.match(describeDue('2026-06-18', false, today), /^Due .*18/);
});

test('a completed task shows its date, never "overdue"', () => {
  const text = describeDue('2026-06-01', true, '2026-06-10');
  assert.ok(!/overdue/.test(text));
  assert.match(text, /2026/);
});

test('isOverdueNow matches the server rule', () => {
  const today = '2026-06-10';
  assert.equal(isOverdueNow('2026-06-09', 'todo', today), true);
  assert.equal(isOverdueNow('2026-06-09', 'in_progress', today), true);
  assert.equal(isOverdueNow('2026-06-09', 'completed', today), false);
  assert.equal(isOverdueNow('2026-06-10', 'todo', today), false);
  assert.equal(isOverdueNow('2026-06-11', 'todo', today), false);
  assert.equal(isOverdueNow(null, 'todo', today), false);
});
