// Omarctalia policy check: judges each merged menu row against the reviewed
// command policy (CommandPolicy.json). Pure logic with no QML or I/O, shared
// by MenuCatalog.qml, the tests and tools/compatibility-report.cjs.
// Shared menu text is only compared here, never parsed or executed.

// Block reasons, in the order a row is checked. A row gets the first that applies.
var BLOCK_REASONS = ["not-in-policy", "action-changed", "action-unsupported", "when-changed",
                     "checked-changed", "disabled-changed", "provider-changed"]

// The conditions a menu row can carry: the row field, the policy entry key
// holding its reviewed text, and the tag the broker's `guards` output uses for
// its answer. command-broker.py keeps a copy of the tags; a test compares them.
var CONDITIONS = [{field: "when", key: "whenText", tag: "w"},
                  {field: "checked", key: "checkedText", tag: "c"},
                  {field: "disabled", key: "disabledText", tag: "d"}]

// The broker's `guards` output as one answer map per condition field
// ({when, checked, disabled}): one `<id>:<tag>:<0|1>` line per answer. Ids may
// hold colons, so the tag and value are the last two parts. A row with no line
// has no answer; unknown tags and lines that are no answer are ignored.
function parseAnswers(text) {
  var answers = ({})
  var fieldForTag = ({})
  for (var c = 0; c < CONDITIONS.length; c++) {
    answers[CONDITIONS[c].field] = ({})
    fieldForTag[CONDITIONS[c].tag] = CONDITIONS[c].field
  }
  var lines = text.split("\n")
  for (var i = 0; i < lines.length; i++) {
    var line = lines[i].trim()
    if (!line) continue
    var colon = line.lastIndexOf(":")
    if (colon < 0) continue
    var value = line.substring(colon + 1) === "1"
    var rest = line.substring(0, colon)
    var tagAt = rest.lastIndexOf(":")
    if (tagAt < 0) continue
    var id = rest.substring(0, tagAt)
    var tag = rest.substring(tagAt + 1)
    if (Object.prototype.hasOwnProperty.call(fieldForTag, tag)) answers[fieldForTag[tag]][id] = value
  }
  return answers
}

// Each menu row field the command policy controls, with the policy entry key
// holding its reviewed text. Every other field is presentation only.
var POLICY_FIELDS = [["action", "actionText"]].concat(
  CONDITIONS.map(function(condition) { return [condition.field, condition.key] }), [["provider", "provider"]])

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

// Whether the row has anything the command policy must approve.
function hasExecutableFields(row) {
  for (var i = 0; i < POLICY_FIELDS.length; i++)
    if (row[POLICY_FIELDS[i][0]]) return true
  return false
}

// The value a map holds under its own key (never an inherited one), or null.
function ownValue(map, key) {
  return map && Object.prototype.hasOwnProperty.call(map, key) ? map[key] : null
}

// The block reason for one row, or "" for a trusted row. `entry` is the
// row's command policy entry, if any.
function blockReason(row, entry) {
  var effective = effectiveRow(row)
  if (!hasExecutableFields(effective)) return ""
  if (!entry) return "not-in-policy"
  var differs = function(field, key) { return (effective[field] || "") !== (entry[key] || "") }
  if (differs("action", "actionText")) return "action-changed"
  if (effective.action && !entry.argv) return "action-unsupported"
  for (var i = 0; i < CONDITIONS.length; i++)
    if (differs(CONDITIONS[i].field, CONDITIONS[i].key)) return CONDITIONS[i].field + "-changed"
  if (differs("provider", "provider")) return "provider-changed"
  return ""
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
    var row = ownValue(items, id)
    if (!row) continue
    var reason = blockReason(row, ownValue(policy, id))
    var judged = Object.assign({}, effectiveRow(row))
    judged.policyBlocked = reason !== ""
    judged.blockReason = reason
    if (judged.policyBlocked) blockedCount++
    nextItems[id] = judged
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
    BLOCK_REASONS: BLOCK_REASONS,
    CONDITIONS: CONDITIONS,
    parseAnswers: parseAnswers,
    POLICY_FIELDS: POLICY_FIELDS,
    usesNativeApps: usesNativeApps,
    effectiveRow: effectiveRow,
    hasExecutableFields: hasExecutableFields,
    ownValue: ownValue,
    blockReason: blockReason,
    checkMenu: checkMenu,
    parsePolicy: parsePolicy
  }
}
