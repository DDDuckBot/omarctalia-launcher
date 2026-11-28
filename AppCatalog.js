// Omarctalia app catalog: the App rows listed under Apps, and the availability
// checks that decide which installed applications they include. Pure logic with
// no QML or I/O, so it runs in the launcher and in Node tests alike.
// MenuCatalog.qml runs the broker's `apps-availability` queries and keeps the
// state between them (generation, queue, watchdog).
//
// Availability maps go from desktop ID to status. They have no prototype and
// are written with defineProperty, so an ID such as `__proto__` is a plain key.

var STATUSES = ["no-requirement", "available", "unavailable", "masked", "missing-definition", "unverifiable"]
var MAX_IDS = 4096
var BATCH_IDS = 128
var BATCH_BYTES = 65536

// The checks to run for a set of desktop entries (`[{entry}]`, as AppLibrary
// or DesktopEntries give them). Returns `candidates`, inert copies of their
// metadata (Quickshell may replace or destroy the originals mid-refresh); a
// `signature` that is equal for equal metadata, to coalesce repeated
// notifications; and `batches` of distinct IDs, or null when there are more
// than the check limit.
function plan(entries) {
  var candidates = entries.filter(function(row) { return row && row.entry }).map(function(row) {
    var e = row.entry
    return {entry: {id: String(e.id || ""), name: String(e.name || e.id || ""),
      genericName: String(e.genericName || ""), keywords: e.keywords ? Array.prototype.slice.call(e.keywords) : [],
      icon: String(e.icon || ""), comment: String(e.comment || "")}}
  })
  var signature = JSON.stringify(candidates.map(function(row) {
    var e = row.entry
    return [e.id, e.name, e.genericName, e.keywords, e.icon, e.comment]
  }))
  var ids = []
  var seen = ({})
  for (var row of candidates) {
    var id = row.entry.id
    if (id && !Object.prototype.hasOwnProperty.call(seen, id)) {
      Object.defineProperty(seen, id, {value: true, enumerable: true})
      ids.push(id)
    }
  }
  if (ids.length > MAX_IDS) return {candidates: candidates, signature: signature, batches: null}
  var batches = []
  var batch = []
  var size = 2
  for (var next of ids) {
    // Bound both UTF-8 input and ensure_ascii output, including long nested
    // IDs. Six bytes per JS character plus record overhead is conservative.
    var estimate = JSON.stringify(next).length * 6 + 64
    if (batch.length && (batch.length >= BATCH_IDS || size + estimate > BATCH_BYTES)) {
      batches.push(batch); batch = []; size = 2
    }
    batch.push(next); size += estimate
  }
  if (batch.length) batches.push(batch)
  return {candidates: candidates, signature: signature, batches: batches}
}

function withStatus(availability, id, status) {
  Object.defineProperty(availability, id, {value: status, enumerable: true, configurable: true, writable: true})
}

// The availability map after the broker's reply for one batch. A reply that is
// incomplete, out of order, has an unknown status or extra fields throws.
function withReply(availability, ids, records) {
  if (!Array.isArray(records) || records.length !== ids.length) throw new Error("Incomplete availability reply")
  var next = Object.assign(Object.create(null), availability)
  for (var i = 0; i < ids.length; i++) {
    var record = records[i]
    if (!record || record.id !== ids[i] || STATUSES.indexOf(record.status) < 0 || Object.keys(record).length !== 2)
      throw new Error("Invalid availability reply")
    withStatus(next, record.id, record.status)
  }
  return next
}

// The availability map with a batch whose check failed marked `unchecked`.
function withUnchecked(availability, ids) {
  var next = Object.assign(Object.create(null), availability)
  for (var id of ids) withStatus(next, id, "unchecked")
  return next
}

// The App rows to list for the candidates, and the issue to report ("" for
// none). With no availability map every candidate is listed; otherwise an app
// is left out when its check rules it out, and an unchecked one is listed.
function rows(candidates, availability) {
  var listed = candidates
  var issue = ""
  if (availability) {
    var uncertain = false
    var unchecked = false
    listed = candidates.filter(function(row) {
      var status = availability[String(row.entry.id || "")]
      if (status === "unverifiable" || status === "missing-definition") uncertain = true
      if (!status || status === "unchecked") unchecked = true
      return !status || status === "unchecked" || status === "no-requirement" || status === "available"
    })
    // Ordinary unavailable TryExec targets are quiet. Permanent per-ID
    // uncertainty is distinct from a failed advisory query's compatibility fallback.
    issue = (unchecked ? "Application availability query failed; showing unchecked apps. " : "") +
        (uncertain ? "Some application definitions are invalid or unverifiable and were omitted." : "")
  }
  var appRows = []
  for (var j = 0; j < listed.length; j++) {
    var entry = listed[j].entry
    var appId = String(entry.id || "")
    if (!appId) continue
    var subtext = (entry.genericName || "")
    var aliases = subtext ? [subtext] : []
    try {
      if (entry.keywords && typeof entry.keywords.join === "function") aliases = aliases.concat(entry.keywords)
    } catch (e) { }
    appRows.push({
      id: "apps." + appId, parent: "apps", kind: "app", icon: "", appIcon: String(entry.icon || ""), appId: appId,
      label: (entry.name || entry.id), title: "", target: "", description: entry.comment || subtext, action: "",
      provider: "", aliases: aliases, when: "", checked: "", order: 0
    })
  }
  return {rows: appRows, issue: issue}
}

if (typeof module !== "undefined") {
  module.exports = {MAX_IDS: MAX_IDS, BATCH_IDS: BATCH_IDS, BATCH_BYTES: BATCH_BYTES,
                    plan: plan, withReply: withReply, withUnchecked: withUnchecked, rows: rows}
}
