import QtQuick
import QtTest
import Quickshell
import Quickshell.Io
import "../" as Plugin
Item {
    id: fixture
    QtObject {
        id: library
        property var rows: []
        signal appsChanged()
        function sortedEntries(query) { return rows }
    }
    Plugin.MenuCatalog { id: shared; autoLoad: false; appLibrary: library; opened: true }
    Plugin.MenuCatalog { id: fallback; autoLoad: false; opened: true }
    property bool watchPending: false
    property bool badPendingOrdering: false
    property int previousQueueLength: 0
    Connections {
        target: shared
        function onAppCandidatesChanged() { if (fixture.watchPending && !shared.appsPending) fixture.badPendingOrdering = true }
        function onAppAvailabilityQueueChanged() {
            if (fixture.watchPending && (!shared.appsPending || (fixture.previousQueueLength > 0 && !shared.appAvailabilityQueue.length && !shared.appQueryActive))) fixture.badPendingOrdering = true
            fixture.previousQueueLength = shared.appAvailabilityQueue.length
        }
    }
    property var desktopModel: DesktopEntries.applications
    Process {
        id: editFixture
        property bool done: false
        property int result: -1
        onExited: function(code, status) { result = status === 0 ? code : -1; done = true }
    }
    TestCase {
        name: "AppAvailability"
        when: true
        function entry(id) {
            return {entry:{id:id,name:"Label " + id,genericName:"Generic",keywords:["keyword"],icon:"example",comment:"Description"}}
        }
        function ready(catalog) { tryVerify(function() { return !catalog.appsPending }, 15000) }
        function editDesktop(remove) {
            editFixture.done = false
            editFixture.command = ["/usr/bin/python3", "-I", "-c",
                "import sys; from pathlib import Path; p=Path(sys.argv[1]); assert str(p).startswith('/tmp/omarctalia-test-'); p.unlink() if sys.argv[2]=='remove' else p.write_text('[Desktop Entry]\\nType=Application\\nName=Added Model\\nExec=/does/not/exist\\n')",
                Quickshell.env("OMARCTALIA_TEST_APPLICATIONS") + "/AddedModel.desktop", remove ? "remove" : "add"]
            editFixture.running = true
            tryVerify(function() { return editFixture.done }, 3000)
            compare(editFixture.result, 0)
        }
        function init() {
            fixture.watchPending = false
            fixture.badPendingOrdering = false
            library.rows = []
            for (var catalog of [shared, fallback]) {
                catalog.acceptSource('{}', true)
                catalog.acceptSource('{"apps":{"label":"Apps","provider":"apps"}}', false)
                ready(catalog)
            }
        }
        function test_shared_filter_and_metadata() {
            library.rows = [entry("Available"), entry("Missing"), entry("NoRequirement"), entry("Available")]
            library.appsChanged()
            ready(shared)
            verify(shared.item("apps.Available") !== null)
            verify(shared.item("apps.NoRequirement") !== null)
            compare(shared.item("apps.Missing"), null)
            compare(shared.item("apps.Available").label, "Label Available")
            compare(shared.item("apps.Available").description, "Description")
            compare(shared.item("apps.Available").aliases.join(","), "Generic,keyword")
            compare(shared.itemOrder.filter(function(id) { return id === "apps.Available" }).length, 1)
            compare(shared.itemOrder.filter(function(id) { return id.indexOf("apps.") === 0 }).join(","), "apps.Available,apps.NoRequirement")
        }
        function test_fallback_real_desktop_model() {
            tryVerify(function() { return fixture.desktopModel.values.length >= 3 }, 5000)
            fallback.refreshAppRows()
            ready(fallback)
            verify(fallback.item("apps.Available") !== null)
            verify(fallback.item("apps.NoRequirement") !== null)
            compare(fallback.item("apps.Missing"), null)
            compare(fallback.item("apps.Hidden"), null)
            compare(fallback.item("apps.NoDisplay"), null)
        }
        function test_refresh_add_remove_and_inflight_replacement() {
            library.rows = [entry("Available")]
            library.appsChanged()
            // Replace the candidate snapshot while its query is in flight.
            library.rows = [entry("NoRequirement")]
            library.appsChanged()
            ready(shared)
            compare(shared.item("apps.Available"), null)
            verify(shared.item("apps.NoRequirement") !== null)
            library.rows = []
            library.appsChanged()
            ready(shared)
            compare(shared.item("apps.NoRequirement"), null)
        }
        function test_fallback_desktop_model_add_remove() {
            editDesktop(false)
            tryVerify(function() { return fixture.desktopModel.values.some(function(e) { return e.id === "AddedModel" }) }, 5000)
            ready(fallback)
            verify(fallback.item("apps.AddedModel") !== null)
            editDesktop(true)
            tryVerify(function() { return !fixture.desktopModel.values.some(function(e) { return e.id === "AddedModel" }) }, 5000)
            ready(fallback)
            compare(fallback.item("apps.AddedModel"), null)
        }
        function test_unverifiable_definition_and_model_limit() {
            library.rows = [entry("NotIndexed"), entry("NoRequirement")]
            library.appsChanged()
            ready(shared)
            compare(shared.item("apps.NotIndexed"), null)
            verify(shared.item("apps.NoRequirement") !== null)
            verify(shared.issues["apps-availability"].length > 0)
            var rows = []
            for (var i = 0; i < 4097; i++) rows.push(entry("OverLimit"+i))
            library.rows = rows
            library.appsChanged()
            verify(!shared.appsPending)
            compare(shared.itemOrder.filter(function(id) { return id.indexOf("apps.") === 0 }).length, 4097)
            verify(shared.issues["apps-availability"].indexOf("limit") >= 0)
        }
        function test_old_reply_rejected() {
            var generation = shared.appsGeneration
            library.rows = [entry("NoRequirement")]
            library.appsChanged()
            verify(!shared.acceptAppAvailability(generation, ["Missing"], [{id:"Missing",status:"available"}]))
            ready(shared)
            compare(shared.item("apps.Missing"), null)
            verify(shared.item("apps.NoRequirement") !== null)
        }
        function test_real_watchdog_and_next_open() {
            var watchdog = null
            for (var resource of shared.resources) {
                if (resource.objectName === "applicationAvailabilityWatchdog") watchdog = resource
            }
            verify(watchdog !== null)
            watchdog.interval = 100
            library.rows = [entry("Watchdog")]
            library.appsChanged()
            verify(shared.appsPending)
            ready(shared)
            verify(shared.item("apps.Watchdog") !== null)
            verify(shared.issues["apps-availability"].indexOf("unchecked") >= 0)
            watchdog.interval = 12000
            library.rows = [entry("NoRequirement")]
            library.appsChanged()
            ready(shared)
            compare(shared.item("apps.Watchdog"), null)
            verify(shared.item("apps.NoRequirement") !== null)
        }
        function test_pending_snapshot_ordering_and_duplicate_coalescing() {
            library.rows = [entry("Available"), entry("NoRequirement")]
            library.appsChanged()
            ready(shared)
            var before = JSON.stringify(shared.publishedAppSnapshot)
            fixture.watchPending = true
            library.rows = [entry("Available")]
            library.appsChanged()
            var generation = shared.appsGeneration
            library.appsChanged()
            compare(shared.appsGeneration, generation)
            verify(shared.appsPending)
            compare(JSON.stringify(shared.publishedAppSnapshot), before)
            verify(shared.item("apps.NoRequirement") !== null)
            ready(shared)
            fixture.watchPending = false
            verify(!fixture.badPendingOrdering)
            compare(shared.item("apps.NoRequirement"), null)
        }
        function test_candidate_metadata_is_a_snapshot() {
            var row = entry("Available")
            library.rows = [row]
            library.appsChanged()
            row.entry.name = "Changed after request"
            ready(shared)
            compare(shared.item("apps.Available").label, "Label Available")
        }
        function test_broker_refusal_falls_back_with_healthy_bystander() {
            library.rows = [entry("NoRequirement")]
            library.appsChanged()
            ready(shared)
            library.rows = [entry("QueryRefusal"), entry("NoRequirement")]
            library.appsChanged()
            verify(shared.item("apps.NoRequirement") !== null)
            ready(shared)
            verify(shared.item("apps.QueryRefusal") !== null)
            verify(shared.item("apps.NoRequirement") !== null)
            verify(shared.issues["apps-availability"].indexOf("unchecked") >= 0)
        }
        function test_previously_unavailable_app_after_failed_query() {
            library.rows = [entry("Missing")]
            library.appsChanged()
            ready(shared)
            compare(shared.item("apps.Missing"), null)
            library.rows = [entry("Missing"), entry("QueryRefusal")]
            library.appsChanged()
            ready(shared)
            verify(shared.item("apps.Missing") !== null)
            verify(shared.issues["apps-availability"].indexOf("unchecked") >= 0)
        }
        function test_failed_later_batch_keeps_completed_filters() {
            var rows = [entry("Missing")]
            for (var i = 0; i < 127; i++) rows.push(entry("Batch"+i))
            rows.push(entry("QueryRefusal"))
            library.rows = rows
            library.appsChanged()
            ready(shared)
            compare(shared.item("apps.Missing"), null)
            compare(shared.itemOrder.filter(function(id) { return id.indexOf("apps.Batch") === 0 }).length, 127)
            verify(shared.item("apps.QueryRefusal") !== null)
        }
        function test_invalid_reply_and_literal_special_id() {
            verifyException(function() { shared.acceptAppAvailability(shared.appsGeneration, ["Available"], []) })
            verifyException(function() { shared.acceptAppAvailability(shared.appsGeneration, ["Available"], [{id:"Missing",status:"available"}]) })
            verifyException(function() { shared.acceptAppAvailability(shared.appsGeneration, ["Available"], [{id:"Available",status:"available",text:"must not leak"}]) })
            library.rows = [entry("__proto__")]
            library.appsChanged()
            ready(shared)
            verify(shared.item("apps.__proto__") !== null)
        }
        function verifyException(fn) {
            var thrown = false
            try { fn() } catch (error) { thrown = true }
            verify(thrown)
        }
        function test_batch_limit_and_search_does_not_query() {
            var rows = []
            for (var i = 0; i < 129; i++) rows.push(entry("Batch"+i))
            library.rows = rows
            library.appsChanged()
            ready(shared)
            compare(shared.itemOrder.filter(function(id) { return id.indexOf("apps.Batch") === 0 }).length, 129)
            var generation = shared.appsGeneration
            for (var query of ["B", "Ba", "Bat", "Batch"]) {
                shared.filterText = query
                shared.loadProvidersForSearch()
            }
            compare(shared.appsGeneration, generation)
            verify(!shared.appsPending)
            shared.prepare()
            verify(shared.appsGeneration > generation)
            ready(shared)
        }
        function test_unicode_nested_ids_fit_response_budget() {
            var prefix = Array(61).join("Ω")
            prefix = prefix + "-" + prefix + "-" + prefix + "-Unicode"
            var rows = []
            for (var i = 0; i < 128; i++) rows.push(entry(prefix + i))
            library.rows = rows
            library.appsChanged()
            ready(shared)
            compare(shared.itemOrder.filter(function(id) { return id.indexOf("apps." + prefix) === 0 }).length, 128)
            verify(!shared.issues["apps-availability"])
        }
        function cleanup() {
            if (qtest_results.failed) console.warn("Availability assertion failed in " + qtest_results.functionName)
        }
        function cleanupTestCase() {
            console.log("OMARCTALIA_TEST_RESULT=" + JSON.stringify({failed:qtest_results.failCount,passed:qtest_results.passCount}))
            Qt.quit()
        }
    }
}
