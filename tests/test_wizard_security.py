import json, pathlib, os, hashlib, time, sys
from playwright.sync_api import sync_playwright, expect
root=pathlib.Path(sys.argv[1]).resolve() if len(sys.argv)>1 else pathlib.Path(__file__).resolve().parents[1]; ui=root/'index.html'
edge=os.environ.get('HANDOFFLENS_CHROMIUM')
h='a'*40
data=b'fake-test-log\n'
r={'id':'receipt-a','task_id':'A','agent':'X','commit':h,'tree':h,'origin':'local_runner','repo_unchanged':True,'command_status':'exited','checks':[{'name':'smoke','exit_code':0,'elapsed_ms':1,'argv':['python'],'log_sha256':hashlib.sha256(data).hexdigest(),'output_complete':True}]}
sample={'schema_version':1,'project':{'name':'Existing synthetic','commit':h,'tree':h},'tasks':[{'id':'A','title':'First','owner':'X','depends_on':[],'required_checks':['smoke']}],'receipts':[r]}
count=0
with sync_playwright() as p:
 b=p.chromium.launch(**({'executable_path':edge} if edge else {}),headless=True,chromium_sandbox=True)
 c=b.new_context(viewport={'width':1280,'height':720})
 requests=[];errors=[]
 def route(rt):
  if rt.request.url.startswith(('http:','https:')):
   requests.append(rt.request.url);rt.abort()
  else:rt.continue_()
 c.route('**/*',route)
 page=c.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(ui.as_uri(),wait_until='load')
 loc=page.locator
 def field(key,i=0):return loc('.task-form-row').nth(i).locator('[data-field="'+key+'"]')
 def fillrow(i,ident,title,owner,dep='',check='smoke'):
  for k,v in zip(('id','title','owner','depends_on','required_checks'),(ident,title,owner,dep,check)):field(k,i).fill(v)
 def create(name='New synthetic',commit=h,tree=h):
  loc('#newProjectBtn').click();loc('#newProjectName').fill(name);loc('#newProjectCommit').fill(commit);loc('#newProjectTree').fill(tree);fillrow(0,'A','New Task','X')
 def current(name):expect(loc('#projectName')).to_have_text(name)
 def fail(msg):
  loc('#freezeProject').click();expect(loc('#projectCreateError')).to_contain_text(msg);current('Existing synthetic')
 def passed(name):
  global count
  count+=1;print('PASS',name,flush=True)
 loc('#newImport').click();loc('#bundleInput').fill(json.dumps(sample));loc('#doImport').click();current('Existing synthetic')
 loc('.verify-log').click();loc('#logFile').set_input_files({'name':'synthetic.log','mimeType':'text/plain','buffer':data});expect(loc('.hash-result')).to_contain_text('Hash matched')
 create();fail('Confirm replacement');loc('#replaceCurrent').check();loc('#newProjectCommit').fill('invalid');fail('Invalid hash');loc('#newProjectCommit').fill(h);passed('confirmation and invalid commit retain original')
 field('depends_on').fill('A');fail('Dependency cycle');field('depends_on').fill('UNDECLARED');fail('Unknown dependency');field('depends_on').fill('');loc('#addTaskRow').click();fillrow(1,'A','Duplicate','Y');fail('Duplicate task ID');field('id',1).fill('B');field('depends_on',1).fill('A\nA');fail('Duplicate value');passed('cycle unknown and duplicate reject')
 page.keyboard.press('Escape');expect(loc('#projectDialog')).not_to_be_visible();expect(loc('.hash-result')).to_contain_text('Hash matched');passed('cancel retains old transient hash')
 create(name='<svg onload="window.testInjected=1">');field('title').fill('<img src=x onerror="window.testInjected=2">');field('owner').fill('X');loc('#replaceCurrent').check();loc('#freezeProject').click();current('<svg onload="window.testInjected=1">');expect(loc('.task-name')).to_contain_text('<img src=x');assert page.evaluate('window.testInjected===undefined');passed('HTML-like text renders as text')
 loc('#appendBtn').click();loc('#receiptInput').fill(json.dumps(r));loc('#previewAppend').click();loc('#applyAppend').click();expect(loc('.verify-log')).to_be_visible();expect(loc('.hash-result')).to_have_text('');passed('replacement clears stale temporary hash even reused IDs')
 loc('#newProjectBtn').click();assert not loc('#replaceCurrent').is_checked();assert loc('.task-form-row').count()==1;passed('reopen resets confirmation and task inputs')
 # create the 500 task maximum with real UI handler invocation, then try one more
 loc('#newProjectName').fill('Large synthetic');loc('#newProjectCommit').fill(h)
 t=time.monotonic()
 page.evaluate("()=>{for(let i=1;i<501;i++)document.getElementById('addTaskRow').click()}")
 assert loc('.task-form-row').count()==500;expect(loc('#addTaskRow')).to_be_disabled()
 page.evaluate("()=>{const rows=[...document.querySelectorAll('.task-form-row')]; rows.forEach((row,i)=>{const v=(k,x)=>row.querySelector('[data-field='+k+']').value=x;v('id','T'+i);v('title','Task '+i);v('owner','Owner');v('required_checks','smoke');if(i)v('depends_on','T'+(i-1));});}")
 loc('#replaceCurrent').check();loc('#freezeProject').click();expect(loc('#statTotal')).to_have_text('500');print('500 tasks actual GUI elapsed',round(time.monotonic()-t,2),'s');passed('maximum 500 tasks with chain and button cap')
 loc('#newProjectBtn').click();loc('#newProjectName').fill('Too large');loc('#newProjectCommit').fill(h)
 page.evaluate("()=>{for(let i=1;i<500;i++)document.getElementById('addTaskRow').click();[...document.querySelectorAll('.task-form-row')].forEach((row,i)=>{const v=(k,x)=>row.querySelector('[data-field='+k+']').value=x;v('id','T'+i);v('title','Task '+i);v('owner','Owner');v('required_checks',Array.from({length:100},(_,j)=>('k'+j).padEnd(100,'x')).join('\\n'));});}")
 loc('#replaceCurrent').check();loc('#freezeProject').click();expect(loc('#projectCreateError')).to_contain_text('2 MiB');current('Large synthetic');passed('aggregate > 2MiB rejected and old project retained')
 loc('#closeProject').click()
 for width,height in [(320,568),(390,844)]:
  page.set_viewport_size({'width':width,'height':height});loc('#newProjectBtn').click()
  loc('#addTaskRow').click();loc('#addTaskRow').click()
  loc('#jumpProjectTasks').click();expect(field('id')).to_be_focused()
  assert loc('#projectDialog .modal-body').evaluate('(e)=>e.scrollTop')>0
  loc('#jumpProjectSettings').click();expect(loc('#newProjectName')).to_be_focused()
  assert loc('#projectDialog .modal-body').evaluate('(e)=>e.scrollTop')==0
  for button in ('#jumpProjectSettings','#jumpProjectTasks','#freezeProject','#closeProject'):
   box=loc(button).bounding_box();assert box and box['y']>=0 and box['y']+box['height']<=height+1,button
  assert page.evaluate('document.documentElement.scrollWidth')<=width+1
  loc('#closeProject').click()
 passed('mobile settings and tasks jump; fixed controls fit')
 assert errors==[],errors;assert requests==[],requests;passed('no external network or JS error')
 c.close();b.close()
 print('RESULT',count,'PASS')
