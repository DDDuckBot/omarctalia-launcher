// Omarctalia policy check: judges each merged menu row against the reviewed
// command policy (CommandPolicy.json). Pure logic with no QML or I/O, shared
// by MenuCatalog.qml, the tests and tools/compatibility-report.cjs.
// Shared menu text is only compared here, never parsed or executed.

// Block reasons, in the order a row is checked. A row gets the first that applies.
var REASONS = ["not-in-policy", "action-changed", "action-unsupported", "when-changed",
               "checked-changed", "disabled-unsupported", "provider-changed"]

// The launcher lists applications itself, so the native Apps row never runs a
// command, whatever the shared menu attaches to it (Omarchy 4.5 adds a dock action).
function usesNativeApps(row) {
  return Boolean(row) && row.id === "apps" && row.provider === "apps"
}

// The row as the launcher will use it.
function effectiveRow(row) {
  if (!usesNativeApps(row) || !row.action) return row
  var copy = Object.assign({}, row)
  copy.action = ""
  copy.kind = copy.target ? "link" : "menu"
  return copy
}

function hasExecutableFields(row) {
  return Boolean(row.action || row.when || row.checked || row.disabled || row.provider)
}

// The block reason for one row, or "" for a trusted row. `entry` is the
// row's command policy entry, if any.
function blockReason(row, entry) {
  var effective = effectiveRow(row)
  if (!hasExecutableFields(effective)) return ""
  if (!entry) return "not-in-policy"
  var action = effective.action || ""
  if (action !== (entry.actionText || "")) return "action-changed"
  if (action && !entry.argv) return "action-unsupported"
  if ((effective.when || "") !== (entry.whenText || "")) return "when-changed"
  if ((effective.checked || "") !== (entry.checkedText || "")) return "checked-changed"
  // The command policy cannot express `disabled` yet, so any row that uses it
  // stays hidden rather than becoming selectable while its software is installed.
  if (effective.disabled) return "disabled-unsupported"
  if ((effective.provider || "") !== (entry.provider || "")) return "provider-changed"
  return ""
}

function own(map, key) {
  return map && Object.prototype.hasOwnProperty.call(map, key) ? map[key] : null
}

// Judges every row of a merged menu. Returns fresh rows carrying
// `policyBlocked` and `blockReason`; the input map is left untouched.
// `policy` maps row IDs to entries; pass {} when the policy is unavailable,
// which blocks every row with executable fields.
function checkMenu(items, itemOrder, policy) {
  var nextItems = ({})
  var blockedCount = 0
  for (var i = 0; i < itemOrder.length; i++) {
    var id = itemOrder[i]
    var row = own(items, id)
    if (!row) continue
    var reason = blockReason(row, own(policy, id))
    var checked = Object.assign({}, effectiveRow(row))
    checked.policyBlocked = reason !== ""
    checked.blockReason = reason
    if (checked.policyBlocked) blockedCount++
    nextItems[id] = checked
  }
  return {items: nextItems, itemOrder: itemOrder.slice(), blockedCount: blockedCount}
}

// Parses the command policy file. Anything malformed yields null, so callers
// can fail closed.
function parsePolicy(raw) {
  try {
    var parsed = JSON.parse(String(raw || ""))
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return null
    for (var id in parsed) {
      var entry = parsed[id]
      if (!entry || typeof entry !== "object" || Array.isArray(entry)) return null
    }
    return parsed
  } catch (error) {
    return null
  }
}

if (typeof module !== "undefined") {
  module.exports = {
    REASONS: REASONS,
    usesNativeApps: usesNativeApps,
    effectiveRow: effectiveRow,
    blockReason: blockReason,
    checkMenu: checkMenu,
    parsePolicy: parsePolicy
  }
}
