import assert from 'node:assert/strict';
import { test } from 'node:test';

import { debounce, readUrlState, urlFor } from '../web/static/js/lib/util.js';
import { validatePasswordChange, validateRegistration, validateTask } from '../web/static/js/lib/validate.js';

test('debounce waits for quiet and only fires once with the last arguments', async () => {
  const seen = [];
  const fn = debounce((v) => seen.push(v), 20);
  fn('a');
  fn('b');
  fn('c');
  assert.deepEqual(seen, []);
  await new Promise((r) => setTimeout(r, 60));
  assert.deepEqual(seen, ['c']);
});

test('debounce.cancel stops a pending call', async () => {
  const seen = [];
  const fn = debounce((v) => seen.push(v), 20);
  fn('a');
  fn.cancel();
  await new Promise((r) => setTimeout(r, 50));
  assert.deepEqual(seen, []);
});

test('readUrlState reads only known keys and defaults to empty strings', () => {
  assert.deepEqual(
    readUrlState('?status=todo&page=2&evil=1', ['search', 'status', 'page']),
    { search: '', status: 'todo', page: '2' },
  );
  assert.deepEqual(readUrlState('', ['a']), { a: '' });
});

test('urlFor leaves defaults and empty values out of the address', () => {
  const defaults = { ordering: '-created_at', page: '1' };
  assert.equal(urlFor('/tasks/', { search: '', status: '', ordering: '-created_at', page: '1' }, defaults), '/tasks/');
  assert.equal(
    urlFor('/tasks/', { search: 'py dev', status: 'todo', ordering: 'due_date', page: '2' }, defaults),
    '/tasks/?search=py+dev&status=todo&ordering=due_date&page=2',
  );
});

test('registration checks', () => {
  const good = { first_name: 'Eva', email: 'eva@example.com', password: 'Str0ng-pass', password_confirm: 'Str0ng-pass' };
  assert.deepEqual(validateRegistration(good), {});
  const bad = validateRegistration({ first_name: ' ', email: 'nope', password: 'short', password_confirm: 'different' });
  assert.deepEqual(Object.keys(bad).sort(), ['email', 'first_name', 'password', 'password_confirm']);
});

test('password change checks', () => {
  assert.deepEqual(validatePasswordChange({ current_password: 'x', new_password: 'longenough', new_password_confirm: 'longenough' }), {});
  assert.deepEqual(
    Object.keys(validatePasswordChange({ current_password: '', new_password: 'abc', new_password_confirm: 'abd' })).sort(),
    ['current_password', 'new_password', 'new_password_confirm'],
  );
});

test('task title is required and limited to 200 characters', () => {
  assert.deepEqual(validateTask({ title: 'Pay bill' }), {});
  assert.deepEqual(validateTask({ title: 'x'.repeat(200) }), {});
  assert.ok(validateTask({ title: '   ' }).title);
  assert.ok(validateTask({ title: 'x'.repeat(201) }).title);
});
