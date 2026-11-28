#!/usr/bin/python3
"""Record what the launcher lists, using the real Launcher.qml offscreen (not part of tests/run.py).

    python3 tests/record_listings.py <repo> <output.json>

It builds a fixture as tests/run.py does: the saved Omarchy 4.5 menu, two apps
(Chromium, Kitty), two font choices, fixed condition answers and one virtual
machine. Then it records each result of 29 menus and searches. Version 1.6.1
used it to record the 1.6.0 launcher before the listing moved to Listing.js,
and again on the new code: the two outputs were byte-identical.
tests/fixtures/listings-omarchy-4.5.0-3.json holds those listings with requests
added.
"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(sys.argv[1]); OUT = Path(sys.argv[2])
sys.path.insert(0, str(ROOT / 'tests')); import run
SCENARIOS = [["root", ""]] + [[m, ""] for m in ["apps","system","learn","appearance","trigger","setup","install","remove","update","about","setup.default.browser","install.terminal","appearance.font"]] + \
    [["root", q] for q in ["chrome","reboot","font","install","theme","vm","1+2","https://example.com","www.example.com","test guest","suspend","kitty"]] + [["install","chrome"],["install.terminal","kit"],["appearance","bar"]]
probe = '''
    TestCase {
        name: "ListingProbe"
        when: root.opened
        function test_record() {
            tryVerify(function() { return catalog.rowsLoaded && catalog.providersLoaded.apps && !catalog.appsPending }, 8000)
            verify(catalog.acceptSource(FIXTURE, false))
            verify(catalog.acceptSource("{}", true))
            tryVerify(function() { return catalog.providersLoaded.apps && !catalog.appsPending }, 8000)
            catalog.mergeProviderRows("Fira Code\\tFira Code\\tJetBrains Mono\\nJetBrains Mono\\tJetBrains Mono\\tJetBrains Mono", "appearance.font", "fonts")
            var when = ({}), checked = ({}), disabled = ({})
            for (var id of catalog.itemOrder) { var e = catalog.item(id); if (e.when) when[id] = id !== "system.hibernate"; if (e.checked) checked[id] = id === "setup.default.browser.brave"; if (e.disabled) disabled[id] = id === "install.terminal.kitty" }
            catalog.whenResults = when; catalog.checkedResults = checked; catalog.disabledResults = disabled
            virtualMachines.rows = [{id:"vm:qemu:///system:12345678-1234-1234-1234-123456789abc",kind:"vm",name:"Test Guest",uuid:"12345678-1234-1234-1234-123456789abc",uri:"qemu:///system",state:"Stopped"}]
            var out = []
            for (var s of SCENARIOS) {
                root.activeMenu = s[0]; searchField.text = s[1]; root.rebuild(true)
                out.push({menu: s[0], query: s[1], results: root.results.map(function(r) {
                    return {id:r.id, name:r.name, kind:r.kind, disabled:Boolean(r.disabled), comment:r.comment||"", glyph:r.glyph||"", icon:r.icon||"", iconFont:r.iconFont||"",
                            target:r.target||"", appId:r.appId||"", action:r.action||"", url:r.url||"", uuid:r.uuid||"", uri:r.uri||"", value:r.value||""} })})
            }
            console.log("LISTING_SNAPSHOT=" + JSON.stringify(out))
        }
        function cleanupTestCase() { console.log("OMARCTALIA_TEST_RESULT=" + JSON.stringify({failed: qtest_results.failCount, passed: qtest_results.passCount})); Qt.quit() }
    }
}
'''.replace('FIXTURE', json.dumps((ROOT/'tests/fixtures/omarchy-menu-4.5.0-3.jsonc').read_text())).replace('SCENARIOS', json.dumps(SCENARIOS))
with tempfile.TemporaryDirectory(prefix='omarctalia-listing-') as folder:
    temp = Path(folder)
    for name in run.RUNTIME: shutil.copy2(ROOT/name, temp/name)
    (temp/'Commons').symlink_to('/usr/share/omarchy/shell/Commons', target_is_directory=True); (temp/'runtime').mkdir(mode=0o700)
    vm = run.replace_once((temp/'VirtualMachines.qml').read_text(), '    function refresh() {', '    function refresh() { return')
    (temp/'VirtualMachines.qml').write_text(vm)
    source = (ROOT/'Launcher.qml').read_text()
    source = run.replace_once(source, 'import QtQuick\n', 'import QtQuick\nimport QtTest\n')
    source = run.replace_once(source, '    PanelWindow {', '    Item {\n        width: 1000\n        height: 800')
    start = source.index('        anchors {'); end = source.index('        Rectangle {', start); source = source[:start] + source[end:]
    source = run.replace_present(source, 'Quickshell.execDetached(', 'root.recordDispatch(')
    source = source.rstrip()[:-1] + '    property var lastDispatch: []\n    function recordDispatch(c) { lastDispatch = c }\n    Timer { interval: 200; running: true; onTriggered: root.open("{}") }\n' + probe
    (temp/'Probe.qml').write_text(source)
    catalog = run.replace_once((temp/'MenuCatalog.qml').read_text(), '  function evaluateGuards() {', '  function evaluateGuards() {\n    return')
    catalog = run.replace_once(catalog, '    providerProc.running = true', '    // providers supplied by the probe')
    (temp/'MenuCatalog.qml').write_text(catalog)
    ui = temp/'ui-data'/'applications'; ui.mkdir(parents=True)
    for ident, name in [('chromium','Chromium'),('kitty','Kitty')]:
        (ui/(ident+'.desktop')).write_text('[Desktop Entry]\nType=Application\nName='+name+'\nExec=/does/not/exist\n')
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_QPA_PLATFORMTHEME='basic', XDG_RUNTIME_DIR=str(temp/'runtime'), XDG_DATA_HOME=str(temp/'ui-data'), XDG_DATA_DIRS=str(temp/'empty'))
    r = subprocess.run(['/usr/bin/quickshell','-p',str(temp/'Probe.qml'),'--no-color'], env=env, capture_output=True, text=True, timeout=90)
    lines = [l for l in (r.stdout+r.stderr).splitlines() if 'LISTING_SNAPSHOT=' in l]
    if not lines: print((r.stdout+r.stderr)[-3000:]); sys.exit(1)
    OUT.write_text(json.dumps(json.loads(lines[-1].split('LISTING_SNAPSHOT=',1)[1]), indent=1) + '\n')
    print('recorded', OUT)
