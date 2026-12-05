# Execution boundary

The marketplace review for submission #6377 identified automatic shell evaluation of shared menu data, ambient executable lookup, and arbitrary selected action strings. Version 1.1.0 removes these paths.

`CommandPolicy.json` contains fixed executable/argument lists and typed guards derived from the installed Omarchy 4.0.3 menu snapshot, with individually reviewed Omarchy 4.5 updates. QML reads the same file and judges each Menu row with `PolicyCheck.js`. If the file is missing or malformed, every row with commands, conditions or a Provider stays hidden. Incoming executable fields (`action`, `when`, `checked`, `provider`, and Omarchy 4.5's `disabled`) must exactly match the policy for their item ID; no tokenization or shell interpretation of incoming menu data occurs. Presentation-only overrides remain supported. The policy is never regenerated from shared menu input. `tools/policy_rules.py` holds the reviewed translation from menu text to argument lists and typed checks. `tests/policy_test.py` checks offline that every entry matches it.

The broker accepts operation names and identifiers, not command strings. It looks up fixed argument lists itself. Only Provider Choices (fonts, language codes and kernel names) can parameterize those operations; values must appear in a freshly queried list and cannot start with an option prefix or contain control characters. A language code must also match `[a-z]{2,3}(-[A-Z]{2})?`, so it can never be one of `omarchy-language`'s own words (`list`, `locale`, `seed`). A kernel name must match `[a-z0-9][a-z0-9@._+-]*`, the characters of an Arch package name. Desktop application IDs are checked for option/path/control-character abuse and only launch after selection.

QML invokes `/usr/bin/python3 -I` and `/usr/bin/timeout`. The broker invokes absolute `/usr/bin` executables with PATH fixed to `/usr/bin` and shell/Python startup hooks removed from the child environment. Some installed Omarchy commands internally use shells or request privileges; those remain trusted system programs and are only selected through the fixed policy. Terminal-wrapper command arguments are fixed, quoted strings from the policy, not shared menu text. This is not a sandbox for system commands or installed desktop applications.

Only typed availability checks run automatically. They read state, apart from the one reviewed exception described below. A typed check is one of these:
- a package, command or path test;
- the exit status of a fixed Check command;
- a comparison of that command's output with a literal value;
- `not`, `all` or `any` of other checks.

Output comparisons follow bash: only trailing newlines are dropped, and the command's exit status is ignored. The original 1.1 `equals` form keeps its stricter meaning: the command must succeed and its trimmed output must match.

Check commands come only from `REVIEWED_CHECKS` in `tools/policy_rules.py`, which lists the exact arguments of each command reviewed as only reading state. The one reviewed exception is `omarchy-capture-screenrecording --status`, the check behind Stop Screenrecording, which Omarchy's own menu and bar also run. It creates its runtime directory and lock file if they are missing. When `XDG_RUNTIME_DIR` is unset, it also restricts its fallback directory to the user (`chmod 700`). If a recording has died but left its process file behind, it also unloads the PulseAudio modules that recording loaded and deletes their list. It starts, stops and notifies nothing. One program can both read and change state, such as `omarchy-bar get` and `omarchy-bar set`, so approval is per argument list. Conditions that need pipes, arithmetic, filename patterns or unreviewed commands are unsupported. Each distinct command runs once per evaluation.

A check that cannot be answered, because it is unsupported, times out or fails, reports nothing. The launcher then hides a `when` row, omits a checkmark, and keeps a `disabled` row disabled. Query failures do not run a fallback shell expression. The broker and policy are part of the plugin's trusted code; another process able to modify the plugin itself is outside this boundary.

## Compatibility limits

These compound actions are currently hidden pending explicit typed implementations:

- Color picker (`trigger.capture.color`)
- Background and unlock selectors (`appearance.background`, `appearance.unlock`). They are still compound and have no policy entry; since 1.7.0 neither do their Omarchy 4.0 IDs (`style.background`, `style.unlock`). The theme selector (`appearance.theme`) is approved from 1.8.0.
- Night-light and XCompose config/edit-and-restart flows (`setup.config.hyprsunset`, `setup.config.xcompose`)
- Ollama hardware-dependent installer (`install.ai.ollama`)

Unsupported conditions still hide plugin removal, Chromium account setup, Phoenix installation, and webapp/TUI removal entries. Use the stock Omarchy menu for these. Missing checked-state support only omits the checkmark.

## Omarchy 4.5 status

Version 1.6.0 requires Omarchy 4.5 or later. Policy entries are keyed by row ID, and approving a row's 4.5 text replaces its 4.0 text.

- Version 1.5.1: Logout, Reboot and Shutdown run `omarchy-system logout|reboot|shutdown`. Font, bar position and About/screensaver branding rows are approved under their `appearance.*` IDs. The Apps provider row ignores any `action`, because the launcher enumerates applications natively; Omarchy 4.5 gives that row a dock action.
- Version 1.6.0: 84 rows whose command was already approved get their Omarchy 4.5 conditions, including Suspend, Hibernate, the default browser, terminal and editor choices, and most Install and Remove rows. The scripts these rows run and check were compared between Omarchy 4.0.6 and 4.5.0-3, and the changed ones were read (see `VALIDATION.md`). Selecting a default app that is not installed now installs it in a terminal, as in Omarchy's own menu. Touchpad haptics (Dell XPS) and factory reset (Btrfs) also appear where their conditions hold. Factory reset asks for a sudo password and requires typing `reset` before changing anything.
- Version 1.7.0: 28 rows that Omarchy 4.5 renamed or split into On and Off pairs keep their already-approved command and get their new conditions: Hide/Show Bar, Battery %, Window Gaps, 1-Window Ratio, Stay Awake, Notifications, Nightlight, Screensaver, Crash Capture, the laptop display and mirroring, the hybrid GPU, touchpad and touchscreen. Their conditions needed new Check commands, each read and approved by exact arguments: `omarchy-hyprland-toggle-enabled` and three more `omarchy-toggle-enabled` flags (file tests), `omarchy-bar get omarchy.power showPercentage` (jq over `shell.json`), `omarchy-shell notifications isDnd` (the shell returns a property), `omarchy-toggle-nightlight --status` (exits before toggling) and `grep -q` on `/etc/supergfxd.conf`. The 14 entries they replace were removed, as were `style.background` and `style.unlock`; none had a row in the 4.5 menu.
- Version 1.8.0: 32 Appearance and Trigger rows with new commands, each read before approval, and the Dock menu with its `when` condition. Theme and Clipboard History summon the shell's own picker and clipboard panels (`omarchy-shell shell summon …`). The others set one user setting each, in `shell.json` or a Hyprland toggle file, and restart hyprctl or the shell where needed: `omarchy-bar background|set omarchy.clock format`, `omarchy-hyprland-corners`, `omarchy-hyprland-window-transparency`, `omarchy-dock autohide|position`, `omarchy-hyprland-workspace-layout-default` and `omarchy-toggle-animations`. None needs root or the network. Their conditions use the same programs' read-only forms (no value, or `get`), each read and approved by exact arguments, plus `omarchy-hyprland-workspace-layout-current`. The stacked clock rows stay Blocked rows: their `$'…'` arguments are refused by the policy rules. 20 entries with no row in the 4.5 menu were removed: the 19 Omarchy 4.0 `style` and `style.*` entries, and `trigger.toggle.workspace-layout`.
- Version 1.9.0: 17 Setup rows. The 12 new agent rows run the already-approved `omarchy-default-agent` with a new argument. An agent that is not installed is installed with mise from Omarchy's own declaration in `/etc/mise/conf.d/omarchy-tools.toml`, which the `omarchy-settings` package owns, as for the 13 agents approved before. The declarations include npm packages, GitHub release binaries through aqua (Antigravity, Ori), and prebuilt archives from the vendors' own download servers (Kiro CLI, Devin CLI). The 2 dictation rows run `omarchy-default-dictation`, which opens `omarchy-install-dictation-superwhisper|voxtype` in a terminal. Those install `superwhisper-bin` or `voxtype-bin` from Omarchy's own package repository, with sudo. Voxtype also downloads its speech model and enables its user service. Their checkmark uses `omarchy-default-dictation` with no arguments, which reads one file. Keyboard Layouts and Input Methods open Omarchy's typing picker, which edits the input configuration (reloading Hyprland for layouts) and installs nothing. Git runs `omarchy-setup-git` in a terminal: it sets the global git name and email, fills the matching `~/.XCompose` shortcuts and restarts XCompose, and offers `gh auth login`. `setup.default.agent.gemini` and `install.ai.dictation` were removed; neither has a row in the 4.5 menu.
- Version 1.10.0: 17 Install, Remove and Setup rows, and the Remove › Dictation menu updated to 4.5, where it has no command. Every script was read before approval:
  - Notion, Slack and Amp Desktop run the already-approved `omarchy-install-and-launch`; Claude Desktop runs `omarchy-install-ai-claude`. Each installs its package with sudo from Omarchy's own repository and opens the app.
  - Microsoft installs six web apps with `omarchy-webapp-install`, whose icons come from the same jsDelivr icon set as the approved Spotify web app.
  - Microsoft's remove row deletes the six web apps with `omarchy-webapp-remove`. The other app remove rows uninstall with sudo through `omarchy-pkg-drop`, and most then delete the app's own settings and caches under `~/.config`, `~/.cache` or `~/.local/share`. The scripts name the directories of the matching command-line tools (the Amp, Claude Code, Codex and Grok CLIs) that they leave alone.
  - Details that differ by row:
    - 1Password also removes `1password-cli`, and its Chromium extension file under `/usr/share/chromium/extensions` with sudo.
    - LM Studio deletes `~/.lmstudio`, and also any other directory that `~/.lmstudio-home-pointer` names, refusing only `/` and the home directory.
    - Ollama stops its system service and deletes `/var/lib/ollama` (with sudo) and `~/.ollama`, which hold every model it pulled.
    - Superwhisper disables its user service and panel plugin, and removes only the links its setup made. It keeps preferences, history and models.
    - Grok Bot also deletes `~/.grokbot`.
    - Voxtype deletes `~/.config/voxtype` and `~/.local/share/voxtype`.
    - Each dictation removal clears the saved backend only if it was that backend, and restarts hyprctl. Superwhisper's also restarts Fcitx if it is running.
  - SSH Agent setup enables the user unit `gcr-ssh-agent.socket` and writes `SSH_AUTH_SOCK` to `~/.config/environment.d/90-gcr-ssh-agent.conf`. Its remove row deletes that file, disables the socket, stops the service and unsets `SSH_AUTH_SOCK` in the user manager. Neither uses sudo. Their condition uses `systemctl --user -q is-enabled gcr-ssh-agent.socket`, approved by exact arguments; it only reports unit state.
  - As in Omarchy's menu, nothing asks for confirmation before a removal, apart from the sudo password the package removal asks for.
- Version 1.11.0: the 4 stacked clock rows held in 1.8.0. They run `omarchy-bar set omarchy.clock verticalFormat VALUE`, which passes the value to the shell as a JSON string (`jq --arg`), like the approved `format` rows. Their checkmark uses `omarchy-bar get omarchy.clock verticalFormat`, which reads `shell.json` with jq, approved by exact arguments. `tools/policy_rules.py` now decodes bash's `$'…'` quoting for these values. It accepts only the `\n`, `\'`, `\"` and `\\` escapes, and only as a command's last word after plain words, or as the whole right-hand side of a `[[ ]]` comparison. Anything else with `$'` is still refused, and the tests compare the decoder with bash.
- Version 1.11.1: the policy rules read each command word the way bash and the broker would, and refuse it where they would differ. Outside quotes, words bash would expand are refused (`~`, `*`, `?`, `[ ]`, `{ }`, `( )`, `$`, backslashes), as are unbalanced quotes, whitespace other than spaces and tabs, and control characters. A leading `$HOME/` or `~/`, which the broker expands in every argument, is allowed only as `"$HOME/…"` or `~/…`, the forms bash expands the same way. No policy entry changed.
- Version 1.12.0: Setup › Language, through a new `languages` Provider. It lists with `omarchy-language list`, reads the current code with `omarchy-language`, and sets one with `omarchy-language CODE`, the same commands Omarchy's own menu uses. Setting a language writes `~/.config/omarchy/language` and `~/.config/uwsm/env.d/50-omarchy-language`, sets `LANG` in Hyprland, seeds an input method for Chinese, Japanese or Korean unless one is already set up, and restarts the shell. If the locale isn't generated yet, it runs `omarchy-locale-generate CODE` as root. That runs without a password through `omarchy-settings`' sudoers rule, or else after a polkit prompt. The helper takes only a code, checks it against its own pattern, and reads the locale from the packaged registry, so nothing the caller passes reaches `locale.gen` or `localedef`.
- Version 1.13.0: Update › Kernel, through a new `kernels` Provider. It lists with `omarchy-kernel list` (the `pkgbase` of each module tree in `/usr/lib/modules`), reads the default with `omarchy-kernel get` (empty when the first matching boot-order pattern is a wildcard, or none matches; then nothing is ticked), and sets one with `omarchy-kernel set NAME`, the same commands Omarchy's own menu uses.
  - `set` refuses a kernel that isn't installed, and refuses while Direct Boot is on. Otherwise it runs itself as root through `pkexec`, which asks on screen when the polkit policy requires it. As root it pins `PATH` and takes a lock. It rewrites `BOOT_ORDER` in `/etc/default/limine` with the kernel first, rebuilds that kernel's boot entry with `limine-mkinitcpio`, and checks that the kernel now leads the boot menu. If any step fails, it restores the old file and menu order.
  - It then marks a reboot as required. Nothing changes until the next boot.
  - Its `when`, `(( $(omarchy-kernel list | wc -l) > 1 ))`, is a new typed check, `line-count-above`. The policy rules accept only that exact form, with a reviewed Check command and a plain number, and the broker counts newlines as `wc -l` does. `omarchy-kernel list` is approved as a Check command by exact arguments; it only reads files.

Rows with a `disabled` condition (for example, Install rows for software already present) stay listed, dimmed and ticked, and cannot be selected, as in Omarchy's menu. Until their check answers, they count as disabled. From 1.6.1 the broker enforces this too: before running an action, it evaluates that row's reviewed `disabled` check and refuses the action if the check holds or cannot be answered.

Destructive actions keep their stock presentation. Every action under Remove, Remove Plugin (`setup.plugin.remove`), Setup › Reset (`setup.reset`) and the five Update › Config resets (Hyprland, Hyprsunset, Plymouth, Tmux and Shell) runs only while it, and every menu above it, matches the packaged stock menu read before the shared extension is applied. The Policy check compares each one's kind, parent, label, title, description, icon, icon font and aliases, as normalized by the menu model; the root's own text is never shown. A custom rename, relocation, alias or glyph on the action or on any menu above it gives the Block reason `presentation-changed`, so the action is hidden from browsing and every search, with no new prompt. An identical override changes nothing, other rows are unaffected, and a custom link into an intact menu only navigates there. Without a usable stock menu, these actions stay hidden. This addresses shared-menu overrides; it does not establish that an upstream package update is safe.

Held after review, with no Command policy entry, so the menu hides them and the broker refuses their Request: Install PHP, Laravel and Symfony (`install.development.php.*`), because Omarchy 4.5 installs PHP from prebuilt binaries in a third-party GitHub repository (`github:nunomaduro/static-php-builds`) instead of Arch packages; and Remove LM Studio (`remove.ai.lm-studio`), withdrawn after the destructive-action review because what its removal deletes needs a separate decision. PHP removal stays approved. They are listed in `HELD_ROWS` in `tools/policy_rules.py`; `tools/propose_policy.py` never drafts an entry for them, and `tests/policy_test.py` fails if one returns. 8 other rows stay Blocked: the 4 rows that need a shell, Chromium Account and Phoenix (conditions that can't be expressed), and Background and Unlock.

Future command/guard changes require an explicit reviewed policy update. Run `node tools/compatibility-report.cjs` to list Blocked rows and their Block reasons. Then run `python3 tools/propose_policy.py [menu]` to draft condition updates for rows whose command is already approved. It never approves a new command or Check command. Update `CommandPolicy.json` and `tests/fixtures/trusted-rows-*.txt` in the same change, so the diff shows which rows become visible. Do not resolve incompatibilities by restoring evaluation of menu strings. Tests cover malicious executable-field overrides and typed dispatch; real applications are not launched during tests.

## Desktop application availability

`apps-availability` is a read-only metadata operation with a JSON list of desktop
IDs on stdin. It accepts no filename, command, source-directory or executable-path
argument. Only IDs and fixed availability statuses are returned: `no-requirement`,
`available`, `unavailable`, `masked`, `missing-definition`, or `unverifiable`.
Desktop contents and their `Exec`/`TryExec` text never cross into QML.

The helper resolves the effective definition under `$XDG_DATA_HOME/applications`
(default `~/.local/share/applications`), followed by `$XDG_DATA_DIRS/applications`
(default `/usr/local/share:/usr/share`). Empty/relative/invalid elements are skipped;
a relative data home uses the default. Missing, non-directory or inaccessible roots
are skipped; identity/race and other root failures make the ID unverifiable without
falling through to lower precedence. Nested paths map
to IDs by replacing `/` with `-`, preserving case. A selected hidden, broken, unsafe
or unavailable definition never falls back to a lower root. Relevant unreadable
subtrees with no verified definition, and same-root flattened-ID ambiguity, make
only that ID unverifiable. Non-contributing broken/over-link-limit prefix links
and unreadable siblings do not invalidate a definition found in that same root.
Quickshell metadata is not used to infer provenance. Existing discovery owns names,
keywords, sorting and visibility; the helper additionally respects Hidden/NoDisplay.

Only relevant ASCII keys are parsed. Absent/empty `TryExec` means no requirement.
Repeated groups and duplicate keys use the last relevant value, like GLib; unrelated
invalid UTF-8 values are ignored. GLib true boolean spellings (`true`, `1`) mask
entries; other spellings are false. Localized TryExec keys are not requirements.
Actual TryExec values require valid UTF-8 and supported string escapes (`\s`, `\n`,
`\t`, `\r`, `\\`). Unescaped controls and invalid escapes are rejected. Escaped
controls remain literal filename characters, as do spaces, quotes and shell-looking
punctuation. Absolute names are paths; other names must contain no `/` and resolve
only under `/usr/bin`. Relative paths with `/` are a conservative product policy.
There is no shell, splitting, expansion, execution or Exec fallback. Regular-file
and current-user execute-access checks use O_PATH descriptors, including for
executable-only files. Captured text is never returned to QML.

Instead of scanning entire application trees, each ID probes only paths that can
produce it (hyphens may be either literal characters or directory separators).
Retained descriptors, explicit link resolution, no-follow inode pinning and binding
checks around each read detect observed replacement/growth. Symlinks may resolve
outside XDG roots, including into a Stow checkout, but special files are never
opened for data I/O. Up to 16 links and 256 components are resolved per path; relative
links use their physical parent. An unrelated tree mutation does not invalidate a
healthy app. Observations are per-ID, not an atomic generation-wide filesystem
snapshot; earlier files and roots may change later. Launch time is independent.

Each call accepts at most 128 unique IDs, 64 KiB input and 64 KiB output. Invalid
individual IDs are unverifiable; malformed protocol requests are refused. IDs and
paths are capped at 4,096 bytes; lookup examines at most 32 roots, depth 16 and 2,048
probes per ID. Exceeding the root tail does not erase identities found earlier, but
unresolved IDs cannot be verified beyond the bound. Reads allow 1 MiB per file and
a derived aggregate bound of 128 MiB plus 128 growth-detection bytes per call.
The aggregate bound cannot starve later IDs within their independent per-file limits. Deadline exceptions propagate through link resolution; an eight-
second alarm bounds the query. QML adds a ten-second external timeout (one-second
kill grace) and twelve-second failed-start/exit watchdog. Uninterruptible kernel
I/O cannot be made interruptible by userspace deadlines.

QML packs bounded batches for up to 4,096 IDs. It keeps the last published snapshot
while querying; initially it shows the existing unfiltered candidates. Pending
state is set before queue mutation, duplicate in-flight snapshots are coalesced,
and obsolete responses are ignored. A successful generation omits unavailable,
masked or unverifiable IDs. An unexpected failed batch uses the original candidates
for that batch with a diagnostic, preserving completed results from other batches.
A model beyond the query limit likewise retains unfiltered visibility with a limit
diagnostic. This compatibility fallback is intentional: availability is a same-user
advisory hint, not a security boundary. No per-keystroke lookup, polling or PATH
watcher is added. Ordinary unavailable targets produce no warning; per-ID invalidity
and whole-query fallback have distinct diagnostics without exposing source text.

Queries use absolute interpreter/timeout paths, isolated Python and cleared loader,
Python and shell startup hooks. Ambient PATH and plugin/repository directories do
not participate in executable-name lookup. No command-policy entry or selected
application dispatch changes.

## Filesystem and resource limits (1.1.1)

No menu or desktop-entry path/URL is returned directly to Qt. The broker enumerates only configured icon/pixmap roots, rejects symlinked root components, opens descendants relative to directory descriptors with O_NOFOLLOW, and accepts only regular PNG files. Approved roots must match their realpath; descriptor-relative traversal prevents symlink replacement races. Files are read through the validated descriptor and sent as data:image/png snapshots, so later path changes cannot redirect image loading. SVG/XPM and arbitrary file/image/qrc URLs are not loaded. Missing images use the placeholder.

Each scan accepts at most 512 requested names, visits at most 65,536 entries with depth 16 and an eight-second traversal deadline, reads at most 128 KiB per image, and accepts PNG dimensions up to 512x512. Total emitted JSON is capped at 2 MiB and 512 records. Overflow exits the producer immediately. QML independently caps records/bytes and kills the direct scan process on overflow; Quickshell reaps it on exit. The scan has no subprocess descendants.

Guard/provider helpers read stdout and stderr incrementally with a combined 64 KiB budget and an eight-second timeout. Cleanup kills their process group, waits for the direct child, and reaps adopted descendants using Linux subreaper semantics. SIGTERM from the outer query deadline also enters this cleanup. No helper capture_output buffering remains.

The unsupported-menu notice was removed from the UI. Unsupported commands remain blocked.

## Menu and installer boundaries (1.1.2)

FileView no longer loads menu files. A periodic timer requests an isolated broker read instead. The broker traverses directory components without following links and opens the final file with O_NOFOLLOW and O_NONBLOCK. Only regular, single-link files with the expected owner and no group/world write permission are accepted. Each read is capped at 128 KiB, including growth after fstat. The default menu must have the installed system tree's owner; the custom menu must have the current user's UID. A 1.5-second alarm and a two-second external deadline (one-second kill grace) bound filesystem stalls. QML only parses bounded broker records; rejected input keeps the working menu. Missing custom files mean empty overrides.

The optional installer uses lexical paths, never target resolve(). It retains no-follow directory descriptors for source, target and snapshots. All file reads, exclusive temporary creation, rename and unlink operations are relative to those descriptors. Existing reads are limited to 2 MiB and require regular, single-link, current-user-owned files without group/world write bits. Destination/snapshot directories must be owned by the user and not group/world writable. Published files and directories are fsynced. Restore validates the complete bounded snapshot into memory before mutation and, for new snapshots, verifies the recorded target directory identity. Automatic rollback uses the same retained destination descriptor.

A directory renamed after opening remains the same filesystem object; writes stay on that retained object rather than following a replacement pathname. This does not protect against an actor who can directly modify the plugin's own trusted code or the contents of the retained directories as the same user.

## Calculator (1.2.0)

Calculator.js parses only a fixed arithmetic grammar, capped at 256 characters, 128 tokens and 32 nested operations. It cannot access JavaScript objects, evaluate code, or invoke processes. Results must be finite. Clipboard writes occur only on selection, through Qt TextEdit.copy(), and contain only the formatted numeric result.

## Explicit menu source (1.2.1)

The trusted plugin setting customMenuPath can select an absolute real custom-menu file. It is passed as a separate broker argument, never as code, and cannot contain parent traversal. Owner/type/mode/link/size and deadline checks are unchanged. The default menu source is unchanged. The launcher does not discover or follow a symlink's target automatically.

## Virtual machines (1.3.0)

Automatic discovery uses a read-only libvirt connection in the broker, limited to qemu:///system or qemu:///session. QML enforces a five-second discovery deadline with one-second kill grace. Results are capped at 128 guests and 64 KiB; display names are length/control-character checked. Starting/resuming occurs only after selection, using a canonical UUID and a fresh domain-state check. Console launch uses fixed absolute virt-manager argv; names never become shell text. No sudo or remote connection is used. Tests mock all start/resume/console effects.

## Web URLs (1.4.0)

Only explicit HTTP/HTTPS URLs (or www. addresses normalized to HTTPS) produce a browser result. The UI and broker reject whitespace/control characters, backslashes, embedded credentials and oversized URLs. The broker independently checks scheme, host and port and passes the original normalized URL as one argument to /usr/bin/xdg-open. No shell evaluation is used. Navigation occurs only after selection; typing does not contact the website.
