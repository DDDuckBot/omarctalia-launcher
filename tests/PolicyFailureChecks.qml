import QtQuick
import QtTest
import Quickshell
import "../" as Plugin
// Runs in a copy of the plugin without CommandPolicy.json.
Item {
    Plugin.MenuCatalog { id: catalog; autoLoad: false }
    TestCase {
        name: "PolicyUnavailable"
        when: true
        function test_missing_policy_hides_commands() {
            compare(catalog.commandPolicy, null)
            catalog.acceptSource('{}', true)
            verify(catalog.acceptSource('{"about":{"label":"About","action":"omarchy-launch-about"},"learn":{"label":"Learn"}}', false))
            verify(catalog.item('about').policyBlocked)
            compare(catalog.item('about').blockReason, 'not-in-policy')
            verify(!catalog.isVisible(catalog.item('about')))
            // A row with no commands is not blocked (an empty menu still hides itself).
            verify(!catalog.item('learn').policyBlocked)
            compare(catalog.item('learn').blockReason, '')
            verify(String(catalog.issues.policy).indexOf('Command policy could not be loaded') === 0)
        }
        function cleanupTestCase() {
            console.log("OMARCTALIA_TEST_RESULT=" + JSON.stringify({failed: qtest_results.failCount, passed: qtest_results.passCount}))
            Qt.quit()
        }
    }
}
