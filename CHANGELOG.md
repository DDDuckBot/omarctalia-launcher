# 1.5.3 — Fixes from the 1.5.2 code review (2026-11-27)

- A menu row that links to Apps (`"target": "apps"`) loads again. In 1.5.2 it stopped the whole menu loading, because Apps still counted as a command row when links were checked.
- Write the 1.5.2 installer file set out literally, and test that a changed file list is recorded as a new set.
- Correct a stale description of the command policy in `UPSTREAM.md`.
- Release process: run the Matt Pocock code review before every release.

# 1.5.2 — One command policy and a policy check (2026-11-27)

The menu works as in 1.5.1: the same 161 rows are trusted and 197 blocked on Omarchy 4.5.0-3.

- Keep the command policy in one file. QML now reads `CommandPolicy.json` and `CommandPolicy.js` is removed, so each approval is written once. If the policy can't be read, menu commands stay hidden and the launcher reports it.
- Judge menu rows in one module, `PolicyCheck.js`, which gives each blocked row a reason. The native Apps exception moved there from `MenuModel.js`.
- Treat Omarchy 4.5's `disabled` field as a condition the policy must match. Rows that use it stay hidden until it is supported, rather than becoming selectable for software that is already installed.
- Log how many rows are hidden when that number changes, and add `tools/compatibility-report.cjs` to list blocked rows with their reasons.
- Test against a saved Omarchy 4.5 menu and a recorded list of trusted rows, and check that every policy entry's command and conditions match its reviewed text.
- The installer lists every released file set. Upgrades remove the old `CommandPolicy.js` and keep it in the backup, and backups from 1.0 onward restore. 1.0 backups were previously rejected.

# 1.5.1 — First Omarchy 4.5 compatibility fixes (2026-11-27)

- Show Apps on Omarchy 4.5 without a personal-menu override. The launcher lists applications itself and now ignores the dock action Omarchy 4.5 added to that row.
- Restore Logout, Reboot and Shutdown through Omarchy 4.5's `omarchy-system` command.
- Restore the Appearance category, with Font, bar position and About/screensaver branding rows reviewed under their new IDs.
- Use Omarchy's qualified theme colors, which Qt 6.12's own `Color` type had replaced, so launcher colors follow the theme again.
- Describe Omarchy 4.5's new and renamed menu rows.
- Test that the QML and broker policy copies match. Other changed Omarchy 4.5 rows stay hidden pending review.

# 1.5.0 — Desktop-entry availability (2026-10-08)

- Filter Apps/search using the effective desktop definition's generic TryExec requirement.
- Preserve XDG override/masking semantics and nested desktop IDs; support bounded Stow-style links.
- Resolve executable names only in the constrained application PATH; never execute metadata.
- Add bounded per-ID metadata lookup and generation-safe asynchronous refresh.
- Preserve app snapshots during refresh and healthy results beside anomalous metadata; failed queries retain unchecked candidates with a diagnostic.
- Match GLib empty/duplicate-key behavior without over-validating unrelated fields.
- Cover availability, provenance, resource/security limits, shared/fallback discovery and unchanged dispatch.

# 1.4.1 — Security and preference fixes

- Render menu and application text as plain text so markup cannot trigger resource loads.
- Preserve the configured VM connection during upgrades.
- Restore snapshots from older runtime file sets while retaining strict validation.
- Apply an external timeout to icon discovery.

# 1.4.0 — Open web URLs

- Recognize HTTP/HTTPS URLs and www. addresses in search.
- Open the selected URL in the default browser with one literal argument to xdg-open.
- Preserve query strings and fragments; reject unsupported schemes and embedded credentials.

# 1.3.0 — Virtual machine search

- Find local libvirt VMs by name or `vm`, with their current status shown.
- Start stopped guests, resume paused guests, and open running guests in virt-manager without restarting.
- Bound read-only discovery and validate local connection URIs and domain UUIDs before explicit launch actions.

# 1.2.1 — Dotfiles custom-menu support

- Allow an explicit real custom-menu path without following symlinks or relaxing file checks.
- Preserve this preference during local-installer upgrades.

# 1.2.0 — Search calculator

- Show arithmetic answers directly in search, including powers, percentages, parentheses, sqrt and abs.
- Enter or click copies the answer using Qt's clipboard and closes the launcher.
- Use a bounded arithmetic parser with no eval or shell execution; preserve ordinary application searches.

# 1.1.3 — Application search priority

- Rank matching applications before menu commands and categories, so searching Chromium puts the application before default-browser settings.

# 1.1.2 — Menu input and installer filesystem boundaries

- Read shared menus through a bounded no-follow helper with owner/type checks and a hard deadline.
- Replace FileView reads with periodic refresh requests, preserving last-good menus.
- Retain directory descriptors throughout installation, snapshots and restore; bound file reads and fsync publication.
- Add symlink, FIFO, file-growth, deadline, target-swap and backup-swap regression tests.

# 1.1.1 — Filesystem and resource boundaries

- Validate icon files beneath approved roots without following symlinks; pass bounded PNG snapshots to Qt.
- Cap scan bytes, records, visits, depth and image size; stop producers on overflow.
- Bound combined helper output and kill/reap process groups on overflow or timeout.
- Remove the hidden-menu-items warning while retaining command restrictions.

# 1.1.0 — Marketplace security review

- Stop evaluating shared menu strings as shell programs.
- Add a fixed command policy and typed Python broker; pin executable paths and sanitize child environment.
- Replace shell icon scanning with filesystem APIs.
- Hide unsupported or modified executable menu entries (see SECURITY.md).
- Add regression checks for menu injection and ambient PATH/startup hooks.

# Changes

## 1.0.0

- Display the title “Omarctalia Launcher”.
- Bundle the menu model and fix description-only overrides, JSONC parsing, schema validation, and menu hierarchy validation.
- Keep the working menu on configuration errors; show status messages for failed loads/lookups.
- Bound provider, availability and icon scans; preserve working data, reject obsolete results, and support retries.
- Cache and debounce icon scans instead of scanning on every summon.
- Report unsuccessful command exits through a detached supervisor.
- Add repeatable model, QML/key-event, failure-recovery, installer and rollback tests, including test-runner failure detection.
- Add a dependency check, setting-preserving installer, verified backups, and rollback conflict protection.

## 0.2.4

Working development baseline: category navigation, descriptions and search, optional vi controls, live theme colors, and installed-icon fallback.
