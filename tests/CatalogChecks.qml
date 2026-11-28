import QtQuick
import QtTest
import Quickshell
import "../" as Plugin
import "../PolicyCheck.js" as PolicyCheck
Item {
    Plugin.MenuCatalog { id: catalog; autoLoad: false; lookupTimeoutSeconds: 1 }
    Plugin.MenuCatalog { id: startup; autoLoad: false }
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
            for (var condition of PolicyCheck.CONDITIONS) startup[condition.field + "Results"] = ({})
            startup.evaluateGuards()
            tryVerify(function() {
                return !startup.guardsPending && PolicyCheck.CONDITIONS.every(function(c) {
                    return JSON.stringify(startup[c.field + "Results"]) === JSON.stringify(expected[c.field]) })
            }, 10000)
            for (var c of PolicyCheck.CONDITIONS) compare(JSON.stringify(startup[c.field + "Results"]), JSON.stringify(expected[c.field]), c.field)
            // An id with no answer line is absent from every map, so its Disabled row stays disabled.
            for (var c2 of PolicyCheck.CONDITIONS) verify(!("unanswered" in startup[c2.field + "Results"]), c2.field)
            verify(startup.isDisabled({id: "unanswered", disabled: "check"}))
            verify(!startup.isDisabled({id: "ok", disabled: "check"}))
        }
        function test_each_condition_has_published_answers() {
            // MenuCatalog publishes each condition's answers as `<field>Results`.
            verify(PolicyCheck.CONDITIONS.length > 0)
            for (var condition of PolicyCheck.CONDITIONS) {
                var name = condition.field + "Results"
                verify(name in catalog, name)
                verify(catalog[name] !== null && typeof catalog[name] === "object" && !Array.isArray(catalog[name]), name)
            }
        }
        function test_provider_rows_with_alike_ids_are_both_kept() {
            // Fira Code and Fira-Code slugify alike; each keeps a row of its own.
            catalog.mergeProviderRows("Fira Code\tFira Code\tFira Code\nFira-Code\tFira-Code\tFira Code", "appearance.font", "fonts")
            var rows = catalog.itemOrder.filter(function(id) { return catalog.item(id).parent === "appearance.font" })
            compare(JSON.stringify(rows), JSON.stringify(["appearance.font.fira-code", "appearance.font.fira-code-"]))
            compare(catalog.item(rows[1]).choice.value, "Fira-Code")
        }
        function test_description_override_allowed() {
            catalog.acceptSource('{"about":{"description":"Personal description"}}', true)
            verify(catalog.isVisible(catalog.item('about')))
            compare(catalog.item('about').description, 'Personal description')
        }
        function cleanupTestCase() {
            console.log("OMARCTALIA_TEST_RESULT=" + JSON.stringify({failed: qtest_results.failCount, passed: qtest_results.passCount}))
            Qt.quit()
        }
    }
}
