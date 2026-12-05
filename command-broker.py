#!/usr/bin/python3
"""Typed operations only. Shared menu text is never an executable program."""
import ctypes
import base64
import selectors
import signal
import stat
import struct
import time
from urllib.parse import urlsplit
import uuid
import json
import os
import re
from pathlib import Path
import subprocess
import sys
from contextlib import contextmanager

POLICY = json.loads(Path(__file__).with_name('CommandPolicy.json').read_text())
# Child scripts also inherit only the system executable search path. Never read
# shell startup hooks supplied through the calling environment.
ENV = {k:v for k,v in os.environ.items() if k not in {'BASH_ENV','ENV','PYTHONPATH','PYTHONHOME','LD_PRELOAD','LD_LIBRARY_PATH','SHELLOPTS','BASHOPTS','CDPATH'} and not k.startswith('BASH_FUNC_')}
ENV['PATH'] = '/usr/bin'

# Adopt orphaned grandchildren so group cleanup can reap them as well.
if ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) != 0:
    raise OSError('Cannot establish child reaping boundary')

def terminate(signum, frame):
    raise SystemExit(128 + signum)

signal.signal(signal.SIGTERM, terminate)
MAX_OUTPUT = 65536

def run(argv, timeout=8, byte_limit=MAX_OUTPUT):
    """Bound stdout + stderr before decoding; kill the entire child group."""
    child = subprocess.Popen(argv, env=ENV, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, start_new_session=True)
    streams = selectors.DefaultSelector()
    streams.register(child.stdout, selectors.EVENT_READ)
    streams.register(child.stderr, selectors.EVENT_READ)
    output = {child.stdout: bytearray(), child.stderr: bytearray()}
    deadline = time.monotonic() + timeout
    total = 0
    try:
        while streams.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0: raise subprocess.TimeoutExpired(argv, timeout)
            for key, _ in streams.select(min(remaining, 0.1)):
                chunk = os.read(key.fileobj.fileno(), min(4096, byte_limit - total + 1))
                if not chunk:
                    streams.unregister(key.fileobj)
                    continue
                total += len(chunk)
                if total > byte_limit: raise ValueError('Helper output limit exceeded')
                output[key.fileobj].extend(chunk)
        child.wait(timeout=max(0.001, deadline-time.monotonic()))
        return subprocess.CompletedProcess(argv, child.returncode,
            output[child.stdout].decode('utf-8', 'replace'), output[child.stderr].decode('utf-8', 'replace'))
    finally:
        # Also stop descendants left running after the parent exits.
        try: os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        child.wait()
        while True:
            try: os.waitpid(-child.pid, 0)
            except ChildProcessError: break
            except InterruptedError: continue
        streams.close()
        child.stdout.close()
        child.stderr.close()

# Icon bytes, not mutable filenames, cross into the QML image loader.
ICON_ENTRIES = 512
ICON_BYTES = 2 * 1024 * 1024
ICON_FILE_BYTES = 128 * 1024
ICON_VISITS = 65536

def icon_roots():
    home = str(Path.home())
    data = os.environ.get('XDG_DATA_HOME') or home + '/.local/share'
    roots = [home+'/.icons', data+'/icons', data+'/pixmaps']
    for folder in (os.environ.get('XDG_DATA_DIRS') or '/usr/local/share:/usr/share').split(':'):
        if folder.startswith('/'):
            roots.extend([folder+'/icons', folder+'/pixmaps'])
    return list(dict.fromkeys(roots))

def open_directory(path):
    # O_NOFOLLOW at every component prevents root and descendant symlink races.
    if not os.path.isabs(path) or '..' in Path(path).parts: raise ValueError('Invalid icon root')
    fd=os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in Path(path).parts[1:]:
            next_fd=os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd); fd=next_fd
        return fd
    except BaseException:
        os.close(fd)
        raise

def icon_data(fd, name):
    image_fd=os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    try:
        info=os.fstat(image_fd)
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= ICON_FILE_BYTES: return None
        data=b''
        while len(data)<=ICON_FILE_BYTES:
            chunk=os.read(image_fd,min(8192,ICON_FILE_BYTES+1-len(data)))
            if not chunk: break
            data+=chunk
        if len(data)>ICON_FILE_BYTES: return None
        # PNG only: no SVG external references, XML entities or file URLs.
        if len(data)<24 or data[:8]!=b'\x89PNG\r\n\x1a\n' or data[12:16]!=b'IHDR': return None
        width,height=struct.unpack('>II',data[16:24])
        if not (0<width<=512 and 0<height<=512): return None
        return 'data:image/png;base64,'+base64.b64encode(data).decode('ascii')
    finally: os.close(image_fd)

def scan_icons(requested, roots=None, entry_limit=ICON_ENTRIES, byte_limit=ICON_BYTES, visit_limit=ICON_VISITS):
    if len(requested)>entry_limit: raise ValueError('Too many icon requests')
    wanted=set(requested)
    total=0; emitted=0; visits=0
    deadline=time.monotonic()+8
    def walk(fd, parent, depth=0):
        nonlocal total, emitted, visits
        if depth>16: return
        with os.scandir(fd) as entries:
            for entry in entries:
                visits+=1
                if visits>visit_limit or time.monotonic()>deadline: raise ValueError('Icon traversal budget exceeded')
                if entry.is_symlink(): continue
                if entry.is_dir(follow_symlinks=False):
                    if entry.name in {"actions", "status", "places", "devices", "mimetypes", "emblems", "animations", "categories", "stock", "panel", "emotes", "cursors", "scalable", "symbolic"}: continue
                    try: child=os.open(entry.name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
                    except OSError: continue
                    try: yield from walk(child,parent+'/'+entry.name,depth+1)
                    finally: os.close(child)
                elif entry.name.lower().endswith('.png'):
                    path=parent+'/'+entry.name
                    name=entry.name[:-4]
                    matches=wanted.intersection((name,path))
                    if not matches: continue
                    try: data=icon_data(fd,entry.name)
                    except OSError: continue
                    if not data: continue
                    for key in sorted(matches):
                        record=json.dumps({'name':key,'source':data},ensure_ascii=True)
                        size=len(record.encode())+1
                        if emitted>=entry_limit or total+size>byte_limit: raise ValueError('Icon output budget exceeded')
                        total+=size; emitted+=1; wanted.remove(key)
                        yield record
                if not wanted: return
    for root in roots if roots is not None else icon_roots():
        if not wanted: break
        if not os.path.isabs(root) or os.path.realpath(root)!=os.path.normpath(root): continue
        try: fd=open_directory(root)
        except OSError: continue
        try: yield from walk(fd,os.path.normpath(root))
        finally: os.close(fd)


def expand(value):
    home = str(Path.home())
    if value.startswith('$HOME/'): return home + value[5:]
    if value.startswith('~/'): return home + value[1:]
    return value

# Answer tags in the `guards` output for each condition field. PolicyCheck.js
# holds the same table for the launcher; tests/security_test.py compares them.
CONDITION_TAGS = (('w','when'),('c','checked'),('d','disabled'))

class Unanswered(Exception):
    """A condition the broker cannot answer; the launcher treats it as unknown."""

def run_once(argv, results):
    """Run a reviewed Check command once per evaluation, reusing its result or failure."""
    key=tuple(argv)
    if key not in results:
        try: results[key]=run(argv)
        except (OSError, ValueError, subprocess.TimeoutExpired) as error: results[key]=error
    if isinstance(results[key], Exception): raise Unanswered(str(results[key]))
    return results[key]

def command_output(result):
    # As in bash's $(…): only trailing newlines are dropped, and the exit status is ignored.
    return result.stdout.rstrip('\n')

def evaluate(spec, results=None):
    """Evaluate a typed policy check. Raises Unanswered when it cannot be answered."""
    if spec is None: return True
    if results is None: results={}
    kind=spec['type']
    if kind=='unsupported': raise Unanswered('Unsupported condition')
    if kind=='not': return not evaluate(spec['child'], results)
    # && and || short-circuit as in bash.
    if kind=='all': return all(evaluate(child, results) for child in spec['children'])
    if kind=='any': return any(evaluate(child, results) for child in spec['children'])
    if kind=='pkg': return run_once(['/usr/bin/pacman','-Q',spec['value']], results).returncode==0
    if kind=='cmd': return os.access('/usr/bin/'+spec['value'],os.X_OK)
    if kind=='path':
        p=Path(expand(spec['value']))
        result=p.is_dir() if spec['test']=='d' else p.is_file() if spec['test']=='f' else os.access(p,os.X_OK)
        return not result if spec.get('negate') else result
    if kind not in ('exit','equals','output-equals','output-differs','output-contains','line-count-above'): raise Unanswered('Unknown condition type')
    result=run_once(spec['argv'], results)
    if kind=='equals': return result.returncode==0 and result.stdout.strip()==spec['value']
    if kind=='output-equals': return command_output(result)==spec['value']
    if kind=='output-differs': return command_output(result)!=spec['value']
    if kind=='output-contains': return spec['value'] in command_output(result)
    # wc -l counts newline characters, so a last line without one is not counted.
    if kind=='line-count-above': return result.stdout.count('\n')>spec['value']
    return result.returncode==0

# Each Provider's reviewed commands: list its Choices, read the current one, and
# set one (the Choice is appended). Names must match MenuModel.js `providers`.
# `columns` names the tab-separated fields of a listed line (default: the value
# alone); `value` is a pattern every Choice must match in full.
PROVIDERS={'fonts':{'list':['/usr/bin/omarchy-font-list'],'current':['/usr/bin/omarchy-font-current'],'set':['/usr/bin/omarchy-font-set']},
           # Codes only, so no Choice can be one of omarchy-language's own words (list, locale, seed).
           'languages':{'list':['/usr/bin/omarchy-language','list'],'current':['/usr/bin/omarchy-language'],'set':['/usr/bin/omarchy-language'],
                        'columns':('label','value','alias'),'value':r'[a-z]{2,3}(-[A-Z]{2})?'},
           # Kernel package names (pkgbase), as Arch spells them; `set` also refuses one that isn't installed.
           'kernels':{'list':['/usr/bin/omarchy-kernel','list'],'current':['/usr/bin/omarchy-kernel','get'],'set':['/usr/bin/omarchy-kernel','set'],
                      'value':r'[a-z0-9][a-z0-9@._+-]*'}}

def provider(name):
    """The Provider's Choices as (label, value, alias) tuples, and the current value."""
    spec=PROVIDERS[name]
    rows=run(spec['list']); selected=run(spec['current'])
    if rows.returncode or selected.returncode: raise ValueError('Provider failed')
    columns=spec.get('columns',('value',))
    choices=[]
    # shortcut: a line with other columns is skipped, so a changed list format shows an empty menu; re-review the Provider when that happens.
    for line in rows.stdout.splitlines():
        parts=line.split('\t')
        fields=dict(zip(columns,parts))
        value=fields.get('value','')
        if len(parts)!=len(columns) or not value or value.startswith('-') or any(ord(c)<32 for c in ''.join(parts)): continue
        if 'value' in spec and not re.fullmatch(spec['value'],value): continue
        choices.append((fields.get('label') or value, value, fields.get('alias','')))
    return choices, selected.stdout.strip()

def action(mode, value):
    if mode=='url':
        if not value or len(value)>4096 or any(c.isspace() or ord(c)<32 or ord(c)==127 or c=='\\' for c in value):
            raise ValueError('Invalid web URL')
        parsed=urlsplit(value)
        if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username is not None or parsed.password is not None:
            raise ValueError('Only HTTP and HTTPS URLs are supported')
        if parsed.port is not None and not 1<=parsed.port<=65535: raise ValueError('Invalid URL port')
        return ['/usr/bin/xdg-open',value]
    if mode=='action':
        argv=POLICY[value]['argv']
        if not argv: raise ValueError('Unsupported action')
        # A Disabled row cannot run, here as in the launcher: its reviewed
        # `disabled` check holding, or failing to answer, refuses the action.
        if POLICY[value].get('disabled') is not None:
            try: disabled=evaluate(POLICY[value]['disabled'])
            except Unanswered: disabled=True
            if disabled: raise ValueError('Row is disabled')
        return [expand(a) for a in argv]
    if mode=='app':
        if not value or value.startswith('-') or '/' in value or any(ord(c)<32 for c in value): raise ValueError('Invalid desktop ID')
        return ['/usr/bin/uwsm-app','--','/usr/bin/gtk-launch',value+'.desktop']
    if mode in PROVIDERS:
        choices,_=provider(mode)
        if value not in {listed for _,listed,_ in choices}: raise ValueError('Invalid provider choice')
        return PROVIDERS[mode]['set']+[value]
    raise ValueError('Unknown operation')

MENU_BYTES = 128 * 1024

# Desktop metadata is data, never a program. This separate reader deliberately
# permits bounded links (including Stow leaves), unlike the shared-menu reader.
APP_IDS = 128
APP_INPUT = 65536
APP_FILE_BYTES = 1024 * 1024
APP_READ_BYTES = APP_IDS * (APP_FILE_BYTES + 1)  # per-ID bounds cannot starve later IDs
APP_VISITS = 2048
APP_SECONDS = 8

class AppQueryError(ValueError):
    pass

class AppBudgetError(AppQueryError):
    pass

class AppLinkLimitError(AppQueryError):
    pass

def file_identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)

@contextmanager
def app_path(path, flags=os.O_RDONLY):
    """Walk with retained descriptors; verify every binding before returning.

    Symlinks are resolved as filesystem paths, not text expansion. Relative
    targets use the physical parent, including .. after a linked directory.
    O_PATH avoids requiring read permission on an executable-only target.
    """
    if not isinstance(path, str) or not path.startswith('/') or len(os.fsencode(path)) > 4096:
        raise AppQueryError('Invalid application path')
    pending = path.split('/')[1:]
    descriptors = [os.open('/', os.O_PATH | os.O_DIRECTORY)]
    stack = [descriptors[0]]
    bindings = []
    links = steps = 0
    final = None
    try:
        while pending:
            steps += 1
            if steps > 256: raise AppQueryError('Application path budget exceeded')
            part = pending.pop(0)
            if not part or part == '.': continue
            if part == '..':
                if len(stack) > 1: stack.pop()
                continue
            parent = stack[-1]
            before = os.stat(part, dir_fd=parent, follow_symlinks=False)
            bindings.append((parent, part, before))
            if stat.S_ISLNK(before.st_mode):
                links += 1
                if links > 16: raise AppLinkLimitError('Application link budget exceeded')
                target = os.readlink(part, dir_fd=parent)
                if file_identity(os.stat(part, dir_fd=parent, follow_symlinks=False)) != file_identity(before):
                    raise AppQueryError('Application link changed')
                if len(os.fsencode(target)) > 4096: raise AppQueryError('Application link too long')
                if target.startswith('/'): stack = [descriptors[0]]
                pending = target.split('/') + pending
                continue
            remaining = any(p not in ('', '.') for p in pending)
            if remaining:
                descriptor = os.open(part, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
                descriptors.append(descriptor)
                stack.append(descriptor)
            else:
                # O_PATH never opens a device/FIFO for I/O, even if replaced
                # after lstat. Reopen only a validated regular/directory inode
                # through its descriptor, not the mutable candidate pathname.
                descriptor = os.open(part, os.O_PATH | os.O_NOFOLLOW, dir_fd=parent)
                descriptors.append(descriptor)
                pinned = os.fstat(descriptor)
                if file_identity(pinned) != file_identity(before):
                    raise AppQueryError('Application path changed')
                if flags == os.O_RDONLY:
                    if not stat.S_ISREG(pinned.st_mode) and not stat.S_ISDIR(pinned.st_mode):
                        raise AppQueryError('Special application file')
                    descriptor = os.open('/proc/self/fd/' + str(descriptor), os.O_RDONLY | os.O_NONBLOCK)
                    descriptors.append(descriptor)
                final = descriptor
            if file_identity(os.fstat(descriptor)) != file_identity(before):
                raise AppQueryError('Application path changed')
        if final is None:
            final = os.open('.', flags | os.O_NONBLOCK, dir_fd=stack[-1])
            descriptors.append(final)
        opened = os.fstat(final)
        if path.endswith('/') and not stat.S_ISDIR(opened.st_mode):
            raise AppQueryError('Trailing slash on application file')
        yield final
        if file_identity(os.fstat(final)) != file_identity(opened):
            raise AppQueryError('Application file changed')
        for parent, name, before in bindings:
            after = os.stat(name, dir_fd=parent, follow_symlinks=False)
            # Ancestor directory contents may change independently. Their
            # binding identity must remain; unrelated directory changes do
            # not invalidate another application's observation.
            if stat.S_ISDIR(before.st_mode):
                changed = (after.st_dev, after.st_ino, after.st_mode) != (before.st_dev, before.st_ino, before.st_mode)
            else:
                changed = file_identity(after) != file_identity(before)
            if changed: raise AppQueryError('Application binding changed')
    finally:
        for descriptor in reversed(descriptors): os.close(descriptor)

class AppBudget:
    def __init__(self):
        self.deadline = time.monotonic() + APP_SECONDS
        self.visits = self.bytes = 0

    def check(self):
        if time.monotonic() > self.deadline:
            raise TimeoutError('Application deadline exceeded')

    def visit(self):
        self.check()
        self.visits += 1
        if self.visits > APP_VISITS:
            raise AppBudgetError('Application lookup budget exceeded')

    def read(self, size):
        self.check()
        self.bytes += size
        if self.bytes > APP_READ_BYTES:
            raise AppBudgetError('Application read budget exceeded')

def application_roots():
    home = os.environ.get('XDG_DATA_HOME') or str(Path.home()) + '/.local/share'
    if not home.startswith('/'): home = str(Path.home()) + '/.local/share'
    dirs = (os.environ.get('XDG_DATA_DIRS') or '/usr/local/share:/usr/share').split(':')
    # XDG requires absolute paths; invalid elements do not poison other roots.
    roots = []
    for root in [home] + dirs:
        if not root.startswith('/') or '\x00' in root or len(os.fsencode(root)) > 4000: continue
        path = root.rstrip('/') + '/applications'
        if path not in roots: roots.append(path)
    # Keep observed high-priority roots usable even if the tail exceeds bounds.
    # The sentinel prevents a missing ID from being claimed absent beyond it.
    return roots[:32] + ([None] if len(roots) > 32 else [])

def validate_app_ids(ids):
    if not isinstance(ids, list) or len(ids) > APP_IDS:
        raise AppQueryError('Too many application requests')
    if any(not isinstance(i, str) for i in ids) or len(set(ids)) != len(ids):
        raise AppQueryError('Invalid or duplicate application requests')

def app_definition(identifier, roots, budget):
    """Probe only paths capable of producing this case-sensitive desktop ID.

    Every hyphen can be a filename character or a flattened directory separator.
    This avoids traversing unrelated trees. Ambiguous/unreadable relevant paths
    affect this ID only; a selected unsafe leaf still masks all lower roots.
    """
    if not identifier or len(identifier.encode('utf-8')) > 4096 or any(c == '/' or ord(c) < 32 or ord(c) == 127 for c in identifier):
        raise AppQueryError('Invalid desktop ID')
    def find(path, suffix, depth=0):
        budget.visit()
        if depth > 16: raise AppQueryError('Application nesting limit exceeded')
        found = []
        unreadable = False
        with app_path(path, os.O_PATH) as fd:
            if not stat.S_ISDIR(os.fstat(fd).st_mode): return found
            leaf = suffix + '.desktop'
            if len(os.fsencode(leaf)) <= 255:
                try: info = os.stat(leaf, dir_fd=fd, follow_symlinks=False)
                except FileNotFoundError: pass
                else:
                    if not stat.S_ISDIR(info.st_mode):
                        found.append((path + '/' + leaf, file_identity(info)))
            for index, char in enumerate(suffix):
                if char != '-' or index == 0 or index == len(suffix)-1: continue
                component = suffix[:index]
                if len(os.fsencode(component)) > 255: continue
                budget.visit()
                try: info = os.stat(component, dir_fd=fd, follow_symlinks=False)
                except FileNotFoundError: continue
                if stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
                    # Broken/non-directory/over-limit links cannot contribute
                    # nested desktop paths. Identity failures still propagate.
                    try:
                        with app_path(path + '/' + component, os.O_PATH) as child:
                            if not stat.S_ISDIR(os.fstat(child).st_mode): continue
                            if not os.access('/proc/self/fd/' + str(child), os.R_OK | os.X_OK, effective_ids=True):
                                unreadable = True
                                continue
                        found.extend(find(path + '/' + component, suffix[index+1:], depth+1))
                    except (FileNotFoundError, NotADirectoryError, AppLinkLimitError): continue
                    except PermissionError: unreadable = True
        # An unreadable sibling does not invalidate a definition already found
        # in this root. Without one, retain uncertainty instead of falling lower.
        if unreadable and not found: raise AppQueryError('Unverifiable application subtree')
        return found
    for root in roots:
        budget.check()
        if root is None: raise AppQueryError('XDG root lookup limit exceeded')
        try:
            with app_path(root, os.O_PATH) as fd:
                if not stat.S_ISDIR(os.fstat(fd).st_mode): continue
                if not os.access('/proc/self/fd/' + str(fd), os.R_OK | os.X_OK, effective_ids=True): continue
        except TimeoutError: raise
        except (FileNotFoundError, NotADirectoryError, PermissionError): continue
        # Other errors, including root identity/race failures, must stop lookup
        # for this ID rather than expose a lower-priority definition.
        found = find(root, identifier)
        if len(found) > 1: raise AppQueryError('Ambiguous desktop ID')
        if found: return found[0]
    return None

def desktop_string(value):
    result = []
    escapes = {'s':' ', 'n':'\n', 't':'\t', 'r':'\r', '\\':'\\'}
    index = 0
    while index < len(value):
        char = value[index]
        if ord(char) < 32 or ord(char) == 127:
            raise AppQueryError('Unescaped desktop string control')
        if char == '\\':
            index += 1
            if index == len(value) or value[index] not in escapes:
                raise AppQueryError('Invalid desktop string escape')
            char = escapes[value[index]]
        result.append(char)
        index += 1
    return ''.join(result)

def desktop_requirement(data):
    # Inspect only the relevant ASCII keys. GLib uses the last duplicate key,
    # merges repeated groups, and tolerates invalid UTF-8 in unrelated values.
    # No Exec, Type or localized-name validation belongs in this advisory query.
    fields = {}
    group = None
    seen = False
    for line in bytes(data).split(b'\n'):
        line = line.lstrip(b' \t').rstrip(b'\r')
        if not line or line.startswith(b'#'): continue
        if line.startswith(b'['):
            header = line.rstrip(b' \t')
            group = header[1:-1] if header.endswith(b']') else None
            seen = seen or group == b'Desktop Entry'
            continue
        if group != b'Desktop Entry': continue
        if b'=' not in line:
            if line.rstrip(b' \t') == b'TryExec': raise AppQueryError('Malformed TryExec')
            continue
        key, value = line.split(b'=', 1)
        key = key.strip(b' \t')
        if key in (b'Hidden', b'NoDisplay', b'TryExec'):
            fields[key] = value.lstrip(b' \t').rstrip(b'\r')
    if not seen: raise AppQueryError('Missing desktop entry group')
    if any(fields.get(key, b'').rstrip(b' \t') in (b'true', b'1') for key in (b'Hidden', b'NoDisplay')):
        return 'masked', None
    raw = fields.get(b'TryExec', b'')
    if not raw: return 'no-requirement', None
    value = desktop_string(raw.decode('utf-8'))
    if not value.startswith('/') and '/' in value: raise AppQueryError('Relative TryExec path')
    return 'requirement', value

def app_availability(ids):
    validate_app_ids(ids)
    budget = AppBudget()
    roots = application_roots()
    results = []
    for identifier in ids:
        budget.visits = 0  # each ID gets an independent bounded lookup
        try:
            definition = app_definition(identifier, roots, budget)
            status = 'missing-definition'
            if definition is not None:
                path, expected = definition
                if file_identity(os.lstat(path)) != expected: raise AppQueryError('Desktop definition replaced')
                with app_path(path) as fd:
                    info = os.fstat(fd)
                    if not stat.S_ISREG(info.st_mode) or info.st_size > APP_FILE_BYTES:
                        raise AppQueryError('Invalid desktop file type or size')
                    data = bytearray()
                    while True:
                        chunk = os.read(fd, min(8192, APP_FILE_BYTES + 1 - len(data)))
                        if not chunk: break
                        budget.read(len(chunk)); data.extend(chunk)
                        if len(data) > APP_FILE_BYTES: raise AppQueryError('Desktop read limit exceeded')
                    status, requirement = desktop_requirement(data)
                if file_identity(os.lstat(path)) != expected: raise AppQueryError('Desktop definition replaced')
                if requirement is not None:
                    target = requirement if requirement.startswith('/') else '/usr/bin/' + requirement
                    try:
                        with app_path(target, os.O_PATH) as fd:
                            info = os.fstat(fd)
                            status = 'available' if stat.S_ISREG(info.st_mode) and os.access('/proc/self/fd/' + str(fd), os.X_OK, effective_ids=True) else 'unavailable'
                    except TimeoutError: raise
                    except FileNotFoundError: status = 'unavailable'
        except TimeoutError: raise  # never swallow a signal deadline as OSError
        except (OSError, ValueError, UnicodeError): status = 'unverifiable'
        results.append({'id':identifier, 'status':status})
    output = json.dumps(results, ensure_ascii=True)
    if len(output.encode()) > MAX_OUTPUT: raise AppQueryError('Application output limit exceeded')
    return results

def app_deadline(signum, frame):
    raise TimeoutError('Application availability deadline exceeded')

def query_app_availability():
    if len(sys.argv) != 2: raise AppQueryError('Application query accepts IDs on stdin only')
    signal.signal(signal.SIGALRM, app_deadline)
    signal.setitimer(signal.ITIMER_REAL, APP_SECONDS)
    try:
        raw = sys.stdin.buffer.read(APP_INPUT + 1)
        if len(raw) > APP_INPUT: raise AppQueryError('Application input limit exceeded')
        ids = json.loads(raw)
        print(json.dumps(app_availability(ids), ensure_ascii=True))
    except TimeoutError: raise
    except OSError:
        # Never send filesystem names or candidate content as diagnostics.
        raise AppQueryError('Application metadata query could not be verified') from None
    finally: signal.setitimer(signal.ITIMER_REAL, 0)

def read_menu(path, owner, limit=MENU_BYTES):
    path=Path(path)
    parent=open_directory(str(path.parent))
    try:
        fd=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parent)
        try:
            info=os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid!=owner or info.st_mode & 0o022 or info.st_nlink!=1 or info.st_size>limit:
                raise ValueError('Unsafe or oversized menu')
            data=bytearray()
            while True:
                chunk=os.read(fd,min(8192,limit+1-len(data)))
                if not chunk: break
                data.extend(chunk)
                if len(data)>limit: raise ValueError('Menu grew beyond limit')
            return data.decode('utf-8')
        finally: os.close(fd)
    finally: os.close(parent)

def menu_deadline(signum, frame):
    raise TimeoutError('Menu read deadline exceeded')

def menu_sources(custom_path=None):
    if custom_path is not None and (not os.path.isabs(custom_path) or ".." in Path(custom_path).parts):
        raise ValueError("Custom menu path must be absolute without parent traversal")
    # A separate hard outer timeout also bounds blocked filesystem operations.
    signal.signal(signal.SIGALRM,menu_deadline)
    signal.setitimer(signal.ITIMER_REAL,1.5)
    try:
        sources=[(False,Path('/usr/share/omarchy/default/omarchy/omarchy-menu.jsonc'),os.stat('/usr/share/omarchy',follow_symlinks=False).st_uid),
                 (True,Path(custom_path) if custom_path is not None else Path.home()/'.config/omarchy/extensions/omarchy-menu.jsonc',os.getuid())]
        for user,path,owner in sources:
            try: result={'user':user,'status':'ok','text':read_menu(path,owner)}
            except FileNotFoundError: result={'user':user,'status':'missing'}
            except (OSError,ValueError): result={'user':user,'status':'error'}
            print(json.dumps(result,ensure_ascii=True),flush=True)
    finally: signal.setitimer(signal.ITIMER_REAL,0)

VM_URIS = ('qemu:///system', 'qemu:///session')

def vm_connection(uri, readonly):
    if uri not in VM_URIS: raise ValueError('Unsupported VM connection')
    import libvirt
    connection=libvirt.openReadOnly(uri) if readonly else libvirt.open(uri)
    if connection is None: raise ValueError('VM connection unavailable')
    return connection

def vm_rows(uri):
    if not os.access("/usr/bin/virt-manager",os.X_OK): return []
    connection=vm_connection(uri, True)
    try:
        rows=[]
        states={0:'Unknown',1:'Running',2:'Busy',3:'Paused',4:'Shutting down',5:'Stopped',6:'Crashed',7:'Suspended'}
        domains=connection.listAllDomains(0)
        if len(domains)>128: raise ValueError('Too many virtual machines')
        for domain in domains:
            name=domain.name()
            if not name or len(name)>256 or any(ord(c)<32 for c in name): continue
            identifier=str(uuid.UUID(domain.UUIDString()))
            state=domain.state()[0]
            rows.append({'id':'vm:'+uri+':'+identifier,'kind':'vm','name':name,
                         'uuid':identifier,'uri':uri,'state':states.get(state,'Unknown')})
        return sorted(rows,key=lambda row:row['name'].casefold())
    finally: connection.close()

def vm_open(uri, identifier):
    if not os.access("/usr/bin/virt-manager",os.X_OK): raise ValueError("virt-manager is not installed")
    # Only canonical UUIDs are passed to lookup and virt-manager, never names or commands.
    if str(uuid.UUID(identifier))!=identifier: raise ValueError('Invalid VM identifier')
    connection=vm_connection(uri,False)
    try:
        domain=connection.lookupByUUIDString(identifier)
        state=domain.state()[0]
        if state==5: domain.create()
        elif state==3: domain.resume()
        elif state not in (1,2): raise ValueError('VM is not ready to open')
    finally: connection.close()
    subprocess.Popen(['/usr/bin/virt-manager','--connect',uri,'--show-domain-console',identifier],
                     env=ENV,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)

def main():
    mode=sys.argv[1]
    if mode=='apps-availability':
        query_app_availability()
        return 0
    if mode=='vm-list':
        rows=vm_rows(sys.argv[2])
        output=json.dumps(rows,ensure_ascii=True)
        if len(output)>65536: raise ValueError('VM catalog too large')
        print(output)
        return 0
    if mode=='vm-open':
        try: vm_open(sys.argv[2],sys.argv[3])
        except Exception:
            run(['/usr/bin/notify-send','-a','Omarctalia Launcher','--','Could not open virtual machine','Check its state and connection in virt-manager.'])
            raise
        return 0
    if mode=='menus':
        menu_sources(sys.argv[2] if len(sys.argv) == 3 else None)
        return 0
    if mode=='icons':
        for record in scan_icons(sys.argv[2:]): print(record,flush=True)
        return 0
    if mode=='guards':
        results={}
        for key,spec in POLICY.items():
            for tag,field in CONDITION_TAGS:
                if spec.get(field) is not None:
                    # An unanswered check prints nothing: the launcher hides a `when`
                    # row, omits a checkmark, and keeps a `disabled` row disabled.
                    try: answer = evaluate(spec[field], results)
                    except (Unanswered, OSError, ValueError, subprocess.TimeoutExpired): continue
                    print(f'{key}:{tag}:{int(answer)}')
        return 0
    if mode=='provider':
        choices,current=provider(sys.argv[2])
        for label,value,alias in choices: print('\t'.join([label,value,current]+([alias] if alias else [])))
        return 0
    # Refused selections still fail closed. The detached launcher shows no
    # stderr, so fixed text tells the user; the reason stays out of it.
    try: argv=action(mode,sys.argv[2])
    except Exception:
        run(['/usr/bin/notify-send','-a','Omarctalia Launcher','--','Action did not complete','It is not available right now.'])
        raise
    result=subprocess.run(argv,env=ENV,check=False).returncode
    if result not in (0,130,143,-2,-15):
        run(['/usr/bin/notify-send','-a','Omarctalia Launcher','--','Action did not complete','See the application output for details.'])
    return result

if __name__=='__main__':
    try: sys.exit(main())
    except (KeyError,ValueError,OSError,subprocess.TimeoutExpired) as error:
        print('Omarctalia operation refused or failed: '+str(error),file=sys.stderr)
        sys.exit(1)
