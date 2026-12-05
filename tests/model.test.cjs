const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {spawnSync} = require('node:child_process');
const m = require('../MenuModel.js');
const parse = value => m.parseMenuJsonc(JSON.stringify(value));
const base = parse({about: {label: 'About', icon: 'i', action: 'show-about', when: 'true'}, apps: {label:'Apps', provider:'apps'}});
test('partial overrides preserve action, label, conditions and provider', () => {
 const merged=m.mergeMenuSources(base,parse({about:{description:'Read more'},apps:{description:'Launch apps'}}));
 assert.equal(merged.items.about.action,'show-about');
 assert.equal(merged.items.about.kind,'action');
 assert.equal(merged.items.about.label,'About');
 assert.equal(merged.items.about.when,'true');
 assert.equal(merged.items.apps.provider,'apps');
 assert.equal(merged.items.about.description,'Read more');
 const cleared=m.mergeMenuSources(base,parse({about:{action:'',when:''}}));
 assert.equal(cleared.items.about.kind,'menu');
});
test('JSONC comments and trailing commas do not damage strings',()=>{
 const text=`{/* block */ "about": {"action":"echo 'https://example.com/a//b,}'", // inline\n "description":"escaped \\\"quote\\\" /* text */",},}`;
 const rows=m.parseMenuJsonc(text);
 assert.equal(rows[0].action,"echo 'https://example.com/a//b,}'");
 assert.equal(rows[0].description,'escaped "quote" /* text */');
 assert.deepEqual(m.parseMenuJsonc('// empty\n'),[]);
 assert.throws(()=>m.parseMenuJsonc('/* unfinished'));
 assert.throws(()=>m.parseMenuJsonc('{"x":'));
});
test('schema and hierarchy reject malformed values and cycles',()=>{
 for(const raw of ['[]','null','{"x":null}','{"x":{"action":7}}','{"x":{"aliases":[7]}}','{"__proto__":{}}']) assert.throws(()=>m.parseMenuJsonc(raw));
 assert.throws(()=>m.mergeMenuSources(parse({'x.y':{}}),[]),/Missing parent/);
 assert.throws(()=>m.mergeMenuSources(parse({x:{parent:'y'},y:{parent:'x'}}),[]),/cycle/);
 assert.throws(()=>m.mergeMenuSources(parse({x:{target:'missing'}}),[]),/target/);
 assert.throws(()=>m.mergeMenuSources(parse({x:{target:'y'},y:{target:'x'}}),[]),/cycle/);
 assert.throws(()=>m.mergeMenuSources(parse({x:{target:'y'},y:{action:'true'}}),[]),/target a menu/);
});
test('every row of the saved Omarchy menu has a description',()=>{
 const rows=m.parseMenuJsonc(fs.readFileSync(require.resolve('./fixtures/omarchy-menu-4.5.0-3.jsonc'),'utf8'));
 const merged=m.mergeMenuSources(rows,[]);
 const scope=vm.createContext({}); vm.runInContext(fs.readFileSync(require.resolve('../MenuDescriptions.js'),'utf8'),scope);
 for(const id of merged.itemOrder){
  if(id==='root')continue;
  const e=merged.items[id], description=scope.describe(e);
  assert.ok(description && description!==`Run ${e.label}` && description!==`Browse ${e.label} options`,id);
 }
});
test('dynamic rows replace stale entries without duplicating IDs',()=>{
 const original=m.mergeMenuSources(base,[]);
 const once=m.mergeAppRows(original.items,original.itemOrder,[{id:'apps.x',kind:'app'},{id:'apps.x',kind:'app'}]);
 assert.equal(once.itemOrder.filter(x=>x==='apps.x').length,1);
 const next=m.mergeAppRows(once.items,once.itemOrder,[{id:'apps.y',kind:'app'}]);
 assert.equal(next.items['apps.x'],undefined); assert.ok(next.items['apps.y']); assert.ok(once.items['apps.x']);
});

test('a Provider fills its menu with rows that carry their Choice as data',()=>{
 const rows=m.providerRows('Fira Code\tFira Code\tFira-Code\nFira-Code\tFira-Code\tFira-Code\n\n','style.font','fonts');
 assert.deepEqual(rows.map(r=>r.id),['style.font.fira-code','style.font.fira-code-']);
 assert.deepEqual(rows.map(r=>r.icon),[m.providers.fonts.icon,'✓']);
 assert.deepEqual(rows[1].choice,{provider:'fonts',value:'Fira-Code'});
 assert.equal(rows[1].action,'');
 assert.equal(rows[0].description,'Use Fira Code as the desktop font');
 assert.deepEqual(rows[0].aliases,[]);
 assert.deepEqual(m.providerRows('A\tA\tA','x','power-profiles'),[]);
 const languages=m.providerRows('Dansk\tda\ten\tDanish\nEnglish\ten\ten\tEnglish','setup.language','languages');
 assert.deepEqual(languages.map(r=>[r.label,r.aliases,r.icon,r.choice.value]),[['Dansk',['Danish'],m.providers.languages.icon,'da'],['English',['English'],'✓','en']]);
 const kernels=m.providerRows('linux\tlinux\tlinux-omarchy\nlinux-omarchy\tlinux-omarchy\tlinux-omarchy','update.kernel','kernels');
 assert.deepEqual(kernels.map(r=>[r.label,r.icon,r.choice.value,r.description]),[['linux','','linux','Boot linux by default'],['linux-omarchy','✓','linux-omarchy','Boot linux-omarchy by default']]);
 assert.equal(m.providers.kernels.volatile,true);
});

test('the version shown in the launcher matches manifest.json',()=>{
 const manifest=JSON.parse(fs.readFileSync(require.resolve('../manifest.json'),'utf8'));
 const shown=fs.readFileSync(require.resolve('../Launcher.qml'),'utf8').match(/readonly property string version: "([^"]+)"/);
 assert.ok(shown,'Launcher.qml declares its version');
 assert.equal(shown[1],manifest.version);
});

test('each manifest kind has an entry point that install.py installs',()=>{
 const manifest=JSON.parse(fs.readFileSync(require.resolve('../manifest.json'),'utf8'));
 const files=fs.readFileSync(require.resolve('../install.py'),'utf8').match(/^FILES = \[([^\]]*)\]/m);
 assert.ok(files,'install.py lists FILES literally');
 const installed=[...files[1].matchAll(/'([^']+)'/g)].map(found=>found[1]);
 assert.ok(Array.isArray(manifest.kinds)&&manifest.kinds.length>0,'manifest.json declares its kinds');
 assert.deepEqual(Object.keys(manifest.entryPoints).sort(),[...manifest.kinds].sort());
 for(const name of Object.values(manifest.entryPoints)) assert.ok(installed.includes(name),'install.py does not install entry point '+name);
});
