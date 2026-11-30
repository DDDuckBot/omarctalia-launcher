#!/usr/bin/python3
"""Each Command policy entry must run what its reviewed menu text says.

Every entry stores the shared menu text it must match (actionText, whenText,
checkedText, disabledText) beside the typed form the broker runs (argv, when,
checked, disabled). tools/policy_rules.py holds the reviewed translation; it
runs here offline, on the reviewed policy only, never on shared menu input.
"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import policy_rules as rules

POLICY = json.loads((ROOT / 'CommandPolicy.json').read_text())
FIELDS = [('argv', 'actionText', rules.command)] + [(field, key, rules.condition) for field, key in rules.CONDITION_FIELDS]

# Entries whose typed form deliberately differs from these rules, with the reason.
EXCEPTIONS = {}

mismatches = []
for row_id, entry in POLICY.items():
    for field, key, translate in FIELDS:
        text = entry.get(key, '')
        expected = translate(text) if text else None
        if entry.get(field) != expected and (row_id, field) not in EXCEPTIONS:
            mismatches.append(f'{row_id}.{field}: policy has {entry.get(field)!r}, its text gives {expected!r}')
stale = [key for key in EXCEPTIONS if key[0] not in POLICY]
assert not mismatches, 'Command policy entries disagree with their text:\n' + '\n'.join(mismatches)
assert not stale, 'Exceptions name missing policy entries: ' + repr(stale)


def check_commands(spec):
    if not spec: return
    if spec.get('argv'): yield tuple(spec['argv'])
    for child in spec.get('children', []) + ([spec['child']] if 'child' in spec else []): yield from check_commands(child)


# The tools' condition table must match the launcher's (PolicyCheck.js).
script = "const c=require(process.argv[1]); console.log(JSON.stringify(c.CONDITIONS.map(x=>[x.field,x.key])))"
launcher = json.loads(subprocess.run(['node', '-e', script, str(ROOT / 'PolicyCheck.js')], capture_output=True, text=True, check=True).stdout)
assert [list(pair) for pair in rules.CONDITION_FIELDS] == launcher, (rules.CONDITION_FIELDS, launcher)

used = {argv for entry in POLICY.values() for field in ('when', 'checked', 'disabled') for argv in check_commands(entry.get(field))}
reviewed = {('/usr/bin/' + name,) + args for name, (_, calls) in rules.REVIEWED_CHECKS.items() for args in calls}
assert used <= reviewed, 'Unreviewed check commands: ' + repr(sorted(used - reviewed))
assert reviewed <= used, 'Reviewed check commands no entry uses: ' + repr(sorted(reviewed - used))
assert all(reason for reason, _ in rules.REVIEWED_CHECKS.values())

# The rules must still refuse shell programs, option-like names and unreviewed commands.
assert rules.command('a && b') is None and rules.command('x=$(y)') is None and rules.command('pkill a || b') is None
# bash's $'...' is decoded, only as a last word after plain words, and only with the escapes the menu uses.
assert rules.command("omarchy-bar set omarchy.clock verticalFormat $'HH\\nmm'") == [
    '/usr/bin/omarchy-bar', 'set', 'omarchy.clock', 'verticalFormat', 'HH\nmm']
for text in ["omarchy-bar set $'a' b", "omarchy-bar \"x\" $'a'", "omarchy-bar set x $'a\\tb'", "omarchy-bar set x $'a\\x41'",
             "omarchy-bar set x $'a'; rm y", "omarchy-bar set x $'a", "omarchy-bar set x a$'b'",
             "omarchy-bar set x # $'a'", 'omarchy-bar set x # y', 'omarchy-bar set\nrm x', 'a | b', 'a > b', 'a < b', 'a & b',
             # bash expands these outside quotes, or reads them literally where the broker would expand them.
             "omarchy-bar set ~ $'a'", 'a ~', 'a x~/y', 'a *', 'a x?', 'a [x]', 'a {x,y}', 'a $X', 'a "$HOME"', 'a "$HOME/$X"',
             'a x\\y', 'a "~/x"', "a '$HOME/x'", "a b $'~/x'", 'a $HOME/x', "  $'a'", 'a "b',
             'a x\xa0b', 'a x\x0bb', 'a x\x0cb', 'a x\rb', 'a x b', 'a x\x01b', "a 'b", "omarchy-launch-floating-terminal-with-presentation 'omarchy-x ~/y'"]:
    assert rules.command(text) is None, text
assert rules._ansi_c('a\\') is None
# A leading $HOME/ or ~/ is kept for the broker to expand, in the forms bash expands too.
for text, last in [('a "$HOME/x y"', '$HOME/x y'), ('a\t~/x', '~/x'), ('a ~/x', '~/x'), ('a "$HOME/"b', '$HOME/b')]:
    assert rules.command(text) == ['/usr/bin/a', last], text
assert rules.condition("[[ $(omarchy-bar get omarchy.clock verticalFormat) == $'a\\' || b' ]]") == {
    'type': 'output-equals', 'argv': ['/usr/bin/omarchy-bar', 'get', 'omarchy.clock', 'verticalFormat'], 'value': "a' || b"}
assert rules.condition("[[ $(omarchy-bar get omarchy.clock verticalFormat) == $'a\\tb' ]]") == rules.UNSUPPORTED
# The decoder must agree with bash itself.
for body in ["HH\\n—\\nmm", "dd\\nMMM\\n\\'W\\'ww\\n\\'\\'yy", 'a\\"b\\\\c']:
    assert rules._ansi_c(body) == subprocess.run(['bash', '-c', f"printf %s $'{body}'"], capture_output=True, text=True, check=True).stdout, body
try: rules.command('../evil arg')
except ValueError: pass
else: raise AssertionError('Path-like command accepted')
U = rules.UNSUPPORTED
for text in ['[[ -f a ]] && [[ -f b ]] && compgen -G "a*"', 'rm -rf ~', 'omarchy-bar set omarchy.clock format x',
             '[[ $(omarchy-network-status) == wifi* ]]', '[[ -f $(echo x) ]]',
             # Only (( $(REVIEWED | wc -l) > N )) is read; any other arithmetic, pipe or count is refused.
             '(( $(omarchy-kernel list | wc -l) >= 1 ))', '(( $(omarchy-kernel list | wc -l) > 01 ))', '(( $(omarchy-kernel list | wc -l) > -1 ))',
             '(( $(omarchy-kernel list | wc -l) > $X ))', '(( $(omarchy-kernel list | grep x | wc -l) > 1 ))', '(( $(omarchy-kernel get | wc -l) > 1 ))',
             '(( $(omarchy-kernel list | wc -c) > 1 ))', '(( $(omarchy-kernel list|wc -l) > 1 ))', '(( $(rm x | wc -l) > 0 ))', '(( 2 > 1 ))',
             '[[ $(omarchy-dns | tee /tmp/x) == x ]]', 'omarchy-hw-x86; rm x', '[[ -f "$HOME/a $(id)" ]]', "[[ -f '$HOME/a' ]]",
             '[[ $(omarchy-dns) == @(Google|DHCP) ]]', '[[ $(omarchy-dns) == a(b) ]]', '[[ $(omarchy-dns) == !(x) ]]']:
    assert rules.condition(text) == U, text
kernel_count = {'type': 'line-count-above', 'argv': ['/usr/bin/omarchy-kernel', 'list'], 'value': 1}
assert rules.condition('(( $(omarchy-kernel list | wc -l) > 1 ))') == kernel_count
assert rules.condition('! (( $(omarchy-kernel list | wc -l) > 1 ))') == {'type': 'not', 'child': kernel_count}
path = lambda test, value: {'type': 'path', 'test': test, 'value': value, 'negate': False}
# Inside [[ ]], && binds tighter than ||: this is a || (b && c), as in bash.
assert rules.condition('[[ -d a || -d b && -f c ]]') == {'type': 'any', 'children': [
    path('d', 'a'), {'type': 'all', 'children': [path('d', 'b'), path('f', 'c')]}]}
assert rules.condition('[[ -d a && -d b || -f c ]]') == {'type': 'any', 'children': [
    {'type': 'all', 'children': [path('d', 'a'), path('d', 'b')]}, path('f', 'c')]}
# A quoted ~ is literal in bash, so it cannot name the home directory.
assert rules.condition('[[ -f "~/x" ]]') == U and rules.condition("[[ -f '~/x' ]]") == U
assert rules.condition('[[ -f ~/x ]]') == path('f', '~/x') and rules.condition('[[ -f "$HOME/x" ]]') == path('f', '$HOME/x')
assert rules.condition('[[ -f a ]] && [[ -f b ]]') == {'type': 'all', 'children': [
    {'type': 'path', 'test': 'f', 'value': 'a', 'negate': False}, {'type': 'path', 'test': 'f', 'value': 'b', 'negate': False}]}
assert rules.condition('omarchy-hw-x86 || omarchy-hw-laptop && ! omarchy-sleep-disabled') == {'type': 'all', 'children': [
    {'type': 'any', 'children': [{'type': 'exit', 'argv': ['/usr/bin/omarchy-hw-x86']}, {'type': 'exit', 'argv': ['/usr/bin/omarchy-hw-laptop']}]},
    {'type': 'not', 'child': {'type': 'exit', 'argv': ['/usr/bin/omarchy-sleep-disabled']}}]}
assert rules.condition('[[ $(omarchy-channel-current) != *\'edge\'* ]]') == {
    'type': 'not', 'child': {'type': 'output-contains', 'argv': ['/usr/bin/omarchy-channel-current'], 'value': 'edge'}}
# A double quote is literal inside single quotes; the closing quote itself never is.
assert rules.condition('[[ $(omarchy-toggle-nightlight --status) == *\'"enabled":true\'* ]]') == {
    'type': 'output-contains', 'argv': ['/usr/bin/omarchy-toggle-nightlight', '--status'], 'value': '"enabled":true'}
assert rules.condition('[[ $(omarchy-channel-current) == *"a"b"* ]]') == U
print(f'PASS: {len(POLICY)} command policy entries run what their reviewed text says; {len(reviewed)} reviewed check commands, all used')
