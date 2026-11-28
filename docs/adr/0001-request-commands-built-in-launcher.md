# 1. Command lines for Requests are built in Launcher.qml

Date: 2026-11-28 · Status: accepted

## Context

`Listing.js` decides the **Request** each **Result** makes: entering a menu, copying a calculation, opening a virtual machine, or a broker operation with its value. `Launcher.launch` turns a Request into the command line it runs: `python3 -I <broker> <mode> <value>`, with a `timeout` wrapper around `vm-open`.

The 2026-11-28 architecture review suggested moving that last step into `Listing.js` too, so Node tests could check the command lines and a QML test patch could go.

## Decision

Keep building command lines in `Launcher.qml`. `Listing.js` stops at the Request.

## Reasons

- The command lines are already tested end to end. Since 1.6.1, `tests/UiChecks.qmlpart` compares the whole command line for every kind of Request, including the `timeout` wrapper.
- The test patch would stay anyway. `tests/run.py` replaces `Quickshell.execDetached(` with a recorder so UI tests never run anything, and it would have to do so wherever the command lines were built.
- Building them in `Listing.js` would widen its interface for two lines of code: it would need the broker's file path as an input, and every Request in the listing snapshot would grow a command line. `Listing.js` would no longer be free of file paths.

## Consequences

A new kind of Request needs a branch in `Launcher.launch` and a dispatch check in `tests/UiChecks.qmlpart`. The broker's path should come from `catalog.broker` rather than being worked out again in `Launcher.launch` (held for the next code release).
