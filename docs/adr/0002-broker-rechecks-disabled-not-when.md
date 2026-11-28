# 2. The broker re-checks `disabled` before an action, but not `when`

Date: 2026-11-28 · Status: accepted

## Context

When a **Result** is selected, the launcher sends its **Request** to `command-broker.py`. For an action, the broker looks up the row's reviewed command in `CommandPolicy.json`. Since 1.6.1 it also evaluates the row's reviewed `disabled` check, and it refuses the action if the check holds or has no **Answer** (`command-broker.py`, `action()`). It does not evaluate the row's `when` check.

The 2026-11-28 architecture review suggested the broker should also refuse an action whose `when` does not hold, to match the launcher.

## Decision

The broker keeps re-checking `disabled` only. `when` stays a launcher-side rule.

## Reasons

- `when` decides whether a row is shown, for example Stop Screenrecording only while recording. It does not decide what may run: every command the broker can run is a reviewed one, and menu text never becomes a command.
- Anything able to call the broker directly runs as the same user, and could run the reviewed command itself. Refusing it in the broker protects nothing.
- Checking `when` at selection time would add a check run to every action, some of them slower ones. It would also refuse a row that was correctly shown when the launcher opened, if its state changed before it was selected.
- `disabled` is different: Omarchy itself makes Disabled rows unselectable (an Install row for software already present), and the owner chose in 1.6.1 that the broker should enforce that too, so the launcher is not the only safeguard.

## Consequences

Comments that say the broker "checks every operation again" must say what it checks: that it runs only reviewed commands, validates the value, and refuses Disabled rows. `Listing.js` (`requestFor`) and `Launcher.qml` (`launch`) are to be reworded in the next code release.
