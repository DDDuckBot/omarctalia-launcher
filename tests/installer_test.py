import importlib.util
from pathlib import Path
import tempfile
spec=importlib.util.spec_from_file_location('installer',Path(__file__).resolve().parents[1]/'install.py')
installer=importlib.util.module_from_spec(spec); spec.loader.exec_module(installer)
with tempfile.TemporaryDirectory(prefix='omarctalia-install-') as directory:
    root=Path(directory); target=root/'plugin'; target.mkdir()
    original=b'// local\nproperty bool viModeEnabled: false\n'
    (target/'Launcher.qml').write_bytes(original)
    (target/'personal-notes.txt').write_text('Preserve this')
    backup=installer.install(target,root/'backups')
    assert b'property bool viModeEnabled: false' in (target/'Launcher.qml').read_bytes()
    assert (target/'personal-notes.txt').read_text()=='Preserve this'
    installer.restore(backup,target)
    assert (target/'Launcher.qml').read_bytes()==original
    assert not (target/'MenuModel.js').exists()
    assert (target/'personal-notes.txt').read_text()=='Preserve this'
    backup=installer.install(target,root/'backups')
    (target/'Launcher.qml').write_text('New edits')
    try: installer.restore(backup,target)
    except RuntimeError: pass
    else: raise AssertionError('Restore overwrote new edits')
print('PASS: install, vi setting preservation, rollback, and edit-conflict protection')

import os
from unittest.mock import patch

def rejects(call):
    try: call()
    except (OSError, ValueError, RuntimeError): return
    raise AssertionError('Unsafe path was accepted')

with tempfile.TemporaryDirectory(prefix='omarctalia-installer-boundary-') as directory:
    root=Path(directory); outside=root/'outside'; outside.mkdir()
    (outside/'sentinel').write_text('untouched')
    target=root/'plugin'; target.symlink_to(outside,target_is_directory=True)
    rejects(lambda: installer.install(target,root/'backups'))
    target.unlink(); target.mkdir()
    backup_link=root/'backup-link'; backup_link.symlink_to(outside,target_is_directory=True)
    rejects(lambda: installer.install(target,backup_link))
    leaf=target/'Launcher.qml'; leaf.symlink_to(outside/'sentinel')
    rejects(lambda: installer.install(target,root/'backups'))
    leaf.unlink(); os.mkfifo(leaf)
    rejects(lambda: installer.install(target,root/'backups'))
    leaf.unlink()
    with leaf.open('wb') as file: file.truncate(installer.MAX_FILE+1)
    rejects(lambda: installer.install(target,root/'backups'))
    leaf.unlink()
    # Swap the pathname after the installer has retained its target descriptor.
    original_replace=installer.replace_file
    swapped=False
    def swap_then_write(fd,name,data):
        global swapped
        if not swapped and name=='MenuModel.js' and os.readlink('/proc/self/fd/'+str(fd))==str(target):
            swapped=True
            target.rename(root/'original-plugin')
            target.symlink_to(outside,target_is_directory=True)
        return original_replace(fd,name,data)
    with patch.object(installer,'replace_file',side_effect=swap_then_write):
        snapshot=installer.install(target,root/'backups')
    assert swapped and (root/'original-plugin/MenuModel.js').is_file()
    assert list(outside.iterdir())==[outside/'sentinel']
    rejects(lambda: installer.restore(snapshot,target,force=True))
    # Symlinked snapshot directories and backed-up files must be refused too.
    target.unlink(); (root/'original-plugin').rename(target)
    snapshot_link=root/'snapshot-link';snapshot_link.symlink_to(snapshot,target_is_directory=True)
    rejects(lambda: installer.restore(snapshot_link,target,force=True))
    snapshot2=installer.install(target,root/'backups')
    saved=snapshot2/'Launcher.qml';saved.unlink();saved.symlink_to(target/'Launcher.qml')
    rejects(lambda: installer.restore(snapshot2,target,force=True))
    assert (outside/'sentinel').read_text()=='untouched'
print('PASS: installer no-follow paths, bounded reads, target swaps, and hostile restore paths')
with tempfile.TemporaryDirectory(prefix='omarctalia-backup-swap-') as d:
    root=Path(d); target=root/'plugin'; target.mkdir(); (target/'Launcher.qml').write_text('old')
    outside=root/'outside';outside.mkdir(); base=root/'backups'
    original_replace=installer.replace_file
    swapped=False
    def swap_backup(fd,name,data):
        global swapped
        path=Path(os.readlink('/proc/self/fd/'+str(fd)))
        if not swapped and path.parent==base:
            swapped=True
            path.rename(root/'retained-backup')
            path.symlink_to(outside,target_is_directory=True)
        return original_replace(fd,name,data)
    with patch.object(installer,'replace_file',side_effect=swap_backup): installer.install(target,base)
    assert swapped and not list(outside.iterdir())
    assert (root/'retained-backup/Launcher.qml').read_text()=='old'
    assert (root/'retained-backup/snapshot.json').is_file()
print('PASS: backup path swaps cannot redirect descriptor-relative writes')
with tempfile.TemporaryDirectory(prefix='omarctalia-path-preference-') as d:
    root=Path(d); target=root/'plugin';target.mkdir()
    configured='/home/example/dotfiles/custom "menu".jsonc'
    import json
    (target/'MenuCatalog.qml').write_text('property string customMenuPath: '+json.dumps(configured)+'\n')
    installer.install(target,root/'backups')
    assert 'property string customMenuPath: '+json.dumps(configured) in (target/'MenuCatalog.qml').read_text()
print('PASS: explicit menu path preference survives upgrades')

for connection in ['', 'qemu:///session']:
    with tempfile.TemporaryDirectory(prefix='omarctalia-vm-preference-') as d:
        root=Path(d); target=root/'plugin'; target.mkdir()
        (target/'VirtualMachines.qml').write_text('property string connectionUri: '+json.dumps(connection))
        installer.install(target,root/'backups')
        assert 'property string connectionUri: '+json.dumps(connection) in (target/'VirtualMachines.qml').read_text()
print('PASS: disabled and session VM preferences survive upgrades')

# A setting edited by hand into a form the installer cannot read keeps its default, and says so.
import contextlib, io
for name,edited,default in [('Launcher.qml','property bool viModeEnabled : false\n','property bool viModeEnabled: true'),
                            ('MenuCatalog.qml',"property string customMenuPath: '/home/example/menu.jsonc'\n",'property string customMenuPath: ""'),
                            ('VirtualMachines.qml',"property string connectionUri: 'qemu:///session'\n",'property string connectionUri: "qemu:///system"')]:
    with tempfile.TemporaryDirectory(prefix='omarctalia-unread-setting-') as d:
        root=Path(d); target=root/'plugin'; target.mkdir()
        (target/name).write_text(edited)
        warnings=io.StringIO()
        with contextlib.redirect_stderr(warnings): backup=installer.install(target,root/'backups')
        assert default in (target/name).read_text(), name
        assert (backup/name).read_text()==edited, name
        assert str(backup/name) in warnings.getvalue() and 'could not be read' in warnings.getvalue(), warnings.getvalue()
# A setting the installed file does not mention keeps its default quietly.
with tempfile.TemporaryDirectory(prefix='omarctalia-no-setting-') as d:
    root=Path(d); target=root/'plugin'; target.mkdir()
    (target/'MenuCatalog.qml').write_text('// an old catalog without the setting\n')
    warnings=io.StringIO()
    with contextlib.redirect_stderr(warnings): installer.install(target,root/'backups')
    assert warnings.getvalue()=='', warnings.getvalue()
# A new release whose files no longer declare a setting cannot install.
with tempfile.TemporaryDirectory(prefix='omarctalia-undeclared-setting-') as d:
    root=Path(d); target=root/'plugin'; target.mkdir()
    real=installer.source
    def renamed(): payload=real(); payload['Launcher.qml']=payload['Launcher.qml'].replace(b'viModeEnabled:',b'viControls:'); return payload
    with patch.object(installer,'source',renamed):
        try: installer.install(target,root/'backups'); raise AssertionError('installed without the setting')
        except RuntimeError as error: assert 'viModeEnabled' in str(error)
    assert not list(target.iterdir()) and not list((root/'backups').iterdir())  # no file written, no snapshot taken
print('PASS: unreadable settings keep their defaults with a warning, and undeclared ones stop the install')

# Written out here, not taken from install.py, so a change there cannot quietly
# redefine what earlier versions recorded. Each list is one released installer's FILES.
V1_1=['MenuModel.js','MenuDescriptions.js','IconResolver.qml','command-broker.py','CommandPolicy.json','CommandPolicy.js',
      'MenuCatalog.qml','Launcher.qml','manifest.json','LICENSE','LICENSE-OMARCHY','UPSTREAM.md']
HISTORICAL={
    '1.0.0':['MenuModel.js','MenuDescriptions.js','IconResolver.qml','run-action.sh','MenuCatalog.qml','Launcher.qml','manifest.json','LICENSE-OMARCHY','UPSTREAM.md'],
    '1.1.0-1.1.3':V1_1,
    '1.2.0-1.2.1':V1_1+['Calculator.js'],
    '1.3.0':V1_1+['Calculator.js','VirtualMachines.qml'],
    '1.4.0-1.5.1':V1_1+['Calculator.js','VirtualMachines.qml','UrlSearch.js'],
    # From 1.5.2 a backup also lists retired files, recorded as absent after the install.
    '1.5.2-1.6.0':['MenuModel.js','VirtualMachines.qml','MenuDescriptions.js','Calculator.js','UrlSearch.js','IconResolver.qml',
              'command-broker.py','CommandPolicy.json','PolicyCheck.js','MenuCatalog.qml','Launcher.qml','manifest.json',
              'LICENSE','LICENSE-OMARCHY','UPSTREAM.md','CommandPolicy.js'],
    '1.6.1-1.6.2':['MenuModel.js','VirtualMachines.qml','MenuDescriptions.js','Calculator.js','UrlSearch.js','IconResolver.qml',
              'command-broker.py','CommandPolicy.json','PolicyCheck.js','Listing.js','MenuCatalog.qml','Launcher.qml','manifest.json',
              'LICENSE','LICENSE-OMARCHY','UPSTREAM.md','CommandPolicy.js'],
    '1.6.3': ['MenuModel.js','VirtualMachines.qml','MenuDescriptions.js','Calculator.js','UrlSearch.js','IconResolver.qml',
              'command-broker.py','CommandPolicy.json','PolicyCheck.js','Listing.js','AppCatalog.js','MenuCatalog.qml','Launcher.qml',
              'manifest.json','LICENSE','LICENSE-OMARCHY','UPSTREAM.md','CommandPolicy.js'],
}
# A changed file list must be recorded as a new set, or its backups could not be restored.
assert set(installer.MANAGED) in [set(names) for names in HISTORICAL.values()], 'Record the new installer file set'
assert sorted(map(sorted, HISTORICAL.values()))==sorted(map(sorted, installer.RELEASED_FILE_SETS.values())), 'install.py and this test disagree on released file sets'
# The test runner copies exactly the plugin's runtime files (licenses and notes aside).
spec_run=importlib.util.spec_from_file_location('runner',Path(__file__).resolve().parent/'run.py')
runner=importlib.util.module_from_spec(spec_run); spec_run.loader.exec_module(runner)
assert set(runner.RUNTIME)==set(installer.FILES)-{'LICENSE','LICENSE-OMARCHY','UPSTREAM.md'}, (sorted(runner.RUNTIME), sorted(installer.FILES))
for release,names in HISTORICAL.items():
    with tempfile.TemporaryDirectory(prefix='omarctalia-historical-') as d:
        root=Path(d); target=root/'plugin'; target.mkdir(); backup=root/'backup'; backup.mkdir(mode=0o700)
        # A backup as that release's installer made it: the files before, and digests of both states.
        for name in names:
            (backup/name).write_text('before '+name); (target/name).write_text('installed '+name)
        before={name:installer.digest(('before '+name).encode()) for name in names}
        after={name:installer.digest(('installed '+name).encode()) for name in names}
        (target/'personal-notes.txt').write_text('a file the backup knows nothing about')
        (backup/'snapshot.json').write_text(json.dumps({'target':str(target),'before':before,'after':after,'version':release}))
        installer.restore(backup,target)
        assert all((target/name).read_text()=='before '+name for name in names), release
        assert (target/'personal-notes.txt').read_text()=='a file the backup knows nothing about'
        partial=dict(before); partial.pop('Launcher.qml')
        (backup/'snapshot.json').write_text(json.dumps({'target':str(target),'before':partial,'after':partial,'version':release}))
        rejects(lambda: installer.restore(backup,target,force=True))
print('PASS: backups from every released file set restore, preserve newer files, and reject unknown file sets')

with tempfile.TemporaryDirectory(prefix='omarctalia-retired-') as d:
    root=Path(d); target=root/'plugin'; target.mkdir()
    (target/'CommandPolicy.js').write_text('var entries = {};')
    (target/'Launcher.qml').write_text('1.5.1 launcher')
    backup=installer.install(target,root/'backups')
    assert not (target/'CommandPolicy.js').exists() and (target/'PolicyCheck.js').is_file()
    assert (backup/'CommandPolicy.js').read_text()=='var entries = {};'
    record=json.loads((backup/'snapshot.json').read_text())
    assert record['after']['CommandPolicy.js'] is None and record['before']['CommandPolicy.js']
    # Recreating the retired file afterwards counts as an edit the restore must not overwrite.
    (target/'CommandPolicy.js').write_text('new local file')
    rejects(lambda: installer.restore(backup,target))
    (target/'CommandPolicy.js').unlink()
    installer.restore(backup,target)
    assert (target/'CommandPolicy.js').read_text()=='var entries = {};'
    assert (target/'Launcher.qml').read_text()=='1.5.1 launcher'
    assert not (target/'PolicyCheck.js').exists()
    # Only retired files may be recorded as absent after an installation.
    record['after']['Launcher.qml']=None
    (backup/'snapshot.json').write_text(json.dumps(record))
    rejects(lambda: installer.restore(backup,target,force=True))
print('PASS: upgrades remove and back up the retired policy copy, and restore brings it back')
