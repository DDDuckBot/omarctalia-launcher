"""An installation that fails partway through the replacement loop puts the
installed plugin back as it was. Runs on any host: only the host command probe
in check() is stubbed, since it is not the behavior under test."""
import importlib.util
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('installer',Path(__file__).resolve().parents[1]/'install.py')
installer=importlib.util.module_from_spec(spec); spec.loader.exec_module(installer)

with tempfile.TemporaryDirectory(prefix='omarctalia-install-rollback-') as d:
    root=Path(d); target=root/'plugin'; target.mkdir()
    # Installed files the failed upgrade must hand back byte for byte.
    originals={'MenuModel.js':b'// installed model\n',
               'Launcher.qml':b'// installed launcher\nproperty bool viModeEnabled: false\n',
               'MenuDescriptions.js':b'// installed descriptions\n',
               'CommandPolicy.js':b'var entries = {};\n'}
    for name,data in originals.items(): (target/name).write_bytes(data)
    (target/'personal-notes.txt').write_bytes(b'not a managed file\n')
    payload=installer.source()
    # Replacement follows FILES order: MenuModel.js is overwritten, VirtualMachines.qml
    # is created, then replacing MenuDescriptions.js fails once.
    assert installer.FILES[:3]==['MenuModel.js','VirtualMachines.qml','MenuDescriptions.js']
    original_replace=installer.replace_file
    failure=OSError(28,'No space left on device')
    written=[]; failed=False
    def fail_once(fd,name,data):
        global failed
        if os.readlink('/proc/self/fd/'+str(fd))==str(target) and not failed:
            if name=='MenuDescriptions.js':
                failed=True
                raise failure
            original_replace(fd,name,data)
            assert (target/name).read_bytes()==payload[name], name  # the write before the failure succeeded
            written.append(name)
            return
        original_replace(fd,name,data)
    with patch.object(installer,'check',lambda:'rollback-test'), patch.object(installer,'replace_file',side_effect=fail_once):
        try: installer.install(target,root/'backups')
        except OSError as error: assert error is failure, error
        else: raise AssertionError('install reported success after a failed write')
    assert failed and written==['MenuModel.js','VirtualMachines.qml'], written
    for name,data in originals.items(): assert (target/name).read_bytes()==data, name
    assert (target/'personal-notes.txt').read_bytes()==b'not a managed file\n'
    # Files the failed install created are gone, and no pending temporary file remains.
    assert sorted(p.name for p in target.iterdir())==sorted([*originals,'personal-notes.txt']), sorted(p.name for p in target.iterdir())
print('PASS: a failed write mid-install restores installed files and removes files it created')
