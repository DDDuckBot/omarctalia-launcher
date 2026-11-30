# Product validation

## 1.13.0 checks — 2026-11-30

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0. The Command policy trusts Update › Kernel through a new `kernels` Provider and a new typed check: Blocked rows go from 12 to 11, and Trusted from 346 to 347.
- **Commands read in 4.5.0-3** (`/usr/bin/omarchy-kernel`, owned by `omarchy`):
  - `list` prints each module tree's `pkgbase`, and `get` prints the default kernel. `get` prints nothing when the first matching boot-order pattern is a wildcard, or none matches. These are the commands Omarchy's own `kernels` provider uses (`Menu.qml`).
  - `set NAME` refuses a kernel that isn't installed, and refuses while Direct Boot is on. Otherwise it runs itself as root via `pkexec`, which pins `PATH`, takes a lock, rewrites `BOOT_ORDER` in `/etc/default/limine`, runs `limine-mkinitcpio` and checks the kernel leads the menu. It restores the old file and menu order on any failure, then marks a reboot as required.
- **New typed check, `line-count-above`.**
  - `tools/policy_rules.py` produces it only for `(( $(COMMAND | wc -l) > N ))`, with COMMAND a reviewed Check command and N from 0 to 999 (a `shortcut:` comment; `01` is refused, since bash reads it as octal).
  - The broker counts newlines as `wc -l` does and ignores the exit status.
  - `omarchy-kernel list` is a new Check command, approved by exact arguments.
- **Broker.** `PROVIDERS['kernels']` uses fixed `/usr/bin` argument lists. A Choice must be in a fresh listing and match `[a-z0-9][a-z0-9@._+-]*`.
- **Checked:**
  - `tests/policy_test.py` covers the translation, `! (( … ))`, and ten refused variants: `>=`, `01`, `-1`, `$X`, a second pipe, `get`, `wc -c`, no spaces around `|`, an unreviewed command, and plain arithmetic.
  - `tests/security_test.py` covers the line counting (newlines, exit status ignored), the kernel listing (refusing `-x`, uppercase, a leading `.` and spaces) and Choices.
  - `tests/model.test.cjs` covers the rows, and `tests/policy.test.cjs` covers the whole entry.
  - The trusted-rows fixture gains `update.kernel`. The listings snapshot was extended with only that row, in the Update menu and in the `install` search (its description says "installed kernel").
  - `/usr/bin/python3 -B tests/run.py` passes every suite, and `omarchy-plugin-validate` passes.
  - The real broker shows the row (`update.kernel:w:1`), as bash does for the same expression with two kernels installed. It lists `linux` and `linux-omarchy` with `linux-omarchy` current, and refuses `linux-zen`. No kernel was set.
- **Code review against v1.12.0** (`/mattpocock-skills:code-review` invoked; parallel standards and spec reviewers in both rounds):
  - Round 1, standards: no hard violations. Fixed: `omarchy-kernel` out of alphabetical order in REVIEWED_CHECKS, with a neighbouring line edited by mistake (restored); a partial `update.kernel` assertion (now the whole entry); and the 999 cap, now a `shortcut:` comment. Kept: the broker's type tuple plus `if` branches, `value` holding an int threshold for this type, and the comment naming `set`'s own refusal.
  - Round 1, spec: met. It tried 34 variants of the form and accepted nothing unsafe, and the broker agreed with bash in 16 cases. It noted a missing model test and a missing `! (( … ))` test (both added), and two over-claims in SECURITY.md about pkexec and `get` (both reworded).
  - Round 2, standards: confirmed the fixes, with nothing new. It noted that a string threshold would raise an uncaught `TypeError` in the broker. Only the reviewed policy reaches it, and `tests/policy_test.py` checks every entry against the rules, so this was left as it is. It also noted that the kernel name pattern is written in both PROVIDERS and SECURITY.md, as the language pattern is.
  - Round 2, spec: met. It found two CHANGELOG wordings, both fixed: the password prompt depends on polkit, and the tick appears only when the default is known. It judged the 0–999 cap acceptable, because it can only hide the row, never trust a wrong one.
- Live test (2026-11-30): the owner upgraded the live installation to 1.13.0 and reported that the tests passed. The steps were: Update › Kernel shown with two kernels installed, listing linux and linux-omarchy with linux-omarchy ticked; a search for `kernel` finding it; and Language and Font unchanged. Switching kernels was optional and not recommended, and the report doesn't say whether it was done.


Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0. The Command policy trusts Setup › Language through a new `languages` Provider: Blocked rows go from 13 to 12, and Trusted from 345 to 346.
- **Commands read in 4.5.0-3** (all owned by `omarchy`):
  - `omarchy-language list` prints `nativeName<TAB>code<TAB>englishName` from the packaged `locales.json` (50 languages here), and `omarchy-language` prints the current code. These are the commands Omarchy's own `languages` provider uses (`Menu.qml`).
  - `omarchy-language CODE` refuses an unknown code. It generates the locale if needed, through `omarchy-locale-generate`, which runs as root via `omarchy-settings`' passwordless sudoers rule (live on this machine) or else polkit. That helper takes only a code, checks it against its own pattern, and reads the locale from the packaged registry. It then writes the language and uwsm `LANG` files, seeds a CJK input method unless one is set, sets `LANG` in Hyprland and restarts the shell.
- **Broker.** `PROVIDERS['languages']` uses fixed `/usr/bin` argument lists. `provider()` reads each listed line by the Provider's columns and keeps it only if it has exactly those columns, a value that doesn't start with `-`, no control characters, and, for languages, a code matching `[a-z]{2,3}(-[A-Z]{2})?`. So a Choice can never be `list`, `locale` or `seed`. A Choice is accepted only if it's in a fresh listing. Font now drops lines it could never set, instead of listing them (in CHANGELOG).
- **Launcher.** `MenuModel.providers.languages` (icon U+F1AB, as in Omarchy; volatile). A fourth field becomes the row's alias, so a search for `danish` finds Dansk.
- **Checked:**
  - `tests/security_test.py` covers the parsing (wrong column count, `-x`, control characters, `list`) and refuses `list`, `locale`, `seed`, an unlisted code and an empty one.
  - `tests/model.test.cjs` covers labels, the tick and aliases.
  - The trusted-rows fixture gains `setup.language`, and the listings snapshot was extended with only that row in the Setup menu.
  - `/usr/bin/python3 -B tests/run.py` passes every suite, and `omarchy-plugin-validate` passes.
  - The real broker lists all 50 languages with `en` current, the font listing is unchanged, and `languages list` is refused. No language was actually set.
- **Code review against v1.11.1** (`/mattpocock-skills:code-review` invoked; parallel standards and spec reviewers in both rounds):
  - Round 1, standards: no hard violations. Fixed: a `shortcut:` comment for lines with other columns (a changed list format would show an empty menu), unpacking instead of indexing Choices in `action()`, and the order of one test assertion. Kept: the generic `columns`/`value` keys (two Providers use them). The CHANGELOG 1.11.0 label correction (Appearance › Menu Bar › Bar Indicators › Clock) rides in this release commit.
  - Round 1, spec: met. It noted that Font now drops lines it could never set (now in CHANGELOG), and that two SECURITY claims were unverified.
  - Round 2, standards: confirmed the fixes. Kept as judgement calls: `value` names both a column and the pattern key, the shared `providerRows` comment uses a language as its example, the existing duplicated `-`/control-character guard (the `app` branch already had it), and the `(label, value, alias)` tuples. Changing those would be a code change for naming alone.
  - Round 2, spec: met. It verified both SECURITY claims against the scripts; one wording was made exact (the input method is seeded only if none is set up).
- Live test (2026-11-30): the owner upgraded the live installation to 1.12.0 and reported that the tests passed. The steps were: Setup › Language listing 50 languages with English ticked, a search for `danish` finding Dansk, and Appearance › Font unchanged. Actually switching language was optional, and the report doesn't say whether it was done.


Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0. This closes the gap left open in 1.11.0: `command()` passed words that bash would expand straight through `shlex`, as plain text. No policy entry changed: Trusted stays 345 and Blocked 13.
- **The change.** `command()` now reads each word with `_action_words()` in `tools/policy_rules.py`:
  - The quoting and expansion checks reuse `_words()`, which conditions already use. Outside quotes it refuses `~`, `*`, `?`, `[ ]`, `{ }`, `$`, backslashes and parentheses; inside double quotes it refuses `$`, backquotes and backslashes.
  - Anything the word pattern cannot read, such as an unbalanced quote, is refused.
  - Words are split only at spaces and tabs, as in bash. Any other whitespace (NBSP, `\v`, `\f`, `\r`, Unicode spaces) and control characters are refused, because Python's `\s` and shlex would split at them where bash does not.
  - An action that is only a `$'…'` word is refused, because it has no plain program name.
- **`$HOME/` and `~/`.** The broker expands a leading `$HOME/` or `~/` in every action argument (`expand()` in `command-broker.py`). The rules therefore keep them only as `"$HOME/x"` and `~/x`, which bash expands the same way.
  - Unquoted `$HOME/x` is refused, because bash would also word-split and glob the value of `HOME`.
  - They are refused where bash would keep them literal: `'$HOME/x'`, `"~/x"`, and a `$'…'` word.
  - They are also refused inside a floating-terminal command, where `shlex.join` would single-quote them.
  - Setup › Monitors, Keybindings, Input and Hyprland pass `"$HOME/.config/hypr/…"`, and keep working.
- **Checked:** `tests/policy_test.py` still matches all 405 entries to their text. It adds refusals for each case above, and checks that the accepted `"$HOME/…"` and `~/` forms are kept (including after a tab). `/usr/bin/python3 -B tests/run.py` passes every suite, and `omarchy-plugin-validate` passes.
- The program name itself still must be a plain command name, as before.
- **Code review against v1.11.0** (`/mattpocock-skills:code-review` invoked; parallel standards and spec reviewers in both rounds):
  - Round 1, standards: no hard violations. It found:
    - a dead `if not argv` check, and an undocumented refusal of an action that is only a `$'…'` word;
    - a known limit that was not in the `shortcut:` form;
    - lists of refused characters that differed between the three docs.
    All were fixed. Kept as judgement calls: the home-prefix handling repeats `_path_value`'s (merging them would rework condition code outside this release), and the local names.
  - Round 1, spec, found two problems:
    - a regression: words were split at any Python `\s`, including NBSP, `\v`, `\f` and Unicode spaces, where bash splits only at spaces and tabs;
    - unquoted `$HOME/x` was accepted, though bash would also split and glob it.
    Both were fixed, with tests, and so the review ran again.
  - Round 2, standards, confirmed the fixes. It left as judgement calls a second spelling of the kept home prefixes, two lines that would read better with a comment, and the nested CHANGELOG list. Changing those would be a code change for readability alone.
  - Round 2, spec, confirmed the fixes. It fuzzed about 20,000 accepted actions against bash, with HOME set to `/home/u`, to `/`, and to a value containing a space and `*`, and found no mismatch. Over 200,000 inputs, nothing is accepted that v1.11.0 refused, and every entry is unchanged.
  - Still open, all refusing or unchanged: a bare `~/` word is refused though bash and the broker agree on it. A plain program name that is also a bash builtin or keyword (`time`, `exec`, `echo`) is still mapped to `/usr/bin/NAME`, as before; no entry uses one.
- Live test: the owner upgraded the live installation to 1.11.1 and reported that all the tests passed. They covered the 1.11.0 stacked clock rows (hidden with the bar at the top, then shown with it on the left, with `14 — 30` ticked, and `14 30` applied and ticked) and Setup › Monitors opening `monitors.lua`. 1.11.0 was not live-tested on its own.

## 1.11.0 checks — 2026-11-29

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0. The Command policy trusts the 4 stacked clock rows held in 1.8.0: Blocked rows go from 17 to 13, and Trusted from 341 to 345. Every entry was built from its 4.5 menu text by `tools/policy_rules.py`.
- **Decoder.** `_ansi_c` in `tools/policy_rules.py` decodes the body of bash's `$'…'` with only `\n`, `\'`, `\"` and `\\`, and refuses every other escape.
  - `command()` accepts it only as the last word, after words with no quotes, `$`, backquote or backslash.
  - `_comparison()` accepts it only as the whole right-hand side.
  - `_split()` skips a whole `$'…'` word, so a `\'` or `||` inside it is not read as a quote or an operator.
  - `command()` now also refuses `#`, `|`, `&`, `<`, `>` and newlines anywhere outside a `$'…'` word, where bash reads them literally. shlex reads them as plain text where bash would not. Of these, it refused only `&&` and `||` before; `;`, `$(` and backquotes were already refused. No policy entry changes: every action that has any of them was already refused.
- **Checked against bash:** the four menu strings decode exactly as `bash -c "printf %s $'…'"` prints them. `tests/policy_test.py` keeps that comparison for the hardest strings, and adds refusals: `$'…'` before another word, after a quoted word, glued to a word, unterminated, followed by `;`, or with `\t` or `\x41`. It also refuses actions with `#`, `|`, `&`, `>` or a newline, and a lone trailing backslash. `<` has no test of its own.
- **Commands read in 4.5.0-3:**
  - `omarchy-bar set omarchy.clock verticalFormat VALUE` encodes the value with `jq --arg` and asks the running shell to store it (`setBarWidget`). This is the same path as the approved `format` rows.
  - `omarchy-bar get omarchy.clock verticalFormat` is jq over `shell.json`, and exits 1 when nothing is set. It is approved by exact arguments.
  - The `when` (`omarchy-bar position` is left or right) uses already-approved checks.
- **The real broker on this desktop** hides all four rows, because the bar is at the top. It ticks Stacked 24h, because the saved `verticalFormat` is `HH\n—\nmm`; that shows a value with line breaks round-trips through the broker's `output-equals`.
- **Fixtures:**
  - `tests/fixtures/trusted-rows-omarchy-4.5.0-3.txt` gains exactly the 4 rows.
  - The listings snapshot was extended rather than re-recorded. Its additions are the 4 rows in the Appearance `bar` search.
- `/usr/bin/python3 -B tests/run.py` passes every suite, and `omarchy-plugin-validate` passes.
- **Still Blocked (13):**
  - the 4 rows that need a shell;
  - Chromium Account and Phoenix;
  - PHP, Laravel and Symfony (held);
  - Background and Unlock;
  - Language and Kernel.
- **Code review against v1.10.0** (`/mattpocock-skills:code-review` invoked; parallel standards and spec reviewers in both rounds):
  - Round 1, standards: no hard violations. The shortcut comment listed a literal `—` as a refused escape; it now names `\u` and `\e`. The local match variable was renamed `ansi_word`, and the pattern is compiled once. Kept as judgement calls: the test calls the private `_ansi_c` to compare it with bash, and the decoder rules are described in three docs.
  - Round 1, spec: the decoder matched bash on every input tried. It found two problems:
    - `command()` accepted `#`, `|`, `&`, `<`, `>` and newlines as plain words, which this release now refuses;
    - a lone trailing backslash raised an error in `_ansi_c` instead of returning None.
    Both were fixed, with tests, and so the review ran again.
  - Round 2, standards: confirmed the fixes. It found two doc wordings, both fixed. It left as judgement calls the names `ansi_word` and `_ANSI_C`/`_ANSI_C_WORD`/`_ansi_c`, and the semicolon in the shortcut comment. Changing those would have been a code change for naming alone.
  - Round 2, spec: confirmed the fixes, and that every existing entry is unchanged. It found "anywhere" too broad in the line above, now fixed.
  - Still open, unchanged since before 1.11.0: `command()` accepts words that bash expands but shlex does not, such as `~`, `*`, `{a,b}` and `!`. No policy entry uses them, and every entry must still match its reviewed text exactly.

## 1.10.0 checks — 2026-11-29

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0. The Command policy trusts 18 more rows of the 4.5 menu: Blocked rows go from 35 to 17, and Trusted from 323 to 341. Every entry was built from its 4.5 menu text by `tools/policy_rules.py`. Every script was read in the 4.5.0-3 package `omarchy`, which owns them all.
- **Install (5 rows).**
  - Notion (`notion-desktop`), Slack (`slack-desktop`) and Amp Desktop (`amp-desktop-bin`) run `omarchy-install-and-launch`, which 6 approved rows already use. It quotes each word and runs `omarchy-pkg-add` in a floating terminal, then `gtk-launch`.
  - Claude Desktop runs `omarchy-install-ai-claude`, which installs `claude-desktop` and starts it.
  - All four packages come from Omarchy's own `omarchy` repository (`pacman -Si`).
  - Microsoft runs `omarchy-install-service-microsoft`, which calls `omarchy-webapp-install` six times with fixed Microsoft URLs and jsDelivr `homarr-labs/dashboard-icons` icons, as the approved Spotify and Tailscale installers do.
  - Each row's `disabled` condition is a package check, or for Microsoft, all six `.desktop` files existing.
- **Remove (10 rows, plus the Dictation menu).** Each `when` is the package check, or for Microsoft, any of the six `.desktop` files. What each script deletes is in `SECURITY.md`. From the script text:
  - Amp and Claude kill the running app first, and use `set -u` so an unset `HOME` stops them before any `rm -rf`. ChatGPT, Grok Bot, LM Studio and Ollama use `set -e` only.
  - LM Studio deletes the directory named in `~/.lmstudio-home-pointer` only if it is absolute, exists, and is neither `/` nor `$HOME`.
  - Ollama's `when` checks only `ollama`, but its script drops all four variants (`ollama`, `-cuda`, `-rocm` and `-vulkan`). All four Ollama packages come from Arch's `extra` repository; the other removed packages are Omarchy's.
  - 1Password's script has no `set -e`, so a failed extension delete does not stop the package removal.
  - Superwhisper removes a link only if it still points at the package's file.
  - `remove.dictation` had a 4.0 entry, running `omarchy-voxtype-remove`, and was held in 1.7.0 because its command changed. In 4.5 it has no command, only `when` = Voxtype or Superwhisper installed. Its entry now has that text, and the two child rows are trusted with it.
- **SSH Agent (2 rows).** The setup runs `systemctl --user enable --now gcr-ssh-agent.socket` and writes one `environment.d` file. The remove script deletes that file first, so the environment generator stops exporting it. It then disables the socket, stops the service, and unsets `SSH_AUTH_SOCK` only if it still has the agent's value.
  - Their `when` needed a new argument list for the reviewed `systemctl` check: `--user -q is-enabled gcr-ssh-agent.socket`. `is-enabled` only reports state.
- **Fixtures:**
  - `tests/fixtures/trusted-rows-omarchy-4.5.0-3.txt` gains exactly the 18 rows.
  - The listings snapshot was extended rather than re-recorded, and every earlier result is unchanged and in order. Its additions are `remove.dictation` in the Remove menu, and the new Install and Remove rows in the `install` search.
- **The real broker on this desktop** (`command-broker.py guards`) matches the system:
  - It shows SSH Agent setup and hides its removal, because `gcr-ssh-agent.socket` is disabled.
  - It shows Remove 1Password and Remove Ollama, which are installed, and hides the other remove rows.
  - No new Install row is dimmed, because none of those apps is installed.
- `/usr/bin/python3 -B tests/run.py` passes every suite, and `omarchy-plugin-validate` passes.
- **Still Blocked (17):**
  - the 4 rows that need a shell;
  - Chromium Account and Phoenix;
  - PHP, Laravel and Symfony (held);
  - the 4 stacked clock rows;
  - Background and Unlock;
  - Language and Kernel.
- **Code review against v1.9.0** (`/mattpocock-skills:code-review` invoked; parallel standards and spec reviewers in both rounds):
  - Round 1, standards: the Remove count included the SSH Agent removal a second time (11 instead of 10), and SECURITY called the 17 rows "Install and Remove" though one is under Setup. Both were fixed.
  - Round 1, spec: the same two slips, plus:
    - the Ollama GPU variants were said to be Omarchy's, though all four are in Arch's `extra`;
    - Grok Bot's `~/.grokbot` was not named;
    - the dictation removals' hyprctl and Fcitx restarts, and 1Password's missing `set -e`, were not recorded.
    All were fixed, in the docs only.
  - Round 2, standards, confirmed the fixes. It found "entry" (a glossary term to avoid) for a row in CHANGELOG, which was fixed. It left three judgement calls as they are: the nested SECURITY entry, script details repeated between VALIDATION and SECURITY, and the Microsoft conditions copied from the menu text.
  - Round 2, spec, confirmed the fixes. It found that CHANGELOG said every removal deletes the app's data, though Superwhisper keeps it, and fixed that. There was no code change after round 1.
- Live test: the owner upgraded the live installation to 1.10.0 and reported that the tests passed. The shell logged 17 blocked menu rows.

## 1.9.0 checks — 2026-11-29

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0. The Command policy trusts 17 more rows of the 4.5 menu: Blocked rows go from 52 to 35, and Trusted from 306 to 323. Every entry was built from its 4.5 menu text by `tools/policy_rules.py`.

- **Agents (12 rows).** `omarchy-default-agent` was already approved for 13 agents. The 12 new arguments were read in the 4.5.0-3 script:
  - Each new argument maps to a mise tool declared in `/etc/mise/conf.d/omarchy-tools.toml` (owned by `omarchy-settings` 4.5.0-3): `amp` (`npm:@ampcode/cli`), `qwen` (`npm:@qwen-code/qwen-code`), `antigravity-cli` and `ori` (GitHub releases through `aqua:`), `npm:command-code`, `npm:@deepseek-ai/dsh`, `npm:freebuff`, `npm:@kilocode/cli`, `npm:@moonshot-ai/kimi-code`, `npm:@minimax-ai/code` (with `allow_builds = "better-sqlite3"`), `http:kiro-cli` and `http:devin`. The last two are prebuilt archives from the vendors' own servers.
  - For a declared tool the script runs `mise install`, in a floating terminal when the agent is missing. It then writes `~/.config/omarchy/defaults/agent` and starts `omarchy-agent`. That is the path the approved agents take too.
  - `gemini` is now an alias for Antigravity, so `setup.default.agent.gemini` was removed.
- **Dictation (2 rows).** `omarchy-default-dictation superwhisper|voxtype` checks the backend name and opens `omarchy-install-dictation-<backend>` in a floating terminal.
  - Superwhisper's installer adds `superwhisper-bin` and runs its user setup. It sets the toggle shortcut to Ctrl+Alt+Space and clears the hold shortcut, so neither uses Omarchy's Right Alt. It then selects Superwhisper, restarts hyprctl and opens Superwhisper's settings.
  - Voxtype's installer asks first, adds `wtype` and `voxtype-bin`, downloads its model, and enables its user service.
  - Both packages come from Omarchy's own `omarchy` repository. `install.ai.dictation` (the 4.0 Voxtype row) was removed.
  - The checkmark's Check command, `omarchy-default-dictation` with no arguments, reads `${XDG_CONFIG_HOME:-~/.config}/omarchy/defaults/dictation`. With no backend set it exits 1, so neither row is ticked, as in Omarchy's menu.
- **Typing (2 rows).** `omarchy-setup-keyboard` and `omarchy-setup-input` (with no arguments) run `typing_setup.py`, which opens `omarchy-menu-select` with the current layouts or input methods ticked.
  - A choice is validated against the picker's own rows and saved to the live input group.
  - Keyboard Layouts also writes `~/.config/omarchy/keyboard-layouts` and runs `hyprctl reload`. If the change fails for any reason (for example, new config errors), it puts back the old file and input group and reloads again.
  - Input Methods also sets a CJK font default for a saved engine. It restarts Fcitx (`omarchy-restart-xcompose`) when a chosen engine is installed but not yet loaded.
  - An input method whose engine is missing gives an error rather than an install. Only `omarchy-setup-input <method>`, which no row uses, installs packages.
- **Git (1 row).** `omarchy-setup-git` runs in a floating terminal. It asks for a name and email with `gum`, and sets them with `git config --global`. It fills the matching `~/.XCompose` shortcuts, writing through a symlink, and offers `gh auth login`.
- **Not in this release:** the SSH Agent rows (`setup.security.ssh-agent`, `remove.service.ssh-agent`) go with the Install and Remove release, so that the pair is reviewed together. The owner's personal menu uses none of the removed IDs.
- **Fixtures:**
  - `tests/fixtures/trusted-rows-omarchy-4.5.0-3.txt` gains exactly the 17 rows.
  - The listings snapshot was extended rather than re-recorded, and every earlier result is unchanged and in order. Its one addition is the Setup › Typing menu.
- **The real broker on this desktop** (`command-broker.py guards`) ticks Codex, the saved agent. It ticks no dictation backend, because none is set.
- `/usr/bin/python3 -B tests/run.py` passes every suite, and `omarchy-plugin-validate` passes.
- **Correction to the record:** the 1.8.0 entry's review round 2 and the whole 1.8.1 review did not follow the skill exactly; their entries now say so.
- **Code review against v1.8.1** (`/mattpocock-skills:code-review` invoked; parallel standards and spec reviewers in both rounds):
  - Round 1, standards, found:
    - a dropped space after `'omarchy-default-editor':` (a hard violation of the file's spacing);
    - a CHANGELOG heading that left out Git.
    Both were fixed.
  - Round 1, spec, found gaps in the security write-up, all fixed:
    - the aqua and npm backends of four agents were not named;
    - Voxtype's model download and user service were missing from `SECURITY.md`;
    - Superwhisper's shortcut changes were described wrongly;
    - Keyboard Layouts' layout file and Hyprland reload were left out;
    - the dictation path ignored `XDG_CONFIG_HOME`.
  - Round 2, standards: nothing new.
  - Round 2, spec, confirmed the fixes. It found three more description gaps, all fixed in the docs only, with no code change:
    - Git's `~/.XCompose` write was missing from `SECURITY.md`;
    - Keyboard Layouts restores its old file on any failure, not only on config errors;
    - Input Methods may restart Fcitx.
- Live test: the owner upgraded the live installation to 1.9.0 and reported that the tests passed. The shell logged 35 blocked menu rows.

## 1.8.1 checks — 2026-11-29

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0. The Command policy is unchanged; only how rows are highlighted changes.

- **Cause of the two selection bars.** In `Launcher.qml`, the row under the pointer used `hoverBackground`, the menu text colour at 0.08 opacity. In Omarchy 4.5, `Commons.Color.menu.selectedBackground` defaults to the foreground at 0.08 opacity, and `menu.text` defaults to the foreground, so the two colours match. `selectedBorder` defaults to alpha 0. So the hovered row looked exactly like the selected one.
- **The fix follows Omarchy's menu** (`shell/plugins/menu/Menu.qml`, `selectFromPointer` with `Ui/PointerMoveGate.qml`):
  - Pointer movement sets `appList.currentIndex`, and the hover colour is removed.
  - The gate is a few lines in `Launcher.qml` (`pointerMoved`) rather than an import of `qs.Ui`, so the test setups do not need another shell symlink.
  - `rebuild()` resets it, so a pointer resting over a list that just opened or changed only primes it. Every list change goes through `rebuild()`: open, entering or leaving a menu, search edits, and the catalog, VM and settings updates.
  - `moveSelection()` resets it too, as Omarchy's `select()` calls `disarmPointer()`. After an arrow key, a pointer nudge does not snap the highlight back.
  - Movement is measured in `appList` coordinates, so rows scrolling under a still pointer do not count. Sub-threshold steps add up, as in Omarchy's gate.
  - As in `selectFromPointer` and its click handler, the pointer never highlights a Disabled row. A click highlights the row it chooses, unless that row is a Disabled row, which choosing still does nothing to. The arrow keys can still highlight a Disabled row, as before.
  - Not copied from Omarchy: `allowInitialSample()` after a menu is entered by a click, which keeps the row under the pointer highlighted there. Here the first row is highlighted until the pointer moves.
- **Test:** `test_pointer_moves_the_one_selection` in `tests/UiChecks.qmlpart` moves the real pointer with QtTest's `mouseMove`:
  - the first move after a rebuild keeps the highlight;
  - a real move highlights the row under the pointer;
  - after another rebuild, a move to a new spot only primes;
  - after arrow keys, the first move only primes, and the next one moves the highlight.

  It fails on the 1.8.0 `Launcher.qml` and passes on this one.
- `/usr/bin/python3 -B tests/run.py` passes every suite, and `omarchy-plugin-validate` passes.
- **Code review against v1.8.0**, standards and spec. The skill (`/mattpocock-skills:code-review`) was not invoked: its process was run by hand, with parallel standards and spec reviewers in round 1 and one combined reviewer in round 2 (corrected in 1.9.0):
  - Round 1, spec, found:
    - arrow keys did not reset the pointer check, as Omarchy's do;
    - the test's last step moved to the spot the check already held, so it could not catch a missing reset;
    - a click did not highlight the row it chose.
    All were fixed.
  - Round 1, standards, found:
    - the pointer highlighted Disabled rows, which Omarchy's menu does not (fixed in code);
    - "select" was used for both highlighting and choosing a row;
    - "Disabled row" was not capitalised;
    - the CHANGELOG entry had no summary line;
    - "under a list" and "over a list" were used for the same thing.
    All were fixed.
  - Round 2 confirmed the fixes. It found trailing whitespace here and "selection" in two `Launcher.qml` comments that mean the highlight; both were fixed, and nothing else.
- Live test: the owner upgraded the live installation to 1.8.1 and reported that the tests passed. That covers the one selection bar and the 1.8.0 Appearance rows; 1.8.0 was not live-tested on its own. The shell logged 52 blocked menu rows.

## 1.8.0 checks — 2026-11-29

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0. The Command policy trusts 33 more rows of the 4.5 menu: Blocked rows go from 85 to 52, and Trusted from 273 to 306.

- **New commands, each read before approval.** Every entry was built from its 4.5 menu text by `tools/policy_rules.py`, and `propose_policy.py` re-translates 0 entries afterwards.
  - `appearance.theme` and `trigger.clipboard-history` run `omarchy-shell shell summon` for the shell's own `omarchy.image-picker` (with `{"source":"themes"}`) and `omarchy.clipboard` panels. The picker applies a theme with `omarchy-theme-set`. It can also remove a user theme with `omarchy-theme-remove`, but only after its own confirmation, as in Omarchy's menu. Three summon rows were approved before.
  - `omarchy-bar background opaque|glassy|none` and `omarchy-bar set omarchy.clock format "…"` change `shell.json` through `commit`. The background change also syncs the bar's blur, and puts the old value back if that fails.
  - `omarchy-hyprland-corners theme|sharp|rounded` and `omarchy-hyprland-window-transparency opaque|transparent|glassy` copy or remove one toggle file under `~/.local/state/omarchy/toggles/hypr` and restart hyprctl. Transparency does this under the theme lock and re-renders the terminal themes.
  - `omarchy-dock autohide on|off` and `omarchy-dock position top|bottom|left|right` change `shell.json`.
  - `omarchy-hyprland-workspace-layout-default dwindle|scrolling|floating` saves the default layout. Workspaces with windows on them keep the layout they have. It then refreshes the shell and sends a notification.
  - `omarchy-toggle-animations` flips the `no-animations` Hyprland toggle.
  - None of these use root, sudo or the network.
- **Check commands read before approval**, each approved for its exact arguments only. Each one returns before any code that writes:
  - `omarchy-bar background`, `omarchy-bar position` and `omarchy-bar get omarchy.clock format` are jq over `shell.json`, or the defaults.
  - `omarchy-dock autohide` and `omarchy-dock position` are jq over the same file.
  - `omarchy-hyprland-corners` and `omarchy-hyprland-window-transparency`, with no arguments, test for toggle files.
  - `omarchy-hyprland-workspace-layout-current`, with no arguments, reads `hyprctl activeworkspace -j` and the workspace's saved layout file.
  - `omarchy-hyprland-workspace-layout-default`, with no arguments, reads the saved default, or `hyprctl getoption general.layout`.
  - `omarchy-hyprland-toggle-enabled no-animations` is one `[[ -f ]]` test.
- **Held:** the four stacked clock rows (`appearance.top-bar.indicators.clock.stacked-*`). Their actions and conditions use bash's `$'…'` quoting. `shlex` read `$'HH\nmm'` as the literal text `$HH\nmm`, so `policy_rules.command` now refuses `$'`, and a test covers it. Their conditions were already unsupported.
- **Animations On/Off** both run `omarchy-toggle-animations` (a toggle) and differ only in `when`. The broker does not re-check `when` (ADR 0002), so choosing one from a menu opened before animations changed elsewhere flips them the other way. This is harmless and matches Omarchy's menu.
- **Removed entries.** The 20 entries with no row in the 4.5 menu: `style` and its 18 rows, which the `appearance.*` entries replace, and `trigger.toggle.workspace-layout`, which the workspace-layout rows replace. `setup.default.agent.gemini` and `install.ai.dictation` are left for the Defaults release.
- **Tests:**
  - `CatalogChecks` queued a Provider load for `style.font` behind `appearance.font`. That entry is gone, so `tests/run.py` now gives the fake-broker copy of the policy a test-only `test.font` entry (a copy of `appearance.font`).
  - `tests/fixtures/trusted-rows-omarchy-4.5.0-3.txt` gains exactly the 33 rows.
  - The listings snapshot was extended rather than re-recorded. A script checked that every earlier result in each scenario is unchanged and in order. The 23 added results are new rows or their parent menus, in Appearance, Trigger, the `theme` search and the `bar` search inside Appearance.
- **The real broker on this desktop** (`command-broker.py guards`) gives the same answer for every new condition as the script run directly. Exactly one row of each choice is ticked. The Dock menu is hidden, because the current workspace is scrolling, not floating. No clock format is ticked, because this machine's format, `dddd h:mm ap`, matches none of the presets; bash compares case-sensitively, so Omarchy's menu ticks none either.
- `/usr/bin/python3 -B tests/run.py` passes every suite, and `omarchy-plugin-validate` passes.
- **Code review against v1.7.0** (`/mattpocock-skills:code-review`, standards and spec):
  - Round 1, spec: every point of the agreed plan was implemented, and nothing was wrong. The reviewer also read each new Check command in `/usr/bin` and confirmed that it returns before any code that writes.
  - Round 1, standards, found:
    - `omarchy-dock` out of alphabetical order in `REVIEWED_CHECKS`;
    - a dropped space after `'omarchy-dns':`;
    - a count in `SECURITY.md` that read as 21 removed entries (the real number is 20);
    - "33 rows with new commands", although the Dock menu has no command;
    - "hidden" used for Blocked rows.
    All were fixed.
  - Round 2, one combined reviewer rather than the skill's two, confirmed the fixes. It found one more "stay hidden" in `SECURITY.md`, which was also fixed, and nothing else.

## 1.7.0 checks — 2026-11-28

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0. The Command policy trusts 28 more rows of the 4.5 menu: Blocked rows go from 113 to 85, and Trusted from 245 to 273.

- **The new rows are renamed or split toggles.** In Omarchy 4.5 each has the same action text as one toggle the policy already approved, so no new action command is approved. Each new entry copies that entry's action and argument list and takes its `when` text from the 4.5 menu, translated by `tools/policy_rules.py`. `propose_policy.py` re-translates 0 entries afterwards.
- **Check commands read before approval**, each approved for its exact arguments only:
  - `omarchy-toggle-enabled` (adding the `bar-off`, `screensaver-off` and `crash-capture-off` flags) and `omarchy-hyprland-toggle-enabled` are each one `[[ -f ]]` test under `~/.local/state/omarchy/toggles`.
  - `omarchy-bar get omarchy.power showPercentage` runs `cmd_get`, which is `jq -e -r` over `shell.json` (or the defaults). Sourcing `omarchy-shell-config` only defines helpers and an exit trap, and `commit` is never reached.
  - `omarchy-shell notifications isDnd` forwards an IPC call. The handler, `isDnd()` at `shell/plugins/notifications/Service.qml:1402`, returns "on" or "off" from a property.
  - `omarchy-toggle-nightlight --status` asks `hyprctl hyprsunset temperature`, prints JSON and exits before the code that starts hyprsunset or changes the temperature.
  - `grep -q '"mode": "Hybrid"' /etc/supergfxd.conf` reads one file. If the file is missing, grep exits 2 and the check is false, as it is in bash.
- **The rules read `*'"enabled":true'*` as bash does.** A double quote inside a single-quoted contains pattern is now literal. A test covers it, and the double-quoted form still refuses an inner quote.
- **Removed entries.** 16 entries had no row in the 4.5 menu: the 14 old toggles these rows replace, plus `style.background` and `style.unlock`, which were compound and had no argument list. The owner's personal menu uses none of them. 22 other such entries are left for the releases that trust their replacements.
- **Not in this release:**
  - `setup.language` and `update.kernel` need new Providers (`languages`, `kernels`) in the broker. `update.kernel`'s condition also uses arithmetic and a pipe.
  - `appearance.dock` moves to the Appearance release with its rows.
  - `appearance.background` and `appearance.unlock` still need a shell, and a test keeps them out of the policy.
- **Fixtures:**
  - `tests/fixtures/trusted-rows-omarchy-4.5.0-3.txt` gains exactly the 28 rows.
  - The listings snapshot was extended rather than re-recorded. A script compared it with the listings `Listing.js` now builds: every earlier result is unchanged and in order. The seven added results are new rows or their parent menus: Appearance › Windows, Trigger › Toggle, Top Bar › Indicators, Hide/Show Bar and Show/Hide Battery %.
- **The real broker on this desktop** (`command-broker.py guards`) answers exactly one row of each toggle pair. It hides the laptop-display, mirroring, hybrid-GPU, touchpad and touchscreen pairs, because this machine has none of that hardware. Those pairs have not been seen on real hardware.
- `/usr/bin/python3 -B tests/run.py` passes every suite, and `omarchy-plugin-validate` passes.
- **Code review against v1.6.11** (`/mattpocock-skills:code-review`, standards and spec):
  - Round 1 found:
    - one wrong count in `SECURITY.md` ("16 entries they replace"; 14 are replaced);
    - `omarchy-hyprland-toggle-enabled` out of alphabetical order;
    - a dropped space;
    - a group comment that did not mention IPC;
    - this entry, which was still to be written.
    All were fixed.
  - Round 2 confirmed the fixes and found nothing new.
- Live test: the owner upgraded the live installation to 1.7.0 and reported that the tests passed. The shell logged 85 blocked menu rows. Omarchy 4.5 labels `appearance.top-bar` "Menu Bar"; the first test instructions wrongly called it Top Bar.

## 1.6.11 checks — 2026-11-28

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0. Only comments, docstrings and documentation change, apart from the version strings, so the launcher behaves exactly as in 1.6.10.

- This settles the sweep left in 1.6.10. Comments, docstrings, the README, `SECURITY.md` and `UPSTREAM.md` now capitalise these glossary terms wherever they mean the concept: Menu row, Command policy, Policy check, Trusted row, Blocked row, Disabled row, Check command, Block reason, App row and Provider. Each replacement was applied as an exact match that had to occur once.
- A diff check confirmed that no executable line changed except the version strings.
- Left lowercase on purpose:
  - Printed text: the "blocked menu rows" log line this file quotes, report headings, test names, PASS messages and errors.
  - Identifiers and the `provider` field.
  - "a typed policy check" in `command-broker.py`, which means a guard's check.
  - "an unknown provider", because a name nobody reviewed is not a Provider.
  - The Apps provider row, because Apps is not a Provider.
  - The DNS provider.
  - Single-word everyday terms such as answer, result, request, choice and listing.
- `/usr/bin/python3 -B tests/run.py` passes every suite, and `omarchy-plugin-validate` passes.
- Code review against v1.6.10 (`/mattpocock-skills:code-review`, standards and spec):
  - Round 1 found no hard violations and no wrong edits. It found three missed terms in `SECURITY.md` and `README.md`, and one wrong capital ("an unknown Provider"). All four were fixed.
  - Round 2 found nothing new.
- Live test: the owner upgraded the live installation to 1.6.11 and reported that the tests passed.

## 1.6.10 checks — 2026-11-28

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0. Only names and comments change, so the launcher behaves exactly as in 1.6.9.

- This settles the item deferred in 1.6.1. The listing tests' helpers are now `catalogOf` and `loopCatalog`, after the `catalog` parameter of `Listing.js`, and no old name remains. The comment above `MenuCatalog.isVisible` writes "Menu row" and "Provider".
- Also in comments: `PolicyCheck.js` writes "Policy check", "Command policy" and "Menu row" at the top of the file and in two other comments. The comment above `MenuCatalog.refreshAppRows` said Apps was a Provider. It now says Apps is not one, as the glossary does.
- `/usr/bin/python3 -B tests/run.py` passes every suite, and `omarchy-plugin-validate` passes.
- Code review against v1.6.9 (`/mattpocock-skills:code-review`, standards and spec):
  - Round 1 found no hard violations and no missing spec. It found the wrong Provider comment and lowercase terms in `PolicyCheck.js`, and both were fixed.
  - Round 2 found nothing that blocks the release. The changelog heading was corrected, and the comment now says "App rows".
  - Left for a later sweep: other lowercase glossary terms in comments elsewhere in `PolicyCheck.js` and `MenuCatalog.qml`, and in `README.md` and `SECURITY.md`. The log line "blocked menu rows" stays as it is, because this file quotes its output as evidence.
- Live test: the owner upgraded the live installation to 1.6.10 and reported that the live test passed.

## 1.6.9 checks — 2026-11-28

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0. Nothing the launcher does changes: `MenuCatalog.refreshAppRows` is a rename of `mergeAppRows`, and the assignment removed from `startAppAvailability` repeated one a few lines above it, which nothing in between can clear.

- VM search replies: two new catalog phases run the real `VirtualMachines` Process against the fake broker. A valid list is shown. Each of these replies is rejected whole, after a valid list, leaving no VM results:
  - malformed JSON;
  - a non-list;
  - an empty string;
  - more than 128 rows;
  - a wrong kind;
  - a non-string or too-long name;
  - a bad UUID;
  - another connection;
  - a reply past 64 KiB whose first line alone is a valid list.
- Mutation check: removing each validation condition in `VirtualMachines.qml` in turn makes the catalog checks fail. The conditions are the list check, the row limit, kind, name type, name length, UUID, connection, the overflow flag and the 64 KiB read limit. The original file was restored and its checksum confirmed.
- Broker modes: a security test reads the modes from `command-broker.py` (action, app, apps-availability, guards, icons, menus, provider, url, vm-list, vm-open). It checks that none is a Provider name, and that four known modes are found, so a regex that stops matching cannot pass.
- `/usr/bin/python3 -B tests/run.py` passes every suite, including 40 Node tests and every QML phase (CatalogChecks now 16). `omarchy-plugin-validate` passes.
- Code review against v1.6.8 (`/mattpocock-skills:code-review`, standards and spec):
  - Round 1 found no hard violations and no missing spec. Fixed: an empty-string reply got past the tests when the list check was removed, because only the row count was compared. The tests now also require a list, with an empty-string case. The oversized-reply comment was also reworded.
  - Round 2 found nothing new beyond the same comment wording, which was applied as both reviewers suggested.
  - Left as they are: the test-local resolved-path line (the existing style), the test resetting `lastRefresh` to pass the 10-second throttle, and finding modes by a source regex, which the known-modes check guards.
- The release commit was tagged before this entry was written, so the entry follows as a docs-only commit.
- Live test: the owner upgraded the live installation to 1.6.9 and reported that it works well.

## 1.6.8 checks — 2026-11-28

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0. The launcher's runtime files change only in their version strings.

- Settings carry-over: for valid values, the patterns, carried bytes, refusal messages and order are the same as in 1.6.7. A new installer test covers each setting hand-edited into a form the installer cannot read (single quotes, or a space before the colon): the default is installed, the previous file is in the backup, and a warning on stderr names the setting and the backup file's full path. A setting the installed file never mentions still installs its default without a word. A release whose files no longer declare a setting cannot install, and that refusal leaves the plugin and the backups untouched.
- A readable `viModeEnabled` declaration does not warn, although `Launcher.qml` mentions the property in several places; the reviewer checked this on a real installed file.
- `/usr/bin/python3 -B tests/run.py` passes every suite, including the installer tests (8), 40 Node tests and every QML phase. `omarchy-plugin-validate` passes.
- Code review against v1.6.7 (`/mattpocock-skills:code-review`, standards and spec):
  - Round 1 found no hard violations. Fixed: the warning said "the backup above" rather than the backup's path, which could mislead when output is piped; the returned pairs were in the reverse of the table's order; the validator's name; and the shortcut behind "the file mentions the setting" is now commented. The undeclared-setting test also checks that nothing was written.
  - Round 2 found the validator's new name shadowed the installer's own `check()`; it is now `validate`. Round 3 found nothing new.
  - Left as they are: a refused install still ends in a traceback, as in earlier releases; two validators share a json round-trip.
- Live test: the owner upgraded the live installation to 1.6.8 and reported that the tests passed.

## 1.6.7 checks — 2026-11-28

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- Background: the owner remembered Escape going back a level. Every release from 1.0.0 to 1.6.6 closed the launcher on Escape (in vi normal mode) or left insert mode; Omarchy's own menu clears its search on Escape and otherwise closes. The new behaviour was the owner's request.
- Four new UI tests send real Escape key presses through the search field: from Apps with vi on (insert mode first, then back to the top, then close); a search typed in a menu is cleared before going back; two levels back one at a time; and returning to the search a menu was opened from, with its query and selection restored, before closing. Removing the go-back line made two of them fail, and removing the clear-first line made one fail. Existing Escape tests at the top level pass unchanged.
- `/usr/bin/python3 -B tests/run.py` passes every suite, including 40 Node tests, CatalogChecks (14) and UiChecks (19). `omarchy-plugin-validate` passes.
- Code review against v1.6.6 (`/mattpocock-skills:code-review`, standards and spec):
  - Round 1 found no hard violations and no defects. It asked what Escape should do to a search typed in a menu; the owner chose to clear it first, like Omarchy's menu. It also noted untested cases (several levels, a menu opened from search), which now have tests.
  - Round 2 found nothing new.
  - Left as is: two branches of the Escape handler test for the top level, as `goBack()` also does; the chain reads top to bottom.
- Live test: after installing 1.6.7 and restarting the shell, the owner checked that Escape from Setup › Defaults goes back two levels and then closes, that in Learn Escape leaves insert mode, clears the search and then goes back, and that Escape from a menu opened from a search for `capture` returns to that search with its row selected. All passed.

## 1.6.6 checks — 2026-11-28

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- Provider loading runs against a fake broker in four new CatalogChecks tests: a second load waits behind a slow one and then runs; a reply for a menu rebuilt meanwhile is ignored; a failed load sets the issue, is not marked loaded, and is retried on the next visit; entering the fonts menu reloads it while searching does not. Two deliberate breaks, removing the stale-reply check and making the volatile reset do nothing, each made one of these tests fail.
- Every write to `providersLoaded` goes through `markProviderLoaded`, which replaces the map; `providerQueue` is reassigned, never shifted.
- Small behaviour differences, found in review: a request arriving between one load finishing and the next starting now waits behind menus already queued, instead of overtaking them; an unsupported Provider no longer holds up the menus queued behind it; and a second row whose Provider is `apps` in a custom menu now also counts as the Apps menu being live (before, only the row with ID `apps` did). The listing snapshot still matches.
- Icons: `resolve` ignored the removed parameters already, `AppLibrary.iconSource` only computed a value, and the fallback retry produced the same source, so no row can show a different icon or placeholder. The icon cache test passes with the one-argument `resolve`.
- `/usr/bin/python3 -B tests/run.py` passes every suite, including 40 Node tests, CatalogChecks (14), AppAvailabilityChecks (16) and UiChecks (15). `omarchy-plugin-validate` passes.
- Code review against v1.6.5 (`/mattpocock-skills:code-review`, standards and spec):
  - Round 1 found no hard violations and no defects. Fixed: the three copies of the copy-on-write step became `markProviderLoaded`, the `Launcher.qml` comment now says the broker does not check `when` again, and the changelog documents the queue-order and unsupported-Provider differences. Dropping the repeated eligibility check in search was tried and reverted: it would walk the ancestors of every row on each keystroke.
  - Round 2 found nothing new.
  - Left as they are: `entry` as the name of local rows, matching the rest of the file.
- Live test: after installing 1.6.6 and restarting the shell, the owner checked that Appearance › Font lists the fonts, that picking one moves the ✓ when the menu is reopened, that searching `font` lists the choices, and that app icons look as before. All passed.

## 1.6.5 checks — 2026-11-28

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- Behaviour preserved: the listing snapshot is untouched and still matches, and every QML test passes. The check-answer test against the fake broker now compares the catalog's whole `answers` value with the expected maps. A test checks that `answers` holds exactly one map per condition field, in `PolicyCheck.CONDITIONS` order.
- This settles the item deferred in 1.6.0, the unchecked link between `PolicyCheck.CONDITIONS` and the `<field>Results` properties: those properties, and the property names built from strings, are gone.
- The old names `whenResults`, `checkedResults` and `disabledResults` are read and written nowhere. No QML binding or change handler depended on them; the launcher reads the answers when it rebuilds.
- `catalog.broker` gives the path the launcher used to compute, since both QML files are in the plugin's root. The UI tests already compare every dispatched command line with it.
- `/usr/bin/python3 -B tests/run.py` passes every suite, including 40 Node tests, CatalogChecks (10) and UiChecks (15). `omarchy-plugin-validate` passes.
- Code review against v1.6.4 (`/mattpocock-skills:code-review`, standards and spec): no hard violations and no spec findings. Two doc follow-ups were made, to ADR 0001 and this entry. Judgement calls left as they are: `PolicyCheck.parseAnswers("")` serves as the empty answers (it keeps their fields tied to the condition table), and the `broker` local in `Launcher.launch`.
- Live test: after installing 1.6.5 and restarting the shell, the owner checked rows hidden by `when` (Setup › Security › Fingerprint, Stop Screenrecording, Touchpad Haptics) and shown by it (System › Suspend, Hibernate), ticks from `checked` (Setup › Defaults, DNS › DHCP, Update › Channel › Stable), Disabled rows that do nothing when selected (Install › Terminal › Kitty, Ghostty, Install › Browser › Brave), and a search for `kitty`. All passed.

## 1.6.4 checks — 2026-11-28

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- Behaviour preserved: the listing snapshot (29 listings on the saved 4.5 menu) still matches, and every QML test passes unchanged. The visibility test for chains of links moved from the model tests to the listing tests, with the same assertions.
- Dead code: every removed name was grepped across QML, JS, tests and tools with any receiver. A first pass that searched only some receiver names missed `isDisabled`, which `tests/CatalogChecks.qml` calls on a second catalog; the suite failed, and that function was kept.
- Omarchy 4.5's `MenuModel.js` still has the removed helpers, but with changed signatures (`displayRow` and `labelFor` now take `disabledResults`), so ours were 4.0.3 copies.
- `/usr/bin/python3 -B tests/run.py` passes every suite, including 40 Node tests, AppAvailabilityChecks (16), CatalogChecks (10) and UiChecks (15). `omarchy-plugin-validate` passes.
- Code review against v1.6.3 (`/mattpocock-skills:code-review`, standards and spec): no hard violations and no code findings. Two changelog wording fixes were made. Judgement calls left as they are: the repeated `when` test and the hop-capped link walk in `visibleHere` (kept as upstream wrote them; merging the two link walks was out of scope), its internal `depth` parameter, and a lowercase "provider" in one comment.
- Live test: after installing 1.6.4 and restarting the shell, the owner reported that the tests passed.

## 1.6.3 checks — 2026-11-28

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- Behaviour preserved: every QML test is kept and passes unchanged. That includes the 16 app-availability phases against the real broker (races, the watchdog, batch limits, Unicode IDs, invalid replies, a `__proto__` app) and the check-answer phase against the fake broker. The listing snapshot still matches, now with its app rows built by `AppCatalog.rows`.
- New Node tests: check-answer parsing (IDs with colons, unknown tags, junk lines), batch limits and the reply byte budget (measured as the broker's ASCII-escaped JSON), reply validation, failed batches with a `__proto__` ID, and which app rows are listed with which warning.
- The installer records the new 1.6.3 file set, and older backups still restore. The installer and test-runner file lists match.
- `/usr/bin/python3 -B tests/run.py` passes every suite, including 40 Node tests, AppAvailabilityChecks (16), CatalogChecks (10) and UiChecks (15). `omarchy-plugin-validate` passes.
- Code review against v1.6.2, standards and spec:
  - Round 1 found no defects. Its small findings were fixed: two input fallbacks nobody asked for were dropped, tests use the exported limits and measure the real reply size, `withUnchecked` got its own test, a local was renamed, an unused export was dropped, and the App row glossary entry was reworded.
  - Round 2 found nothing new. One round-1 fix was then reverted: sharing one set of app rows between two publishes would let the merge write `order` into rows the catalog already held, and would skip a redraw that 1.6.2 did. Each publish builds its own rows again, with a comment saying why.
  - Round 3 reviewed that revert and found no remaining or new findings on either axis.
  - Kept as is: `appAvailability` is reset to a plain object; only the null-prototype copies are ever read.
- Live test: after installing 1.6.3 and restarting the shell, the owner reported that the live test passed.

## 1.6.2 checks — 2026-11-28

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- Behaviour preserved: the listing snapshot test now builds its two font rows with the real `MenuModel.providerRows` instead of a hand-made copy, and every listing still matches. Only the font rows' `action` changed in the snapshot (to empty); every recorded request is unchanged, which a script checked when the snapshot was edited.
- Power profiles: Omarchy 4.5.0-3's default menu (byte-identical to the test fixture) has no row using the `power-profiles` provider, and `CommandPolicy.json` trusted none, so the removed code could not run. Omarchy's power panel sets power profiles itself.
- `tests/security_test.py` checks that the broker, `MenuModel.js` and the providers trusted by `CommandPolicy.json` (other than `apps`) name the same providers. Existing broker tests still cover font choices: a listed value only, no option prefix, no shell interpretation.
- `/usr/bin/python3 -B tests/run.py` passes every suite, including 33 Node tests, CatalogChecks (10) and UiChecks (15). `omarchy-plugin-validate` passes.
- Code review against v1.6.1, standards and spec:
  - Round 1 found no defects or hard violations. A guard in `mergeProviderRows` that looked redundant is needed (without it an unknown provider would empty its menu), so it gained a comment. `UPSTREAM.md` now records the new local `MenuModel.js` change.
  - Round 2 found nothing new. Remaining judgement calls, left as they are: provider names live in three places (kept equal by the test above), the pre-existing `slugify` pass-through in `MenuCatalog.qml`, and the font description now living with its provider rather than in `MenuDescriptions.js`.
- Not run: a live test in the running shell.

## 1.6.1 checks — 2026-11-27

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- Behaviour preserved:
  - Before the change, `tests/record_listings.py` (an offscreen probe of the real `Launcher.qml`) recorded 29 listings from the 1.6.0 launcher, 272 results in all.
  - Run again on the final 1.6.1 code, it produced byte-identical output.
  - `tests/listing.test.cjs` rebuilds the same inputs in Node and matches those listings.
  - Their requests were derived from 1.6.0's `launch()` and `enterMenu()` logic (ported) and converted to 1.6.1's request shapes.
  - In review, an independent port of 1.6.0's listing and dispatch ran 19,500 cases across every menu, 26 searches, five sets of answers and several VM states. None differed except the link fix.
- Link fix:
  - Tests cover a link to a blocked menu, to a submenu of a blocked menu, and to a submenu of a menu hidden by `when`.
  - The fix was incomplete when first reviewed: it missed links to submenus. With the destination check removed, the submenu tests fail.
  - `enter` requests name the final menu, also for chains of links.
- What is listed (search priority, scope, `when`, VMs, URLs, the calculator, disabled rows, descriptions) is now tested in Node. The UI tests check one end-to-end dispatch per request kind, comparing the whole argument list, and that selecting a disabled row does nothing.
- The broker refuses actions for disabled rows. It does so when the row's `disabled` check holds and when it can't be answered, including after a timeout (`tests/security_test.py`).
- The catalog's test of check answers runs against a fake broker with fixed answers, junk lines and an unanswered row. It fails if one condition's answers are dropped. Another test checks that every condition in `PolicyCheck.CONDITIONS` has a matching `<field>Results` property.
- The installer's and the test runner's file lists must match. That test fails when `Listing.js` is left out of either.
- `/usr/bin/python3 -B tests/run.py` passes every suite, including 33 Node tests, CatalogChecks (10) and UiChecks (15). `omarchy-plugin-validate` passes.
- Code review rounds:
  - Round 1 found the incomplete link fix and seven judgement calls. The owner chose to fix them all, plus five items deferred from earlier releases.
  - Round 2 found no defects. An independent v1.6.0 rebuild compared what 30,450 selections do and found no difference. Its three small judgement calls in `Listing.js` were fixed.
  - Round 3 found no defects. An old-against-new comparison of `Listing.js` over 1,660 cases found no difference.
  - Deferred to the next release: the test helpers `menuOf` and `loopMenu` in `tests/listing.test.cjs` still use the old name for the catalog value, and the comment in `MenuCatalog.qml` above `isVisible` writes "menu row" rather than the glossary's "Menu row".
- Live check: the owner installed the release candidate and ran `omarchy-restart-shell`. The header showed "Omarctalia Launcher 1.6.1", and the shell log showed 113 blocked menu rows. All the checks passed: browsing the main menus, searching for chrome, kitty, reboot and 1+2 (copied), reapplying a font, launching an app, disabled Install rows, and Back with its restored selection.

## 1.6.0 checks — 2026-11-27

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- `/usr/bin/python3 -B tests/run.py` passes every suite, including the new broker check tests, the policy correspondence test (344 entries, 27 reviewed check commands, all used), 8 policy-check Node tests, the CatalogChecks (8) phase that runs the real broker and checks that `when`, `checked` and `disabled` answers all arrive (it fails when `disabled` answers are dropped), and the UiChecks (12) disabled-row phase. The code review of 1.6.0 found two cases where the translation from menu text did not follow bash: `&&` before `||` inside `[[ ]]`, and a quoted `~`. It also found that an unquoted pattern on the right of a comparison was read as literal text. All three are fixed and tested, and no entry was affected. The fixes were reviewed again. That review corrected the description of the screen-recording status check, which the owner kept as a documented exception, and its minor findings were fixed. A third review found no defects or behaviour changes. Its remaining judgement calls are deferred to the next release: an import placement in `tests/policy_test.py`, the unchecked link between `PolicyCheck.CONDITIONS` and the `<field>Results` properties in `MenuCatalog.qml`, and a catalog test that depends on this machine's menu.
- `omarchy-plugin-validate` passes.
- The policy update came from `tools/propose_policy.py` and was then reviewed. 88 entries changed, all in condition fields only. No command, argument list or provider changed. The trusted-row list gains 84 rows and loses none.
- Script review: each command these rows run or check was compared between the Omarchy 4.0.6 and 4.5.0-3 packages from the pacman cache.
  - Of the action scripts, 24 changed. They were read along the code path each row uses:
    - `omarchy-capture-screenrecording`
    - `omarchy-default-browser`, `-editor` and `-terminal`
    - `omarchy-install-ai-t3-code`, `omarchy-install-browser` and `omarchy-install-dev-env`
    - `omarchy-install-gaming-battlenet`, `-lutris`, `-steam` and `-xbox-controllers`
    - `omarchy-install-preinstalls`
    - `omarchy-install-service-1password`, `-dropbox`, `-nordvpn`, `-once` and `-spotify`
    - `omarchy-launch-floating-terminal-with-presentation`
    - `omarchy-remove-ai-t3-code` and `omarchy-remove-dev-env`
    - `omarchy-setup-direct-boot`, `omarchy-shell`, `omarchy-system-factory-reset` and `omarchy-windows-vm`

    The other 16 action scripts are unchanged from 4.0.6.
  - Of the check commands, these were read in full on the code path their arguments use:
    - New in 4.5: `omarchy-hw-aarch64-apple`, `omarchy-hw-x86`, `omarchy-network-wifi-connected` and `omarchy-sleep-disabled`.
    - Changed: `omarchy-capture-screenrecording --status`, `omarchy-default-agent`, `-browser`, `-editor` and `-terminal` with no arguments, `omarchy-hibernation-available`, and `omarchy-hw-fingerprint`, `-hybrid-gpu`, `-laptop`, `-touchpad` and `-webcam`.
    - Unchanged, with their no-argument or approved-argument paths confirmed: `omarchy-channel-current`, `omarchy-dns`, `omarchy-hw-dell-xps-haptic-touchpad`, `omarchy-hw-touchscreen`, `omarchy-sudo-docker --configured`, `omarchy-theme-extras` and `omarchy-toggle-enabled`.
    - The helpers these call: `omarchy-hw-platform`, `omarchy-hw-match`, `omarchy-version-channel`, `omarchy-cmd-default-browser` and `omarchy-capture-webcam-list`.
  - Besides the 84 restored rows, supporting `&&` makes four rows with unchanged text appear where their conditions hold. They are touchpad haptics on a Dell XPS (three rows), which only change a haptics level, and factory reset on Btrfs.
  - Each approved check command only reads state for the arguments approved, except `omarchy-capture-screenrecording --status`. That one creates its runtime directory and lock file, and cleans up the audio modules of a recording that died (see `SECURITY.md`).
  - `dell-xps-touchpad-haptics get` is the check behind the three Dell XPS rows. It comes from the `omarchy` package repository, and Omarchy installs it on Dell XPS machines. It is not installed here or in the pacman cache, so it could not be re-read. Its approval dates from 1.1.
  - Notes:
    - `omarchy-install-service-once` now runs ONCE's interface with `sudo`.
    - T3 Code is now the vendor's self-updating AppImage.
    - Factory reset needs a sudo password and a typed `reset`. Its prompt does not say that `/var/log` is wiped or that the factory snapshot is changed in place.
  - Concern: PHP, Laravel and Symfony now install third-party prebuilt PHP binaries. Those three rows are held.
- Live check: the first live test showed no Suspend or Hibernate. The shell, started before the 1.5.2 test install, was still running cached older launcher code. 1.6.0 therefore adds a version to the launcher header. After `omarchy-restart-shell`, the owner saw "Omarctalia Launcher 1.6.0" and confirmed each item:
  - Suspend and Hibernate are listed.
  - Every default browser is listed, with Brave ticked.
  - The Kitty and Ghostty Install rows are dimmed and ticked, and Enter does nothing on them.
  - Reset Computer is listed.
  - Everything else works.

  The count of blocked rows was first logged with `console.info`, which the shell drops, so it now uses `console.log`. After that change and the restart, the shell log showed "113 blocked menu rows (not approved by the command policy)".
- Broker answers on this machine match its state: Btrfs root (Reset shown), kitty and ghostty installed (their Install rows disabled), vim and Firefox absent (selectable), Brave default (Chromium and Firefox unticked). A full evaluation takes 1.85 s, down from 2.9 s.

## 1.5.3 checks — 2026-11-27

Fixes from the Matt Pocock code review of 1.5.2 (`v1.5.1...v1.5.2`). Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- `/usr/bin/python3 -B tests/run.py` passes every suite, including 7 policy-check and 7 model Node tests and the CatalogChecks (7), PolicyFailureChecks (2) and UiChecks (11) QML phases.
- `omarchy-plugin-validate` passes.
- New regression tests: a link to the Omarchy 4.5 Apps row loads, both in Node (`tests/policy.test.cjs`) and through the real catalog (`CatalogChecks.qml`). Both failed on the 1.5.2 code.
- Links to an action row, to a non-Apps provider row, and to an `apps` row whose provider was overridden are still rejected.
- With an extra retired file added to `install.py`, the installer tests fail.
- Behaviour is otherwise unchanged from 1.5.2. Every row's ID, kind, blocked state, block reason and action are identical in the saved Omarchy 4.5 menu, and in the installed menu with and without the owner's custom menu: 161 trusted and 197 blocked.
- The Matt Pocock code review of 1.5.3 (`v1.5.2...` the release commit) found no defects. Its documentation finding, this section's missing checks, is fixed here.
- Live check: the owner installed the release candidate with `install.py`, tried it in the live shell, and reported that it looks good. Correction (1.6.0): the shell had not been restarted since 21:24, before the 1.5.1, 1.5.2 and 1.5.3 installs, so this check most likely ran older cached launcher code. 1.5.3 is covered by the automated suites, which load the files fresh, and its code is part of 1.6.0, which was checked live after a restart.

## 1.5.2 checks — 2026-11-27

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- `/usr/bin/python3 -B tests/run.py` passes every suite: 52 availability tests, the policy correspondence test (344 entries), 7 model and 6 policy-check tests, broker/security, calculator, URL, VM and installer tests, and the CatalogChecks (6), IconChecks (2), AppAvailabilityChecks (16), IconFailureChecks (2), PolicyFailureChecks (2) and UiChecks (11) QML phases.
- Behaviour is unchanged. The trusted-row list was recorded with the 1.5.1 code before the refactor, and the new policy check reproduces it exactly: 161 trusted, 197 blocked, with and without the owner's custom menu.
- Mutation checks: deleting the Reboot policy entry fails the trusted-row test, a mistyped Reboot argument list fails the correspondence test, and dropping the 1.0 file set fails the installer history test.
- Writing the correspondence test showed the original guard rules read `[[ -f a ]] && [[ -f b ]]` as one file test. No approved entry relied on that, and the test's rules now refuse it.
- A missing command policy hides every row with commands and sets the launcher issue (PolicyFailureChecks).
- `omarchy-plugin-validate` passes.
- Live check: the owner installed the release candidate with `install.py`, tried it in the live shell, and reported that everything looks the same as 1.5.1. Correction (1.6.0): the shell had not been restarted, so this check most likely ran older cached launcher code. 1.5.2 is covered by the automated suites, and its code is part of 1.6.0, which was checked live after a restart.

## 1.5.1 checks — 2026-11-27

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- `/usr/bin/python3 -B tests/run.py` passes every suite: 52 availability tests, 9 model tests, broker/security, calculator, URL, VM and installer tests, and the CatalogChecks (6), IconChecks (2), AppAvailabilityChecks (16), IconFailureChecks (2) and UiChecks (11) QML phases.
- The installed Omarchy 4.5 default menu now has descriptions for every row, and the model test passes on this host again.
- New tests: the Apps row stays visible with Omarchy 4.5's dock action and ignores user-supplied actions there. QML and broker policy copies are identical. Reviewed rows have exact argument lists. Session actions dispatch by ID.
- Before the colour fix, UI tests on Qt 6.12 resolved `Color` to Qt's own type and logged 22 binding errors. Qualified `Commons.Color` bindings log none, and the theme-switching assertions pass.
- `omarchy-plugin-validate` passes.
- The scripts behind each approved row were read: `omarchy-system` (it accepts only logout/reboot/shutdown), `omarchy-bar position` (it validates the edge), `omarchy-branding-about`, `omarchy-branding-screensaver` and the fonts provider scripts. This is not a security audit.
- With the reviewed policy, 197 of 358 executable rows in the installed default menu remain blocked (212 before). Apps and Appearance are visible with or without the personal override.

Live check, 2026-11-27: the owner installed the release candidate with `install.py`, tried it in the live shell, and reported that it works well. Correction (1.6.0): the shell had been running since 21:24, before this 21:56 install, so this check most likely ran older cached launcher code. 1.5.1 is covered by the automated suites, which load the files fresh, and its code is part of 1.6.0, which was checked live after a restart. Live Wayland focus, multiple displays and suspend/resume were not specifically tested.

## Revised unreleased TryExec candidate — 2026-10-08

Prepared against `15853b0e8a0aa953face324e69b3b822cb91a398` (v1.4.1),
revised after an independent CHANGES_REQUIRED review. Proposed release is **v1.5.0**;
manifest/version remains unchanged pending separate release preparation.

`/usr/bin/python3 -B tests/run.py` passes the complete product suite:

- 52 focused Python availability tests cover exact absolute/system-name lookup,
  literal spaces/escaping, no execution or expansion, symlinks/Stow, precedence and
  masking, per-ID special-file/replacement/growth rejection, deadlines and limits.
- Healthy bystanders survive invalid IDs/filenames, unreadable relevant subtrees,
  stray cycles, deep nesting, oversized unrelated trees/sources, excess roots and
  odd application roots. Empty, relative and trailing-colon XDG elements are ignored.
- A Gio differential fixture covers empty TryExec, unrelated invalid UTF-8,
  boolean variants, duplicate keys, repeated groups and a 300 KB desktop file.
  PyGObject/Gio is test-only; this differential case explicitly skips if unavailable.
- Fifteen QML availability cases (sixteen reported phases) run the actual broker
  in disposable fixtures: both discovery paths, real add/remove events, metadata,
  batching/Unicode, stale responses, duplicate coalescing, snapshot retention,
  pending/queue ordering, whole-query refusal fallback and preservation of earlier
  successful filters. A real shortened watchdog terminates a delayed fixture
  process and tests the next refresh. Poisoned environment assertions execute in
  the real QML child; all source-injection anchors are checked before replacement.
- Second-review regressions verify root integrity/I/O errors never expose lower
  definitions; unreadable/broken/self-loop prefix siblings preserve valid same-root
  apps and override masking. Ten near-1 MiB entries followed by a small app remain
  healthy past the old aggregate cap. Total reads remain bounded by the maximum
  128 requests and independent 1 MiB limits (plus one growth-detection byte each).
- Previously unavailable apps become unchecked after total-query failure, matching
  the accepted advisory fallback. UI app fixtures are isolated from installed apps;
  Enter-during-pending does not depend on Chromium. Missing PyGObject yields an
  explicit differential skip reason.
- A pre-existing intermittent fixture failure was traced to the deliberate
  QueryRefusal marker entering native-discovery batches. That marker is now
  NoDisplay in the isolated catalog while remaining explicit in shared-model
  fault tests. Five consecutive focused QML runs pass; failure-only diagnostics
  identify the case if any future assertion fails.
- Existing security/dispatch/policy, six Node model cases, calculator, URL, VM,
  installer/rollback, catalog (five phases), icons (two), icon failure (two) and
  UI/key-event tests (eleven phases) pass. Enter during revalidation still dispatches
  the selected app. The deliberately failing QtTest runner sentinel is rejected.

Read-only real-catalog differential:
`/usr/bin/python3 -B tests/app_availability_test.py --real-catalog`
examined 105 desktop IDs, compared 102 Gio definitions and found **zero relevant-
field mismatches**. Gio rejected three definitions; none were advertised as available
or without a requirement by the helper. This comparison covers relevant fields,
not every Gio visibility rule or launch behavior. No application is executed.

Python AST/JSON checks, Omarchy manifest validation and whitespace pass. QML lint
uses `/usr/lib/qt6/bin/qmllint`; Quickshell exit-status/environment type-metadata
warnings are interpreted alongside real QML execution. Gitleaks source/history
scans use redaction. Exact check logs and protected-tree snapshots are kept outside
this product repository in local review evidence.

CommandPolicy, application dispatch, manifest and HEAD remain unchanged. Installed
Omarctalia and dotfiles content/link snapshots are unchanged. All fixture writes,
installer operations and model edits use temporary test directories. No deployment,
production app interaction, commit, tag, push, release or marketplace submission
occurs. Visual validation of an installed release remains a separate supervised step.

The earlier candidate's whole-batch refusal, strict unrelated-field parsing and
empty pending list were rejected and replaced. Availability is advisory: initial
candidates and failed query batches retain pre-feature visibility with diagnostics.
Per-ID uncertainty omits only the affected ID. State may change after observations;
there is no batch-wide atomic snapshot. Bounds, same-root ambiguity and inaccessible
relevant metadata can still omit an individual app. Linux O_PATH and /proc are
required; kernel uninterruptible I/O cannot be eliminated by userspace deadlines.

## 1.4.1 checks

Full regression suite and Omarchy manifest validation pass. Added actual result-delegate checks for literal markup in names and descriptions, upgrade tests for disabled/session VM connections, and restore tests for all three historical runtime file sets. Historical restore preserves newer files and rejects unknown file lists. Icon discovery now uses an external timeout.

Validated on 2026-09-11 with Omarchy 4.0.3-1 and Quickshell 0.3.1.

- Omarchy manifest validation passes.
- Six model tests pass, including JSONC parsing, partial overrides, and linked-menu visibility.
- Catalog QML tests pass for recovery, presentation overrides, and rejection of altered action/when/checked/provider fields.
- Broker tests reject unknown commands, option/path injection, and invalid dynamic choices. Shell metacharacters remain literal arguments. Poisoned PATH and shell startup-hook tests pass.
- Real QML icon decoding/cache/error-preservation and UI keyboard/search/theme tests pass offscreen. Action dispatch is mocked; no selected applications or administrative commands run in tests.
- Installer, vi preference preservation, rollback, and edit-conflict protection tests pass.
- Read-only broker guard enumeration completed against the installed system.

The former generated-shell guard and arbitrary shell-supervisor tests were removed together with those execution paths. This is not a security audit. Live Wayland focus, multiple displays and suspend/resume are not exhaustively tested. See SECURITY.md for intentionally unsupported menu operations.

## 1.1.1 checks

Added checks for linked roots/files/directories, named pipes, icon entry/byte/traversal budgets, immutable image snapshots, helper output overflow, timeout, and descendant process cleanup. Real QML PNG decoding, cache preservation after budget failure, and navigation/theme tests are rerun for this version.

## 1.1.2 checks

Added menu owner/type/mode/size, symlink/FIFO, growth-during-read and hard-deadline tests. Installer tests now cover linked target/backup/snapshot paths, linked files, FIFOs, oversized existing files, target-directory replacement during publication and backup-directory replacement during snapshot creation. Writes remain on retained descriptors and outside sentinel files stay unchanged. The actual installed default and custom menus both pass the broker checks. Full QML and existing regression suites are rerun.

## 1.3.0 checks

Read-only discovery found the user's running VM on qemu:///system. Added mocked broker checks for stopped/running/paused/transitional states, rejected UUIDs and remote URIs, catalog limits, and fixed console argv. UI tests cover VM-name/alias search, category scope, status text, and dispatch. No real VM was started, resumed, or restarted by tests.

## 1.4.0 checks

Added URL recognition, limits and rejection tests plus mocked broker/UI dispatch checks. Query strings, fragments and shell-like URL text remain a single argument. The complete suite passes; no real browser navigation is performed by tests.
