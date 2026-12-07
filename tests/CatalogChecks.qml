import QtQuick
import QtTest
import Quickshell
import Quickshell.Io
import "../" as Plugin
import "../PolicyCheck.js" as PolicyCheck
Item {
    Plugin.MenuCatalog { id: catalog; autoLoad: false; lookupTimeoutSeconds: 1 }
    Plugin.MenuCatalog { id: startup; autoLoad: false }
    Plugin.MenuCatalog { id: providers; autoLoad: false }
    Plugin.MenuCatalog { id: unstocked; autoLoad: false }
    FileView {
        id: behaviour
        path: decodeURIComponent(Qt.resolvedUrl("provider-behaviour").toString().replace(/^file:\/\//, ""))
        blockWrites: true
        printErrors: false
    }
    Plugin.MenuCatalog {
        id: guarded; autoLoad: false; lookupTimeoutSeconds: 5
        // Every revision the catalog publishes as answered or failed, in order.
        property var published: []
        onAnswersRevisionChanged: published = published.concat([answersRevision])
    }
    FileView {
        id: guardBehaviour
        path: decodeURIComponent(Qt.resolvedUrl("guard-behaviour").toString().replace(/^file:\/\//, ""))
        blockWrites: true
        printErrors: false
    }
    Plugin.VirtualMachines { id: vms; connectionUri: "qemu:///system" }
    FileView {
        id: vmReply
        path: decodeURIComponent(Qt.resolvedUrl("vm-reply").toString().replace(/^file:\/\//, ""))
        blockWrites: true
        printErrors: false
    }
    TestCase {
        name: "CatalogRecovery"
        when: true
        function init() {
            catalog.acceptSource('{}', true)
            catalog.acceptSource('{"about":{"label":"About","action":"omarchy-launch-about"}}', false)

        }
        function test_partial_and_invalid() {
            verify(catalog.acceptSource('{"about":{"description":"New description"}}', true))
            compare(catalog.item('about').action, 'omarchy-launch-about')
            compare(catalog.item('about').label, 'About')
            verify(!catalog.acceptSource('{"about":', true))
            compare(catalog.item('about').description, 'New description')
            verify(catalog.statusMessage.length > 0)
            verify(catalog.acceptSource('{}', true))
            compare(catalog.item('about').description, '')
            verify(!catalog.issues['user-menu'])
            verify(!catalog.acceptSource('{"orphan.child":{}}', false))
            compare(catalog.item('about').action, 'omarchy-launch-about')
        }
        function test_reverse_startup() {
            verify(startup.acceptSource('{"about":{"description":"Override"}}', true))
            verify(startup.acceptSource('{"about":{"label":"About","action":"omarchy-launch-about"}}', false))
            compare(startup.item('about').action, 'omarchy-launch-about')
            compare(startup.item('about').description, 'Override')
        }
        function test_untrusted_executable_fields() {
            verify(catalog.isVisible(catalog.item('about')))
            for (var field of ['action', 'when', 'checked', 'provider']) {
                var patch = {about: {}}
                patch.about[field] = '/usr/bin/touch /tmp/omarctalia-injection'
                verify(catalog.acceptSource(JSON.stringify(patch), true))
                verify(catalog.item('about').policyBlocked)
                verify(!catalog.isVisible(catalog.item('about')))
                catalog.acceptSource('{}', true)
            }
            verify(catalog.acceptSource('{"custom":{"action":"echo injected"}}', true))
            verify(!catalog.isVisible(catalog.item('custom')))
            verify(!catalog.issues.policy)
        }
        function test_apps_dock_action_stays_visible() {
            var upstream = '{"apps":{"label":"Apps","provider":"apps","action":"omarchy-shell omarchy.dock apps"}}'
            verify(catalog.acceptSource(upstream, false))
            verify(!catalog.item('apps').policyBlocked)
            verify(catalog.isVisible(catalog.item('apps')))
            compare(catalog.item('apps').kind, 'menu')
            verify(catalog.acceptSource('{"apps":{"action":"echo injected"}}', true))
            verify(catalog.isVisible(catalog.item('apps')))
            compare(catalog.item('apps').action, '')
        }
        function test_link_to_apps_loads() {
            // Omarchy 4.5's Apps row carries a dock action; a link to it must still load.
            var upstream = '{"apps":{"label":"Apps","provider":"apps","action":"omarchy-shell omarchy.dock apps"}}'
            verify(catalog.acceptSource(upstream, false))
            verify(catalog.acceptSource('{"my-apps":{"label":"My Apps","target":"apps"}}', true))
            compare(catalog.item('my-apps').kind, 'link')
            verify(catalog.isVisible(catalog.item('my-apps')))
            verify(!catalog.issues['user-menu'])
        }
        function test_guard_answers_reach_each_condition() {
            // tests/run.py runs this file beside a fake broker whose `guards` mode prints fixed
            // lines (see FAKE_GUARDS there), so the answers do not depend on this machine.
            var expected = {when: {x: true, "odd:id": false}, checked: {x: false, y: false}, disabled: {z: true, ok: false}}
            compare(JSON.stringify(Object.keys(expected)), JSON.stringify(PolicyCheck.CONDITIONS.map(function(c) { return c.field })))
            startup.answers = PolicyCheck.parseAnswers("")
            startup.evaluateGuards()
            tryVerify(function() {
                return !startup.guardsPending && JSON.stringify(startup.answers) === JSON.stringify(expected)
            }, 10000)
            compare(JSON.stringify(startup.answers), JSON.stringify(expected))
            // An id with no answer line is absent from every map, so its Disabled row stays disabled.
            for (var c of PolicyCheck.CONDITIONS) verify(!("unanswered" in startup.answers[c.field]), c.field)
            verify(startup.isDisabled({id: "unanswered", disabled: "check"}))
            verify(!startup.isDisabled({id: "ok", disabled: "check"}))
        }
        function test_each_condition_has_published_answers() {
            // MenuCatalog publishes one answer map per condition field, and nothing else.
            verify(PolicyCheck.CONDITIONS.length > 0)
            compare(JSON.stringify(Object.keys(catalog.answers)), JSON.stringify(PolicyCheck.CONDITIONS.map(function(c) { return c.field })))
            for (var condition of PolicyCheck.CONDITIONS) {
                var map = catalog.answers[condition.field]
                verify(map !== null && typeof map === "object" && !Array.isArray(map), condition.field)
            }
        }
        function test_provider_rows_with_alike_ids_are_both_kept() {
            // Fira Code and Fira-Code slugify alike; each keeps a row of its own.
            catalog.mergeProviderRows("Fira Code\tFira Code\tFira Code\nFira-Code\tFira-Code\tFira Code", "appearance.font", "fonts")
            var rows = catalog.itemOrder.filter(function(id) { return catalog.item(id).parent === "appearance.font" })
            compare(JSON.stringify(rows), JSON.stringify(["appearance.font.fira-code", "appearance.font.fira-code-"]))
            compare(catalog.item(rows[1]).choice.value, "Fira-Code")
        }
        // tests/run.py approves the inert synthetic action `run remove.synthetic.example`.
        readonly property string destructiveStock: '{"remove":{"label":"Remove"},"remove.synthetic":{"label":"Synthetic"},'
            + '"remove.synthetic.example":{"label":"Example","action":"run remove.synthetic.example"}}'
        function test_destructive_override_is_applied_and_reverted() {
            verify(catalog.acceptSource(destructiveStock, false))
            verify(!catalog.item('remove.synthetic.example').policyBlocked)
            verify(catalog.acceptSource('{"remove.synthetic":{"label":"Harmless"}}', true))
            compare(catalog.item('remove.synthetic.example').blockReason, 'presentation-changed')
            verify(!catalog.isVisible(catalog.item('remove.synthetic.example')))
            verify(catalog.acceptSource('{}', true))
            verify(!catalog.item('remove.synthetic.example').policyBlocked)
            compare(catalog.item('remove.synthetic.example').blockReason, '')
        }
        function test_destructive_action_without_stock_menu_stays_hidden() {
            // The default menu could not be read, so the custom menu's copy is no stock reference.
            unstocked.sourceUnavailable(false, -1)
            verify(unstocked.acceptSource(destructiveStock, true))
            compare(unstocked.item('remove.synthetic.example').blockReason, 'presentation-changed')
            verify(!unstocked.isVisible(unstocked.item('remove.synthetic.example')))
        }
        function test_description_override_allowed() {
            catalog.acceptSource('{"about":{"description":"Personal description"}}', true)
            verify(catalog.isVisible(catalog.item('about')))
            compare(catalog.item('about').description, 'Personal description')
        }

        // Provider loading runs the real Process against the fake broker (see FAKE_BROKER
        // in tests/run.py), whose answers the control file `provider-behaviour` picks.
        readonly property string fontMenus: '{"appearance":{"label":"Appearance"},"appearance.font":{"label":"Font","provider":"fonts"},' +
                                            '"test":{"label":"Test"},"test.font":{"label":"Font","provider":"fonts"}}'
        function freshProviders(answer) {
            behaviour.setText(answer)
            verify(providers.acceptSource('{}', true))
            verify(providers.acceptSource(fontMenus, false))
        }
        function choicesIn(menu) {
            return providers.itemOrder.filter(function(id) { return providers.item(id).parent === menu })
                                      .map(function(id) { return providers.item(id).label })
        }
        function test_provider_load_waits_behind_the_one_in_flight() {
            freshProviders("slow")
            providers.loadProviderForMenu("appearance.font")
            providers.loadProviderForMenu("test.font")
            compare(JSON.stringify(providers.providerQueue), JSON.stringify(["test.font"]))
            tryVerify(function() { return choicesIn("appearance.font").length === 2 && choicesIn("test.font").length === 2 }, 8000)
            compare(providers.providerQueue.length, 0)
        }
        function test_a_provider_reply_for_an_older_menu_is_ignored() {
            freshProviders("slow")
            providers.loadProviderForMenu("appearance.font")
            verify(providers.acceptSource(fontMenus, false))
            wait(1600)
            compare(choicesIn("appearance.font").length, 0)
            verify(providers.needsProviderRows("appearance.font"))
        }
        function test_a_failed_provider_load_is_retried_on_the_next_visit() {
            freshProviders("fail")
            providers.loadProviderForMenu("appearance.font")
            tryVerify(function() { return Boolean(providers.issues["provider:appearance.font"]) }, 5000)
            verify(providers.needsProviderRows("appearance.font"))
            compare(choicesIn("appearance.font").length, 0)
            behaviour.setText("answer")
            providers.loadProviderForMenu("appearance.font")
            tryVerify(function() { return choicesIn("appearance.font").length === 2 }, 5000)
            verify(!providers.issues["provider:appearance.font"])
        }
        function test_entering_a_volatile_menu_reloads_it_and_search_does_not() {
            freshProviders("answer")
            providers.loadProviderForMenu("appearance.font")
            tryVerify(function() { return choicesIn("appearance.font").length === 2 }, 5000)
            behaviour.setText("other")
            providers.loadProviderForMenu("appearance.font")
            providers.activeMenu = "root"
            providers.loadProvidersForSearch()
            wait(500)
            compare(JSON.stringify(choicesIn("appearance.font")), JSON.stringify(["Fira Code", "JetBrains Mono"]))
            providers.invalidateVolatileProvider("appearance.font")
            providers.loadProviderForMenu("appearance.font")
            tryVerify(function() { return JSON.stringify(choicesIn("appearance.font")) === JSON.stringify(["Hack"]) }, 5000)
        }

        // Guard checks run the real Process against the fake broker, whose `guards` mode the
        // control file `guard-behaviour` makes answer, answer slowly or fail. Each menu rebuild
        // starts a check; a waiting summon resolves once answersRevision reaches menuRevision.
        function rebuildGuarded(answer) {
            guardBehaviour.setText(answer)
            verify(guarded.acceptSource('{}', true))
            return guarded.menuRevision
        }
        function freshGuards() {
            guardBehaviour.setText("answer")
            verify(guarded.acceptSource('{"about":{"label":"About"}}', false))
            rebuildGuarded("answer")
            tryVerify(function() {
                return guarded.answersRevision === guarded.menuRevision && !guarded.guardsPending && !guarded.issues.guards
            }, 10000)
            guarded.published = []
        }
        function cleanup() { guardBehaviour.setText("answer") }
        function test_guard_answers_publish_their_revision() {
            freshGuards()
            var revision = rebuildGuarded("answer")
            verify(guarded.answersRevision !== revision)
            tryVerify(function() { return guarded.answersRevision === revision }, 10000)
            compare(JSON.stringify(guarded.published), JSON.stringify([revision]))
            compare(guarded.answers.when.x, true)
            verify(!guarded.issues.guards)
        }
        function test_failed_guards_publish_their_revision_and_can_be_retried() {
            freshGuards()
            var revision = rebuildGuarded("fail")
            tryVerify(function() { return guarded.answersRevision === revision }, 10000)
            compare(JSON.stringify(guarded.published), JSON.stringify([revision]))
            verify(Boolean(guarded.issues.guards))
            verify(!("x" in guarded.answers.when))
            guardBehaviour.setText("answer")
            guarded.evaluateGuards()
            tryVerify(function() { return !guarded.issues.guards && guarded.answers.when.x === true }, 10000)
            compare(guarded.answersRevision, revision)
        }
        function test_a_guard_reply_for_an_older_menu_is_not_published() {
            freshGuards()
            var stale = rebuildGuarded("slow")
            var current = rebuildGuarded("slow")
            compare(current, stale + 1)
            tryVerify(function() { return guarded.answersRevision === current }, 10000)
            // The older run finished first; its answers must not stand for either revision.
            compare(JSON.stringify(guarded.published), JSON.stringify([current]))
            compare(guarded.answers.when.x, true)
            verify(!guarded.issues.guards)
        }

        // VM search runs the real Process against the fake broker, which replies with `vm-reply`.
        function vmRow(fields) {
            return Object.assign({kind: "vm", name: "Guest", uuid: "12345678-1234-1234-1234-123456789abc", uri: "qemu:///system", state: "Stopped"}, fields || {})
        }
        function listedVms(reply) {
            vmReply.setText(reply)
            vms.lastRefresh = 0
            vms.refresh()
            tryVerify(function() { return vms.lastRefresh > 0 }, 8000)
            return Array.isArray(vms.rows) ? vms.rows.length : -1
        }
        function test_a_valid_vm_list_is_accepted() {
            compare(listedVms(JSON.stringify([vmRow(), vmRow({name: "Other"})])), 2)
            compare(vms.rows[1].name, "Other")
        }
        function test_an_invalid_vm_list_is_rejected_whole() {
            var many = []
            for (var i = 0; i < 129; i++) many.push(vmRow())
            var replies = {
                "malformed JSON": "[{",
                "not a list": JSON.stringify({rows: [vmRow()]}),
                "an empty string": '""',
                "too many rows": JSON.stringify(many),
                "a wrong kind": JSON.stringify([vmRow(), vmRow({kind: "app"})]),
                "a name that is not a string": JSON.stringify([vmRow({name: 7})]),
                "a name that is too long": JSON.stringify([vmRow({name: "x".repeat(257)})]),
                "a bad UUID": JSON.stringify([vmRow({uuid: "12345678-1234-1234-1234-123456789ABC"})]),
                "another connection": JSON.stringify([vmRow({uri: "qemu:///session"})]),
                // The first line alone would parse as a valid list; only the overflow check rejects the reply.
                "an oversized reply": JSON.stringify([vmRow()]) + "\n" + " ".repeat(70000)
            }
            for (var reason in replies) {
                compare(listedVms(JSON.stringify([vmRow()])), 1, "valid list before " + reason)
                compare(listedVms(replies[reason]), 0, reason)
            }
        }
        function cleanupTestCase() {
            console.log("OMARCTALIA_TEST_RESULT=" + JSON.stringify({failed: qtest_results.failCount, passed: qtest_results.passCount}))
            Qt.quit()
        }
    }
}
