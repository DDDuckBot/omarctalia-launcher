// Data adapter for the installed Omarchy menu model. No windows or action execution.
import QtQuick
import Quickshell
import Quickshell.Io
import "MenuModel.js" as MenuModel
import "PolicyCheck.js" as PolicyCheck
import "Listing.js" as Listing
import "AppCatalog.js" as AppCatalog

Item {
  id: root
  property string omarchyPath: "/usr/share/omarchy"
  property var appLibrary: null
  property bool opened: false
  property string activeMenu: "root"
  property string filterText: ""
  property var defaultMenuItems: [{id: "apps", label: "Apps", provider: "apps"}]
  property bool defaultReady: false
  property bool userReady: false
  property var issues: ({})
  readonly property string statusMessage: Object.keys(issues).map(function(k) { return root.issues[k] }).join(" · ")
  property int lookupTimeoutSeconds: 12
  property bool autoLoad: true

  function setIssue(key, message) {
    if ((issues[key] || "") === message) return
    var next = Object.assign({}, issues)
    if (message) { next[key] = message; console.warn("Omarctalia Launcher:", message) }
    else delete next[key]
    issues = next
  }

  function acceptSource(raw, user) {
    var key = user ? "user-menu" : "default-menu"
    var previous = user ? userMenuItems : defaultMenuItems
    if (user) userReady = true
    else defaultReady = true
    try {
      var parsed = MenuModel.parseMenuJsonc(raw)
      if (!user && !parsed.length) throw new Error("Default menu is empty")
      if (user) userMenuItems = parsed
      else defaultMenuItems = parsed
      if (defaultReady && userReady) rebuildItemsFromSources()
      setIssue(key, "")
      return true
    } catch (error) {
      if (user) userMenuItems = previous
      else defaultMenuItems = previous
      console.warn("Omarctalia menu parse:", String(error))
      setIssue(key, "Could not load " + (user ? "custom" : "default") + " menu changes; keeping the working menu.")
      loadFirstMenu()
      return false
    }
  }

  function sourceUnavailable(user, error) {
    if (user && error === FileViewError.FileNotFound) { acceptSource("{}", true); return }
    if (user) userReady = true
    else defaultReady = true
    setIssue(user ? "user-menu" : "default-menu", "Could not read " + (user ? "custom" : "default") + " menu; keeping the working menu.")
    loadFirstMenu()
  }

  // When a source fails before any menu has loaded, show what there is,
  // falling back to the default menu alone if the custom one breaks the merge.
  function loadFirstMenu() {
    if (rowsLoaded || !defaultReady || !userReady) return
    try { rebuildItemsFromSources() } catch (fallbackError) {
      userMenuItems = []
      rebuildItemsFromSources()
      setIssue("user-menu", "Custom menu could not be loaded; showing the default menu.")
    }
  }
  property var userMenuItems: []
  property var items: ({})
  property var itemOrder: []
  property bool rowsLoaded: false
  // Goes up each time the menu is rebuilt; a Provider or check reply from an
  // older menu is ignored.
  property int menuRevision: 0
  property var providersLoaded: ({})
  property var providerQueue: []
  // Whether the Apps menu is filled from the app catalog (Apps is not a Provider).
  property bool appsLive: false
  property string defaultMenuPath: omarchyPath + "/default/omarchy/omarchy-menu.jsonc"
  // Optional explicit real path for dotfiles-managed menus; no symlinks are followed.
  property string customMenuPath: ""
  property string userMenuPath: Quickshell.env("HOME") + "/.config/omarchy/extensions/omarchy-menu.jsonc"
  signal changed()
  function rebuildDisplay() { changed() }
  readonly property string broker: decodeURIComponent(Qt.resolvedUrl("command-broker.py").toString().replace(/^file:\/\//, ""))
  function prepare() {
    refreshSources()
    evaluateGuards()
    if (root.appsLive) root.refreshAppRows()
    loadProviderForMenu("apps")
    loadProviderForMenu(activeMenu)
  }
  function item(id) {
    return root.items[id] || null
  }

  // Merge defaults + user extension. Later entries override earlier ones
  // on a per-key basis (so the user can tweak label/icon/action without
  // re-declaring the whole row).
  function rebuildItemsFromSources() {
    var mergedMenu = MenuModel.mergeMenuSources(root.defaultMenuItems, root.userMenuItems, PolicyCheck.effectiveRow)
    root.answers = PolicyCheck.parseAnswers("")
    root.menuRevision += 1
    root.providersLoaded = ({})
    root.providerQueue = []
    root.appsLive = false
    // Destructive actions are compared with the packaged stock menu alone, before
    // the shared extension; if it cannot be merged they stay hidden.
    var stockItems = null
    try { stockItems = MenuModel.mergeMenuSources(root.defaultMenuItems, [], PolicyCheck.effectiveRow).items } catch (stockError) {}
    var judged = PolicyCheck.checkMenu(mergedMenu.items, mergedMenu.itemOrder, root.commandPolicy || ({}), stockItems)
    root.setIssue("policy", root.commandPolicy ? "" : "Command policy could not be loaded; menu commands are hidden.")
    if (judged.blockedCount !== root.blockedRowCount) {
      root.blockedRowCount = judged.blockedCount
      // console.log, not console.info: the Omarchy shell's log drops info messages.
      console.log("Omarctalia Launcher:", judged.blockedCount, "blocked menu rows (not approved by the command policy)")
    }
    var withApps = MenuModel.mergeAppRows(judged.items, judged.itemOrder, root.publishedAppSnapshot)
    root.items = withApps.items
    root.itemOrder = withApps.itemOrder
    root.rowsLoaded = true
    if (root.opened) root.loadProviderForMenu("apps")
    root.evaluateGuards()
    if (root.opened) {
      root.rebuildDisplay()
      if (root.filterText.trim()) root.loadProvidersForSearch()
      else root.loadProviderForMenu(root.activeMenu)
    }
  }

  // Apps is not a Provider: its App rows come from the shared AppLibrary
  // (DesktopEntries) instead of a bash enumeration, so they carry image
  // icons, launch feedback, and uninstall support like the launcher.
  function refreshAppRows() {
    var rows = root.appLibrary && typeof root.appLibrary.sortedEntries === "function" ? root.appLibrary.sortedEntries("") :
      (DesktopEntries.applications.values || []).filter(function(e) { return !e.noDisplay }).map(function(e) { return {entry: e} })
    root.refreshAppCandidates(rows)
  }

  // The current generation owns these rows and responses. Search only reads
  // the published snapshot; it never performs metadata/filesystem queries.
  property int appsGeneration: 0
  property var appCandidates: []
  property var appAvailabilityQueue: []
  property var appAvailability: ({})
  property bool appQueryActive: false
  property bool appsRefreshing: false
  property var publishedAppSnapshot: []
  property bool hasPublishedApps: false
  property string appCandidateSignature: ""
  readonly property bool appsPending: root.appsRefreshing

  function refreshAppCandidates(rows) {
    var checks = AppCatalog.plan(rows)
    // Coalesce duplicate model notifications while the same snapshot is being
    // checked. A later open still rechecks executable availability.
    if (root.appsRefreshing && checks.signature === root.appCandidateSignature) return
    root.appsRefreshing = true // before any queue/candidate notifications
    root.appCandidateSignature = checks.signature
    root.appsGeneration += 1
    root.appCandidates = checks.candidates
    root.appAvailability = ({})
    root.appAvailabilityQueue = []
    // Each publish gets rows of its own: merging writes their `order`, so rows
    // shared between publishes would be written while the catalog holds them.
    if (!root.hasPublishedApps) root.publishAppRows(AppCatalog.rows(checks.candidates, null).rows)
    if (!checks.batches) {
      root.publishAppRows(AppCatalog.rows(checks.candidates, null).rows)
      root.setIssue("apps-availability", "Application catalog exceeds its availability-check limit; showing unchecked apps.")
      root.appsRefreshing = false
      return
    }
    root.appAvailabilityQueue = checks.batches
    if (!checks.batches.length) { root.publishAvailableApps(); return }
    root.startAppAvailability()
  }

  function startAppAvailability() {
    if (root.appQueryActive || !root.appAvailabilityQueue.length) return
    // After a watchdog timeout, wait for the old process to actually exit.
    // Never overwrite its IDs/generation while a reply can still arrive.
    if (appAvailabilityProc.running) {
      root.appQueryActive = true
      return
    }
    root.appQueryActive = true // before removing the final queued batch
    var queue = root.appAvailabilityQueue.slice()
    appAvailabilityProc.ids = queue.shift()
    root.appAvailabilityQueue = queue
    appAvailabilityProc.generation = root.appsGeneration
    appAvailabilityProc.collected = ""
    appAvailabilityProc.failed = false
    appAvailabilityProc.abandoned = false
    appAvailabilityProc.stdinEnabled = true
    appAvailabilityProc.running = true
  }

  function acceptAppAvailability(generation, ids, records) {
    if (generation !== root.appsGeneration) return false
    root.appAvailability = AppCatalog.withReply(root.appAvailability, ids, records)
    return true
  }

  function failAppBatch(ids) {
    root.appAvailability = AppCatalog.withUnchecked(root.appAvailability, ids)
  }

  function publishAvailableApps() {
    var listed = AppCatalog.rows(root.appCandidates, root.appAvailability)
    root.publishAppRows(listed.rows)
    root.setIssue("apps-availability", listed.issue)
    root.appsRefreshing = false
  }

  // Lists these App rows under Apps, redrawing only when they changed.
  function publishAppRows(appRows) {
    var unchanged = root.hasPublishedApps && JSON.stringify(root.publishedAppSnapshot) === JSON.stringify(appRows)
    root.publishedAppSnapshot = appRows
    root.hasPublishedApps = true
    var merged = MenuModel.mergeAppRows(root.items, root.itemOrder, appRows)
    root.items = merged.items
    root.itemOrder = merged.itemOrder
    if (root.opened && !unchanged) root.rebuildDisplay()
  }

  Process {
    id: appAvailabilityProc
    command: ["/usr/bin/timeout", "--kill-after=1s", "10s", "/usr/bin/python3", "-I", root.broker, "apps-availability"]
    environment: ({PATH: "/usr/bin", LD_PRELOAD: "", LD_LIBRARY_PATH: "", PYTHONPATH: "", PYTHONHOME: "", PYTHONSTARTUP: "", BASH_ENV: "", ENV: ""})
    property int generation: 0
    property var ids: []
    property string collected: ""
    property bool failed: false
    property bool abandoned: false
    onStarted: {
      write(JSON.stringify(ids))
      stdinEnabled = false
    }
    stdout: SplitParser {
      onRead: function(data) {
        if (appAvailabilityProc.collected.length + data.length > 65536) {
          appAvailabilityProc.failed = true
          appAvailabilityProc.signal(15)
        } else appAvailabilityProc.collected += data + "\n"
      }
    }
    onExited: function(code, status) {
      if (!abandoned && generation === root.appsGeneration) {
        try {
          if (code !== 0 || status !== 0 || failed) throw new Error("Availability query failed")
          root.acceptAppAvailability(generation, ids, JSON.parse(collected))
        } catch (error) {
          root.failAppBatch(ids)
        }
        if (!root.appAvailabilityQueue.length) root.publishAvailableApps()
      }
      root.appQueryActive = false
      Qt.callLater(function() { root.startAppAvailability() })
    }
  }
  Timer {
    objectName: "applicationAvailabilityWatchdog"
    interval: 12000
    running: root.appQueryActive
    onTriggered: {
      // Failed start/delayed exit: preserve completed batches, use the original
      // candidate visibility for unanswered IDs, and disregard late replies.
      appAvailabilityProc.abandoned = true
      if (appAvailabilityProc.generation === root.appsGeneration) root.failAppBatch(appAvailabilityProc.ids)
      for (var ids of root.appAvailabilityQueue) root.failAppBatch(ids)
      root.appAvailabilityQueue = []
      root.publishAvailableApps()
      root.appQueryActive = false
      appAvailabilityProc.running = false
      if (appAvailabilityProc.running) appAvailabilityProc.signal(9)
    }
  }

  // Whether a menu still needs its rows from a Provider (or, for Apps, from the
  // launcher's own app catalog): the row exists, is not Blocked, names one, and
  // has not loaded since the menu was last rebuilt.
  function needsProviderRows(id) {
    var entry = root.item(id)
    if (!entry || entry.policyBlocked || !entry.provider) return false
    return entry.provider === "apps" ? !root.appsLive : !root.providersLoaded[id]
  }

  // Records whether a menu's Provider rows are loaded. The map is replaced,
  // never written in place (see MenuModel.js on lost writes).
  function markProviderLoaded(id, loaded) {
    var next = Object.assign({}, root.providersLoaded)
    next[id] = loaded
    root.providersLoaded = next
  }

  // Loads a menu's Provider rows, or queues them behind the load in flight.
  // Apps comes from the shared app catalog, never from the broker, so it never queues.
  function loadProviderForMenu(id) {
    if (!root.needsProviderRows(id)) return
    if (root.item(id).provider === "apps") {
      root.appsLive = true
      root.refreshAppRows()
      return
    }
    if (root.providerQueue.indexOf(id) < 0) root.providerQueue = root.providerQueue.concat([id])
    root.startNextProvider()
  }

  // Starts the first queued menu that still needs its rows, unless a load is in
  // flight. Runs for each new request and again after each reply, so menus load
  // in the order they were asked for. The queue is replaced, never shifted.
  function startNextProvider() {
    if (providerProc.running) return
    var queue = root.providerQueue
    while (queue.length > 0) {
      var id = queue[0]
      queue = queue.slice(1)
      if (!root.needsProviderRows(id)) continue
      var entry = root.item(id)
      if (!MenuModel.providers[entry.provider]) {
        root.setIssue("provider:" + id, "This menu provider is not supported: " + entry.provider)
        continue
      }
      root.providerQueue = queue
      root.markProviderLoaded(id, true)
      providerProc.menuId = id
      providerProc.providerKey = entry.provider
      providerProc.revision = root.menuRevision
      providerProc.collected = ""
      providerProc.overflow = false
      providerProc.command = ["/usr/bin/timeout", "--kill-after=2s", root.lookupTimeoutSeconds + "s", "/usr/bin/python3", "-I", root.broker, "provider", entry.provider]
      providerProc.running = true
      return
    }
    root.providerQueue = queue
  }

  function mergeProviderRows(rows, menuId, providerKey) {
    // Not redundant: an unknown provider gives no rows, and swapping in none would wipe the menu's rows.
    if (!MenuModel.providers[providerKey]) return
    var merged = MenuModel.swapProviderRows(root.items, root.itemOrder, menuId, MenuModel.providerRows(rows, menuId, providerKey))
    root.items = merged.items
    root.itemOrder = merged.itemOrder
    if (root.opened) root.rebuildDisplay()
  }

  // Entering a submenu is the one moment a volatile list is worth paying for
  // again: it may have been reshaped by the last pick from it. Search doesn't
  // invalidate, or every keystroke would restart the same enumeration.
  function invalidateVolatileProvider(id) {
    var entry = root.item(id)
    var spec = entry && entry.provider ? MenuModel.providers[entry.provider] : null
    if (!spec || !spec.volatile) return
    root.markProviderLoaded(id, false)
  }

  function loadProvidersForSearch() {
    var active = root.item(root.activeMenu) ? root.activeMenu : "root"
    for (var i = 0; i < root.itemOrder.length; i++) {
      var id = root.itemOrder[i]
      if (!root.needsProviderRows(id)) continue  // cheap test first: most rows have no Provider
      if (active !== "root" && id !== active && !root.isDescendantOf(id, active)) continue
      root.loadProviderForMenu(id)
    }
  }

  function pathFor(id) {
    return MenuModel.pathFor(root.items, id)
  }

  function isDescendantOf(id, ancestorId) {
    return MenuModel.isDescendantOf(root.items, id, ancestorId)
  }

  // Whether a Menu row is shown, by the listing's rule (Listing.isShown): its
  // `when:` holds, a static submenu has something to show (Provider menus load
  // on demand), no menu above it is blocked or hidden, and a link leads to a
  // menu that is shown. The launcher's Listing applies the same rule.
  function isVisible(entry) {
    return Listing.isShown({model: MenuModel, items: root.items, itemOrder: root.itemOrder, when: root.answers.when}, entry)
  }

  // A Disabled row stays listed but dimmed and cannot be selected, as in
  // Omarchy's menu: its `disabled:` condition holds (for example, the software
  // is installed). A row whose condition has no answer yet counts as disabled.
  function isDisabled(entry) {
    return Listing.isDisabled(entry, root.answers.disabled)
  }

  Process {
    id: providerProc
    property string menuId: ""
    property string providerKey: ""
    property string collected: ""
    property int revision: 0
    property bool overflow: false
    stdout: SplitParser {
      onRead: function(data) {
        if (providerProc.collected.length + data.length < 1048576) providerProc.collected += data + "\n"
        else providerProc.overflow = true
      }
    }
    onExited: function(exitCode, exitStatus) {
      if (providerProc.revision === root.menuRevision) {
        if (exitCode === 0 && exitStatus === 0 && !providerProc.overflow) {
          root.mergeProviderRows(providerProc.collected, providerProc.menuId, providerProc.providerKey)
          root.setIssue("provider:" + providerProc.menuId, "")
        } else {
          root.markProviderLoaded(providerProc.menuId, false)
          root.setIssue("provider:" + providerProc.menuId, "Could not refresh menu choices; reopen this category to retry.")
        }
      }
      // Do not retry failures in a loop; the next user visit can request a retry.
      Qt.callLater(function() { root.startNextProvider() })
    }
  }

  Connections {
    target: DesktopEntries.applications
    function onValuesChanged() { if (!root.appLibrary && root.appsLive) root.refreshAppRows() }
  }
  Connections {
    target: root.appLibrary
    function onAppsChanged() {
      if (root.appsLive) root.refreshAppRows()
    }
  }

  // The reviewed Command policy is the plugin's own file, as trusted as this
  // QML, so it is read directly. Blocking makes it available before any row is
  // judged; if it is missing or malformed every row with commands stays hidden.
  readonly property var commandPolicy: PolicyCheck.parsePolicy(policyFile.text())
  property int blockedRowCount: -1
  FileView {
    id: policyFile
    path: decodeURIComponent(Qt.resolvedUrl("CommandPolicy.json").toString().replace(/^file:\/\//, ""))
    blockLoading: true
    printErrors: false
  }

  // Shared menus are not read with FileView: even an eager preload could read a
  // FIFO or an unbounded shared file. Poll through the isolated bounded reader.
  property string lastDefaultSource: ""
  property string lastUserSource: ""
  function refreshSources() {
    if (!autoLoad || menuRead.running) return
    menuRead.bytes = 0
    menuRead.records = []
    menuRead.failed = false
    menuRead.running = true
  }
  Component.onCompleted: refreshSources()
  Timer {
    interval: root.opened ? 1000 : 10000
    running: root.autoLoad
    repeat: true
    onTriggered: root.refreshSources()
  }
  Process {
    id: menuRead
    command: ["/usr/bin/timeout", "--kill-after=1s", "2s", "/usr/bin/python3", "-I", root.broker, "menus", root.customMenuPath || root.userMenuPath]
    property int bytes: 0
    property var records: []
    property bool failed: false
    stdout: SplitParser {
      onRead: function(data) {
        if (menuRead.failed) return
        menuRead.bytes += data.length
        if (menuRead.bytes > 1600000 || menuRead.records.length >= 2 || data.length > 800000) {
          menuRead.failed = true
          menuRead.signal(15)
          return
        }
        try { menuRead.records.push(JSON.parse(data)) }
        catch (error) { menuRead.failed = true }
      }
    }
    onExited: function(code, status) {
      if (code !== 0 || status !== 0 || failed || records.length !== 2) {
        root.sourceUnavailable(false, -1)
        root.sourceUnavailable(true, -1)
        return
      }
      for (var record of records) {
        if (record.status === "ok" || (record.user && record.status === "missing")) {
          var text = record.status === "missing" ? "{}" : record.text
          var previous = record.user ? root.lastUserSource : root.lastDefaultSource
          if (text !== previous || (record.user ? !root.userReady : !root.defaultReady)) {
            if (root.acceptSource(text, record.user)) {
              if (record.user) root.lastUserSource = text
              else root.lastDefaultSource = text
            }
          } else root.setIssue(record.user ? "user-menu" : "default-menu", "")
        } else root.sourceUnavailable(record.user, -1)
      }
    }
  }

  // ---------------------------------------------------------------- guards
  //
  // The broker evaluates fixed typed checks from its bundled policy.
  // Shared menu expressions are never passed to this process.

  // The check answers, one map per condition field, id → true|false:
  // `when` allows visibility, `checked` shows ✓, `disabled` dims a row and makes
  // it unselectable. A row with no answer is hidden, unticked and disabled.
  property var answers: PolicyCheck.parseAnswers("")
  property bool guardsPending: false
  // The menuRevision whose checks last finished, answered or failed. Until it
  // matches, a row without an answer may still gain one.
  property int answersRevision: -1

  function evaluateGuards() {
    // Process ignores a command change while it is running, and `collected`
    // belongs to the run in flight, so a second evaluation cannot overwrite
    // the first: it would throw away the lines already read and never start.
    // The surviving tail then lands as the whole answer, and every id lost
    // with it loses its answer: its row hides, its checkmark goes, and a
    // Disabled row stays disabled. Wait for the run in flight and evaluate
    // once it lands instead.
    if (guardProc.running) {
      root.guardsPending = true
      return
    }
    root.guardsPending = false

    guardProc.collected = ""
    guardProc.revision = root.menuRevision
    guardProc.overflow = false
    guardProc.command = ["/usr/bin/timeout", "--kill-after=2s", root.lookupTimeoutSeconds + "s", "/usr/bin/python3", "-I", root.broker, "guards"]
    guardProc.running = true
  }

  Process {
    id: guardProc
    property string collected: ""
    property int revision: 0
    property bool overflow: false
    stdout: SplitParser {
      onRead: function(data) {
        if (guardProc.collected.length + data.length < 1048576) guardProc.collected += data + "\n"
        else guardProc.overflow = true
      }
    }
    onExited: function(exitCode, exitStatus) {
      // A batch that was killed rather than finished has only told us about
      // the rows it reached, and a row whose `when:` went unanswered hides.
      // Keep the last complete set rather than let a half-read one through.
      // A signal leaves the exit code at 0, so the status is what tells us.
      if (guardProc.revision !== root.menuRevision) {
        Qt.callLater(function() { root.evaluateGuards() })
        return
      }
      if (exitCode !== 0 || exitStatus !== 0 || guardProc.overflow) {
        root.setIssue("guards", "Some menu availability checks failed; reopen to retry.")
        root.answersRevision = guardProc.revision
        if (root.guardsPending) Qt.callLater(function() { root.evaluateGuards() })
        return
      }

      root.answers = PolicyCheck.parseAnswers(guardProc.collected)
      root.answersRevision = guardProc.revision
      root.setIssue("guards", "")
      if (root.opened) root.rebuildDisplay()
      // Run the evaluation that had to stand aside. Deferred by a turn so the
      // process is settled before its command is set again.
      if (root.guardsPending) Qt.callLater(function() { root.evaluateGuards() })
    }
  }
}
