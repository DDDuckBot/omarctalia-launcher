# 4. User settings stay in the plugin's own files, carried over by the installer

Date: 2026-11-28 · Status: accepted

## Context

Three user settings live as properties in the plugin's QML: `viModeEnabled` (`Launcher.qml`), `customMenuPath` (`MenuCatalog.qml`) and `connectionUri` (`VirtualMachines.qml`). On upgrade, `install.py` reads each from the installed file and writes it into the new one (`SETTINGS` and `carry_settings`).

The second architecture review on 2026-11-28 suggested a separate settings file that the QML reads, so the installer would never edit code.

## Decision

Keep the settings in the plugin's files, carried over by the installer.

## Reasons

- A settings file would be a new user-writable input in front of the QML. It would need the same care `SECURITY.md` applies to menu files: ownership, type and size checks, no symlinks, and a fallback when it is malformed. The `customMenuPath` setting chooses which menu file is read, so it is security-relevant.
- The plugin's own files are as trusted as the rest of its code, and the README documents editing them. The installer already validates each value it carries (`customMenuPath` must be a string; `connectionUri` must be empty or a supported local connection) and refuses to install an invalid one.
- Each setting has an installer test that its value lands in the new file, and since 1.6.8 the install stops if a new release no longer declares one. A setting the installer cannot read in the installed file keeps its default, with a warning that names the backup holding the previous file.

## Consequences

A new setting is a property in its QML file plus one row in `SETTINGS`, with a validator if its value matters, and an installer test.
