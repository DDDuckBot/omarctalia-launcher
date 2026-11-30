// Bundled Omarchy menu model, with Omarctalia reliability fixes.
// See UPSTREAM.md and LICENSE-OMARCHY for provenance.
function stripJsonc(raw) {
  var text = String(raw || "");
  var out = "", quoted = false, escaped = false;
  for (var i = 0; i < text.length; i++) {
    var c = text[i], next = text[i + 1];
    if (quoted) {
      out += c;
      if (escaped) escaped = false;
      else if (c === "\\") escaped = true;
      else if (c === '"') quoted = false;
    } else if (c === '"') { quoted = true; out += c; }
    else if (c === "/" && next === "/") {
      out += "  "; i++;
      while (i + 1 < text.length && text[i + 1] !== "\n") { out += " "; i++; }
    } else if (c === "/" && next === "*") {
      out += "  "; i++;
      var closed = false;
      while (++i < text.length) {
        if (text[i] === "*" && text[i + 1] === "/") { out += "  "; i++; closed = true; break; }
        out += text[i] === "\n" ? "\n" : " ";
      }
      if (!closed) throw new Error("Unterminated JSONC comment");
    } else out += c;
  }
  // Remove trailing commas only outside strings (URLs and command text survive).
  var clean = ""; quoted = false; escaped = false;
  for (var j = 0; j < out.length; j++) {
    var ch = out[j];
    if (quoted) {
      clean += ch;
      if (escaped) escaped = false;
      else if (ch === "\\") escaped = true;
      else if (ch === '"') quoted = false;
    } else if (ch === '"') { quoted = true; clean += ch; }
    else if (ch === ",") {
      var k = j + 1;
      while (k < out.length && /\s/.test(out[k])) k++;
      clean += out[k] === "}" || out[k] === "]" ? " " : ch;
    } else clean += ch;
  }
  return clean;
}

function normalizeAliases(value) {
  if (Array.isArray(value)) return value.filter(function(v) { return v })
  if (typeof value === "string" && value) return [value]
  return []
}

function normalizeItem(id, raw) {
  var value = raw || {}
  var aliases = normalizeAliases(value.aliases)
  var parent = value.parent
  if (parent === undefined)
    parent = id.indexOf(".") >= 0 ? id.split(".").slice(0, -1).join(".") : "root"
  if (id === "root") parent = ""

  var kind = value.action ? "action" : (value.target ? "link" : "menu")

  return {
    id: id,
    parent: parent,
    kind: kind,
    icon: value.icon || "",
    iconFont: value.iconFont || "",
    label: value.label || id,
    title: value.title || "",
    target: value.target || "",
    description: value.description || "",
    action: value.action || "",
    provider: value.provider || "",
    aliases: aliases,
    when: value.when || "",
    checked: value.checked || "",
    // Kept so the Policy check can see it; see PolicyCheck.js.
    disabled: value.disabled || ""
  }
}

function parseMenuJsonc(raw) {
  var stripped = stripJsonc(raw);
  if (!stripped.trim()) return [];
  var parsed = JSON.parse(stripped);
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed))
    throw new Error("Menu must be an object keyed by item ID");
  var source = Object.prototype.hasOwnProperty.call(parsed, "items") ? parsed.items : parsed;
  if (!source || typeof source !== "object" || Array.isArray(source))
    throw new Error("Menu items must be an object");
  var strings = ["parent", "icon", "iconFont", "label", "title", "target", "description", "action", "provider", "when", "checked", "disabled"];
  return Object.keys(source).map(function(id) {
    if (!id || /[\x00-\x1f]/.test(id) || ["__proto__", "constructor", "prototype"].indexOf(id) >= 0)
      throw new Error("Invalid menu item ID");
    var value = source[id];
    if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("Invalid item: " + id);
    var patch = {id: id};
    strings.forEach(function(key) {
      if (Object.prototype.hasOwnProperty.call(value, key)) {
        if (typeof value[key] !== "string") throw new Error(id + "." + key + " must be text");
        patch[key] = value[key];
      }
    });
    if (Object.prototype.hasOwnProperty.call(value, "aliases")) {
      if (typeof value.aliases !== "string" && !(Array.isArray(value.aliases) && value.aliases.every(function(v) { return typeof v === "string"; })))
        throw new Error(id + ".aliases must be text or a list of text");
      patch.aliases = value.aliases;
    }
    return patch;
  });
}

// `toEffectiveRow`, if given, rewrites each normalized row before the hierarchy
// is validated; the launcher passes PolicyCheck.effectiveRow, so a link to the
// native Apps row sees it as the menu it becomes.
function mergeMenuSources(defaultItems, userItems, toEffectiveRow) {
  var patches = Object.create(null), order = [];
  [defaultItems || [], userItems || []].forEach(function(source) {
    source.forEach(function(patch) {
      if (!patch || !patch.id) return;
      if (!patches[patch.id]) { patches[patch.id] = {}; order.push(patch.id); }
      Object.keys(patch).forEach(function(key) { patches[patch.id][key] = patch[key]; });
    });
  });
  var items = Object.create(null);
  order.forEach(function(id) {
    var row = normalizeItem(id, patches[id]);
    items[id] = toEffectiveRow ? toEffectiveRow(row) : row;
  });
  if (!items.root) { items.root = normalizeItem("root", {label: "Home"}); order.unshift("root"); }
  if (items.root.kind !== "menu") throw new Error("Root must be a menu");
  order.forEach(function(id, index) {
    var entry = items[id]; entry.order = index;
    if (id !== "root" && !items[entry.parent]) throw new Error("Missing parent for " + id + ": " + entry.parent);
    if (entry.kind === "link" && !items[entry.target]) throw new Error("Missing target for " + id);
    if (entry.kind === "link") {
      var linked = entry, links = Object.create(null);
      while (linked && linked.kind === "link") {
        if (links[linked.id]) throw new Error("Menu link cycle at " + id);
        links[linked.id] = true; linked = items[linked.target];
      }
      if (!linked || linked.kind !== "menu") throw new Error("Link must target a menu: " + id);
    }
    var current = entry, seen = Object.create(null);
    while (current && current.id !== "root") {
      if (seen[current.id]) throw new Error("Menu parent cycle at " + id);
      seen[current.id] = true; current = items[current.parent];
    }
  });
  return {items: items, itemOrder: order};
}

// Both merges below return fresh items/itemOrder objects for the caller to
// assign in one go. They must never write into the maps they are handed: those
// live in QML `var` properties, and an in-place write into such an object is
// occasionally dropped by the engine — the key lands with an undefined value.
// A lost write used to leave an id in itemOrder with no item behind it, and
// the next merge then kept that orphan and appended a second row for the same
// app, so the launcher listed it twice (and again on every later rescan).

// Swaps every App row for the current set. Rows keep the order they arrive in;
// ids already claimed (including duplicate desktop ids) are listed once.
function mergeAppRows(items, itemOrder, appRows) {
  var source = items || ({})
  var order = Array.isArray(itemOrder) ? itemOrder : []
  var rows = Array.isArray(appRows) ? appRows : []
  var nextItems = ({})
  var nextOrder = []

  for (var i = 0; i < order.length; i++) {
    var id = order[i]
    var existing = source[id]
    // Orphans (an id with no item) are dropped rather than carried forward,
    // so a single lost write cannot compound into a duplicate row.
    if (!existing || existing.kind === "app") continue
    nextItems[id] = existing
    nextOrder.push(id)
  }

  for (var j = 0; j < rows.length; j++) {
    var row = rows[j]
    if (!row || !row.id || nextItems[row.id]) continue
    row.order = nextOrder.length
    nextItems[row.id] = row
    nextOrder.push(row.id)
  }

  return { items: nextItems, itemOrder: nextOrder }
}

// Swaps the rows one Provider contributed, leaving every other item untouched.
// Rows carry the id of the submenu that produced them, so a Provider that runs
// again drops its previous batch — a plugin that was just enabled disappears
// from the Enable list — without disturbing static children declared in JSONC.
function swapProviderRows(items, itemOrder, menuId, rows) {
  var source = items || ({})
  var order = Array.isArray(itemOrder) ? itemOrder : []
  var incoming = Array.isArray(rows) ? rows : []
  var nextItems = ({})
  var nextOrder = []

  for (var i = 0; i < order.length; i++) {
    var id = order[i]
    var existing = source[id]
    if (!existing || existing.providerMenu === menuId) continue
    nextItems[id] = existing
    nextOrder.push(id)
  }

  for (var j = 0; j < incoming.length; j++) {
    var row = incoming[j]
    if (!row || !row.id || nextItems[row.id]) continue
    row.providerMenu = menuId
    row.order = nextOrder.length
    nextItems[row.id] = row
    nextOrder.push(row.id)
  }

  return { items: nextItems, itemOrder: nextOrder }
}

// Providers: reviewed broker listings that fill a menu with Menu rows. The
// broker holds each one's list, current and set commands; tests keep these
// names equal to the broker's and to the Providers CommandPolicy.json trusts.
// `apps` is filled by the launcher itself and is not listed here.
var providers = {
  "fonts": {icon: "", volatile: true, describe: function(label) { return "Use " + label + " as the desktop font" }},
  "languages": {icon: "", volatile: true, describe: function(label) { return "Use " + label + " as the desktop language" }},
  "kernels": {icon: "", volatile: true, describe: function(label) { return "Boot " + label + " by default" }}
}

// The Menu rows a Provider's broker output fills `menuId` with: one
// `label\tvalue\tcurrent[\talias]` line per Choice. The alias (a language's
// English name) is searchable. Each row carries its Choice as data;
// selecting it asks the broker to set that value.
function providerRows(output, menuId, providerKey) {
  var spec = providers[providerKey]
  if (!spec) return []
  var lines = String(output || "").split("\n")
  var rows = []
  var takenIds = ({})
  for (var i = 0; i < lines.length; i++) {
    var line = lines[i].trim()
    if (!line) continue
    var parts = line.split("\t")
    var label = parts[0] || ""
    var value = parts[1] || parts[0] || ""
    var current = parts[2] || ""
    var aliases = parts[3] ? [parts[3]] : []
    if (!label) continue
    // Distinct values can slugify alike — Fira Code and Fira-Code both give
    // fira-code — and a repeated id is dropped, which would silently lose a
    // row from the list. Nudge it until it is the row's own.
    var rowId = menuId + "." + slugify(value)
    while (takenIds[rowId]) rowId += "-"
    takenIds[rowId] = true
    rows.push({
      id: rowId, parent: menuId, kind: "action",
      icon: (value === current) ? "✓" : (spec.icon || ""),
      label: label, title: "", target: "", description: spec.describe(label),
      action: "", choice: {provider: providerKey, value: value},
      provider: "", aliases: aliases, when: "", checked: "", order: 0
    })
  }
  return rows
}

function item(items, id) {
  return items && items[id] ? items[id] : null
}

function slugify(value) {
  return String(value || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "item"
}

function pathFor(items, id) {
  var labels = []
  var current = item(items, id)
  var guard = 0

  while (current && current.id !== "root" && guard < 32) {
    labels.unshift(current.label)
    current = item(items, current.parent)
    guard += 1
  }

  return labels.join(" › ")
}

function parentPathFor(items, id) {
  var entry = item(items, id)
  if (!entry || !entry.parent || entry.parent === "root") return ""
  return pathFor(items, entry.parent)
}

function isDescendantOf(items, id, ancestorId) {
  if (ancestorId === "root") return id !== "root"

  var current = item(items, id)
  var guard = 0
  while (current && current.parent && guard < 32) {
    if (current.parent === ancestorId) return true
    current = item(items, current.parent)
    guard += 1
  }

  return false
}

// `ticked` adds the ✓ regardless of `checked:`; Disabled rows are ticked, as in Omarchy's menu.
function labelFor(entry, checkedAnswers, ticked) {
  if (!entry) return ""
  if (ticked || (entry.checked && checkedAnswers && checkedAnswers[entry.id])) return entry.label + " ✓"
  return entry.label
}

if (typeof module !== "undefined") {
  module.exports = {
    stripJsonc: stripJsonc,
    normalizeAliases: normalizeAliases,
    normalizeItem: normalizeItem,
    parseMenuJsonc: parseMenuJsonc,
    mergeMenuSources: mergeMenuSources,
    mergeAppRows: mergeAppRows,
    swapProviderRows: swapProviderRows,
    providers: providers,
    providerRows: providerRows,
    item: item,
    slugify: slugify,
    pathFor: pathFor,
    parentPathFor: parentPathFor,
    isDescendantOf: isDescendantOf,
    labelFor: labelFor
  }
}
