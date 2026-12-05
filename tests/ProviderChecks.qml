import QtQuick
import QtTest
import Quickshell
import "../" as Plugin
// Runs in a copy of the plugin whose real command-broker.py reads the languages
// Provider from inert fixture commands (see provider_fixture in tests/run.py).
Item {
    Plugin.MenuCatalog { id: catalog; autoLoad: false }
    TestCase {
        name: "ProviderIntegration"
        when: true
        function rowsIn(menu) {
            return catalog.itemOrder.filter(function(id) { return catalog.item(id).parent === menu })
                                    .map(function(id) { return catalog.item(id) })
        }
        function test_broker_provider_output_becomes_menu_rows() {
            verify(catalog.acceptSource('{}', true))
            verify(catalog.acceptSource('{"setup":{"label":"Setup"},"setup.language":{"label":"Language","provider":"languages"}}', false))
            verify(!catalog.item("setup.language").policyBlocked)
            catalog.loadProviderForMenu("setup.language")
            tryVerify(function() { return rowsIn("setup.language").length > 0 }, 8000)
            verify(!catalog.issues["provider:setup.language"])
            var rows = rowsIn("setup.language").map(function(row) {
                return {id: row.id, label: row.label, icon: row.icon, description: row.description,
                        choice: row.choice, aliases: row.aliases, action: row.action, kind: row.kind}
            })
            // Only the listed Choices the broker accepts, in listed order; the current one is
            // checked and the others carry the languages Provider's glyph (U+F1AB).
            compare(JSON.stringify(rows), JSON.stringify([
                {id: "setup.language.de-de", label: "Deutsch", icon: "✓", description: "Use Deutsch as the desktop language",
                 choice: {provider: "languages", value: "de-DE"}, aliases: ["German"], action: "", kind: "action"},
                {id: "setup.language.fr", label: "Français", icon: "\uf1ab", description: "Use Français as the desktop language",
                 choice: {provider: "languages", value: "fr"}, aliases: ["French"], action: "", kind: "action"},
                {id: "setup.language.en", label: "English", icon: "\uf1ab", description: "Use English as the desktop language",
                 choice: {provider: "languages", value: "en"}, aliases: ["English"], action: "", kind: "action"}
            ]))
        }
        function cleanupTestCase() {
            console.log("OMARCTALIA_TEST_RESULT=" + JSON.stringify({failed: qtest_results.failCount, passed: qtest_results.passCount}))
            Qt.quit()
        }
    }
}
