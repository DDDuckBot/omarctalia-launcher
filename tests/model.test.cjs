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
test('installed menu is compatible and all entries have descriptions',()=>{
 const rows=m.parseMenuJsonc(fs.readFileSync('/usr/share/omarchy/default/omarchy/omarchy-menu.jsonc','utf8'));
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

test('the Apps provider drops an inherited action',()=>{
 // Omarchy 4.5 gives Apps a dock action; this launcher lists applications itself.
 const upstream=parse({apps:{label:'Apps',provider:'apps',action:'omarchy-shell omarchy.dock apps'}});
 const merged=m.mergeMenuSources(upstream,[]);
 assert.equal(merged.items.apps.action,'');
 assert.equal(merged.items.apps.kind,'menu');
 const overridden=m.mergeMenuSources(upstream,parse({apps:{action:'echo injected'}}));
 assert.equal(overridden.items.apps.action,'');
 // Every other row keeps its action so the command policy can judge it.
 const other=m.mergeMenuSources(parse({x:{provider:'apps',action:'true'},apps:{provider:'fonts',action:'true'}}),[]);
 assert.equal(other.items.x.action,'true');
 assert.equal(other.items.apps.action,'true');
});

test('reviewed Omarchy 4.5 rows are approved identically for QML and the broker',()=>{
 const json=JSON.parse(fs.readFileSync(require.resolve('../CommandPolicy.json'),'utf8'));
 const scope=vm.createContext({}); vm.runInContext(fs.readFileSync(require.resolve('../CommandPolicy.js'),'utf8'),scope);
 assert.deepEqual(JSON.parse(JSON.stringify(scope.entries)),json);
 const approved={
  'system.logout':'omarchy-system logout',
  'system.reboot':'omarchy-system reboot',
  'system.shutdown':'omarchy-system shutdown'
 };
 for(const edge of ['top','bottom','left','right']) approved['appearance.top-bar.position.'+edge]='omarchy-bar position '+edge;
 for(const kind of ['about','screensaver']) for(const [row,verb] of [['text','text'],['image','image'],['default','reset']])
  approved[`appearance.branding.${kind}.${row}`]=`omarchy-branding-${kind} ${verb}`;
 for(const [id,text] of Object.entries(approved)){
  const words=text.split(' ');
  assert.deepEqual(json[id],{actionText:text,whenText:'',checkedText:'',provider:'',
   argv:['/usr/bin/'+words[0],...words.slice(1)],when:null,checked:null},id);
 }
 assert.deepEqual(json['appearance.font'],{actionText:'',whenText:'',checkedText:'',provider:'fonts',argv:null,when:null,checked:null});
 for(const id of ['appearance.background','appearance.unlock']) assert.equal(json[id],undefined,id);
});

test('font and bar position rows describe themselves under Appearance',()=>{
 const scope=vm.createContext({}); vm.runInContext(fs.readFileSync(require.resolve('../MenuDescriptions.js'),'utf8'),scope);
 assert.equal(scope.describe({id:'appearance.font.fira-code',label:'Fira Code',providerMenu:'appearance.font'}),'Use Fira Code as the desktop font');
});

test('linked menu chains resolve visibility through to their destination',()=>{
 const g=m.mergeMenuSources(parse({a:{target:'b'},b:{target:'c'},c:{provider:'apps',when:'true'}}),[]);
 assert.equal(m.isVisible(g.items,g.itemOrder,{c:true},g.items.a),true);
 assert.equal(m.isVisible(g.items,g.itemOrder,{c:false},g.items.a),false);
});
