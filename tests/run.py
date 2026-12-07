#!/usr/bin/env python3
"""Run pure-model, real QML/key-event, and detached-action tests safely offscreen."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ['Launcher.qml','MenuCatalog.qml','IconResolver.qml','MenuModel.js','VirtualMachines.qml','MenuDescriptions.js','Calculator.js','UrlSearch.js','command-broker.py','CommandPolicy.json','PolicyCheck.js','Listing.js','AppCatalog.js','manifest.json']

def replace_once(source, anchor, replacement):
    assert source.count(anchor) == 1, 'Fixture anchor must match exactly once: ' + repr(anchor)
    return source.replace(anchor, replacement, 1)


def replace_present(source, anchor, replacement):
    assert anchor in source, 'Fixture anchor did not match: ' + repr(anchor)
    return source.replace(anchor, replacement)


# The `guards` answers CatalogChecks.qml expects, one `<id>:<tag>:<0|1>` line each, as
# command-broker.py prints them. Ids may hold colons; an unknown tag and a line that is
# no answer are ignored; the id "unanswered" has no line at all. The control file
# `guard-behaviour` beside it can make `guards` answer after a second (`slow`) or fail (`fail`).
FAKE_GUARDS = ['x:w:1', 'x:c:0', 'y:c:0', 'z:d:1', 'ok:d:0', 'odd:id:w:0', 'q:t:1', 'not-an-answer']
# Its `provider fonts` answers come from a control file beside it that CatalogChecks.qml
# writes: `answer` and `other` give two different font lists, `slow` answers after a
# second, and `fail` exits with an error. Its `vm-list` reply is the control file `vm-reply`, verbatim.
FAKE_BROKER = f'''import sys, time
from pathlib import Path
# A fake command-broker.py for CatalogChecks.qml: fixed answers, and nothing else runs.
if sys.argv[1:] == ['guards']:
    control = Path(__file__).with_name('guard-behaviour')
    behaviour = control.read_text().strip() if control.exists() else 'answer'
    if behaviour == 'slow': time.sleep(1)
    if behaviour == 'fail': sys.exit(1)
    print({chr(10).join(FAKE_GUARDS)!r})
elif sys.argv[1:] == ['provider', 'fonts']:
    control = Path(__file__).with_name('provider-behaviour')
    behaviour = control.read_text().strip() if control.exists() else 'answer'
    if behaviour == 'slow': time.sleep(1)
    if behaviour == 'fail': sys.exit(1)
    fonts = ['Hack'] if behaviour == 'other' else ['Fira Code', 'JetBrains Mono']
    for font in fonts: print(font + chr(9) + font + chr(9) + 'JetBrains Mono')
elif sys.argv[1:2] == ['vm-list']: print(Path(__file__).with_name('vm-reply').read_text(), end='')
else: sys.exit(2)
'''


# Inert upstream answers for the real broker's `languages` Provider: what
# `omarchy-language list` and `omarchy-language` would print. Only the first three
# lines are Choices; the rest are a broker word, a short line and a control character.
PROVIDER_LIST = 'Deutsch\tde-DE\tGerman\nFrançais\tfr\tFrench\nEnglish\ten\tEnglish\nSeed\tseed\tSeed\nShort\tes\nEvil\x1b\tit\tItalian\n'
PROVIDER_CURRENT = 'de-DE\n'
PROVIDER_OUTPUT = 'Deutsch\tde-DE\tde-DE\tGerman\nFrançais\tfr\tde-DE\tFrench\nEnglish\ten\tde-DE\tEnglish\n'


def provider_fixture(folder):
    """A plugin copy whose real command-broker.py reads `languages` from inert fixture
    commands, never omarchy-language; checks its Provider output before QML reads it."""
    plugin=folder/'provider-broker'; upstream=folder/'provider-upstream'
    plugin.mkdir(); upstream.mkdir()
    for name, text in [('list.py', PROVIDER_LIST), ('current.py', PROVIDER_CURRENT)]:
        (upstream/name).write_text('import sys\nsys.stdout.buffer.write(' + repr(text.encode()) + ')\n')
    for name in RUNTIME:
        if name!='command-broker.py': shutil.copy2(ROOT/name,plugin/name)
    fixture=lambda name: ['/usr/bin/python3','-I',str(upstream/name)]
    # Only the subprocess boundary changes; the setter is a no-op the Provider never calls.
    broker=replace_once((ROOT/'command-broker.py').read_text(),
        "'languages':{'list':['/usr/bin/omarchy-language','list'],'current':['/usr/bin/omarchy-language'],'set':['/usr/bin/omarchy-language'],",
        "'languages':{'list':"+repr(fixture('list.py'))+",'current':"+repr(fixture('current.py'))+",'set':['/usr/bin/false'],")
    (plugin/'command-broker.py').write_text(broker)
    reply=subprocess.run(['/usr/bin/python3','-I',str(plugin/'command-broker.py'),'provider','languages'],capture_output=True,timeout=25)
    assert reply.returncode==0 and reply.stdout.decode()==PROVIDER_OUTPUT, 'Broker Provider output changed: ' + repr(reply)
    name='ProviderChecks.qml'
    (plugin/name).write_text(replace_once((ROOT/'tests'/name).read_text(), 'import "../" as Plugin', 'import "." as Plugin'))
    return plugin


def qml_result(output):
    found = re.findall(r'OMARCTALIA_TEST_RESULT=(\{[^\n]+\})', output)
    if not found:
        raise AssertionError('QML did not finish its assertions:\n' + output)
    result = json.loads(found[-1])
    if result['failed'] or result['passed'] < 1:
        raise AssertionError('QML assertion failure: ' + str(result) + '\n' + output)
    return result

def execute_qml(path, env, expected_failure=False):
    run = subprocess.run(['/usr/bin/quickshell','-p',str(path),'--no-color'],env=env,capture_output=True,text=True,timeout=25)
    output = run.stdout + run.stderr
    if run.returncode: raise AssertionError(output)
    if expected_failure:
        found = re.findall(r'OMARCTALIA_TEST_RESULT=(\{[^\n]+\})', output)
        assert found and json.loads(found[-1])['failed'] > 0, 'Runner self-test did not report its intentional failure: ' + output
        print('PASS: deliberately failing QML is rejected')
        return
    result = qml_result(output)
    print(f'PASS: {path.name} ({result["passed"]} assertions/test phases)')


def main():
    subprocess.run(['/usr/bin/python3','-B',str(ROOT/'tests/security_test.py')],check=True)
    subprocess.run(['/usr/bin/python3','-B',str(ROOT/'tests/app_availability_test.py')],check=True)
    subprocess.run(['/usr/bin/python3','-B',str(ROOT/'tests/policy_test.py')],check=True)
    subprocess.run(['node',str(ROOT/'tests/model.test.cjs')],check=True)
    subprocess.run(['node',str(ROOT/'tests/policy.test.cjs')],check=True)
    subprocess.run(['node',str(ROOT/'tests/listing.test.cjs')],check=True)
    subprocess.run(['node',str(ROOT/'tests/app_catalog.test.cjs')],check=True)
    subprocess.run(['node',str(ROOT/'tests/calculator.test.cjs')],check=True)
    subprocess.run(['node',str(ROOT/'tests/url.test.cjs')],check=True)
    subprocess.run(['/usr/bin/python3','-B',str(ROOT/'tests/vm_test.py')],check=True)
    subprocess.run(['python3','-B',str(ROOT/'tests/installer_test.py')],check=True)
    subprocess.run(['python3','-B',str(ROOT/'tests/installer_rollback_test.py')],check=True)
    with tempfile.TemporaryDirectory(prefix='omarctalia-test-') as folder:
        temp=Path(folder)
        for name in RUNTIME: shutil.copy2(ROOT/name,temp/name)
        (temp/'Commons').symlink_to('/usr/share/omarchy/shell/Commons',target_is_directory=True)
        (temp/'tests').mkdir()
        (temp/'runtime').mkdir(mode=0o700)
        env=dict(os.environ,QT_QPA_PLATFORM='offscreen',QT_QPA_PLATFORMTHEME='basic',XDG_RUNTIME_DIR=str(temp/'runtime'))
        # Verify that a QtTest assertion cannot silently exit with apparent success.
        (temp/'Sentinel.qml').write_text('''import QtQuick
import QtTest
Item { TestCase { name: "RunnerSentinel"; when: true
function test_expected_failure() { verify(false, "Intentional runner self-test") }
function cleanupTestCase() { console.log("OMARCTALIA_TEST_RESULT=" + JSON.stringify({failed:qtest_results.failCount,passed:qtest_results.passCount})); Qt.quit() }
} }''')
        execute_qml(temp/'Sentinel.qml',env,True)
        name='IconChecks.qml'
        (temp/name).write_text(replace_once((ROOT/'tests'/name).read_text(), 'import "../" as Plugin', 'import "." as Plugin'))
        execute_qml(temp/name,env)
        # The catalog's guard answers come from a fake broker, so they do not depend on this machine.
        faked=temp/'fake-broker'; faked.mkdir()
        for name in RUNTIME:
            if name!='command-broker.py': shutil.copy2(ROOT/name,faked/name)
        (faked/'command-broker.py').write_text(FAKE_BROKER)
        # A second fonts menu, so CatalogChecks can queue one Provider load behind another.
        policy=json.loads((faked/'CommandPolicy.json').read_text()); policy['test.font']=policy['appearance.font']
        # A synthetic, inert destructive action, so CatalogChecks can override and revert its presentation.
        policy['remove.synthetic.example']={'actionText':'run remove.synthetic.example','argv':['/usr/bin/run','remove.synthetic.example']}
        (faked/'CommandPolicy.json').write_text(json.dumps(policy))
        (faked/'Commons').symlink_to('/usr/share/omarchy/shell/Commons',target_is_directory=True)
        name='CatalogChecks.qml'
        source=replace_once((ROOT/'tests'/name).read_text(), 'import "../" as Plugin', 'import "." as Plugin')
        (faked/name).write_text(replace_once(source, 'import "../PolicyCheck.js"', 'import "PolicyCheck.js"'))
        execute_qml(faked/name,env)
        # The real broker's Provider output, from inert upstream commands, through the real catalog.
        provider=provider_fixture(temp)
        (provider/'Commons').symlink_to('/usr/share/omarchy/shell/Commons',target_is_directory=True)
        execute_qml(provider/'ProviderChecks.qml',env)
        # Without its Command policy the catalog must hide every row with commands.
        unpoliced=temp/'no-policy'; unpoliced.mkdir()
        for name in RUNTIME:
            if name!='CommandPolicy.json': shutil.copy2(ROOT/name,unpoliced/name)
        (unpoliced/'Commons').symlink_to('/usr/share/omarchy/shell/Commons',target_is_directory=True)
        name='PolicyFailureChecks.qml'
        (unpoliced/name).write_text(replace_once((ROOT/'tests'/name).read_text(), 'import "../" as Plugin', 'import "." as Plugin'))
        execute_qml(unpoliced/name,env)
        # Exercise both real discovery paths with inert, isolated desktop data.
        app_data=temp/'app-data'; applications=app_data/'applications'; applications.mkdir(parents=True)
        for name in ['Available', 'Missing', 'NoRequirement', 'Hidden', 'NoDisplay', '__proto__', 'Watchdog', 'QueryRefusal'] + ['Batch'+str(i) for i in range(129)]:
            fields='[Desktop Entry]\nType=Application\nName='+name+'\nExec=/does/not/exist\n'
            if name=='Available': fields+='TryExec=python3\n'
            if name=='Missing': fields+='TryExec=omarctalia-test-missing-executable\n'
            if name=='Hidden': fields+='Hidden=true\n'
            # Fault injection belongs to explicit shared-model requests, not
            # arbitrary native-catalog batches whose ordering can vary.
            if name in ('NoDisplay', 'QueryRefusal'): fields+='NoDisplay=true\n'
            (applications/(name+'.desktop')).write_text(fields)
        # This valid nested Unicode set would overflow an unbounded 128-ID
        # ensure_ascii response; the adapter must pack smaller batches.
        nested=applications
        for _ in range(3): nested=nested/('Ω'*60)
        nested.mkdir(parents=True)
        for index in range(128):
            (nested/('Unicode'+str(index)+'.desktop')).write_text('[Desktop Entry]\nType=Application\nName=Unicode Fixture\nExec=/does/not/exist\n')
        (temp/'AppAvailabilityChecks.qml').write_text(replace_once((ROOT/'tests/AppAvailabilityChecks.qml').read_text(), 'import "../" as Plugin', 'import "." as Plugin'))
        # Check the actual QML Process environment, not just broker child ENV.
        # The inert assertion runs before the real availability implementation.
        broker_source=(ROOT/'command-broker.py').read_text()
        assertion='''def query_app_availability():
    assert os.environ.get('PATH') == '/usr/bin', 'Query inherited ambient PATH'
    assert all(os.environ.get(k) == '' for k in ('LD_PRELOAD','LD_LIBRARY_PATH','PYTHONPATH','PYTHONHOME','PYTHONSTARTUP','BASH_ENV','ENV')), 'Query inherited startup hooks'
'''
        query_fixture=replace_once(broker_source, 'def query_app_availability():\n', assertion)
        # Keep one known fixture request in flight to test restart/exit races.
        query_fixture=replace_once(query_fixture, '        ids = json.loads(raw)\n', "        ids = json.loads(raw)\n        if ids == ['Available']: time.sleep(0.2)\n        if 'QueryRefusal' in ids: raise AppQueryError('Test transport refusal')\n        if ids == ['Watchdog']: time.sleep(2)\n")
        (temp/'command-broker.py').write_text(query_fixture)
        poisoned=dict(env,XDG_DATA_HOME=str(app_data),XDG_DATA_DIRS=str(temp/'empty-app-data'),OMARCTALIA_TEST_APPLICATIONS=str(applications),PATH=str(temp/'not-system-path'))
        for key in ['LD_PRELOAD','LD_LIBRARY_PATH','PYTHONPATH','PYTHONHOME','PYTHONSTARTUP','BASH_ENV','ENV']:
            poisoned[key]=str(temp/'nonexistent-hook')
        execute_qml(temp/'AppAvailabilityChecks.qml',poisoned)
        (temp/'command-broker.py').write_text(broker_source)
        # A filesystem cycle causes a real find failure; the previous cache must survive.
        bad=temp/'bad-data/icons'; bad.mkdir(parents=True)
        for index in range(65546): (bad/str(index)).touch()
        name='IconFailureChecks.qml'
        (temp/name).write_text(replace_once((ROOT/'tests'/name).read_text(), 'import "../" as Plugin', 'import "." as Plugin'))
        execute_qml(temp/name,dict(env,XDG_DATA_HOME=str(temp/'bad-data')))
        # Keep the production controls and handlers; replace only its Wayland surface
        # and external side effects. Test the real MenuCatalog separately above.
        vm=replace_once((temp/'VirtualMachines.qml').read_text(), '    function refresh() {', '    function refresh() { return // Fixtures supply the VM catalog.')
        (temp/'VirtualMachines.qml').write_text(vm)
        source=(ROOT/'Launcher.qml').read_text()
        source=replace_once(source, 'import QtQuick\n', 'import QtQuick\nimport QtTest\n')
        assert source.count('    PanelWindow {') == 1
        source=replace_once(source, '    PanelWindow {', '    Item {\n        width: 1000\n        height: 800')
        start=source.index('        anchors {')
        end=source.index('        Rectangle {',start)
        source=source[:start]+source[end:]
        source=replace_present(source, 'Quickshell.execDetached(', 'root.recordDispatch(')
        assert source.rstrip().endswith('}'), 'Launcher fixture needs its root closing brace'
        source=source.rstrip()[:-1]+(ROOT/'tests/UiChecks.qmlpart').read_text()
        (temp/'UiChecks.qml').write_text(source)
        catalog=replace_once((temp/'MenuCatalog.qml').read_text(), '  function evaluateGuards() {', '  function evaluateGuards() {\n    return // No desktop probes during keyboard tests.')
        catalog=replace_once(catalog, '    providerProc.running = true', '    // Provider rows are supplied by tests.')
        (temp/'MenuCatalog.qml').write_text(catalog)
        # Keep UI app selection independent of the host's installed catalog.
        ui_data=temp/'ui-data'; ui_apps=ui_data/'applications'; ui_apps.mkdir(parents=True)
        for identifier, name in [('chromium', 'Chromium'), ('revalidation-fixture', 'Availability Revalidation Fixture')]:
            (ui_apps/(identifier+'.desktop')).write_text('[Desktop Entry]\nType=Application\nName='+name+'\nExec=/does/not/exist\n')
        execute_qml(temp/'UiChecks.qml',dict(env, XDG_DATA_HOME=str(ui_data), XDG_DATA_DIRS=str(temp/'empty-app-data')))
    print('ALL TESTS PASSED')

if __name__=='__main__': main()
