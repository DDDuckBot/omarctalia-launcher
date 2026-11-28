const {test} = require('node:test');
const assert = require('node:assert/strict');
const apps = require('../AppCatalog.js');

const entry = (id, more) => ({entry: Object.assign({id, name: id}, more)});
const ids = count => Array.from({length: count}, (_, i) => entry('App' + i));

test('a plan copies metadata, checks each ID once and signs equal metadata alike', () => {
  const keywords = ['web'];
  const planned = apps.plan([entry('a', {keywords, genericName: 'Browser'}), entry('a'), entry(''), null, {entry: null}]);
  assert.equal(planned.candidates.length, 3);
  keywords.push('later');
  assert.deepEqual(planned.candidates[0].entry.keywords, ['web']);
  assert.deepEqual(planned.batches, [['a']]);
  assert.equal(apps.plan([entry('a', {keywords: ['web'], genericName: 'Browser'}), entry('a'), entry('')]).signature, planned.signature);
  assert.notEqual(apps.plan([entry('a')]).signature, planned.signature);
  assert.deepEqual(apps.plan([]).batches, []);
});

test('a plan batches at most 128 IDs, keeps long IDs within the byte budget and gives up past 4096 IDs', () => {
  assert.equal(apps.BATCH_IDS, 128);
  assert.equal(apps.MAX_IDS, 4096);
  assert.deepEqual(apps.plan(ids(apps.BATCH_IDS + 1)).batches.map(b => b.length), [apps.BATCH_IDS, 1]);
  assert.ok(apps.plan(ids(apps.MAX_IDS)).batches);
  assert.equal(apps.plan(ids(apps.MAX_IDS + 1)).batches, null);
  // 128 nested Unicode IDs fit the ID count but not the budget, so they split.
  const nested = 'Ω'.repeat(60) + '/' + 'Ω'.repeat(60) + '/' + 'Ω'.repeat(60) + '/Unicode';
  const batches = apps.plan(Array.from({length: apps.BATCH_IDS}, (_, i) => entry(nested + i))).batches;
  assert.ok(batches.length > 1);
  // Each reply record repeats its ID, escaped to ASCII (6 bytes a character) by the broker.
  for (const batch of batches)
    assert.ok(JSON.stringify(batch.map(id => ({id, status: 'missing-definition'}))).replace(/[^\x00-\x7f]/g, '\\uXXXX').length <= apps.BATCH_BYTES);
});

test('a reply sets each status in a fresh map, and a malformed reply throws', () => {
  const before = apps.withUnchecked(Object.create(null), ['old']);
  const after = apps.withReply(before, ['__proto__', 'b'], [{id: '__proto__', status: 'available'}, {id: 'b', status: 'masked'}]);
  assert.equal(Object.getPrototypeOf(after), null);
  assert.deepEqual(Object.keys(after), ['old', '__proto__', 'b']);
  assert.equal(after['__proto__'], 'available');
  assert.deepEqual(Object.keys(before), ['old']);
  for (const records of [[], [{id: 'b', status: 'available'}], [{id: 'a', status: 'gone'}], [{id: 'a', status: 'available', text: 'x'}], null])
    assert.throws(() => apps.withReply(before, ['a'], records));
});

test('a failed batch marks its IDs unchecked in a fresh map', () => {
  const before = apps.withReply(Object.create(null), ['a'], [{id: 'a', status: 'available'}]);
  const after = apps.withUnchecked(before, ['__proto__', 'b']);
  assert.equal(Object.getPrototypeOf(after), null);
  assert.deepEqual(Object.entries(after), [['a', 'available'], ['__proto__', 'unchecked'], ['b', 'unchecked']]);
  assert.deepEqual(Object.keys(before), ['a']);
});

test('App rows leave out apps their check rules out, and say when checks failed or were uncertain', () => {
  const candidates = apps.plan(['ok', 'none', 'gone', 'masked', 'bad', 'odd', 'unchecked', 'unasked'].map(id => entry(id))).candidates;
  let map = apps.withReply(Object.create(null), ['ok', 'none', 'gone', 'masked', 'bad', 'odd'], [
    {id: 'ok', status: 'available'}, {id: 'none', status: 'no-requirement'}, {id: 'gone', status: 'unavailable'},
    {id: 'masked', status: 'masked'}, {id: 'bad', status: 'missing-definition'}, {id: 'odd', status: 'unverifiable'}]);
  map = apps.withUnchecked(map, ['unchecked']);
  const listed = apps.rows(candidates, map);
  assert.deepEqual(listed.rows.map(r => r.appId), ['ok', 'none', 'unchecked', 'unasked']);
  assert.equal(listed.issue, 'Application availability query failed; showing unchecked apps. ' +
                             'Some application definitions are invalid or unverifiable and were omitted.');
  assert.equal(apps.rows(candidates.slice(0, 2), map).issue, '');
  const all = apps.rows(candidates, null);
  assert.equal(all.rows.length, candidates.length);
  assert.equal(all.issue, '');
});

test('an App row carries the entry\'s name, icon, description and search aliases', () => {
  const [row] = apps.rows(apps.plan([entry('kitty', {name: 'Kitty', icon: 'kitty', genericName: 'Terminal', keywords: ['shell']})]).candidates, null).rows;
  assert.deepEqual(row, {id: 'apps.kitty', parent: 'apps', kind: 'app', icon: '', appIcon: 'kitty', appId: 'kitty', label: 'Kitty',
                         title: '', target: '', description: 'Terminal', action: '', provider: '', aliases: ['Terminal', 'shell'],
                         when: '', checked: '', order: 0});
  assert.equal(apps.rows(apps.plan([entry('x', {comment: 'About x', genericName: 'G'})]).candidates, null).rows[0].description, 'About x');
});
