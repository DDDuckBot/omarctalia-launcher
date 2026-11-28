#!/usr/bin/python3
"""Install runtime files using retained, no-follow directory descriptors."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys

ROOT = Path(os.path.abspath(__file__)).parent
MAX_FILE = 2 * 1024 * 1024
FILES = ['MenuModel.js','VirtualMachines.qml','MenuDescriptions.js','Calculator.js','UrlSearch.js','IconResolver.qml','command-broker.py','CommandPolicy.json','PolicyCheck.js','Listing.js',
         'AppCatalog.js','MenuCatalog.qml','Launcher.qml','manifest.json','LICENSE','LICENSE-OMARCHY','UPSTREAM.md']
# Files earlier versions installed that this one removes. An upgrade keeps them in its backup.
RETIRED = ['CommandPolicy.js']
MANAGED = FILES + RETIRED

# The file set each installer records in its backups, written out literally so a
# later change to FILES cannot redefine an older release. A backup only owns the
# files it lists, so restoring it leaves files added later alone. When FILES or
# RETIRED change, add the new MANAGED set here (tests/installer_test.py checks).
_V1_1 = ['MenuModel.js','MenuDescriptions.js','IconResolver.qml','command-broker.py','CommandPolicy.json','CommandPolicy.js',
         'MenuCatalog.qml','Launcher.qml','manifest.json','LICENSE','LICENSE-OMARCHY','UPSTREAM.md']
RELEASED_FILE_SETS = {
    '1.0': ['MenuModel.js','MenuDescriptions.js','IconResolver.qml','run-action.sh','MenuCatalog.qml','Launcher.qml',
            'manifest.json','LICENSE-OMARCHY','UPSTREAM.md'],
    '1.1': _V1_1,
    '1.2': _V1_1 + ['Calculator.js'],
    '1.3': _V1_1 + ['Calculator.js','VirtualMachines.qml'],
    '1.4': _V1_1 + ['Calculator.js','VirtualMachines.qml','UrlSearch.js'],  # through 1.5.1
    '1.5.2': ['MenuModel.js','VirtualMachines.qml','MenuDescriptions.js','Calculator.js','UrlSearch.js','IconResolver.qml',
              'command-broker.py','CommandPolicy.json','PolicyCheck.js','MenuCatalog.qml','Launcher.qml','manifest.json',
              'LICENSE','LICENSE-OMARCHY','UPSTREAM.md','CommandPolicy.js'],
    '1.6.1': ['MenuModel.js','VirtualMachines.qml','MenuDescriptions.js','Calculator.js','UrlSearch.js','IconResolver.qml',
              'command-broker.py','CommandPolicy.json','PolicyCheck.js','Listing.js','MenuCatalog.qml','Launcher.qml','manifest.json',
              'LICENSE','LICENSE-OMARCHY','UPSTREAM.md','CommandPolicy.js'],  # through 1.6.2
    '1.6.3': ['MenuModel.js','VirtualMachines.qml','MenuDescriptions.js','Calculator.js','UrlSearch.js','IconResolver.qml',
              'command-broker.py','CommandPolicy.json','PolicyCheck.js','Listing.js','AppCatalog.js','MenuCatalog.qml','Launcher.qml',
              'manifest.json','LICENSE','LICENSE-OMARCHY','UPSTREAM.md','CommandPolicy.js'],
}
KNOWN_NAMES = {name for names in RELEASED_FILE_SETS.values() for name in names}

def digest(data): return hashlib.sha256(data).hexdigest()

def lexical(path):
    path=os.fspath(path)
    if '..' in Path(path).parts: raise ValueError('Parent traversal is not allowed')
    return Path(os.path.abspath(os.path.expanduser(path)))

@contextmanager
def directory(path, create=False, owned=True):
    path=lexical(path)
    fd=os.open('/',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for part in path.parts[1:]:
            if create:
                try: os.mkdir(part,0o700,dir_fd=fd); os.fsync(fd)
                except FileExistsError: pass
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd); fd=child
        info=os.fstat(fd)
        if owned and (info.st_uid!=os.getuid() or info.st_mode & 0o022):
            raise ValueError('Directory must be owned by you and not group/world writable')
        yield fd
    finally: os.close(fd)

def read_file(fd,name,missing=False):
    if '/' in name or name in ('.','..'): raise ValueError('Invalid filename')
    try: file=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    except FileNotFoundError:
        if missing: return None
        raise
    try:
        info=os.fstat(file)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_nlink!=1 or info.st_mode & 0o022 or info.st_size>MAX_FILE:
            raise ValueError('Unsafe or oversized file: '+name)
        data=bytearray()
        while True:
            chunk=os.read(file,min(65536,MAX_FILE+1-len(data)))
            if not chunk: break
            data.extend(chunk)
            if len(data)>MAX_FILE: raise ValueError('File grew beyond limit: '+name)
        return bytes(data)
    finally: os.close(file)

def replace_file(fd,name,data):
    if name not in KNOWN_NAMES and name!='snapshot.json': raise ValueError('Invalid output name')
    if len(data)>MAX_FILE: raise ValueError('Output too large')
    temporary='.omarctalia-'+secrets.token_hex(16)+'.pending'
    file=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
    try:
        view=memoryview(data)
        while view:
            written=os.write(file,view)
            if not written: raise OSError('Short write')
            view=view[written:]
        os.fchmod(file,0o644); os.fsync(file)
        os.replace(temporary,name,src_dir_fd=fd,dst_dir_fd=fd)
        os.fsync(fd)
    finally:
        os.close(file)
        try: os.unlink(temporary,dir_fd=fd)
        except FileNotFoundError: pass

def source():
    with directory(ROOT) as fd:
        return {name:read_file(fd,name) for name in FILES}

def check():
    for name in ['quickshell','python3','timeout','uwsm-app','gtk-launch','notify-send']:
        if not os.access('/usr/bin/'+name,os.X_OK): raise RuntimeError('Missing command: '+name)
    payload=source()
    manifest=json.loads(payload['manifest.json'])
    if manifest.get('id')!='omarctalia.launcher': raise RuntimeError('Incorrect plugin ID')
    return manifest['version']

def safe_target(target):
    target=lexical(target)
    if target==ROOT or target==Path('/') or target.is_relative_to('/usr') or target.is_relative_to('/etc'):
        raise ValueError('Choose a user plugin installation directory')
    return target

def write_previous(fd, previous):
    for name,data in previous.items():
        if data is None:
            try: os.unlink(name,dir_fd=fd)
            except FileNotFoundError: pass
            os.fsync(fd)
        else: replace_file(fd,name,data)

# Settings an upgrade carries from the installed plugin into the new files: the
# file, the property, a pattern whose groups are its declaration and its value,
# and a check that returns the value to keep, or raises ValueError if invalid.
def _vi_mode(text): return text  # the pattern already allows only true or false
def _menu_path(text):
    value=json.loads(text)
    if not isinstance(value,str): raise ValueError('Invalid custom menu setting')
    return json.dumps(value).encode()
def _vm_connection(text):
    value=json.loads(text)
    if value not in ('', 'qemu:///system', 'qemu:///session'): raise ValueError('Invalid VM connection setting')
    return json.dumps(value).encode()
_STRING=rb'"(?:[^"\\]|\\.)*"'
SETTINGS=[('Launcher.qml','viModeEnabled',rb'(property bool viModeEnabled:\s*)(true|false)',_vi_mode),
          ('MenuCatalog.qml','customMenuPath',rb'(property string customMenuPath:\s*)('+_STRING+rb')',_menu_path),
          ('VirtualMachines.qml','connectionUri',rb'(property string connectionUri:\s*)('+_STRING+rb')',_vm_connection)]

def carry_settings(previous,payload):
    """Copies each setting from the installed files into payload, and returns
    (file, property) for each one an installed file mentions but in a form that
    cannot be read; those keep their defaults."""
    unread=[]
    for name,prop,pattern,validate in SETTINGS:
        if not re.search(pattern,payload[name]): raise RuntimeError('New '+name+' does not declare '+prop)
        installed=previous[name]
        if not installed: continue
        found=re.search(pattern,installed)
        if found:
            value=validate(found[2])
            payload[name]=re.sub(pattern,lambda m:m[1]+value,payload[name],count=1)
        # shortcut: any mention of the name counts, so a stray use or comment also warns;
        # erring toward a warning is safe, since the previous file is in the backup.
        elif prop.encode() in installed: unread.append((name,prop))
    return unread

def install(target,backups):
    target=safe_target(target); backups=lexical(backups)
    version=check(); payload=source()
    with directory(target,create=True) as dest, directory(backups,create=True) as base:
        previous={name:read_file(dest,name,True) for name in MANAGED}
        unread=carry_settings(previous,payload)
        snapshot=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')+'-'+secrets.token_hex(8)
        os.mkdir(snapshot,0o700,dir_fd=base); os.fsync(base)
        saved=os.open(snapshot,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=base)
        try:
            for name,data in previous.items():
                if data is not None: replace_file(saved,name,data)
            info=os.fstat(dest)
            record={'target':str(target),'targetIdentity':[info.st_dev,info.st_ino],
                'before':{name:digest(data) if data is not None else None for name,data in previous.items()},
                'after':{**{name:digest(data) for name,data in payload.items()},**{name:None for name in RETIRED}},'version':version}
            replace_file(saved,'snapshot.json',json.dumps(record,indent=2).encode())
            try:
                for name,data in payload.items():
                    if previous[name]!=data: replace_file(dest,name,data)
                for name in RETIRED:
                    if previous[name] is not None: os.unlink(name,dir_fd=dest); os.fsync(dest)
                for name,data in payload.items():
                    if read_file(dest,name)!=data: raise RuntimeError('Verification failed: '+name)
                for name in RETIRED:
                    if read_file(dest,name,True) is not None: raise RuntimeError('Retired file remains: '+name)
            except Exception:
                write_previous(dest,previous)
                raise
        finally: os.close(saved)
    backup=backups/snapshot
    print(f'Installed Omarctalia Launcher {version}.')
    print(f'Backup: {backup}')
    for name,prop in unread:
        print(f'Warning: your {prop} setting in {name} could not be read, so it is back to its default. '
              f'Your previous file is {backup/name}; set it again in the installed {name}.',file=sys.stderr)
    return backup

def restore(backup,target,force=False):
    target=safe_target(target)
    with directory(target) as dest, directory(backup) as saved:
        record=json.loads(read_file(saved,'snapshot.json'))
        if record['target']!=str(target): raise RuntimeError('Backup belongs to another installation')
        info=os.fstat(dest)
        if 'targetIdentity' in record and record['targetIdentity']!=[info.st_dev,info.st_ino]: raise RuntimeError('Installation directory was replaced')
        before=record.get('before'); after=record.get('after')
        if not isinstance(before,dict) or not isinstance(after,dict): raise RuntimeError('Invalid backup file list')
        if set(before) != set(after) or set(before) not in [set(names) for names in RELEASED_FILE_SETS.values()]:
            raise RuntimeError('Invalid backup file list')
        def checksum_ok(value): return value is None or (isinstance(value,str) and re.fullmatch('[0-9a-f]{64}',value))
        for name in before:
            # Only a retired file can be absent after an installation.
            if not checksum_ok(before[name]) or not checksum_ok(after[name]) or (after[name] is None and name not in RETIRED):
                raise RuntimeError('Invalid backup checksum')
        previous={}
        # Historical snapshots own only their recorded files. Preserve newer files.
        for name,checksum in before.items():
            data=read_file(saved,name) if checksum is not None else None
            if data is not None and digest(data)!=checksum: raise RuntimeError('Damaged backup: '+name)
            previous[name]=data
            current=read_file(dest,name,True)
            installed=None if current is None else digest(current)
            if not force and installed!=after[name]: raise RuntimeError('Installed file changed since this backup: '+name)
        write_previous(dest,previous)
    print('Restored the previous installation.')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target',type=Path,default=Path.home()/'.config/omarchy/plugins/omarctalia.launcher')
    parser.add_argument('--backup-root',type=Path,default=Path(os.environ.get('XDG_STATE_HOME',str(Path.home()/'.local/state')))/'omarctalia-launcher/backups')
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--restore',type=Path)
    parser.add_argument('--force',action='store_true')
    args=parser.parse_args()
    if args.restore: restore(args.restore,args.target,args.force)
    elif args.check: print('Dependencies ready for Omarctalia Launcher '+check())
    else: install(args.target,args.backup_root)

if __name__=='__main__': main()
