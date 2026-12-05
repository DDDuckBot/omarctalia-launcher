#!/usr/bin/python3
"""Draft Command policy updates from an Omarchy menu, for a person to review.

    python3 tools/propose_policy.py [menu.jsonc] [--write]

Rows whose command is already approved but whose conditions changed get the
menu's new condition text, translated by tools/policy_rules.py. A row is only
updated when its `when` and `disabled` conditions can be expressed: otherwise it
stays blocked. (A `checked` condition that cannot be expressed only loses its
checkmark.) Every existing entry is also re-translated from its reviewed text,
so the policy always matches the rules. New commands are never approved here.

Without --write, it prints what would change. This is an offline tool; the
launcher never generates its policy from shared menu input.
"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import policy_rules as rules

# Block reasons for rows whose only change is a condition (PolicyCheck.js names them `<field>-changed`).
UPDATABLE = {field + '-changed' for field, _ in rules.CONDITION_FIELDS}
DUMP = '''
const fs = require("fs"), path = require("path");
const root = process.argv[1], m = require(path.join(root, "MenuModel.js")), check = require(path.join(root, "PolicyCheck.js"));
const policy = check.parsePolicy(fs.readFileSync(path.join(root, "CommandPolicy.json"), "utf8"));
const merged = m.mergeMenuSources(m.parseMenuJsonc(fs.readFileSync(process.argv[2], "utf8")), [], check.effectiveRow);
const result = check.checkMenu(merged.items, merged.itemOrder, policy, merged.items);
console.log(JSON.stringify(result.itemOrder.map(id => result.items[id])));
'''


def menu_rows(menu):
    output = subprocess.run(['node', '-e', DUMP, str(ROOT), str(menu)], capture_output=True, text=True, check=True).stdout
    return json.loads(output)


def translated(entry):
    """The entry with every typed field derived again from its reviewed text."""
    entry = dict(entry)
    entry['argv'] = rules.command(entry['actionText']) if entry['actionText'] else None
    for field, key in rules.CONDITION_FIELDS:
        if entry.get(key): entry[field] = rules.condition(entry[key])
        elif key in entry: entry[field] = None
    return entry


def propose(policy, rows):
    updated, skipped = {}, []
    for row in rows:
        entry = policy.get(row['id'])
        if row.get('blockReason') not in UPDATABLE and row.get('blockReason') != 'not-in-policy': continue
        if row['id'] in rules.HELD_ROWS:
            skipped.append((row['id'], ['held'], [rules.HELD_ROWS[row['id']]]))
            continue
        if row.get('blockReason') not in UPDATABLE or not entry: continue
        draft = dict(entry)
        for field, key in rules.CONDITION_FIELDS:
            text = row.get(field) or ''
            if text or key in draft: draft[key] = text
        draft = translated(draft)
        hidden = [field for field in ('when', 'disabled') if draft.get(field) == rules.UNSUPPORTED]
        if hidden: skipped.append((row['id'], hidden, [row.get(field) for field in hidden]))
        else: updated[row['id']] = draft
    return updated, skipped


def draft_policy(policy, rows):
    """The proposed policy and a summary of what changed. Held rows never keep or gain an entry."""
    retranslated = {row_id: translated(entry) for row_id, entry in policy.items() if row_id not in rules.HELD_ROWS}
    withheld = [row_id for row_id in policy if row_id in rules.HELD_ROWS]
    changed = [row_id for row_id in retranslated if retranslated[row_id] != policy[row_id]]
    updated, skipped = propose(retranslated, rows)
    proposal = dict(retranslated); proposal.update(updated)
    return proposal, {'changed': changed, 'updated': updated, 'skipped': skipped, 'withheld': withheld}


def main():
    args = [arg for arg in sys.argv[1:] if arg != '--write']
    menu = Path(args[0] if args else '/usr/share/omarchy/default/omarchy/omarchy-menu.jsonc')
    path = ROOT / 'CommandPolicy.json'
    policy = json.loads(path.read_text())
    proposal, summary = draft_policy(policy, menu_rows(menu))
    changed, updated, skipped = summary['changed'], summary['updated'], summary['skipped']
    if summary['withheld']:
        print(f'Held entries dropped (see HELD_ROWS in tools/policy_rules.py): {len(summary["withheld"])}')
        for row_id in summary['withheld']: print(f'  {row_id}')
    print(f'Entries re-translated by the current rules: {len(changed)}')
    for row_id in changed: print(f'  {row_id}')
    print(f'Rows with an approved command and changed conditions, now expressible: {len(updated)}')
    for row_id in updated: print(f'  {row_id}')
    print(f'Rows left blocked (held after review, or a when or disabled condition cannot be expressed): {len(skipped)}')
    for row_id, fields, texts in skipped: print(f'  {row_id}: ' + '; '.join(f'{f} {t!r}' for f, t in zip(fields, texts)))
    if '--write' in sys.argv:
        path.write_text(json.dumps(proposal, indent=2) + '\n')
        print(f'Wrote {path}. Update the trusted-row list and review the diff before committing.')


if __name__ == '__main__':
    main()
