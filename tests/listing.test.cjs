const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const m = require('../MenuModel.js');
const check = require('../PolicyCheck.js');
const listing = require('../Listing.js');

const scope = vm.createContext({});
vm.runInContext(fs.readFileSync(require.resolve('../MenuDescriptions.js'), 'utf8'), scope);
const describe = scope.describe;
const helpers = {model: m, describe, calculate: require('../Calculator.js').calculate,
                 normalizeUrl: require('../UrlSearch.js').normalize};
const policy = JSON.parse(fs.readFileSync(require.resolve('../CommandPolicy.json'), 'utf8'));
const snapshot = JSON.parse(fs.readFileSync(require.resolve('./fixtures/listings-omarchy-4.5.0-3.json'), 'utf8'));
const parse = value => m.parseMenuJsonc(JSON.stringify(value));
const GUEST = '12345678-1234-1234-1234-123456789abc';

// The catalog state the snapshot was recorded with: the saved Omarchy 4.5 menu,
// two apps, two font choices, fixed condition answers and one virtual machine.
function recordedState() {
  const merged = m.mergeMenuSources(m.parseMenuJsonc(fs.readFileSync(require.resolve('./fixtures/omarchy-menu-4.5.0-3.jsonc'), 'utf8')), [], check.effectiveRow);
  let state = check.checkMenu(merged.items, merged.itemOrder, policy);
  const app = (id, name) => ({id: 'apps.' + id, parent: 'apps', kind: 'app', icon: '', appIcon: '', appId: id, label: name, title: '',
                              target: '', description: '', action: '', provider: '', aliases: [], when: '', checked: '', order: 0});
  state = m.mergeAppRows(state.items, state.itemOrder, [app('chromium', 'Chromium'), app('kitty', 'Kitty')]);
  const font = (value, current) => ({id: 'appearance.font.' + m.slugify(value), parent: 'appearance.font', kind: 'action',
    icon: value === current ? '✓' : '', label: value, title: '', target: '', description: '', action: 'fonts:' + value,
    provider: '', aliases: [], when: '', checked: '', order: 0});
  state = m.swapProviderRows(state.items, state.itemOrder, 'appearance.font',
                             [font('Fira Code', 'JetBrains Mono'), font('JetBrains Mono', 'JetBrains Mono')]);
  const answers = {when: {}, checked: {}, disabled: {}};
  for (const id of state.itemOrder) {
    const row = state.items[id];
    if (row.when) answers.when[id] = id !== 'system.hibernate';
    if (row.checked) answers.checked[id] = id === 'setup.default.browser.brave';
    if (row.disabled) answers.disabled[id] = id === 'install.terminal.kitty';
  }
  const machines = [{id: 'vm:qemu:///system:' + GUEST, kind: 'vm', name: 'Test Guest', uuid: GUEST, uri: 'qemu:///system', state: 'Stopped'}];
  return {items: state.items, itemOrder: state.itemOrder, answers, machines};
}
const list = (state, menu, query) => listing.build(Object.assign({}, state, {activeMenu: menu, query}), helpers);
const ids = (state, menu, query) => list(state, menu, query).map(r => r.id);
const menuOf = state => ({model: m, items: state.items, itemOrder: state.itemOrder, when: state.answers.when});
const shown = (state, id) => listing.isShown(menuOf(state), state.items[id]);
const withAnswers = (state, kind, values) => Object.assign({}, state, {answers: Object.assign({}, state.answers, {[kind]: values})});

const FIELDS = ['id', 'name', 'kind', 'comment', 'glyph', 'icon', 'iconFont', 'target', 'appId', 'action', 'url', 'uuid', 'uri', 'value'];
const shape = result => Object.assign(Object.fromEntries(FIELDS.map(f => [f, result[f] || ''])),
                                      {disabled: Boolean(result.disabled), request: result.request});

test('Listings match those recorded from the v1.6.0 launcher, with Requests in 1.6.1 shapes', () => {
  const state = recordedState();
  assert.equal(snapshot.scenarios.length, 29);
  for (const scenario of snapshot.scenarios)
    assert.deepEqual(list(state, scenario.menu, scenario.query).map(shape), scenario.results, `${scenario.menu} ${JSON.stringify(scenario.query)}`);
});

// The rows below make blocked and hidden menus with no other way to see them.
const entryFor = (id, whenText) => ({actionText: whenText ? '' : 'run ' + id, whenText: whenText || '', checkedText: '', provider: '',
                                     argv: whenText ? null : ['/usr/bin/run', id], when: whenText ? {type: 'exit', argv: ['/usr/bin/true']} : null, checked: null});
function stateFor(rows, approved, guarded = [], when = {}) {
  const merged = m.mergeMenuSources(parse(rows), [], check.effectiveRow);
  const entries = Object.fromEntries(approved.map(id => [id, entryFor(id)]).concat(guarded.map(id => [id, entryFor(id, 'check ' + id)])));
  const judged = check.checkMenu(merged.items, merged.itemOrder, entries);
  return {items: judged.items, itemOrder: judged.itemOrder, answers: {when, checked: {}, disabled: {}}, machines: []};
}

test('a Blocked row hides everything beneath it, in browsing and in search', () => {
  const state = stateFor({sub: {label: 'Sub', provider: 'unapproved'}, 'sub.x': {label: 'Inner', action: 'run sub.x'},
                          other: {label: 'Other', action: 'run other'}}, ['sub.x', 'other']);
  assert.equal(state.items['sub.x'].policyBlocked, false);
  assert.deepEqual(ids(state, 'root', ''), ['other']);
  assert.deepEqual(ids(state, 'root', 'inner'), []);
  assert.equal(shown(state, 'sub.x'), false);
});

test('a link to a blocked menu is hidden (it led to an empty menu in v1.6.0)', () => {
  const rows = {sub: {label: 'Sub', provider: 'unapproved'}, go: {label: 'Go', target: 'sub'}, hop: {label: 'Hop', target: 'go'},
                ok: {label: 'Ok'}, 'ok.x': {label: 'X', action: 'run ok.x'}, fine: {label: 'Fine', target: 'ok'}};
  const state = stateFor(rows, ['ok.x']);
  assert.deepEqual(ids(state, 'root', ''), ['ok', 'fine']);
  for (const id of ['go', 'hop']) assert.equal(shown(state, id), false, id);
});

// Cases A and B: the destination menu itself looks fine, but a menu above it is not shown.
test('a link to a submenu of a blocked menu is hidden', () => {
  const rows = {blk: {label: 'Blocked', provider: 'unapproved'}, 'blk.sub': {label: 'Sub'}, 'blk.sub.x': {label: 'X', action: 'run blk.sub.x'},
                go: {label: 'Go', target: 'blk.sub'}, hop: {label: 'Hop', target: 'go'}};
  const state = stateFor(rows, ['blk.sub.x']);
  assert.equal(state.items['blk.sub'].policyBlocked, false);
  assert.equal(listing.visibleHere(menuOf(state), state.items['blk.sub']), true);
  for (const id of ['blk.sub', 'go', 'hop']) assert.equal(shown(state, id), false, id);
  assert.deepEqual(ids(state, 'root', ''), []);
  assert.deepEqual(ids(state, 'root', 'go'), []);
});

test('a link to a submenu of a menu hidden by its when condition is hidden, and shown once it holds', () => {
  const rows = {hid: {label: 'Hidden', when: 'check hid'}, 'hid.sub': {label: 'Sub'}, 'hid.sub.x': {label: 'X', action: 'run hid.sub.x'},
                go: {label: 'Go', target: 'hid.sub'}};
  const hidden = stateFor(rows, ['hid.sub.x'], ['hid'], {hid: false});
  assert.equal(hidden.items.hid.policyBlocked, false);
  for (const id of ['hid', 'hid.sub', 'go']) assert.equal(shown(hidden, id), false, id);
  assert.deepEqual(ids(hidden, 'root', ''), []);
  const allowed = stateFor(rows, ['hid.sub.x'], ['hid'], {hid: true});
  assert.deepEqual(ids(allowed, 'root', ''), ['hid', 'go']);
  assert.deepEqual(list(allowed, 'root', '').find(r => r.id === 'go').request, {type: 'enter', menu: 'hid.sub'});
});

test('a link\'s enter Request names the final menu, not the next link', () => {
  const rows = {ok: {label: 'Ok'}, 'ok.x': {label: 'X', action: 'run ok.x'}, go: {label: 'Go', target: 'ok'}, hop: {label: 'Hop', target: 'go'}};
  const state = stateFor(rows, ['ok.x']);
  assert.equal(listing.linkDestination(menuOf(state), state.items.hop).id, 'ok');
  const requests = Object.fromEntries(list(state, 'root', '').map(r => [r.id, r.request]));
  assert.deepEqual(requests, {ok: {type: 'enter', menu: 'ok'}, go: {type: 'enter', menu: 'ok'}, hop: {type: 'enter', menu: 'ok'}});
  // Saved menus with link cycles are rejected on load; a cycle still leads nowhere here.
  const loop = {a: {id: 'a', parent: 'root', kind: 'link', target: 'b'}, b: {id: 'b', parent: 'root', kind: 'link', target: 'a'}};
  const loopMenu = {model: m, items: loop, itemOrder: ['a', 'b'], when: {}};
  assert.equal(listing.linkDestination(loopMenu, loop.a), null);
  assert.equal(listing.isShown(loopMenu, loop.a), false);
});

test('each Result asks for exactly one typed Request, and Disabled rows ask for nothing', () => {
  assert.equal(listing.requestFor({kind: 'action', id: 'x', disabled: true}), null);
  assert.equal(listing.requestFor({kind: 'calculator-error'}), null);
  assert.deepEqual(listing.requestFor({kind: 'action', id: 'appearance.font.x', action: 'fonts:Fira Code'}),
                   {type: 'broker', mode: 'fonts', value: 'Fira Code'});
  assert.deepEqual(listing.requestFor({kind: 'action', id: 'power.x', action: 'power-profiles:balanced'}),
                   {type: 'broker', mode: 'power-profiles', value: 'balanced'});
  assert.deepEqual(listing.requestFor({kind: 'action', id: 'system.reboot', action: 'omarchy-system reboot'}),
                   {type: 'broker', mode: 'action', value: 'system.reboot'});
  assert.deepEqual(listing.requestFor({kind: 'menu', id: 'learn'}, 'learn'), {type: 'enter', menu: 'learn'});
  assert.deepEqual(listing.requestFor({kind: 'link', id: 'go', target: 'hop'}, 'learn'), {type: 'enter', menu: 'learn'});
  const kinds = new Set(snapshot.scenarios.flatMap(s => s.results.map(r => r.request && [r.request.type, r.request.mode || ''].join(':'))));
  for (const kind of ['enter:', 'copy:', 'broker:action', 'broker:app', 'broker:url', 'broker:fonts', 'vm-open:']) assert.ok(kinds.has(kind), kind);
});

// Moved from tests/UiChecks.qmlpart: what the Listing holds for a menu and search.
test('search lists apps before Menu rows that match as well', () => {
  const state = recordedState();
  state.items = Object.assign({}, state.items, {about: Object.assign({}, state.items.about, {description: 'Chromium details'})});
  const results = list(state, 'root', 'chromium');
  assert.equal(results[0].kind, 'app');
  assert.deepEqual(results[0].request, {type: 'broker', mode: 'app', value: 'chromium'});
  assert.ok(results.some(r => r.id === 'about' && r.kind === 'action'));
  const upper = list(state, 'root', 'CHROMIUM').find(r => r.appId === 'chromium');
  assert.ok(upper.comment.indexOf('Apps') === 0, 'app search breadcrumb: ' + upper.comment);
});

test('search covers the active menu and those beneath it only, with a breadcrumb comment', () => {
  const state = recordedState();
  const screenshot = list(state, 'root', 'screenshot').find(r => r.id === 'trigger.capture.screenshot');
  assert.equal(screenshot.comment, 'Trigger › Capture · ' + describe(state.items['trigger.capture.screenshot']));
  assert.deepEqual(screenshot.request, {type: 'broker', mode: 'action', value: 'trigger.capture.screenshot'});
  assert.deepEqual(ids(state, 'learn', 'screenshot'), []);
  assert.ok(ids(state, 'trigger', 'screenshot').includes('trigger.capture.screenshot'));
  assert.deepEqual(list(state, 'root', 'capture').find(r => r.id === 'trigger.capture').request, {type: 'enter', menu: 'trigger.capture'});
});

test('a Menu row whose when condition is false or unanswered is not listed', () => {
  const state = recordedState();
  const listed = when => ids(withAnswers(state, 'when', when), 'root', 'fingerprint').includes('setup.security.fingerprint');
  assert.equal(listed({'setup.security.fingerprint': true}), true);
  assert.equal(listed({'setup.security.fingerprint': false}), false);
  assert.equal(listed({}), false);
});

test('virtual machines are listed by search at Home and in Apps only, with a verb for their state', () => {
  const state = recordedState();
  const [guest] = list(state, 'root', 'test guest');
  assert.equal(guest.kind, 'vm');
  assert.equal(guest.comment, 'Virtual machine · Stopped · Start and open console');
  assert.deepEqual(guest.request, {type: 'vm-open', uri: 'qemu:///system', uuid: GUEST});
  assert.equal(list(state, 'root', 'vm test')[0].kind, 'vm');
  assert.equal(list(state, 'apps', 'test guest')[0].kind, 'vm');
  assert.ok(!list(state, 'learn', 'test guest').some(r => r.kind === 'vm'));
  assert.ok(!list(state, 'root', '').some(r => r.kind === 'vm'));
  const verb = machineState => list(Object.assign({}, state, {machines: [Object.assign({}, state.machines[0], {state: machineState})]}), 'root', 'guest')[0].comment;
  assert.equal(verb('Paused'), 'Virtual machine · Paused · Resume and open console');
  assert.equal(verb('Running'), 'Virtual machine · Running · Open console');
});

test('a web address is listed first and only for http(s) addresses', () => {
  const state = recordedState();
  const [url] = list(state, 'root', 'https://example.com/path?a=1&b=2#part');
  assert.equal(url.kind, 'url');
  assert.deepEqual(url.request, {type: 'broker', mode: 'url', value: 'https://example.com/path?a=1&b=2#part'});
  assert.equal(list(state, 'root', 'www.example.com')[0].url, 'https://www.example.com');
  assert.ok(!list(state, 'root', 'file:///etc/passwd').some(r => r.kind === 'url'));
});

test('a calculation is listed first; a failed one asks for nothing', () => {
  const state = recordedState();
  const [sum] = list(state, 'root', '(12 + 8) / 5');
  assert.deepEqual([sum.kind, sum.name, sum.request], ['calculator', '4', {type: 'copy', value: '4'}]);
  const [error] = list(state, 'root', '1 / 0');
  assert.equal(error.kind, 'calculator-error');
  assert.equal(error.request, null);
  assert.ok(!list(state, 'root', 'chromium').some(r => r.kind === 'calculator' || r.kind === 'calculator-error'));
});

test('a Disabled row stays listed and ticked with no Request; a false answer makes it selectable', () => {
  const state = recordedState();
  assert.equal(state.items['install.browser.chrome'].policyBlocked, false);
  const chrome = disabled => list(withAnswers(state, 'disabled', disabled), 'root', 'chrome').find(r => r.id === 'install.browser.chrome');
  for (const answers of [{'install.browser.chrome': true}, {}]) {
    const row = chrome(answers);
    assert.deepEqual([row.disabled, row.name.slice(-2), row.request], [true, ' ✓', null], JSON.stringify(answers));
  }
  const enabled = chrome({'install.browser.chrome': false});
  assert.equal(enabled.disabled, false);
  assert.deepEqual(enabled.request, {type: 'broker', mode: 'action', value: 'install.browser.chrome'});
});

test('every Menu row has its own description, shown as the comment and searched', () => {
  const state = recordedState();
  let covered = 0;
  for (const id of state.itemOrder) {
    const row = state.items[id];
    if (id === 'root' || row.kind === 'app') continue;
    const description = describe(row);
    assert.ok(description && description !== 'Run ' + row.label && description !== 'Browse ' + row.label + ' options', 'Missing description: ' + id);
    covered++;
  }
  assert.ok(covered > 200, String(covered));
  assert.equal(describe({id: 'style.theme', description: 'My own description'}), 'My own description');
  assert.equal(describe({id: 'apps.example', kind: 'app', description: 'Original app description'}), 'Original app description');
  assert.ok(ids(state, 'root', 'community help').includes('learn'));
  assert.equal(list(state, 'root', '').find(r => r.id === 'appearance').comment, describe(state.items.appearance));
});
