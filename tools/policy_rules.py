"""Reviewed rules that translate Omarchy menu text into Command policy entries.

These rules run offline only: tests/policy_test.py checks every policy entry
against them, and tools/propose_policy.py uses them to draft entries for a
person to review. The launcher never runs them on shared menu input.

Actions become fixed argument lists. Conditions (`when`, `checked`,
`disabled`) become typed checks the broker evaluates:

  pkg / cmd          omarchy-pkg-present NAME, omarchy-cmd-present NAME
  path               [[ -d|-f|-x PATH ]], optionally negated inside the test
  exit               a reviewed Check command succeeds
  equals             [[ "$(COMMAND)" == "VALUE" ]] in the original 1.1 form:
                     the command must succeed and its trimmed output match
  output-equals      [[ $(COMMAND) == VALUE ]]    } as in bash: only trailing
  output-differs     [[ $(COMMAND) != VALUE ]]    } newlines are dropped, and
  output-contains    [[ $(COMMAND) == *'TEXT'* ]] } the exit status is ignored
  line-count-above   (( $(COMMAND | wc -l) > N )): more than N newlines in the
                     output, as wc -l counts; the exit status is ignored
  not / all / any    !, && and ||. Between commands bash gives && and ||
                     equal precedence, grouped from the left; inside [[ ]]
                     && binds tighter than ||, as in bash
  unsupported        anything else, including pipes, arithmetic, filename
                     patterns and commands not on the reviewed list
"""
import re
import shlex

UNSUPPORTED = {'type': 'unsupported'}
# Each condition's typed field and the policy key holding its reviewed text.
CONDITION_FIELDS = [('when', 'whenText'), ('checked', 'checkedText'), ('disabled', 'disabledText')]


def _system_path(name):
    """/usr/bin/NAME for a plain command name, or None."""
    return '/usr/bin/' + name if re.fullmatch(r'[a-zA-Z0-9_-]+', name) else None


def executable(name):
    path = _system_path(name)
    if not path: raise ValueError('Not a plain command name: ' + name)
    return path


# bash's $'...' quoting, with only the escapes Omarchy's menu uses.
_ANSI_C = r"\$'((?:[^'\\]|\\.)*)'"
_ANSI_C_WORD = re.compile(_ANSI_C)
_ANSI_C_ESCAPES = {'n': '\n', "'": "'", '"': '"', '\\': '\\'}


def _ansi_c(body):
    """The text of $'BODY', or None if it uses another escape."""
    # shortcut: other escapes (\t, \x41, \u, \e, octal, \c) are refused; decode them if a reviewed row needs one.
    parts = re.split(r'(\\.?)', body)
    if any(part.startswith('\\') and part[1:] not in _ANSI_C_ESCAPES for part in parts): return None
    return ''.join(_ANSI_C_ESCAPES[part[1:]] if part.startswith('\\') else part for part in parts)


_HOME_PREFIXES = ('$HOME/', '~/')


def _action_words(text):
    """An action's words, or None where bash and the broker would read one differently."""
    # bash splits words only at spaces and tabs, where Python's \s and shlex also split at other whitespace.
    if re.search(r'[^\S \t]|[\x00-\x08\x0e-\x1f\x7f]', text): return None
    word_pattern = r"""(?:"[^"]*"|'[^']*'|[^ \t"'])+"""
    # Anything the pattern cannot read as a word, such as an unbalanced quote, is refused.
    if re.sub(word_pattern, '', text).strip(' \t'): return None
    words = []
    for raw in re.findall(word_pattern, text):
        # The broker expands a leading $HOME/ or ~/ in every argument, as bash does for these two forms.
        # (Unquoted $HOME/ is refused: bash would also split and glob the value.)
        prefix = next((p for p in ('"$HOME/', '~/') if raw.startswith(p)), '')
        word = _words(('"' if prefix.startswith('"') else '') + raw[len(prefix):])
        if word is None or len(word) != 1: return None
        if not prefix and word[0].startswith(_HOME_PREFIXES): return None
        words.append(prefix.lstrip('"') + word[0])
    return words or None


def command(text):
    """A menu action as a fixed argument list, or None if it needs a shell."""
    # Only literal argument lists; compound shell programs stay unsupported.
    # shlex misreads bash's $'...' quoting, so it is decoded here, and only as a last word after plain words.
    ansi_word = re.fullmatch(r"([^'\"$`\\]*\s)" + _ANSI_C, text)
    head = ansi_word[1] if ansi_word else text
    # shlex reads #, |, &, <, > and newlines as plain text, where bash would not.
    if any(token in head for token in [';', '$(', '`', '&', '|', "$'", '#', '<', '>', '\n']): return None
    argv = _action_words(head)
    # An action that is only a $'...' word has no plain program name, so it is refused here too.
    if argv is None: return None
    if ansi_word:
        last = _ansi_c(ansi_word[2])
        # bash keeps $HOME/ or ~/ inside $'...' literal, where the broker would expand it.
        if last is None or last.startswith(_HOME_PREFIXES): return None
        argv.append(last)
    argv[0] = executable(argv[0])
    if argv[0].endswith('/omarchy-launch-floating-terminal-with-presentation'):
        nested = command(argv[1])
        # shortcut: shlex.join would single-quote a $HOME/ or ~/ word, so bash in the terminal would not expand it;
        # join with "$HOME"/... quoting if a reviewed row needs one.
        if not nested or any(word.startswith(_HOME_PREFIXES) for word in nested): return None
        argv[1] = shlex.join(nested)
    if argv[0].endswith('/uwsm-app') and len(argv) > 2: argv[2] = executable(argv[2])
    if argv[0].endswith('/xdg-terminal-exec'): argv[-1] = executable(argv[-1])
    return argv


# Commands a condition may run, each reviewed as only reading state (one
# documented exception, omarchy-capture-screenrecording --status). Listed by
# exact arguments, because one program can both read and change state (for
# example `omarchy-bar get` and `omarchy-bar set`):
#   program: (why these calls only read state, {argument tuples})
# Reviewed against Omarchy 4.5.0-3 (see VALIDATION.md for the 1.6.0, 1.7.0, 1.8.0, 1.9.0, 1.10.0, 1.11.0 and 1.13.0 reviews).
_NO_ARGS = {()}
REVIEWED_CHECKS = {
    # System tools.
    'findmnt': ('lists mounts', {('-no', 'FSTYPE', '/')}),
    'flatpak': ('`info` prints an installed app', {('info', 'com.nvidia.geforcenow')}),
    'getconf': ('prints a system setting', {('PAGESIZE',)}),
    'grep': ('`-q` reads the supergfxd configuration', {('-q', '"mode": "Hybrid"', '/etc/supergfxd.conf')}),
    'systemctl': ('`is-enabled` reports unit state, for the system or (`--user`) the user manager', {
        ('is-enabled', '--quiet', 'sshd'), ('--user', '-q', 'is-enabled', 'gcr-ssh-agent.socket')}),
    # Omarchy state queries. Each reads files, sysfs, hyprctl, nmcli, busctl or pacman, or asks the
    # running shell over IPC, and prints or exits; the screen-recording status check is the
    # exception described in its reason.
    'dell-xps-touchpad-haptics': ('`get` prints the haptics level (reviewed in 1.1; not installed here)', {('get',)}),
    'omarchy-bar': ('`get`, and `background` or `position` with no value, print a setting from shell.json with jq', {
        ('get', 'omarchy.power', 'showPercentage'), ('get', 'omarchy.clock', 'format'), ('get', 'omarchy.clock', 'verticalFormat'),
        ('background',), ('position',)}),
    'omarchy-capture-screenrecording': ('`--status` reports whether a recording runs. Reviewed exception: it creates its runtime directory and lock file, '
                                        'and cleans up the audio modules of a recording that died (see SECURITY.md)', {('--status',)}),
    'omarchy-channel-current': ('prints the update channel from pacman and the mirror list', _NO_ARGS),
    'omarchy-default-agent': ('with no arguments prints the saved agent', _NO_ARGS),
    'omarchy-default-browser': ('with no arguments prints the default browser', _NO_ARGS),
    'omarchy-default-dictation': ('with no arguments prints the saved backend, or fails when none is set', _NO_ARGS),
    'omarchy-default-editor': ('with no arguments prints the saved editor', _NO_ARGS),
    'omarchy-default-terminal': ('with no arguments prints the default terminal', _NO_ARGS),
    'omarchy-dns': ('with no arguments prints the current DNS provider; setting one needs an argument and root', _NO_ARGS),
    'omarchy-dock': ('`autohide` or `position` with no value prints the setting from shell.json with jq', {('autohide',), ('position',)}),
    'omarchy-hibernation-available': ('checks swap and /sys/power', _NO_ARGS),
    'omarchy-hw-aarch64-apple': ('checks the hardware platform', _NO_ARGS),
    'omarchy-hw-dell-xps-haptic-touchpad': ('checks DMI and an i2c device', _NO_ARGS),
    'omarchy-hw-fingerprint': ('checks USB devices', _NO_ARGS),
    'omarchy-hw-hybrid-gpu': ('checks PCI devices or `supergfxctl -s`', _NO_ARGS),
    'omarchy-hw-laptop': ('checks the lid switch and chassis type', _NO_ARGS),
    'omarchy-hw-touchpad': ('checks hyprctl devices and udev', _NO_ARGS),
    'omarchy-hw-touchscreen': ('checks hyprctl devices', _NO_ARGS),
    'omarchy-hw-webcam': ('checks video4linux devices', _NO_ARGS),
    'omarchy-hw-x86': ('checks `uname -m`', _NO_ARGS),
    'omarchy-hyprland-corners': ('with no arguments checks for the corner toggle files and prints the mode', _NO_ARGS),
    'omarchy-hyprland-toggle-enabled': ('checks for a Hyprland toggle file', {
        ('window-no-gaps',), ('single-window-aspect-ratio',), ('internal-monitor-disable',), ('internal-monitor-mirror',),
        ('no-animations',)}),
    'omarchy-hyprland-window-transparency': ('with no arguments checks for the transparency toggle files and prints the mode', _NO_ARGS),
    'omarchy-hyprland-workspace-layout-current': ('with no arguments reads the active workspace from hyprctl and its saved layout file', _NO_ARGS),
    'omarchy-hyprland-workspace-layout-default': ('with no arguments reads the saved default layout, or hyprctl\'s, and prints it', _NO_ARGS),
    'omarchy-kernel': ('`list` prints the installed kernels from /usr/lib/modules/*/pkgbase; setting one needs `set` and root', {('list',)}),
    'omarchy-network-wifi-connected': ('checks the route and NetworkManager state', _NO_ARGS),
    'omarchy-shell': ('the shell\'s `notifications.isDnd` IPC call returns its Do Not Disturb property', {('notifications', 'isDnd')}),
    'omarchy-sleep-disabled': ('checks for a sleep configuration file', _NO_ARGS),
    'omarchy-sudo-docker': ('`--configured` checks group membership', {('--configured',)}),
    'omarchy-theme-extras': ('lists theme folders', _NO_ARGS),
    'omarchy-toggle-enabled': ('checks for a toggle file', {('suspend-off',), ('bar-off',), ('screensaver-off',), ('crash-capture-off',)}),
    'omarchy-toggle-nightlight': ('`--status` prints hyprsunset\'s temperature as JSON and exits before toggling', {('--status',)}),
}


# Rows held at the authority boundary: they have no Command policy entry, so the
# menu blocks them and the broker refuses their Request, even though their
# command and conditions can be expressed. What their command does needs a
# separate decision; tools/propose_policy.py never drafts an entry for them, and
# a later explicit policy review can restore one by removing it from this list.
_PHP = ('Omarchy 4.5 installs PHP from prebuilt binaries in a third-party GitHub repository '
        '(github:nunomaduro/static-php-builds) instead of Arch packages; held in 1.6.0')
_LM_STUDIO = ('Remove LM Studio was withdrawn from the executable policy after the destructive-action review: '
              'what its removal deletes needs a separate decision. PHP removal stays approved')
HELD_ROWS = {
    'install.development.php.php': _PHP,
    'install.development.php.laravel': _PHP,
    'install.development.php.symfony': _PHP,
    'remove.ai.lm-studio': _LM_STUDIO,
}


def check_command(words):
    """A condition's command as a reviewed argument list, or None."""
    path = _system_path(words[0]) if words else None
    reviewed = REVIEWED_CHECKS.get(words[0]) if path else None
    if not reviewed or tuple(words[1:]) not in reviewed[1]: return None
    return [path] + list(words[1:])


def _words(text):
    """The literal words of a simple command, or None if it needs a shell."""
    quote = None
    for c in text:
        if quote:
            if c == quote: quote = None
            elif quote == '"' and c in '$`\\': return None
        elif c in '"\'': quote = c
        elif c in ';|&<>()`$\\*?[]~{}': return None
    if quote: return None
    words = shlex.split(text)
    return words or None


def _split(text, operators=('&&', '||')):
    """Split at the given operators outside quotes and [[ ]]; None if unbalanced."""
    parts, ops, start, i, depth, quote = [], [], 0, 0, 0, None
    while i < len(text):
        c = text[i]
        if quote:
            if c == quote: quote = None
        elif text.startswith("$'", i):
            # \' does not end $'...', so skip the whole word.
            ansi_word = _ANSI_C_WORD.match(text, i)
            if not ansi_word: return None
            i = ansi_word.end()
            continue
        elif c in '"\'':
            quote = c
        elif text.startswith('[[', i):
            depth += 1; i += 1
        elif text.startswith(']]', i):
            depth -= 1; i += 1
            if depth < 0: return None
        elif depth == 0 and text[i:i + 2] in operators:
            parts.append(text[start:i].strip()); ops.append(text[i:i + 2]); i += 2; start = i
            continue
        i += 1
    if quote or depth: return None
    parts.append(text[start:].strip())
    return parts, ops


def _combine(specs, ops):
    if UNSUPPORTED in specs: return UNSUPPORTED
    result = specs[0]
    for op, spec in zip(ops, specs[1:]):
        kind = 'all' if op == '&&' else 'any'
        result = {'type': kind, 'children': (result['children'] if result['type'] == kind else [result]) + [spec]}
    return result


def _negate(spec):
    return UNSUPPORTED if spec == UNSUPPORTED else {'type': 'not', 'child': spec}


def condition(text):
    """A menu condition as a typed check; UNSUPPORTED when it cannot be expressed."""
    text = text.strip()
    split = _split(text)
    if split is None: return UNSUPPORTED
    parts, ops = split
    if ops: return _combine([condition(part) for part in parts], ops)
    if text.startswith('! '): return _negate(condition(text[2:]))
    if text.startswith('[[ ') and text.endswith(' ]]'): return _test(text[3:-3].strip())
    match = re.fullmatch(r'omarchy-(pkg|cmd)-present ([\w.+-]+)', text)
    if match: return {'type': match[1], 'value': match[2]}
    # Only this exact arithmetic form; the inner command is a reviewed Check command like any other.
    # shortcut: N is 0 to 999, refusing larger counts; widen the pattern if a menu row ever needs one.
    match = re.fullmatch(r'\(\( \$\(([^()`$"\'|]*) \| wc -l\) > (0|[1-9][0-9]{0,2}) \)\)', text)
    if match:
        argv = check_command(_words(match[1].strip()))
        return {'type': 'line-count-above', 'argv': argv, 'value': int(match[2])} if argv else UNSUPPORTED
    argv = check_command(_words(text))
    return {'type': 'exit', 'argv': argv} if argv else UNSUPPORTED


def _path_value(raw):
    """A path a test may name: literal, except a leading $HOME/ or ~/."""
    match = re.fullmatch(r'"([^"]*)"|\'([^\'$]*)\'|([^\s"\']+)', raw)
    if not match: return None
    value = next(group for group in match.groups() if group is not None)
    quoted = match[3] is None
    # Bash expands a leading ~/ only when unquoted, and $HOME/ only outside single quotes.
    if quoted and value.startswith('~'): return None
    rest = value[6:] if value.startswith('$HOME/') else value[2:] if value.startswith('~/') else value
    return None if re.search(r'[$`*?\[\]{}~\\]', rest) or not value else value


def _test(body):
    """The inside of [[ ]], where && binds tighter than ||."""
    for operator in ('||', '&&'):
        split = _split(body, (operator,))
        if split is None: return UNSUPPORTED
        parts, ops = split
        if ops: return _combine([_test(part) for part in parts], ops)
    negate = body.startswith('! ')
    if negate: body = body[2:].strip()
    match = re.fullmatch(r'-(d|f|x) (.+)', body)
    if match:
        value = _path_value(match[2])
        return {'type': 'path', 'test': match[1], 'value': value, 'negate': negate} if value else UNSUPPORTED
    spec = _comparison(body)
    return _negate(spec) if negate else spec


def _comparison(body):
    match = re.fullmatch(r'("?)\$\(([^()`$"]*)\)\1 (==|!=) (.+)', body)
    if not match: return UNSUPPORTED
    quoted, inner, op, right = match[1], match[2].strip(), match[3], match[4].strip()
    argv = check_command(_words(inner))
    if not argv: return UNSUPPORTED
    # The original 1.1 form keeps its stricter meaning, so existing rows are unchanged.
    legacy = re.fullmatch(r'"([\w _-]+)"', right)
    if quoted and op == '==' and legacy and re.fullmatch(r'omarchy-[\w-]+|dell-xps-touchpad-haptics get', inner):
        return {'type': 'equals', 'argv': argv, 'value': legacy[1]}
    # Inside single quotes a double quote is literal, as in *'"enabled":true'*.
    contains = re.fullmatch(r'\*(?:\'([^\'*?\[\]\\$`]+)\'|"([^"\'*?\[\]\\$`]+)")\*', right)
    if contains:
        spec = {'type': 'output-contains', 'argv': argv, 'value': contains[1] or contains[2]}
        return spec if op == '==' else _negate(spec)
    ansi_word = _ANSI_C_WORD.fullmatch(right)
    if ansi_word:
        value = _ansi_c(ansi_word[1])
        if value is None: return UNSUPPORTED
        return {'type': 'output-equals' if op == '==' else 'output-differs', 'argv': argv, 'value': value}
    # An unquoted word is a pattern in bash, so only plain words count as literal.
    literal = re.fullmatch(r'"([^"$`\\]*)"|\'([^\']*)\'|([^\s"\'$`\\*?\[\]{}~()|&;<>@!+]+)', right)
    if not literal: return UNSUPPORTED
    value = next(group for group in literal.groups() if group is not None)
    return {'type': 'output-equals' if op == '==' else 'output-differs', 'argv': argv, 'value': value}
