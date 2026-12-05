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
  const result = check.checkMenu(merged.items, merged.itemOrder, policy, merged.items);
  const trusted = result.itemOrder.filter(id => {
    const row = merged.items[id];
    return check.hasExecutableFields(row) && !result.items[id].policyBlocked;
  });
  const recorded = fs.readFileSync(trustedList, 'utf8').split('\n').filter(line => line && !line.startsWith('#'));
  assert.deepEqual(trusted, recorded);
  assert.equal(result.blockedCount, 12);
  assert.equal(result.items.apps.policyBlocked, false);
  assert.equal(result.items.appearance.policyBlocked, false);
});

// Omarchy 4.6.0-1, a regression observation against the frozen Command policy; it
// claims no 4.6 support and approves nothing. Byte copy of
// usr/share/omarchy/default/omarchy/omarchy-menu.jsonc from the signed `omarchy`
// 4.6.0-1 package in the official stable channel (pkgs.omarchy.org/stable/x86_64,
// package SHA256 1ff1aff29d8b2ea33c1267c6998f3192f44cddb3a04924469c4964942bae5091,
// signing key 40DFB630FF42BCFFB047046CF0134EE680CAC571), extracted as data without
// running anything. Menu SHA256 8252342334a6000b4a232ee548800575ea260414e43101bc275e54843402d77a.
const fixture46 = require.resolve('./fixtures/omarchy-menu-4.6.0-1.jsonc');
const checkStock = file => {
  const merged = m.mergeMenuSources(m.parseMenuJsonc(fs.readFileSync(file, 'utf8')), [], check.effectiveRow);
  const result = check.checkMenu(merged.items, merged.itemOrder, policy, merged.items);
  const withFields = result.itemOrder.filter(id => check.hasExecutableFields(merged.items[id]));
  return {merged, result, withFields, trusted: withFields.filter(id => !result.items[id].policyBlocked)};
};

test('the Omarchy 4.6.0-1 menu trusts no row the 4.5 menu did not', () => {
  const {result, withFields, trusted} = checkStock(fixture46);
  const recorded = new Set(fs.readFileSync(trustedList, 'utf8').split('\n').filter(line => line && !line.startsWith('#')));
  assert.deepEqual(trusted.filter(id => !recorded.has(id)), []);
  assert.equal(withFields.length, 416);
  assert.equal(trusted.length, 252);
  assert.equal(result.blockedCount, 164);
});

test('what changed in the Omarchy 4.6.0-1 menu stays blocked, and held rows stay held', () => {
  const {merged, result} = checkStock(fixture46);
  const reasons = {
    // Factory reset moved from Setup to Remove with the same command: trust stays with the reviewed id.
    'remove.factory-reset': 'not-in-policy',
    'system.about': 'not-in-policy',
    // Renamed scripts, and Cursor's install row relabelled "Grok Build" while it still installs cursor-bin.
    'trigger.hardware.touchpad-on': 'action-changed',
    'trigger.hardware.hybrid-gpu-on': 'action-changed',
    'setup.config.hyprland': 'action-changed',
    'install.editor.cursor': 'action-changed',
    'install.gaming.xbox-controllers': 'disabled-changed',
    'appearance.dock.position.top': 'when-changed',
    'install.service.slack': 'when-changed',
    'trigger.capture.color': 'action-unsupported',
    // Held after review in 1.6.0 (tools/policy_rules.py HELD_ROWS): no Command policy entry.
    'install.development.php.php': 'not-in-policy',
    'install.development.php.laravel': 'not-in-policy',
    'install.development.php.symfony': 'not-in-policy'
  };
  for (const [id, reason] of Object.entries(reasons)) assert.equal(result.items[id].blockReason, reason, id);
  assert.equal(merged.items['remove.factory-reset'].action, policy['setup.reset'].actionText);
  assert.equal(merged.items['setup.reset'], undefined);
  assert.equal(result.items.apps.policyBlocked, false);
  assert.equal(result.items.apps.action, '');
  // Unchanged reviewed rows keep their trust, destructive ones included.
  for (const id of ['system.reboot', 'appearance.font', 'update.kernel', 'remove.webapp', 'update.config.tmux'])
    assert.equal(result.items[id].policyBlocked, false, id);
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
    'checked-changed', 'disabled-changed', 'provider-changed', 'presentation-changed']);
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

// Destructive actions (Remove rows and the explicit resets) must look exactly as
// the packaged stock menu shows them. These rows are inert: `run` never runs.
const SYNTHETIC_STOCK = {
  remove: {label: 'Remove', icon: 'R'},
  'remove.synthetic': {label: 'Synthetic', description: 'Synthetic family'},
  'remove.synthetic.example': {label: 'Example', description: 'Remove the example', icon: 'E', aliases: ['sample'], action: 'run remove.synthetic.example'},
  'remove.synthetic.other': {label: 'Other', action: 'run remove.synthetic.other'},
  update: {label: 'Update'},
  'update.config': {label: 'Config'},
  'update.config.tmux': {label: 'Tmux', action: 'run update.config.tmux'},
  'update.config.example': {label: 'Ordinary', action: 'run update.config.example'}
};
const SYNTHETIC_POLICY = Object.fromEntries(Object.entries(SYNTHETIC_STOCK).filter(([, row]) => row.action)
  .map(([id, row]) => [id, entry({actionText: row.action, argv: ['/usr/bin/run', id]})]));
const judgeOverlay = (overlay, stock = SYNTHETIC_STOCK) => {
  const merged = m.mergeMenuSources(parse(SYNTHETIC_STOCK), parse(overlay), check.effectiveRow);
  const stockItems = stock && m.mergeMenuSources(parse(stock), [], check.effectiveRow).items;
  return check.checkMenu(merged.items, merged.itemOrder, SYNTHETIC_POLICY, stockItems);
};
const blockedIds = result => result.itemOrder.filter(id => result.items[id].policyBlocked);

test('a protected action whose own presentation changed is blocked; its siblings are not', () => {
  assert.deepEqual(blockedIds(judgeOverlay({})), []);
  for (const change of [{label: 'Renamed'}, {description: 'Different'}, {icon: 'X'}, {iconFont: 'Other'}, {aliases: ['added']}, {title: 'Shown'}]) {
    const result = judgeOverlay({'remove.synthetic.example': change});
    assert.deepEqual(blockedIds(result), ['remove.synthetic.example'], JSON.stringify(change));
    assert.equal(result.items['remove.synthetic.example'].blockReason, 'presentation-changed');
  }
});

test('an equivalent normalized override leaves a protected action trusted', () => {
  const same = {'remove.synthetic.example': {label: 'Example', aliases: 'sample', icon: 'E'}, 'remove.synthetic': {label: 'Synthetic'},
                'update.config.tmux': {parent: 'update.config'}};
  assert.deepEqual(blockedIds(judgeOverlay(same)), []);
});

test('changing the menus above a protected action blocks it, and only it and its protected siblings', () => {
  const cases = {
    'renamed category': [{'remove.synthetic': {label: 'Harmless'}}, ['remove.synthetic.example', 'remove.synthetic.other']],
    'renamed higher ancestor': [{remove: {label: 'Tidy'}}, ['remove.synthetic.example', 'remove.synthetic.other']],
    'alias on the category': [{'remove.synthetic': {aliases: ['tidy']}}, ['remove.synthetic.example', 'remove.synthetic.other']],
    'category glyph': [{remove: {icon: 'X'}}, ['remove.synthetic.example', 'remove.synthetic.other']],
    'relocated action': [{'remove.synthetic.example': {parent: 'update'}}, ['remove.synthetic.example']],
    'relocated subtree': [{'remove.synthetic': {parent: 'update'}}, ['remove.synthetic.example', 'remove.synthetic.other']],
    'renamed reset category': [{'update.config': {label: 'Harmless'}}, ['update.config.tmux']],
    'relocated reset': [{'update.config.tmux': {parent: 'update'}}, ['update.config.tmux']]
  };
  for (const [name, [overlay, blocked]] of Object.entries(cases)) {
    const result = judgeOverlay(overlay);
    assert.deepEqual(blockedIds(result), blocked, name);
    for (const id of blocked) assert.equal(result.items[id].blockReason, 'presentation-changed', name + ' ' + id);
  }
  // The non-destructive sibling of a protected reset may be renamed freely.
  assert.deepEqual(blockedIds(judgeOverlay({'update.config.example': {label: 'Renamed'}})), []);
  // A custom link into an intact protected category only navigates; the actions stay trusted.
  assert.deepEqual(blockedIds(judgeOverlay({shortcut: {label: 'Shortcut', target: 'remove.synthetic'}})), []);
});

test('protected actions fail closed without a usable stock reference', () => {
  for (const stock of [null, undefined]) {
    const merged = m.mergeMenuSources(parse(SYNTHETIC_STOCK), [], check.effectiveRow);
    const result = check.checkMenu(merged.items, merged.itemOrder, SYNTHETIC_POLICY, stock);
    assert.deepEqual(blockedIds(result), ['remove.synthetic.example', 'remove.synthetic.other', 'update.config.tmux'], String(stock));
  }
  // A stock menu without the action (or a menu above it) is no reference for it.
  const merged = m.mergeMenuSources(parse(SYNTHETIC_STOCK), [], check.effectiveRow);
  const partial = Object.assign({}, merged.items);
  delete partial['remove.synthetic.other'];
  delete partial['update.config'];
  const result = check.checkMenu(merged.items, merged.itemOrder, SYNTHETIC_POLICY, partial);
  assert.deepEqual(blockedIds(result), ['remove.synthetic.other', 'update.config.tmux']);
});

test('every Remove action, Remove Plugin and the six resets are protected; ordinary rows are not', () => {
  const merged = m.mergeMenuSources(m.parseMenuJsonc(fs.readFileSync(fixture, 'utf8')), [], check.effectiveRow);
  const protectedActions = merged.itemOrder.filter(id => check.isProtected(id) && merged.items[id].action);
  const resets = ['setup.reset', 'update.config.hyprland', 'update.config.hyprsunset', 'update.config.plymouth', 'update.config.tmux', 'update.config.shell'];
  assert.equal(protectedActions.length, 67);
  assert.deepEqual(protectedActions.filter(id => !id.startsWith('remove.')), ['setup.plugin.remove'].concat(resets));
  for (const id of ['remove.webapp', 'remove.tui', 'remove.service.microsoft', 'remove.service.ssh-agent', 'remove.ai.openclaw', 'remove.package', 'remove.preinstalls'])
    assert.ok(protectedActions.includes(id), id);
  for (const id of ['update.config', 'remove', 'remove.browser', 'install.ai.lm-studio', 'setup.plugin.disable', 'system.reboot', 'update.kernel']) assert.equal(protectedActions.includes(id), false, id);
});
