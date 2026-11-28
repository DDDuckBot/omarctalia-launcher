#!/usr/bin/python3
"""Each command policy entry must run what its reviewed menu text says.

Every entry stores the shared menu text it must match (actionText, whenText,
checkedText) beside the typed form the broker runs (argv, when, checked).
These are the rules that first translated the Omarchy 4.0.3 menu; they run
here offline, on the reviewed policy only, never on shared menu input.
"""
import json
from pathlib import Path
import re
import shlex

ROOT = Path(__file__).resolve().parents[1]
POLICY = json.loads((ROOT / 'CommandPolicy.json').read_text())

# Entries whose typed form deliberately differs from these rules, with the reason.
EXCEPTIONS = {}

EXIT_CHECKS = [
    'omarchy-hibernation-available', 'omarchy-hw-fingerprint', 'omarchy-hw-hybrid-gpu', 'omarchy-hw-laptop',
    'omarchy-hw-touchpad', 'omarchy-hw-touchscreen', 'omarchy-hw-webcam', 'omarchy-theme-extras',
    'omarchy-sudo-docker --configured', 'omarchy-toggle-enabled suspend-off', 'flatpak info com.nvidia.geforcenow',
    'systemctl is-enabled --quiet sshd', "pgrep -f '^gpu-screen-recorder'",
]


def executable(name):
    if not re.fullmatch(r'[a-zA-Z0-9_-]+', name): raise ValueError('Not a plain command name: ' + name)
    return '/usr/bin/' + name


def command(text):
    # Only literal argument lists; compound shell programs stay unsupported.
    if any(token in text for token in [';', '$(', '`', '&&', '||']): return None
    argv = shlex.split(text)
    if not argv: return None
    argv[0] = executable(argv[0])
    if argv[0].endswith('/omarchy-launch-floating-terminal-with-presentation'):
        nested = command(argv[1])
        if not nested: return None
        argv[1] = shlex.join(nested)
    if argv[0].endswith('/uwsm-app') and len(argv) > 2: argv[2] = executable(argv[2])
    if argv[0].endswith('/xdg-terminal-exec'): argv[-1] = executable(argv[-1])
    return argv


def guard(text):
    negate = text.startswith('! ')
    value = text[2:] if negate else text
    spec = None
    match = re.fullmatch(r'omarchy-(pkg|cmd)-present ([\w.+-]+)', value)
    if match: spec = {'type': match[1], 'value': match[2]}
    match = re.fullmatch(r'\[\[ (! )?-(d|f|x) ["\']?(.+?)["\']? \]\]', value)
    # Stricter than the original rules, which read `[[ -f a ]] && [[ -f b ]]`
    # as one test of the path `a ]] && [[ -f b`. No reviewed entry relied on that.
    if match and not any(token in match[3] for token in ('[[', ']]', '&&', '||')):
        spec = {'type': 'path', 'test': match[2], 'value': match[3], 'negate': bool(match[1])}
    match = re.fullmatch(r'\[\[ "\$\((omarchy-[\w-]+|dell-xps-touchpad-haptics get)\)" == "([\w _-]+)" \]\]', value)
    if match: spec = {'type': 'equals', 'argv': command(match[1]), 'value': match[2]}
    if value in EXIT_CHECKS: spec = {'type': 'exit', 'argv': command(value)}
    if not spec: spec = {'type': 'unsupported'}
    if negate: spec = {'type': 'not', 'child': spec} if spec['type'] != 'unsupported' else spec
    return spec


mismatches = []
for row_id, entry in POLICY.items():
    expected = {
        'argv': command(entry['actionText']) if entry['actionText'] else None,
        'when': guard(entry['whenText']) if entry['whenText'] else None,
        'checked': guard(entry['checkedText']) if entry['checkedText'] else None,
    }
    for field, value in expected.items():
        if entry[field] != value and (row_id, field) not in EXCEPTIONS:
            mismatches.append(f'{row_id}.{field}: policy has {entry[field]!r}, its text gives {value!r}')
stale = [key for key in EXCEPTIONS if key[0] not in POLICY]
assert not mismatches, 'Command policy entries disagree with their text:\n' + '\n'.join(mismatches)
assert not stale, 'Exceptions name missing policy entries: ' + repr(stale)
# The rules themselves must still refuse shell programs and option-like names.
assert command('a && b') is None and command('x=$(y)') is None and command('pkill a || b') is None
try: command('../evil arg')
except ValueError: pass
else: raise AssertionError('Path-like command accepted')
assert guard('[[ -f a ]] && [[ -f b ]]') == {'type': 'unsupported'}
print(f'PASS: {len(POLICY)} command policy entries run what their reviewed text says')
