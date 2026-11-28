# Upstream code

MenuModel.js and MenuCatalog.qml derive from the installed Omarchy menu implementation (package 4.0.3-1). MenuModel.js is bundled rather than imported from a mutable system path. It has local fixes for JSONC parsing, partial overrides, validation, quoted guard IDs, and keeping Omarchy 4.5's `disabled` field for the policy check, an optional per-row step in `mergeMenuSources` that runs before the menu hierarchy is validated, and an optional `ticked` argument to `labelFor` for rows whose `disabled` condition holds. Since 1.6.2 it also holds the table of Providers and `providerRows`, which builds the rows a Provider fills a menu with, each carrying its Choice as data; upstream builds them in its menu QML with the choice inside the action text. The command policy rules, including the native Apps row ignoring any action, live in the separate `PolicyCheck.js`, which also parses the broker's check answers. Checking which installed apps are available, which upstream does not do, lives in `AppCatalog.js`; MenuCatalog.qml only runs its queries. What a menu lists and what selecting a row does live in `Listing.js`; the launcher does not use the upstream search helpers `matchesQuery`, `searchScore`, `displayRow` and `resolveRoute`, which stay to keep the file close to Omarchy's.

Original MenuModel.js SHA-256: `ff6b265ca477d0d04297b0d9a5d9715960069db6da44603160d329e087e55fd8`.

Source: https://github.com/basecamp/omarchy/tree/master/shell/plugins/menu
License: MIT; see LICENSE-OMARCHY.

Version 1.1.0 removes upstream shell-expression evaluation. The command policy (`CommandPolicy.json`) began as a translation of the same installed menu into argument lists and typed guards. It now changes only through reviewed updates. Incoming shared menu text is only compared with it, by `PolicyCheck.js`.
