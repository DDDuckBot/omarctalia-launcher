# Product validation

## 1.5.3 checks — 2026-11-27

Fixes from the Matt Pocock code review of 1.5.2 (`v1.5.1...v1.5.2`). Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- `/usr/bin/python3 -B tests/run.py` passes every suite, including 7 policy-check and 7 model Node tests and the CatalogChecks (7), PolicyFailureChecks (2) and UiChecks (11) QML phases.
- `omarchy-plugin-validate` passes.
- New regression tests: a link to the Omarchy 4.5 Apps row loads, both in Node (`tests/policy.test.cjs`) and through the real catalog (`CatalogChecks.qml`). Both failed on the 1.5.2 code.
- Links to an action row, to a non-Apps provider row, and to an `apps` row whose provider was overridden are still rejected.
- With an extra retired file added to `install.py`, the installer tests fail.
- Behaviour is otherwise unchanged from 1.5.2. Every row's ID, kind, blocked state, block reason and action are identical in the saved Omarchy 4.5 menu, and in the installed menu with and without the owner's custom menu: 161 trusted and 197 blocked.
- The Matt Pocock code review of 1.5.3 (`v1.5.2...` the release commit) found no defects. Its documentation finding, this section's missing checks, is fixed here.
- Live check: the owner installed the release candidate with `install.py`, tried it in the live shell, and reported that it looks good.

## 1.5.2 checks — 2026-11-27

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- `/usr/bin/python3 -B tests/run.py` passes every suite: 52 availability tests, the policy correspondence test (344 entries), 7 model and 6 policy-check tests, broker/security, calculator, URL, VM and installer tests, and the CatalogChecks (6), IconChecks (2), AppAvailabilityChecks (16), IconFailureChecks (2), PolicyFailureChecks (2) and UiChecks (11) QML phases.
- Behaviour is unchanged. The trusted-row list was recorded with the 1.5.1 code before the refactor, and the new policy check reproduces it exactly: 161 trusted, 197 blocked, with and without the owner's custom menu.
- Mutation checks: deleting the Reboot policy entry fails the trusted-row test, a mistyped Reboot argument list fails the correspondence test, and dropping the 1.0 file set fails the installer history test.
- Writing the correspondence test showed the original guard rules read `[[ -f a ]] && [[ -f b ]]` as one file test. No approved entry relied on that, and the test's rules now refuse it.
- A missing command policy hides every row with commands and sets the launcher issue (PolicyFailureChecks).
- `omarchy-plugin-validate` passes.
- Live check: the owner installed the release candidate with `install.py`, tried it in the live shell, and reported that everything looks the same as 1.5.1.

## 1.5.1 checks — 2026-11-27

Run on Omarchy 4.5.0-3, Quickshell 0.3.2 and Qt 6.12.0.

- `/usr/bin/python3 -B tests/run.py` passes every suite: 52 availability tests, 9 model tests, broker/security, calculator, URL, VM and installer tests, and the CatalogChecks (6), IconChecks (2), AppAvailabilityChecks (16), IconFailureChecks (2) and UiChecks (11) QML phases.
- The installed Omarchy 4.5 default menu now has descriptions for every row, and the model test passes on this host again.
- New tests: the Apps row stays visible with Omarchy 4.5's dock action and ignores user-supplied actions there. QML and broker policy copies are identical. Reviewed rows have exact argument lists. Session actions dispatch by ID.
- Before the colour fix, UI tests on Qt 6.12 resolved `Color` to Qt's own type and logged 22 binding errors. Qualified `Commons.Color` bindings log none, and the theme-switching assertions pass.
- `omarchy-plugin-validate` passes.
- The scripts behind each approved row were read: `omarchy-system` (it accepts only logout/reboot/shutdown), `omarchy-bar position` (it validates the edge), `omarchy-branding-about`, `omarchy-branding-screensaver` and the fonts provider scripts. This is not a security audit.
- With the reviewed policy, 197 of 358 executable rows in the installed default menu remain blocked (212 before). Apps and Appearance are visible with or without the personal override.

Live check, 2026-11-27: the owner installed the release candidate with `install.py`, tried it in the live shell, and reported that it works well. Live Wayland focus, multiple displays and suspend/resume were not specifically tested.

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
