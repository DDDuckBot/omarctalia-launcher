const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const m = require('../MenuModel.js');
const check = require('../PolicyCheck.js');

const policy = JSON.parse(fs.readFileSync(require.resolve('../CommandPolicy.json'), 'utf8'));
const fixture = require.resolve('./fixtures/omarchy-menu-4.5.0-3.jsonc');
const trustedList = require.resolve('./fixtures/trusted-rows-omarchy-4.5.0-3.txt');
const parse = value => m.parseMenuJsonc(JSON.stringify(value));
const entry = fields => Object.assign({actionText: '', whenText: '', checkedText: '', provider: '', argv: null, when: null, checked: null}, fields);
const judge = (rows, entries) => {
  const merged = m.mergeMenuSources(parse(rows), [], check.effectiveRow);
  return check.checkMenu(merged.items, merged.itemOrder, entries);
};

test('the saved Omarchy 4.5 menu trusts exactly the recorded rows', () => {
  const merged = m.mergeMenuSources(m.parseMenuJsonc(fs.readFileSync(fixture, 'utf8')), [], check.effectiveRow);
  const result = check.checkMenu(merged.items, merged.itemOrder, policy);
  const trusted = result.itemOrder.filter(id => {
    const row = merged.items[id];
    return check.hasExecutableFields(row) && !result.items[id].policyBlocked;
  });
  const recorded = fs.readFileSync(trustedList, 'utf8').split('\n').filter(line => line && !line.startsWith('#'));
  assert.deepEqual(trusted, recorded);
  assert.equal(result.blockedCount, 11);
  assert.equal(result.items.apps.policyBlocked, false);
  assert.equal(result.items.appearance.policyBlocked, false);
});

test('each row gets the first block reason that applies', () => {
  const entries = {
    a: entry({actionText: 'run a', argv: ['/usr/bin/run', 'a']}),
    b: entry({actionText: 'run b', argv: ['/usr/bin/run', 'b'], whenText: 'old'}),
    c: entry({actionText: 'compound'}),
    d: entry({actionText: 'run d', argv: ['/usr/bin/run', 'd'], checkedText: 'old'}),
    e: entry({actionText: 'run e', argv: ['/usr/bin/run', 'e']}),
    f: entry({provider: 'fonts'}),
    g: entry({actionText: 'run g', argv: ['/usr/bin/run', 'g']})
  };
  const result = judge({
    a: {action: 'run changed', when: 'also changed'},
    b: {action: 'run b', when: 'new'},
    c: {action: 'compound'},
    d: {action: 'run d', checked: 'new'},
    e: {action: 'run e', disabled: 'installed', provider: 'fonts'},
    f: {provider: 'other'},
    g: {action: 'run g', label: 'Renamed', description: 'Presentation only'},
    unknown: {action: 'echo injected'},
    plain: {label: 'Submenu with no commands'}
  }, entries);
  const reasons = Object.fromEntries(Object.entries(result.items).map(([id, row]) => [id, row.blockReason]));
  assert.deepEqual(reasons, {
    a: 'action-changed', b: 'when-changed', c: 'action-unsupported', d: 'checked-changed',
    e: 'disabled-changed', f: 'provider-changed', g: '', unknown: 'not-in-policy', plain: '', root: ''
  });
  assert.equal(result.blockedCount, 7);
  assert.equal(result.items.g.policyBlocked, false);
  assert.equal(result.items.unknown.policyBlocked, true);
  assert.deepEqual(check.BLOCK_REASONS, ['not-in-policy', 'action-changed', 'action-unsupported', 'when-changed',
    'checked-changed', 'disabled-changed', 'provider-changed']);
});

test('the native Apps row ignores any command', () => {
  const entries = {apps: entry({provider: 'apps'})};
  const upstream = {apps: {label: 'Apps', provider: 'apps', action: 'omarchy-shell omarchy.dock apps'}};
  const result = judge(upstream, entries);
  assert.equal(result.items.apps.policyBlocked, false);
  assert.equal(result.items.apps.action, '');
  assert.equal(result.items.apps.kind, 'menu');
  const merged = m.mergeMenuSources(parse(upstream), parse({apps: {action: 'echo injected'}}));
  const overridden = check.checkMenu(merged.items, merged.itemOrder, entries);
  assert.equal(overridden.items.apps.action, '');
  assert.equal(overridden.items.apps.policyBlocked, false);
  // Only the native Apps row: other rows keep their actions for the check to judge.
  const other = judge({x: {provider: 'apps', action: 'true'}}, {x: entry({provider: 'apps'})});
  assert.equal(other.items.x.action, 'true');
  assert.equal(other.items.x.blockReason, 'action-changed');
});

test('a link to the native Apps row is a link to a menu', () => {
  const upstream = parse({apps: {label: 'Apps', provider: 'apps', action: 'omarchy-shell omarchy.dock apps'}});
  const merged = m.mergeMenuSources(upstream, parse({'my-apps': {label: 'My Apps', target: 'apps'}}), check.effectiveRow);
  assert.equal(merged.items['my-apps'].kind, 'link');
  assert.equal(merged.items.apps.kind, 'menu');
  // Without the Policy check's view of the row, Apps is an action and the link is refused.
  assert.throws(() => m.mergeMenuSources(upstream, parse({'my-apps': {target: 'apps'}})), /target a menu/);
});

test('the check returns fresh rows and leaves its input alone', () => {
  const merged = m.mergeMenuSources(parse({x: {action: 'echo injected'}}), []);
  const result = check.checkMenu(merged.items, merged.itemOrder, {});
  assert.equal(merged.items.x.policyBlocked, undefined);
  assert.notEqual(result.items.x, merged.items.x);
  assert.deepEqual(result.itemOrder, merged.itemOrder);
});

test('an unreadable policy blocks every row with commands', () => {
  for (const raw of ['', 'not json', '[]', 'null', '{"x": 7}', '{"x": []}']) assert.equal(check.parsePolicy(raw), null, raw);
  assert.deepEqual(check.parsePolicy('{"x": {}}'), {x: {}});
  const result = judge({x: {action: 'run'}, y: {provider: 'apps'}, z: {label: 'Plain'}}, check.parsePolicy('broken') || {});
  assert.equal(result.items.x.blockReason, 'not-in-policy');
  assert.equal(result.items.y.blockReason, 'not-in-policy');
  assert.equal(result.items.z.policyBlocked, false);
});

test('reviewed Omarchy 4.5 rows have exact argument lists', () => {
  const approved = {
    'system.logout': 'omarchy-system logout',
    'system.reboot': 'omarchy-system reboot',
    'system.shutdown': 'omarchy-system shutdown'
  };
  for (const edge of ['top', 'bottom', 'left', 'right']) approved['appearance.top-bar.position.' + edge] = 'omarchy-bar position ' + edge;
  for (const kind of ['about', 'screensaver']) for (const [row, verb] of [['text', 'text'], ['image', 'image'], ['default', 'reset']])
    approved[`appearance.branding.${kind}.${row}`] = `omarchy-branding-${kind} ${verb}`;
  for (const [id, text] of Object.entries(approved)) {
    const words = text.split(' ');
    assert.deepEqual(policy[id], entry({actionText: text, argv: ['/usr/bin/' + words[0], ...words.slice(1)]}), id);
  }
  assert.deepEqual(policy['appearance.font'], entry({provider: 'fonts'}));
  assert.deepEqual(policy['setup.language'], entry({provider: 'languages'}));
  assert.deepEqual(policy['update.kernel'], entry({provider: 'kernels', whenText: '(( $(omarchy-kernel list | wc -l) > 1 ))',
    when: {type: 'line-count-above', argv: ['/usr/bin/omarchy-kernel', 'list'], value: 1}}));
  for (const id of ['appearance.background', 'appearance.unlock']) assert.equal(policy[id], undefined, id);
});

test('the compatibility report has a heading for every block reason', () => {
  const report = require('../tools/compatibility-report.cjs');
  assert.deepEqual(Object.keys(report.TITLES).sort(), [...check.BLOCK_REASONS].sort());
  for (const condition of check.CONDITIONS) assert.ok(check.BLOCK_REASONS.includes(condition.field + '-changed'), condition.field);
});

test('check answers parse into one map per condition; ids may hold colons, and other lines are ignored', () => {
  const lines = ['x:w:1', 'x:c:0', 'y:c:0', 'z:d:1', 'ok:d:0', 'odd:id:w:0', 'q:t:1', 'not-an-answer', '', '  x:c:1  '];
  assert.deepEqual(check.parseAnswers(lines.join('\n')),
                   {when: {x: true, 'odd:id': false}, checked: {x: true, y: false}, disabled: {z: true, ok: false}});
  assert.deepEqual(check.parseAnswers(''), {when: {}, checked: {}, disabled: {}});
});
