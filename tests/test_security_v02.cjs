const fs=require('node:fs'), vm=require('node:vm'), crypto=require('node:crypto');
const file=process.argv[2] || process.env.HANDOFFLENS_UI || require('node:path').join(__dirname,'..','index.html');
if(!file) throw new Error("Usage: node security-v2-review.js /path/to/index.html");
const text=fs.readFileSync(file,'utf8');
console.log('SHA256', crypto.createHash('sha256').update(text,'utf8').digest('hex'));
const candidate=text.split('<script>')[1].split('async function sha256Hex')[0];
const ctx={TextEncoder,crypto:crypto.webcrypto,console};
vm.createContext(ctx);vm.runInContext(candidate,ctx);
const h='a'.repeat(40), sha='a'.repeat(64);
function base(){return {schema_version:1,project:{name:'Synthetic',commit:h,tree:h},tasks:[{id:'A',title:'A',owner:'X',required_checks:['smoke'],depends_on:[]},{id:'B',title:'B',owner:'Y',required_checks:['integration'],depends_on:['A']}],receipts:[{id:'a',task_id:'A',agent:'X',commit:h,origin:'local_runner',checks:[{name:'smoke',exit_code:0,elapsed_ms:1,argv:['python'],log_sha256:sha,output_complete:true}],tree:h,repo_unchanged:true,command_status:'exited'}]}}
let done=0, failed=0;
async function probe(name,mutate,expect){const b=base();mutate(b);ctx.input=JSON.stringify(b);let result;try{result=await vm.runInContext("(async()=>analyze(await parseBundle(input)))()",ctx)}catch(e){result={rejected:e.message}} let ok;try{ok=expect(result)}catch(e){ok=false} if(ok)done++; else failed++;console.log(ok?'PASS':'FAIL',name,result.rejected??result.map(x=>({id:x.task.id,status:x.status,blocked:x.flags.blocked})))}
const A=r=>r[0]?.status, B=r=>r[1]?.status;
const noGreen=r=>!!r.rejected|| (A(r)!=='evidence'&&B(r)==='blocked');
(async()=>{
await probe('Complete baseline',()=>{},r=>A(r)==='evidence'&&B(r)==='missing');
for(const key of ['repo_unchanged','command_status','tree']) await probe('Missing '+key,b=>{delete b.project.tree;delete b.receipts[0][key]},r=>A(r)==='incomplete'&&B(r)==='blocked');
await probe('Missing output_complete',b=>delete b.receipts[0].checks[0].output_complete,r=>A(r)==='incomplete'&&B(r)==='blocked');
await probe('Explicit dirty',b=>b.receipts[0].repo_unchanged=false,r=>A(r)==='failed'&&B(r)==='blocked');
await probe('Explicit timeout',b=>b.receipts[0].command_status='timeout',r=>A(r)==='failed'&&B(r)==='blocked');
await probe('Explicit incomplete capture',b=>b.receipts[0].checks[0].output_complete=false,r=>A(r)==='failed'&&B(r)==='blocked');
await probe('Output byte cap',b=>b.receipts[0].checks[0].output_bytes=67108865,r=>!!r.rejected);
await probe('Duration cap',b=>b.receipts[0].checks[0].elapsed_ms=1e15+1,r=>!!r.rejected);
await probe('Valid boundary limits',b=>{b.receipts[0].checks[0].elapsed_ms=1e15;b.receipts[0].checks[0].output_bytes=67108864},r=>A(r)==='evidence');
await probe('Known raw digest',b=>{b.receipts[0].checks[0].argv_redacted=false;b.receipts[0].checks[0].argv_sha256=crypto.createHash('sha256').update(JSON.stringify(['python']),'ascii').digest('hex')},r=>A(r)==='evidence');
await probe('False raw digest',b=>{b.receipts[0].checks[0].argv_redacted=false;b.receipts[0].checks[0].argv_sha256='b'.repeat(64)},noGreen);
await probe('Invisible apparent self reviewer',b=>b.receipts[0].reviewer='X\u200B',noGreen);
const {execFileSync}=require('node:child_process');
for(const [name,argv] of [
["CJK",["python","中文","日本語"]],["emoji",["python","�","�"]],["controls",["python","tab\tnewline\ncarriage\rDEL\u007f"]],["escapes",["python","quote\"backslash\\","slash/","a\b\f"]],["lone surrogates",["python","\ud800","\udfff"]],["multiple SHA blocks",["python","é".repeat(200),"ASCII".repeat(200)]]]){
const expected=execFileSync(process.env.HANDOFFLENS_PYTHON || 'python',['-B','-c','import sys,hashlib,json; print(hashlib.sha256(json.dumps(json.loads(sys.stdin.buffer.read().decode("utf-8")),ensure_ascii=True,separators=(",",":")).encode("ascii")).hexdigest())'],{input:JSON.stringify(argv),encoding:'utf8'}).trim();
await probe('Python byte parity '+name,b=>{b.receipts[0].checks[0].argv=argv;b.receipts[0].checks[0].argv_redacted=false;b.receipts[0].checks[0].argv_sha256=expected},r=>A(r)==='evidence')
}

console.log(done+' passed, '+failed+' failed');process.exitCode=failed?1:0;
})().catch(e=>{console.error(e);process.exitCode=2});