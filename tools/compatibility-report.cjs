#!/usr/bin/env node
// Compatibility report: lists every Blocked row of an Omarchy menu with its
// Block reason and the values that differ from the Command policy, for a person
// to review before a policy update. It reads files only and runs nothing.
//
//   node tools/compatibility-report.cjs [menu.jsonc] [custom-menu.jsonc]
//
// The menu defaults to the installed Omarchy menu. Blocked rows are a finding,
// not a failure, so the exit status is 0 whenever a report is printed.
const fs = require('node:fs');
const path = require('node:path');
const m = require('../MenuModel.js');
const check = require('../PolicyCheck.js');

const ROOT = path.resolve(__dirname, '..');
const menuPath = process.argv[2] || '/usr/share/omarchy/default/omarchy/omarchy-menu.jsonc';
const customPath = process.argv[3] || '';
// A heading for every Block reason; tests/policy.test.cjs checks none is missing.
const TITLES = {
  'not-in-policy': 'No command policy entry',
  'action-changed': 'Command changed',
  'action-unsupported': 'Command needs a shell (unsupported by design)',
  'when-changed': 'Condition (`when`) changed',
  'checked-changed': 'Checkmark condition (`checked`) changed',
  'disabled-changed': 'Disabled condition (`disabled`) changed',
  'provider-changed': 'Provider changed',
  'presentation-changed': 'Destructive action presentation changed'
};

function read(file) {
  try { return m.parseMenuJsonc(fs.readFileSync(file, 'utf8')); }
  catch (error) { console.error(`Could not read ${file}: ${error.message}`); process.exit(1); }
}
const code = value => value ? '`' + String(value).replace(/`/g, "'").replace(/\n/g, '\\n') + '`' : '(none)';

function main() {
  const policy = check.parsePolicy(fs.readFileSync(path.join(ROOT, 'CommandPolicy.json'), 'utf8'));
  if (!policy) { console.error('CommandPolicy.json could not be parsed'); process.exit(1); }
  const stock = read(menuPath);
  const merged = m.mergeMenuSources(stock, customPath ? read(customPath) : [], check.effectiveRow);
  // Destructive actions are compared with the stock menu alone, as the launcher does.
  const result = check.checkMenu(merged.items, merged.itemOrder, policy, m.mergeMenuSources(stock, [], check.effectiveRow).items);

  const groups = Object.fromEntries(check.BLOCK_REASONS.map(reason => [reason, []]));
  let withFields = 0;
  for (const id of result.itemOrder) {
    const row = merged.items[id];
    if (check.hasExecutableFields(row)) withFields++;
    const reason = result.items[id].blockReason;
    if (reason) groups[reason].push(id);
  }

  const out = [
    '# Compatibility report', '',
    `Menu: \`${menuPath}\`` + (customPath ? ` with custom menu \`${customPath}\`` : ''), '',
    `Rows with commands, conditions or providers: ${withFields}. Trusted: ${withFields - result.blockedCount}. Blocked: ${result.blockedCount}.`, '',
    'This compares text only. Read the scripts a command runs before approving it.', '',
    '| Block reason | Rows |', '|---|---|',
    ...check.BLOCK_REASONS.map(reason => `| ${reason} | ${groups[reason].length} |`)
  ];
  for (const reason of check.BLOCK_REASONS) {
    if (!groups[reason].length) continue;
    out.push('', `## ${TITLES[reason]} (\`${reason}\`, ${groups[reason].length})`, '');
    for (const id of groups[reason]) {
      const row = merged.items[id], entry = check.ownValue(policy, id);
      out.push(`- **${id}** (${row.label})`);
      for (const [field, key] of check.POLICY_FIELDS) {
        const now = row[field] || '', before = entry ? entry[key] || '' : '';
        if (entry && now !== before) out.push(`  - ${field}: ${code(before)} → ${code(now)}`);
        else if (now) out.push(`  - ${field}: ${code(now)}`);
      }
    }
  }
  const stale = Object.keys(policy).filter(id => !merged.items[id]);
  out.push('', `## Command policy entries with no row in this menu (${stale.length})`, '', ...stale.map(id => `- \`${id}\``));
  console.log(out.join('\n'));
}

if (require.main === module) main();
module.exports = {TITLES};
