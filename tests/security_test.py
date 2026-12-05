#!/usr/bin/python3
import importlib.util
from pathlib import Path
import json
import os
import subprocess
import tempfile
from unittest.mock import patch
root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('broker',root/'command-broker.py')
b=importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
assert b.action('action','about')==['/usr/bin/omarchy-launch-about']
for mode,value in [('action','echo hacked'),('app','--help'),('app','../evil'),('fonts','$(touch /tmp/evil)')]:
 try:
  with patch.object(b,'provider',return_value=([('Safe Font','Safe Font','')],'Safe Font')): b.action(mode,value)
 except (ValueError,KeyError): pass
 else: raise AssertionError((mode,value))
with patch.object(b,'provider',return_value=([("Font $(literal); name","Font $(literal); name",'')],'')):
 assert b.action('fonts','Font $(literal); name')==['/usr/bin/omarchy-font-set','Font $(literal); name']
# Listed lines become Choices only when they have the Provider's columns and a safe value.
def listed(name, out, current):
 replies={tuple(b.PROVIDERS[name]['list']):out, tuple(b.PROVIDERS[name]['current']):current}
 with patch.object(b,'run',side_effect=lambda argv: subprocess.CompletedProcess(argv,0,replies[tuple(argv)],'')): return b.provider(name)
fonts='Fira Code\n-x\n\nA\x01B\nTab\tbed\n'
assert listed('fonts',fonts,'Fira Code\n')==([('Fira Code','Fira Code','')],'Fira Code')
languages='English\ten\tEnglish\nDansk\tda\tDanish\n中文\tzh-CN\tChinese\nBad\tlist\tList\nShort\tde\nX\t-x\tX\nY\tfr\x01\tY\n'
assert listed('languages',languages,'en\n')==([('English','en','English'),('Dansk','da','Danish'),('中文','zh-CN','Chinese')],'en')
with patch.object(b,'run',side_effect=lambda argv: subprocess.CompletedProcess(argv,0,languages if argv[-1]=='list' else 'en\n','')):
 assert b.action('languages','da')==['/usr/bin/omarchy-language','da']
 for value in ['list','locale','seed','de','']:
  try: b.action('languages',value)
  except ValueError: pass
  else: raise AssertionError(value)
# Kernels: pkgbase names only; `get` may print nothing (a wildcard boot order), which ticks nothing.
kernels='linux\nlinux-omarchy\nlinux-lts\n-x\nLinux\n.x\n\nlinux zen\n'
assert listed('kernels',kernels,'')==([('linux','linux',''),('linux-omarchy','linux-omarchy',''),('linux-lts','linux-lts','')],'')
with patch.object(b,'run',side_effect=lambda argv: subprocess.CompletedProcess(argv,0,kernels if argv[-1]=='list' else 'linux\n','')):
 assert b.action('kernels','linux-lts')==['/usr/bin/omarchy-kernel','set','linux-lts']
 for value in ['linux-zen','-x','Linux','']:
  try: b.action('kernels',value)
  except ValueError: pass
  else: raise AssertionError(value)
assert b.action('app','org.example.App')==['/usr/bin/uwsm-app','--','/usr/bin/gtk-launch','org.example.App.desktop']
assert b.ENV['PATH']=='/usr/bin'
for value in b.POLICY.values():
 if value['argv']: assert value['argv'][0].startswith('/usr/bin/')
for spec in [{'type':'unsupported'},{'type':'not','child':{'type':'unsupported'}},{'type':'shell','text':'true'}]:
 try: b.evaluate(spec)
 except b.Unanswered: pass
 else: raise AssertionError('Unanswerable check gave an answer: '+repr(spec))
# Poison PATH and shell startup hooks; icon enumeration must not execute either.
with tempfile.TemporaryDirectory() as d:
 p=Path(d); marker=p/'executed'; poison=p/'bin';poison.mkdir();icons=p/'icons';icons.mkdir();(icons/'sample.png').touch()
 for name in ['python3','bash','find','timeout']:
  f=poison/name;f.write_text('#!/bin/sh\ntouch '+str(marker)+'\n');f.chmod(0o755)
 startup=p/'startup';startup.write_text('touch '+str(marker)+'\n')
 env=dict(os.environ,PATH=str(poison),BASH_ENV=str(startup),ENV=str(startup))
 result=subprocess.run(['/usr/bin/python3','-I',str(root/'command-broker.py'),'icons','nonexistent-test-icon'],env=env,capture_output=True,text=True)
 assert result.returncode in (0,1) and (not result.stderr or "budget exceeded" in result.stderr)
 assert not marker.exists()
print('PASS: typed dispatch, rejected commands, literal arguments, and poisoned PATH/startup hooks')
# Traversal ignores links and special files; no unvalidated source path reaches QML.
import struct
with tempfile.TemporaryDirectory() as d:
 p=Path(d); icons=p/'icons';icons.mkdir();outside=p/'outside';outside.mkdir()
 png=b'\x89PNG\r\n\x1a\n'+b'\0\0\0\rIHDR'+struct.pack('>II',16,16)+b'fixture'
 (icons/'safe.png').write_bytes(png);(outside/'escape.png').write_bytes(png)
 (icons/'link.png').symlink_to(outside/'escape.png');(icons/'dir').symlink_to(outside,target_is_directory=True)
 os.mkfifo(icons/'pipe.png')
 assert len(list(b.scan_icons(['safe','link','escape','pipe'],[str(icons)])))==1
 assert not list(b.scan_icons([str(outside/'escape.png')],[str(icons)]))
 assert not list(b.scan_icons(['escape'],[str(icons/'dir')]))
 for kw in [{'byte_limit':10},{'visit_limit':0},{'entry_limit':0}]:
  try: list(b.scan_icons(['safe'],[str(icons)],**kw))
  except ValueError: pass
  else: raise AssertionError('Missing icon budget')
 # Snapshot is already bytes; swapping the original for a symlink cannot redirect Qt.
 record=json.loads(next(b.scan_icons(['safe'],[str(icons)])))
 (icons/'safe.png').unlink();(icons/'safe.png').symlink_to(outside/'escape.png')
 assert record['source'].startswith('data:image/png;base64,')
 assert not list(b.scan_icons(['safe'],[str(icons)]))
# A noisy parent with a sleeping descendant must be killed and reaped.
with tempfile.TemporaryDirectory() as d:
 pidfile=Path(d)/'pids'
 program="import os,time; p=os.fork(); open("+repr(str(pidfile))+",'a').write(str(os.getpid())+'\\n'); time.sleep(.1); "+"\nif p: \n while True: os.write(1,b'x'*4096)\nelse: time.sleep(60)"
 try: b.run(['/usr/bin/python3','-c',program],byte_limit=1024,timeout=2)
 except ValueError: pass
 else: raise AssertionError('No output bound')
 for pid in pidfile.read_text().splitlines(): assert not Path('/proc/'+pid).exists(),pid
 try: b.run(['/usr/bin/python3','-c','import time; time.sleep(60)'],timeout=.05)
 except subprocess.TimeoutExpired: pass
 else: raise AssertionError('No timeout')
print('PASS: no symlinks/special files, icon budgets, immutable image bytes, bounded output and group reaping')
with tempfile.TemporaryDirectory(prefix='omarctalia-menu-boundary-') as d:
 p=Path(d); menu=p/'menu.jsonc';menu.write_text('{"apps":{}}')
 assert b.read_menu(menu,os.getuid())=='{"apps":{}}'
 def rejected(path,owner=os.getuid()):
  try: b.read_menu(path,owner)
  except (OSError,ValueError): return
  raise AssertionError('Unsafe menu accepted')
 rejected(menu,os.getuid()+1)
 menu.chmod(0o666); rejected(menu);menu.chmod(0o600)
 link=p/'link';link.symlink_to(menu);rejected(link)
 folder=p/'folder';folder.symlink_to(p,target_is_directory=True);rejected(folder/'menu.jsonc')
 fifo=p/'fifo';os.mkfifo(fifo);rejected(fifo)
 rejected(p)
 with menu.open('wb') as f:f.truncate(b.MENU_BYTES+1)
 rejected(menu)
 # Growth after fstat is still caught by the byte cap.
 menu.write_bytes(b'x'*10)
 original_read=b.os.read
 grown=False
 def growing_read(fd,size):
  global grown
  if not grown:
   grown=True
   with menu.open('ab') as f:f.write(b'x'*(b.MENU_BYTES+1))
  return original_read(fd,size)
 with patch.object(b.os,'read',side_effect=growing_read): rejected(menu)
print('PASS: menu owner/type/size checks, symlink and FIFO refusal, and growth cap')
# Exercise the production outer deadline even if both menu reads stall.
import time
program="import importlib.util,time; s=importlib.util.spec_from_file_location('b',"+repr(str(root/'command-broker.py'))+"); b=importlib.util.module_from_spec(s); s.loader.exec_module(b); b.read_menu=lambda *args: time.sleep(60); b.menu_sources()"
started=time.monotonic()
result=subprocess.run(['/usr/bin/timeout','--kill-after=1s','2s','/usr/bin/python3','-I','-c',program],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=4)
assert result.returncode==124 and time.monotonic()-started<4
print('PASS: hard deadline for stalled menu reads')
# Explicit dotfiles paths retain every file check; they do not permit links.
import contextlib
import io
with tempfile.TemporaryDirectory(prefix='omarctalia-explicit-menu-') as d:
 p=Path(d); menu=p/'custom menu.jsonc';menu.write_text('{"about":{"description":"Dotfiles description"}}')
 def custom_result(path):
  capture=io.StringIO()
  with contextlib.redirect_stdout(capture): b.menu_sources(str(path))
  return [json.loads(line) for line in capture.getvalue().splitlines() if json.loads(line)['user']][0]
 result=custom_result(menu)
 assert result['status']=='ok' and 'Dotfiles description' in result['text']
 link=p/'linked.jsonc';link.symlink_to(menu)
 assert custom_result(link)['status']=='error'
 menu.chmod(0o666);assert custom_result(menu)['status']=='error';menu.chmod(0o600)
 for bad in ['relative.jsonc',str(p/'..'/'custom.jsonc')]:
  try: b.menu_sources(bad)
  except ValueError: pass
  else: raise AssertionError('Unsafe configured path accepted')
print('PASS: explicit dotfiles menu path retains no-follow and ownership/mode checks')
url='https://example.com/?a=1&literal=$(text)#part'
assert b.action('url',url)==['/usr/bin/xdg-open',url]
for invalid in ['file:///etc/passwd','javascript:alert(1)','https://user:pass@example.com','https://example.com:99999','https://example.com\n','--help']:
 try:b.action('url',invalid)
 except ValueError:pass
 else:raise AssertionError('Invalid URL accepted')
print('PASS: URL broker passes one literal argument and rejects unsupported inputs')
for verb in ['logout','reboot','shutdown']:
 assert b.action('action','system.'+verb)==['/usr/bin/omarchy-system',verb]
assert b.action('action','appearance.top-bar.position.left')==['/usr/bin/omarchy-bar','position','left']
assert b.action('action','appearance.branding.about.default')==['/usr/bin/omarchy-branding-about','reset']
print('PASS: reviewed session and appearance actions use fixed argument lists')

# Typed checks: bash meanings for output, short-circuiting, one run per command,
# and failures left unanswered. Commands are faked; nothing real runs.
import contextlib
import io
import sys
calls=[]
outputs={('/usr/bin/a',):(0,'left\n\n'),('/usr/bin/b',):(1,'on'),('/usr/bin/c',):(0,'"enabled":true,x')}
def fake_run(argv,**kwargs):
 calls.append(tuple(argv))
 if tuple(argv)==('/usr/bin/slow',): raise subprocess.TimeoutExpired(argv,8)
 code,out=outputs.get(tuple(argv),(1,''))
 return subprocess.CompletedProcess(argv,code,out,'')
cmd=lambda name:['/usr/bin/'+name]
with patch.object(b,'run',side_effect=fake_run):
 results={}
 assert b.evaluate({'type':'output-equals','argv':cmd('a'),'value':'left'},results)
 assert b.evaluate({'type':'output-equals','argv':cmd('b'),'value':'on'},results)  # exit status ignored
 assert not b.evaluate({'type':'equals','argv':cmd('b'),'value':'on'},results)   # the 1.1 form still needs success
 assert b.evaluate({'type':'output-differs','argv':cmd('missing'),'value':'left'},results)
 assert b.evaluate({'type':'output-contains','argv':cmd('c'),'value':'"enabled":true'},results)
 assert not b.evaluate({'type':'output-equals','argv':cmd('a'),'value':'left\n'},results)
 # Lines are counted as wc -l does (newlines), whatever the exit status: 'left\n\n' has 2, 'on' has 0.
 assert b.evaluate({'type':'line-count-above','argv':cmd('a'),'value':1},results)
 assert not b.evaluate({'type':'line-count-above','argv':cmd('a'),'value':2},results)
 assert not b.evaluate({'type':'line-count-above','argv':cmd('b'),'value':0},results)
 both={'type':'all','children':[{'type':'exit','argv':cmd('b')},{'type':'exit','argv':cmd('a')}]}
 either={'type':'any','children':[{'type':'exit','argv':cmd('a')},{'type':'exit','argv':cmd('never')}]}
 assert not b.evaluate(both,results) and b.evaluate(either,results)
 assert calls.count(('/usr/bin/a',))==1 and ('/usr/bin/never',) not in calls, calls
 # A command that times out is tried once, and every check using it goes unanswered.
 for _ in range(2):
  try: b.evaluate({'type':'not','child':{'type':'exit','argv':cmd('slow')}},results)
  except b.Unanswered: pass
  else: raise AssertionError('Timed-out check gave an answer')
 assert calls.count(('/usr/bin/slow',))==1
 # The guards listing prints answered checks only, including `disabled`.
 policy={'x':{'when':{'type':'exit','argv':cmd('a')},'checked':{'type':'exit','argv':cmd('slow')},'disabled':{'type':'exit','argv':cmd('b')}},
         'y':{'when':None,'checked':None},'z':{'when':{'type':'unsupported'},'checked':None,'disabled':{'type':'exit','argv':cmd('a')}}}
 captured=io.StringIO()
 with patch.object(b,'POLICY',policy), patch.object(sys,'argv',['broker','guards']), contextlib.redirect_stdout(captured): b.main()
 assert captured.getvalue().split()==['x:w:1','x:d:0','z:d:1'], captured.getvalue()
print('PASS: typed checks follow bash, run each command once, and leave failures unanswered')
# The broker and the launcher must agree on the answer tag for each condition.
script="const c=require(process.argv[1]); console.log(JSON.stringify(c.CONDITIONS.map(x=>[x.tag,x.field])))"
launcher_tags=json.loads(subprocess.run(['node','-e',script,str(root/'PolicyCheck.js')],capture_output=True,text=True,check=True).stdout)
assert [list(pair) for pair in b.CONDITION_TAGS]==launcher_tags, (b.CONDITION_TAGS, launcher_tags)
print('PASS: the broker and the launcher share condition answer tags')
# One set of Providers: the broker's, the launcher's, and those the Command policy trusts (apps is the launcher's own).
script="console.log(JSON.stringify(Object.keys(require(process.argv[1]).providers)))"
launcher_providers=set(json.loads(subprocess.run(['node','-e',script,str(root/'MenuModel.js')],capture_output=True,text=True,check=True).stdout))
trusted={e['provider'] for e in json.loads((root/'CommandPolicy.json').read_text()).values() if e['provider']}-{'apps'}
assert set(b.PROVIDERS)==launcher_providers==trusted, (set(b.PROVIDERS), launcher_providers, trusted)
print('PASS: the broker, the launcher and the Command policy name the same Providers')
# `provider <name>` and the action modes share argv[1] with the broker's fixed modes, which are matched first.
import re
modes=set(re.findall(r"mode=='([a-z-]+)'",(root/'command-broker.py').read_text()))
assert {'guards','provider','vm-list','url'}<=modes, modes
assert not modes & set(b.PROVIDERS), modes & set(b.PROVIDERS)
print('PASS: no Provider is named like a broker mode')
# The broker refuses a Disabled row's action itself, not only the launcher.
row={'actionText':'run x','argv':['/usr/bin/true'],'when':None,'checked':None,'disabled':{'type':'exit','argv':['/usr/bin/a']}}
for code,refused in [(0,True),(1,False)]:
 with patch.object(b,'POLICY',{'x':row}), patch.object(b,'run',side_effect=lambda argv,**k: subprocess.CompletedProcess(argv,code,'','')):
  try: argv=b.action('action','x')
  except ValueError as error: assert refused and 'disabled' in str(error)
  else: assert not refused and argv==['/usr/bin/true']
with patch.object(b,'POLICY',{'x':row}), patch.object(b,'run',side_effect=subprocess.TimeoutExpired(['a'],8)):
 try: b.action('action','x')
 except ValueError: pass
 else: raise AssertionError('An unanswered disabled check let the action run')
with patch.object(b,'POLICY',{'x':dict(row,disabled=None)}): assert b.action('action','x')==['/usr/bin/true']
print('PASS: the broker refuses actions of disabled rows, including when the check cannot answer')
# A selected action the broker refuses at execution tells the user, with fixed text only.
# The launcher runs the broker detached, so stderr alone is silent. Nothing real runs.
notified=[]
def no_dispatch(*args,**kwargs): raise AssertionError('A refused action was dispatched')
with patch.object(b,'POLICY',{'x':row}), patch.object(b,'run',side_effect=lambda argv,**k: notified.append(argv) or subprocess.CompletedProcess(argv,0,'','')), \
     patch.object(b.subprocess,'run',side_effect=no_dispatch), patch.object(sys,'argv',['broker','action','x']):
 try: b.main()
 except ValueError as error: assert 'disabled' in str(error)
 else: raise AssertionError('A disabled row ran')
notices=[argv for argv in notified if argv[0]=='/usr/bin/notify-send']
assert notices==[['/usr/bin/notify-send','-a','Omarctalia Launcher','--','Action did not complete','It is not available right now.']], notified
print('PASS: a refused selected action gives one generic notification and is not run')
