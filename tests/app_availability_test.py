#!/usr/bin/python3
"""Inert desktop metadata, provenance, resource and execution-boundary tests."""
import importlib.util
import json
import os
from pathlib import Path
import socket
import sys
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('availability_broker', ROOT / 'command-broker.py')
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

class AvailabilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='omarctalia-availability-')
        self.base = Path(self.temp.name)
        self.user = self.base / 'user'
        self.system = self.base / 'system'
        for root in (self.user, self.system): (root / 'applications').mkdir(parents=True)
        self.env = patch.dict(os.environ, XDG_DATA_HOME=str(self.user), XDG_DATA_DIRS=str(self.system))
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def desktop(self, identifier='Example', requirement=None, root=None, extra='', raw=None):
        target = (root or self.user) / 'applications' / (identifier + '.desktop')
        target.parent.mkdir(parents=True, exist_ok=True)
        text = '[Desktop Entry]\nType=Application\nName=Example\nExec=/does/not/exist\n'
        if requirement is not None: text += 'TryExec=' + requirement + '\n'
        target.write_text(raw if raw is not None else text + extra)
        return target

    def executable(self, name='target', executable=True):
        target = self.base / name
        target.write_text('NEVER EXECUTE THIS FILE\n')
        target.chmod(0o755 if executable else 0o644)
        return target

    def status(self, identifier='Example'):
        result = b.app_availability([identifier])
        self.assertEqual(set(result[0]), {'id', 'status'})
        self.assertEqual(result[0]['id'], identifier)
        return result[0]['status']

    def test_no_tryexec_does_not_check_exec(self):
        self.desktop()
        self.assertEqual(self.status(), 'no-requirement')

    def test_absolute_targets(self):
        for value, status in [(str(self.executable()), 'available'),
                              (str(self.base / 'absent'), 'unavailable'),
                              (str(self.executable('nonexec', False)), 'unavailable'),
                              (str(self.base), 'unavailable')]:
            with self.subTest(value=value):
                self.desktop(requirement=value)
                self.assertEqual(self.status(), status)

    def test_executable_only_file_does_not_require_read_permission(self):
        target = self.executable(); target.chmod(0o111)
        self.desktop(requirement=str(target))
        self.assertEqual(self.status(), 'available')

    def test_named_targets_use_exact_system_path(self):
        actual = b.app_path
        targets = {'available name':self.executable(), 'nonexec':self.executable('nonexec', False), 'directory':self.base}
        seen = []
        def mapped(path, flags=os.O_RDONLY):
            if path.startswith('/usr/bin/'):
                seen.append(path)
                path = str(targets.get(path[len('/usr/bin/'):], self.base / 'missing'))
            return actual(path, flags)
        with patch.object(b, 'app_path', side_effect=mapped):
            for name, expected in [('available name', 'available'), ('nonexec', 'unavailable'), ('directory', 'unavailable'), ('missing', 'unavailable')]:
                self.desktop(requirement=name)
                self.assertEqual(self.status(), expected)
        # Each exact system filename is checked without ambient PATH lookup.
        self.assertEqual(seen, ['/usr/bin/'+name for name in ['available name', 'nonexec', 'directory', 'missing']])

    def test_real_named_system_executable(self):
        self.desktop(requirement='python3')
        self.assertEqual(self.status(), 'available')

    def test_executable_symlink_and_broken_cycle(self):
        link = self.base / 'link'; link.symlink_to(self.executable())
        self.desktop(requirement=str(link)); self.assertEqual(self.status(), 'available')
        link.unlink(); link.symlink_to(self.base / 'missing')
        self.assertEqual(self.status(), 'unavailable')
        link.unlink(); link.symlink_to(self.base / 'other')
        (self.base / 'other').symlink_to(link)
        self.assertEqual(self.status(), 'unverifiable')

    def test_stow_desktop_leaf(self):
        source = self.desktop(); text = source.read_text(); source.unlink()
        owned = self.base / 'checkout/pkg/app.desktop'; owned.parent.mkdir(parents=True)
        owned.write_text(text)
        source.symlink_to('../../checkout/pkg/app.desktop')
        self.assertEqual(self.status(), 'no-requirement')

    def test_linked_xdg_directory_and_relative_link_physical_parent(self):
        actual = self.base / 'physical'; (actual / 'applications').mkdir(parents=True)
        self.desktop(root=actual)
        alias = self.base / 'alias'; alias.symlink_to(actual, target_is_directory=True)
        with patch.dict(os.environ, XDG_DATA_HOME=str(alias)):
            self.assertEqual(self.status(), 'no-requirement')
        target = self.executable()
        leaf = actual / 'leaf'; leaf.symlink_to('../target')
        self.desktop(requirement=str(alias / 'leaf'))
        self.assertEqual(self.status(), 'available')

    def test_user_precedence_no_fallback(self):
        self.desktop(root=self.system)
        self.desktop(requirement='/absent')
        self.assertEqual(self.status(), 'unavailable')
        self.desktop().unlink()
        self.assertEqual(self.status(), 'no-requirement')

    def test_data_dirs_precedence(self):
        extra = self.base / 'extra'; (extra / 'applications').mkdir(parents=True)
        self.desktop(root=self.system, requirement='/absent')
        self.desktop(root=extra)
        with patch.dict(os.environ, XDG_DATA_DIRS=str(self.system)+':'+str(extra)):
            self.assertEqual(self.status(), 'unavailable')

    def test_hidden_mask_and_nodisplay(self):
        self.desktop(root=self.system)
        self.desktop(raw='[Desktop Entry]\nHidden=true\n')
        self.assertEqual(self.status(), 'masked')
        self.desktop(extra='NoDisplay=true\n')
        self.assertEqual(self.status(), 'masked')

    def test_broken_user_link_masks_lower_definition(self):
        self.desktop(root=self.system)
        path = self.user / 'applications/Example.desktop'; path.symlink_to(self.base / 'absent')
        self.assertEqual(self.status(), 'unverifiable')

    def test_nested_id_and_case(self):
        self.desktop('Vendor/CaseSensitive')
        self.assertEqual(self.status('Vendor-CaseSensitive'), 'no-requirement')
        self.assertEqual(self.status('vendor-casesensitive'), 'missing-definition')
        self.desktop('org.example.desktop')
        self.assertEqual(self.status('org.example.desktop'), 'no-requirement')

    def test_literal_desktop_ids_are_not_command_options(self):
        for identifier in ['--help', 'literal space', 'back\\slash']:
            self.desktop(identifier)
            self.assertEqual(self.status(identifier), 'no-requirement')
        # Discovery does not change the existing selected-app policy.
        with self.assertRaises(ValueError): b.action('app', '--help')

    def test_long_nested_desktop_id(self):
        parts = ['First'+('a'*100), 'Second'+('b'*100), 'Third'+('c'*100), 'App']
        self.desktop('/'.join(parts))
        self.assertGreater(len('-'.join(parts)), 255)
        self.assertEqual(self.status('-'.join(parts)), 'no-requirement')

    def test_ambiguous_flattened_id_refuses(self):
        self.desktop('Vendor/App'); self.desktop('Vendor-App')
        self.assertEqual(self.status('Vendor-App'), 'unverifiable')

    def test_linked_nested_directory(self):
        source = self.base / 'nested'; source.mkdir()
        (source / 'App.desktop').write_text('[Desktop Entry]\nType=Application\n')
        (self.user / 'applications/Vendor').symlink_to(source)
        self.assertEqual(self.status('Vendor-App'), 'no-requirement')

    def test_literal_spaces_and_escaping(self):
        target = self.executable('a space')
        for value in [str(target), str(target).replace(' ', r'\s')]:
            self.desktop(requirement=value); self.assertEqual(self.status(), 'available')
        target = self.executable('trailing ')
        self.desktop(requirement=str(target)); self.assertEqual(self.status(), 'available')
        self.desktop(requirement='/usr/bin/true  '); self.assertEqual(self.status(), 'unavailable')
        target = self.executable(' back\\slash ')
        escaped = str(target).replace('\\', '\\\\').replace(' ', '\\s')
        self.desktop(requirement=escaped); self.assertEqual(self.status(), 'available')

    def test_invalid_declarations(self):
        values = [r'bad\q', 'bad\\', 'relative/path', 'foo\tbar', 'foo\rbar', '\x00', '\x7f']
        for value in values:
            with self.subTest(value=value):
                self.desktop(requirement=value); self.assert_bystander('Example')
        self.desktop(raw='[Desktop Entry]\nTryExec\n')
        self.assertEqual(self.status(), 'unverifiable')
        self.desktop().write_bytes(b'[Desktop Entry]\nType=Application\nTryExec=\xff\n')
        self.assert_bystander('Example')

    def test_supported_control_escapes_are_literal_filename_characters(self):
        for character, escape in [('\n', r'\n'), ('\t', r'\t'), ('\r', r'\r')]:
            target = self.executable('literal'+character+'filename')
            self.desktop(requirement=str(target).replace(character, escape))
            self.assertEqual(self.status(), 'available')

    def test_trailing_slash_cannot_make_file_executable(self):
        self.desktop(requirement=str(self.executable())+'/')
        self.assertEqual(self.status(), 'unverifiable')

    def test_shell_looking_filename_is_literal_never_executed(self):
        marker = self.base / 'ran'
        for value in ['python3 --version', '$(touch marker)', '`touch marker`', '$HOME/bin/tool', '%f', 'python3;touch marker', '"python3"']:
            self.desktop(requirement=value)
            with patch.object(b.subprocess, 'run', side_effect=AssertionError('Executed')), patch.object(b.subprocess, 'Popen', side_effect=AssertionError('Executed')):
                self.assertEqual(self.status(), 'unverifiable' if '/' in value else 'unavailable')
        # Shell punctuation has no special rejection if it really is a filename.
        target = self.executable('$(literal); spaced')
        self.desktop(requirement=str(target)); self.assertEqual(self.status(), 'available')
        self.assertFalse(marker.exists())

    def cli(self, ids, **kwargs):
        return subprocess.run(['/usr/bin/python3', '-I', str(ROOT/'command-broker.py'), 'apps-availability'],
                              input=json.dumps(ids), text=True, capture_output=True, timeout=12, **kwargs)

    def test_poisoned_path_environment_hooks_and_cwd(self):
        poison = self.base / 'poison'; poison.mkdir(); marker = self.base / 'executed'
        for name in ['python3', 'bash', 'timeout', 'fake-runtime']:
            path = poison/name; path.write_text('#!/bin/sh\ntouch '+str(marker)+'\n'); path.chmod(0o755)
        hook = self.base/'hook'; hook.write_text('touch '+str(marker))
        self.desktop(requirement='fake-runtime')
        env = dict(os.environ, PATH=str(poison), BASH_ENV=str(hook), ENV=str(hook), PYTHONPATH=str(poison), PYTHONSTARTUP=str(hook))
        for cwd in [self.base, '/', poison]:
            result = self.cli(['Example'], env=env, cwd=cwd)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)[0]['status'], 'unavailable')
        self.assertFalse(marker.exists())

    def test_special_desktop_files_and_targets(self):
        path = self.user/'applications/Example.desktop'; os.mkfifo(path)
        self.assert_bystander('Example'); path.unlink()
        with socket.socket(socket.AF_UNIX) as sock:
            sock.bind(str(path))
            self.assert_bystander('Example')
        path.unlink()
        fifo = self.base/'fifo'; os.mkfifo(fifo)
        for value in [str(fifo), '/dev/null']:
            self.desktop(requirement=value); self.assertEqual(self.status(), 'unavailable')

    def test_reader_is_not_arbitrary_file_reader_or_execution_primitive(self):
        secret = self.base/'private'; secret.write_text('SECRET-CONTENT-MUST-NOT-RETURN')
        path = self.user/'applications/Example.desktop'; path.symlink_to(secret)
        result = self.cli(['Example'])
        self.assertEqual(result.returncode, 0)
        self.assertNotIn('SECRET', result.stdout+result.stderr)
        self.assertEqual(json.loads(result.stdout), [{'id':'Example','status':'unverifiable'}])
        for ids in [['Example', 'Example'], {'path':str(secret)}, [1]]:
            result = self.cli(ids)
            self.assertNotEqual(result.returncode, 0, ids)
            self.assertFalse(result.stdout)
        result = subprocess.run(['/usr/bin/python3','-I',str(ROOT/'command-broker.py'),'apps-availability',str(secret)],capture_output=True,text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('SECRET', result.stdout+result.stderr)

    def test_request_file_read_and_output_budgets(self):
        with self.assertRaises(b.AppQueryError): b.app_availability(['a'+str(i) for i in range(129)])
        self.desktop(raw='[Desktop Entry]\nType=Application\n'+'#'*b.APP_FILE_BYTES)
        self.assertEqual(self.status(), 'unverifiable')
        self.desktop()
        with patch.object(b, 'APP_VISITS', 0): self.assertEqual(self.status(), 'unverifiable')
        self.assertEqual(b.APP_READ_BYTES, b.APP_IDS * (b.APP_FILE_BYTES + 1))
        with patch.object(b, 'MAX_OUTPUT', 5), self.assertRaises(b.AppQueryError): self.status()
        with patch.object(b, 'APP_SECONDS', -1), self.assertRaises(TimeoutError): self.status()
        result = subprocess.run(['/usr/bin/python3','-I',str(ROOT/'command-broker.py'),'apps-availability'],input=' '*65537,text=True,capture_output=True,timeout=12)
        self.assertNotEqual(result.returncode, 0); self.assertFalse(result.stdout)

    def test_cli_stdin_deadline(self):
        started = time.monotonic()
        child = subprocess.Popen(['/usr/bin/python3','-I',str(ROOT/'command-broker.py'),'apps-availability'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            child.wait(timeout=11)
            self.assertNotEqual(child.returncode, 0)
            self.assertLess(time.monotonic()-started, 11)
            self.assertIn(b"Application availability deadline exceeded", child.stderr.read())
        finally:
            if child.poll() is None: child.kill(); child.wait()
            child.stdin.close(); child.stdout.close(); child.stderr.close()

    def assert_bystander(self, identifier, expected='unverifiable'):
        self.desktop('Healthy')
        result = {r['id']:r['status'] for r in b.app_availability([identifier, 'Healthy'])}
        self.assertEqual(result[identifier], expected)
        self.assertEqual(result['Healthy'], 'no-requirement')

    def test_stray_directory_link_cycle_is_local(self):
        (self.user/'applications/loop').symlink_to('loop')
        self.assert_bystander('loop-App', 'missing-definition')
        self.assertEqual(self.status('Healthy'), 'no-requirement')

    def test_deep_nesting_and_oversized_unrelated_tree_are_local(self):
        name='/'.join(['deep']*18)+'/App'
        self.desktop(name)
        for i in range(2100): (self.user/'applications'/('junk'+str(i))).touch()
        self.assert_bystander(name.replace('/', '-'))

    def test_xdg_empty_trailing_relative_elements(self):
        self.desktop(root=self.system)
        for dirs in [str(self.system)+':', ':'+str(self.system), 'relative::'+str(self.system), str(self.system)+':relative']:
            with self.subTest(dirs=dirs), patch.dict(os.environ, XDG_DATA_DIRS=dirs):
                self.assertEqual(self.status(), 'no-requirement')
        with patch.dict(os.environ, XDG_DATA_HOME='relative'):
            self.assertIn(str(Path.home())+'/.local/share/applications', b.application_roots())

    def test_odd_and_cyclic_application_roots_are_local(self):
        self.desktop(root=self.system)
        odd=self.base/'odd'; odd.mkdir(); (odd/'applications').write_text('not a directory')
        loop=self.base/'cycle'; loop.symlink_to(loop)
        with patch.dict(os.environ, XDG_DATA_HOME=str(odd)):
            self.assertEqual(self.status(), 'no-requirement')
        with patch.dict(os.environ, XDG_DATA_HOME=str(loop)):
            self.assertEqual(self.status(), 'unverifiable')

    def test_higher_root_integrity_failure_cannot_expose_lower_definition(self):
        self.desktop(requirement='/absent')
        self.desktop(root=self.system)
        original = b.app_path
        for error in [b.AppQueryError('Root identity changed'), OSError(5, 'I/O failure')]:
            def fail(path, flags=os.O_RDONLY):
                if path == str(self.user/'applications'): raise error
                return original(path, flags)
            with self.subTest(error=type(error).__name__), patch.object(b, 'app_path', side_effect=fail):
                self.assertEqual(self.status(), 'unverifiable')

    def test_unreadable_prefix_sibling_keeps_valid_same_root_app(self):
        self.desktop('Vendor-App')
        directory=self.user/'applications/Vendor'; directory.mkdir(); directory.chmod(0)
        try: self.assert_bystander('Vendor-App', 'no-requirement')
        finally: directory.chmod(0o755)

    def test_broken_prefix_sibling_keeps_valid_same_root_app(self):
        self.desktop('Vendor-App')
        (self.user/'applications/Vendor').symlink_to(self.base/'absent')
        self.assert_bystander('Vendor-App', 'no-requirement')

    def test_self_loop_prefix_sibling_keeps_valid_same_root_app(self):
        self.desktop('Vendor-App')
        (self.user/'applications/Vendor').symlink_to('Vendor')
        self.assert_bystander('Vendor-App', 'no-requirement')

    def test_noncontributing_sibling_does_not_bypass_found_override(self):
        self.desktop('Vendor-App', requirement='/absent')
        self.desktop('Vendor-App', root=self.system)
        (self.user/'applications/Vendor').symlink_to('Vendor')
        self.assertEqual(self.status('Vendor-App'), 'unavailable')

    def test_large_entries_do_not_starve_later_small_candidate(self):
        large='[Desktop Entry]\nType=Application\n'+'#'*(b.APP_FILE_BYTES-64)+'\n'
        ids=[]
        for i in range(10):
            identifier='Large'+str(i); self.desktop(identifier, raw=large); ids.append(identifier)
        self.desktop('Small'); ids.append('Small')
        results=b.app_availability(ids)
        self.assertGreater(sum(len(large) for _ in range(10)), 8*1024*1024)
        self.assertTrue(all(r['status']=='no-requirement' for r in results))

    def test_excess_roots_do_not_erase_known_high_priority_application(self):
        self.desktop('Healthy')
        dirs=':'.join(str(self.base/('root'+str(i))) for i in range(40))
        with patch.dict(os.environ, XDG_DATA_DIRS=dirs): self.assert_bystander('NotObserved')

    def test_invalid_unrelated_filename_is_not_scanned(self):
        path=os.fsencode(self.user/'applications')+b'/unrelated-\xff.desktop'
        fd=os.open(path, os.O_CREAT|os.O_WRONLY, 0o600); os.close(fd)
        self.desktop('Healthy')
        self.assertEqual(self.status('Healthy'), 'no-requirement')

    def test_unreadable_subtree_with_bystander(self):
        self.desktop('Private/App', root=self.system)
        directory=self.user/'applications/Private'; directory.mkdir(); directory.chmod(0)
        try: self.assert_bystander('Private-App')
        finally: directory.chmod(0o755)

    def test_invalid_filename_and_oversize_source_are_local(self):
        self.assert_bystander('bad\n')
        self.assert_bystander('x'*4097)
        self.assert_bystander('bad\udcff')
        self.desktop('Huge', raw='[Desktop Entry]\n'+'#'*b.APP_FILE_BYTES)
        self.assert_bystander('Huge')

    def test_bounded_symlink_chain(self):
        target = self.executable()
        for i in range(16):
            link = self.base / ('link'+str(i)); link.symlink_to(target); target = link
        self.desktop(requirement=str(target)); self.assertEqual(self.status(), 'available')
        extra = self.base/'extra-link'; extra.symlink_to(target)
        self.desktop(requirement=str(extra)); self.assertEqual(self.status(), 'unverifiable')

    def test_metadata_race_cannot_open_special_file_for_io(self):
        path = self.desktop(); original = os.open; opens = []
        def replace(name, flags, **kwargs):
            opens.append((name, flags))
            if name == 'Example.desktop' and flags & os.O_PATH:
                path.unlink(); os.mkfifo(path)
            return original(name, flags, **kwargs)
        with patch.object(b.os, 'open', side_effect=replace): self.assert_bystander('Example')
        self.assertTrue(all(flags & os.O_PATH for name, flags in opens if name == 'Example.desktop'))

    def test_nested_directory_with_desktop_suffix(self):
        source = self.base/'nested'; source.mkdir()
        (source/'App.desktop').write_text('[Desktop Entry]\nType=Application\n')
        (self.user/'applications/Vendor.desktop').symlink_to(source)
        self.assertEqual(self.status('Vendor.desktop-App'), 'no-requirement')

    def test_file_replacement_during_read_is_detected(self):
        path = self.desktop(); original = os.read; changed = False
        def replace(fd, count):
            nonlocal changed
            data = original(fd, count)
            if not changed:
                changed = True
                other = path.with_name('new'); other.write_text('[Desktop Entry]\nType=Application\n')
                other.replace(path)
            return data
        with patch.object(b.os, 'read', side_effect=replace): self.assert_bystander('Example')

    def test_growth_during_read_is_detected(self):
        path = self.desktop(); original = os.read; changed = False
        def grow(fd, count):
            nonlocal changed
            data = original(fd, count)
            if not changed:
                changed = True
                with path.open('a') as target: target.write('#changed\n')
            return data
        with patch.object(b.os, 'read', side_effect=grow): self.assertEqual(self.status(), 'unverifiable')

    def test_link_replacement_during_resolution_is_detected(self):
        source = self.desktop(); owned = self.base/'source'; source.rename(owned); source.symlink_to(owned)
        original = os.readlink
        def replace(path, **kwargs):
            result = original(path, **kwargs)
            if path == 'Example.desktop':
                source.unlink(); source.symlink_to(self.base/'other')
            return result
        with patch.object(b.os, 'readlink', side_effect=replace): self.assert_bystander('Example')

    def test_unrelated_directory_mutation_does_not_invalidate_observation(self):
        self.desktop(); original = b.desktop_requirement
        def change(data):
            self.desktop('Added')
            return original(data)
        with patch.object(b, 'desktop_requirement', side_effect=change):
            self.assertEqual(self.status(), 'no-requirement')

    def test_deadline_during_link_resolution_is_not_swallowed(self):
        source=self.desktop(); source.unlink(); source.symlink_to(self.base/'somewhere')
        with patch.object(b.os, 'readlink', side_effect=TimeoutError('deadline')):
            with self.assertRaises(TimeoutError): self.status()

    def test_compatibility_differential_with_gio(self):
        try: from gi.repository import GioUnix
        except ImportError: self.skipTest('Gio/PyGObject unavailable for differential checks')
        prefix=b'[Desktop Entry]\nType=Application\nName=Example\nExec=/usr/bin/true\n'
        cases=[b'', b'TryExec=\n', b'TryExec=   \n', b'Name[zz]=\xff\n', b'NoDisplay=False\n', b'NoDisplay=0\n', b'NoDisplay=1\n', b'NoDisplay=true\n', b'Hidden=False\n', b'TryExec[en]=/absent\n', b'TryExec=/absent\nTryExec=/usr/bin/true\n', b'TryExec=/absent\n[Desktop Entry]\nTryExec=/usr/bin/true\n', b'TryExec=/usr/bin/true\nTryExec=\n', b'NoDisplay=true\nNoDisplay=False\n', b'#'+b'x'*300000+b'\n']
        for tail in cases:
            with self.subTest(tail=tail[:100]):
                path=self.desktop(); path.write_bytes(prefix+tail)
                app=GioUnix.DesktopAppInfo.new_from_filename(str(path))
                self.assertIsNotNone(app)
                status=self.status()
                if GioUnix.DesktopAppInfo.get_nodisplay(app) or GioUnix.DesktopAppInfo.get_is_hidden(app): self.assertEqual(status,'masked')
                elif not GioUnix.DesktopAppInfo.get_string(app, 'TryExec'): self.assertEqual(status,'no-requirement')
                else: self.assertEqual(status,'available')

    def test_invalid_id_does_not_allow_arbitrary_file_reads(self):
        for identifier in ['../private', str(self.base/'private'), 'a\n', 'x'*4097]:
            self.assert_bystander(identifier)

    def test_dispatch_and_policy_are_unchanged(self):
        self.desktop(requirement='/absent')
        self.assertEqual(b.action('app', 'Example'), ['/usr/bin/uwsm-app','--','/usr/bin/gtk-launch','Example.desktop'])
        self.assertEqual(b.action('action','about'), ['/usr/bin/omarchy-launch-about'])
        with self.assertRaises(ValueError): b.action('apps-availability', 'arbitrary')

def compare_real_catalog():
    """Read-only diagnostic; compare relevant fields, not all Gio visibility rules."""
    try: from gi.repository import GioUnix
    except ImportError:
        print(json.dumps({'status':'SKIP','reason':'PyGObject/Gio unavailable; real-catalog differential not performed'}))
        return
    os.environ['PATH'] = '/usr/bin'
    ids = set()
    visits = 0
    for root in b.application_roots():
        if root is None: raise AssertionError('Real catalog exceeds root bound')
        for directory, children, files in os.walk(root):
            visits += len(children) + len(files)
            if visits > 65536: raise AssertionError('Differential catalog scan bound exceeded')
            if len(Path(directory).relative_to(root).parts) >= 16: children[:] = []
            for name in files:
                if name.endswith('.desktop'):
                    ids.add(str((Path(directory)/name).relative_to(root))[:-8].replace('/', '-'))
    ids = sorted(ids)
    statuses = {}
    for start in range(0, len(ids), b.APP_IDS):
        statuses.update({r['id']:r['status'] for r in b.app_availability(ids[start:start+b.APP_IDS])})
    compared = 0; rejected = 0; unrelated = []; mismatches = []
    for identifier in ids:
        try: app = GioUnix.DesktopAppInfo.new(identifier+'.desktop')
        except TypeError: app = None
        status = statuses[identifier]
        if app is None:
            rejected += 1
            if status in ('available', 'no-requirement'): unrelated.append(identifier)
            continue
        requirement = GioUnix.DesktopAppInfo.get_string(app, 'TryExec')
        expected = 'masked' if GioUnix.DesktopAppInfo.get_nodisplay(app) or GioUnix.DesktopAppInfo.get_is_hidden(app) else 'no-requirement' if not requirement else 'unverifiable' if not requirement.startswith('/') and '/' in requirement else 'available'
        compared += 1
        if status != expected: mismatches.append({'id':identifier, 'expected':expected, 'actual':status})
    result = {'catalog_ids':len(ids), 'gio_field_comparisons':compared,
              'gio_rejected_definitions':rejected, 'unrelated_gio_rejections':unrelated,
              'mismatches':mismatches}
    print(json.dumps(result, indent=2))
    if mismatches: raise AssertionError('Gio relevant-field differential mismatch')

if __name__ == '__main__':
    if sys.argv[1:] == ['--real-catalog']: compare_real_catalog()
    else: unittest.main(verbosity=2)
