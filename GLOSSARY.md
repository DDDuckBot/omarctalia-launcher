# Omarctalia Launcher

A searchable launcher for Omarchy's menu and installed applications. It shows Omarchy's shared menu, but only runs commands the project has reviewed.

## Language

**Menu row**:
One entry in Omarchy's merged menu (the default menu plus the user's custom menu), identified by its row ID.
_Avoid_: item, entry

**Command policy**:
The reviewed list of **Menu rows** whose commands, conditions and providers the launcher trusts, along with the exact commands it runs for them.
_Avoid_: whitelist, allowlist, compatibility snapshot

**Policy check**:
The judgement of each **Menu row** against the **Command policy**, giving a **Trusted row** or a **Blocked row**.
_Avoid_: policy match, validation

**Trusted row**:
A **Menu row** whose commands, conditions and provider exactly match its **Command policy** entry, or that has none of them.
_Avoid_: allowed row, approved row

**Blocked row**:
A **Menu row** that the **Policy check** rejects. It is hidden, and so are the rows beneath it.
_Avoid_: hidden row, unsupported row

**Disabled row**:
A **Trusted row** whose `disabled` condition holds or has no answer yet. It stays listed, dimmed and ticked, but cannot be selected.
_Avoid_: inactive row, greyed-out row

**Check command**:
A command that a **Command policy** condition runs to read system state. Each is reviewed for its exact arguments.
_Avoid_: guard script, probe

**Answer**:
What a **Check command** reports for one condition of a **Menu row**: it holds, it doesn't, or there is no answer yet.
_Avoid_: result, guard result

**Block reason**:
The single cause the **Policy check** gives for a **Blocked row**, such as a changed command or no **Command policy** entry.
_Avoid_: error, mismatch

**Provider**:
A reviewed broker listing that fills a menu with **Menu rows**, paired with a reviewed command that sets the value chosen. The installed-apps menu is filled by the launcher itself and is not one.
_Avoid_: enumerator, dynamic source

**Choice**:
The value a **Menu row** filled by a **Provider** sets when selected. It travels as data on the row, never inside its command.
_Avoid_: option, provider value

**Listing**:
The ordered **Results** shown for the current menu and search: the **Menu rows** shown there, plus any matching apps, virtual machines, web address or calculation.
_Avoid_: result list, display rows

**Result**:
One entry in a **Listing**. It is a **Menu row**, an installed app, a virtual machine, a web address or a calculation.
_Avoid_: item, entry, hit

**App row**:
The **Menu row** under Apps for an installed application, built from its desktop entry and listed only when its availability check doesn't rule it out.
_Avoid_: app entry

**Request**:
What selecting a **Result** asks for: entering a menu, copying a calculation, or a typed operation the broker checks and runs. A **Disabled row** has none.
_Avoid_: action string, dispatch, command

**Compatibility report**:
A list of every **Blocked row** in a given Omarchy menu with its **Block reason**, made offline for a person to review.
_Avoid_: drift report, audit
