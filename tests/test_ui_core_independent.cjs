// Independent test of actual exported browser payload parsing and assessment core, no DOM claims.
const assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path'), vm=require('node:vm'), crypto=require('node:crypto');
const root=path.join(__dirname,'..');
const fallback=fs.existsSync(path.join(root,'index.html'))?path.join(root,'index.html'):path.join(root,'ui/index.html');
const HTML=path.resolve(process.env.HANDOFFLENS_UI||fallback);
const data=fs.readFileSync(HTML,'utf8');
const script=data.slice(data.indexOf('<script>')+8);
const marker='window.HandoffLens=Object.freeze({parseBundle,validateBundle,analyze,sha256Hex,MAX_INPUT,MAX_LOG});';
assert(script.includes(marker),'Core API marker missing; adapt extraction after seeing version');
const core=script.slice(0,script.indexOf(marker)+marker.length);
const context=vm.createContext({window:{},TextEncoder,crypto:crypto.webcrypto});
vm.runInContext(core,context,{filename:HTML});
const api=context.window.HandoffLens;
const fixture=(name)=>fs.readFileSync(path.join(__dirname,'fixtures',name+'.json'),'utf8');
const bundle=(name)=>api.parseBundle(fixture(name));
const copied=(obj)=>JSON.parse(JSON.stringify(obj));
const states=(obj)=>Object.fromEntries(api.analyze(obj).map(x=>[x.task.id,x.status]));
let passed=0, failed=0;
function test(name,fn){try {fn(); console.log('PASS',name);passed++}catch(e){console.error('FAIL',name,e.message); failed++}}
function expectReject(name){assert.throws(()=>bundle(name),undefined,'must reject invalid contract')}
console.log('UI under test',HTML,'sha256='+crypto.createHash('sha256').update(data).digest('hex'));
test('01 raw JSON accepted',()=>assert.equal(bundle('clean').tasks[0].id,'TASK-01'));
test('02 single Notion fenced JSON accepted',()=>assert.equal(api.parseBundle('A coordination note\n\n```json\n'+fixture('clean')+'\n```\n\nEnd').tasks[0].id,'TASK-01'));
test('03 multiple fenced JSON rejected',()=>assert.throws(()=>api.parseBundle('```json\n'+fixture('clean')+'\n```\n```json\n'+fixture('clean')+'\n```')));
test('04 malformed raw JSON rejected',()=>assert.throws(()=>api.parseBundle('{"not":')));
test('05 over-size import rejected',()=>assert.throws(()=>api.parseBundle(' '.repeat(api.MAX_INPUT+1))));
for(const name of ['bad-version','wrong-task-type','empty-task-id','bad-project-commit','duplicate-task','duplicate-receipt','duplicate-check','dangling-dep','self-dep','cycle','unknown-task','unknown-origin','bad-check-hash','wrong-exit-type','boolean-exit','negative-duration','wrong-argv','duplicate-required-check','proto-pollution']){
 test('reject '+name,()=>expectReject(name));
}
test('06 malicious input remains literal data; no DOM assertion',()=>{const x=bundle('xss');assert(x.project.name.startsWith('<img'));assert(x.tasks[0].title.startsWith('<svg'));assert(x.receipts[0].checks[0].argv[2].includes('$('));assert.equal(context.window.__QA_PWNED,undefined)});
const expected={SELF:'self',STALE:'stale',FAIL:'failed',MISSING:'incomplete',BLOCK:'blocked',CLEAN:'evidence',UNREVIEWED:'missing',SELFREVIEW:'review'};
for(const [task,state] of Object.entries(expected))test('mixed '+task+' status '+state,()=>assert.equal(states(bundle('mixed'))[task],state));
test('foreign owner flagged review',()=>assert.equal(states(bundle('foreign-agent'))['TASK-01'],'review'));
test('local runner imported state not named verified',()=>assert.equal(states(bundle('clean'))['TASK-01'],'evidence'));
test('current conflict not silently chosen',()=>{const x=copied(bundle('clean'));x.receipts.push({...x.receipts[0],id:'ALT'});assert.equal(states(api.validateBundle(x))['TASK-01'],'conflict')});
test('tree mismatched even if same commit => stale',()=>{const x=copied(bundle('clean'));x.project.tree='c'.repeat(40);x.receipts[0].tree='d'.repeat(40);assert.equal(states(api.validateBundle(x))['TASK-01'],'stale')});
test('missing actual tree when project tree frozen => stale',()=>{const x=copied(bundle('clean'));x.project.tree='c'.repeat(40);delete x.receipts[0].tree;assert.equal(states(api.validateBundle(x))['TASK-01'],'stale')});
test('self dependency claim must not unblock child',()=>{const x=copied(bundle('mixed'));x.tasks[4].depends_on=['SELF'];assert.equal(states(api.validateBundle(x)).BLOCK,'blocked')});
test('dependency waiting stale blocks grandchild',()=>{const x=copied(bundle('mixed'));x.tasks[4].depends_on=['STALE'];x.tasks[5].depends_on=['BLOCK'];assert.equal(states(api.validateBundle(x)).CLEAN,'blocked')});
test('empty required check list is not evidence',()=>{const x=copied(bundle('clean'));x.tasks[0].required_checks=[];assert.notEqual(states(api.validateBundle(x))['TASK-01'],'evidence')});
test('duplicate JSON key rejected, including conflicting exit_code',()=>assert.throws(()=>api.parseBundle(fixture('clean').replace('"exit_code": 0','"exit_code": 7, "exit_code": 0'))));
test('same duplicate key via JSON Unicode escape rejected',()=>assert.throws(()=>api.parseBundle(fixture('clean').replace('"exit_code": 0','"exit_code": 7, "exit_co\\u0064e": 0'))));
test('repo_unchanged=false blocks apparent PASS',()=>{const x=copied(bundle('clean'));x.receipts[0].repo_unchanged=false;assert.equal(states(api.validateBundle(x))['TASK-01'],'failed')});
test('output_complete=false blocks apparent PASS',()=>{const x=copied(bundle('clean'));x.receipts[0].checks[0].output_complete=false;assert.equal(states(api.validateBundle(x))['TASK-01'],'failed')});
test('timeout command status blocks apparent PASS',()=>{const x=copied(bundle('clean'));x.receipts[0].command_status='timeout';assert.equal(states(api.validateBundle(x))['TASK-01'],'failed')});
test('prototype property not set',()=>assert.equal(vm.runInContext('({}).tampered',context),undefined));
const merge=context.window.HandoffLensMerge;
test('append one fenced receipt',()=>{const b=bundle('clean'),r={...copied(b.receipts[0]),id:'R-NEW'};const p=merge.previewAppend(b,'note\n'+String.fromCharCode(96).repeat(3)+'json\n'+JSON.stringify(r)+'\n'+String.fromCharCode(96).repeat(3));assert.equal(p.additions.length,1);assert.equal(p.conflicts.length,1);assert.equal(b.receipts.length,1);assert.equal(states(api.parseBundle(merge.bundleText(p.candidate)))['TASK-01'],'conflict')});
test('append semantic duplicates no overwrite',()=>{const b=bundle('clean'),r=copied(b.receipts[0]);const reorder=Object.fromEntries(Object.entries(r).reverse());const p=merge.previewAppend(b,JSON.stringify([reorder,r]));assert.equal(p.duplicates.length,2);assert.equal(p.additions.length,0)});
test('append same ID different contents collision',()=>{const b=bundle('clean'),r={...copied(b.receipts[0]),agent:'Other'},p=merge.previewAppend(b,JSON.stringify(r));assert.equal(p.collisions.length,1);assert.equal(b.receipts.length,1)});
test('append unknown task atomic failure',()=>{const b=bundle('clean'),r={...copied(b.receipts[0]),task_id:'unknown',id:'R-X'};assert.throws(()=>merge.previewAppend(b,JSON.stringify([copied(b.receipts[0]),r])));assert.equal(b.receipts.length,1)});
test('append historical target retained',()=>{const b=bundle('clean'),r={...copied(b.receipts[0]),id:'R-OLD',commit:'b'.repeat(40)},p=merge.previewAppend(b,JSON.stringify(r));assert.equal(p.stale.length,1);assert.equal(states(p.candidate)['TASK-01'],'evidence')});
test('old local receipt remains imported but incomplete',()=>{const b=copied(bundle('clean'));delete b.receipts[0].tree;assert.equal(states(api.validateBundle(b))['TASK-01'],'incomplete')});
test('raw argument digest uses canonical Unicode ASCII',()=>{const b=copied(bundle('clean')),c=b.receipts[0].checks[0];c.argv=['python','中😀','\x7f','\n','\\'];const serialized=JSON.stringify(c.argv).replace(/[\u007f-\uffff]/g,x=>'\\u'+x.charCodeAt(0).toString(16).padStart(4,'0'));c.argv_redacted=false;c.argv_sha256=crypto.createHash('sha256').update(serialized).digest('hex');assert.equal(merge.argvDigest(c.argv),c.argv_sha256);assert.equal(states(api.validateBundle(b))['TASK-01'],'evidence');c.argv_sha256='b'.repeat(64);assert.equal(states(api.validateBundle(b))['TASK-01'],'failed')});
test('new project strict validated manifest',()=>{const b=bundle('clean'),p=merge.createManifest(b.project,b.tasks);assert.equal(p.receipts.length,0);assert.equal(states(p)['TASK-01'],'missing');assert.equal(api.parseBundle(merge.bundleText(p)).tasks.length,1)});
test('new project rejects zero tasks, repeated id, cycle and malformed hash',()=>{const b=bundle('clean'),p=copied(b.project),a=copied(b.tasks[0]);assert.throws(()=>merge.createManifest(p,[]));assert.throws(()=>merge.createManifest(p,[a,a]));assert.throws(()=>merge.createManifest(p,[{...a,depends_on:[a.id]}]));assert.throws(()=>merge.createManifest({...p,commit:'abc'},[a]))});
(async()=>{try {const log=fs.readFileSync(path.join(__dirname,'fixtures/same.log'));const altered=fs.readFileSync(path.join(__dirname,'fixtures/different.log'));const result=await api.sha256Hex(log);assert.equal(result,bundle('clean').receipts[0].checks[0].log_sha256);assert.notEqual(await api.sha256Hex(altered),result);console.log('PASS local hash matching same and altered byte streams');passed++}catch(e){console.error('FAIL local hash matching',e.message);failed++} console.log(JSON.stringify({passed,failed,scope:"actual exported JS core via Node VM, not browser DOM"})); process.exitCode=failed?1:0})();
