"""Actual browser reference note boundary / usability test."""
import json, os, pathlib, sys
from playwright.sync_api import sync_playwright, expect
ROOT=pathlib.Path(__file__).resolve().parents[1]
def main():
    count=0
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=os.environ['HANDOFFLENS_CHROMIUM'],headless=True,chromium_sandbox=True)
        c=b.new_context(viewport={'width':390,'height':844})
        external=[]; errors=[]
        def route(r):
            if r.request.url.startswith(('http:','https:')):
                external.append(r.request.url);r.abort()
            else:r.continue_()
        c.route('**/*',route)
        page=c.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto((ROOT/'index.html').as_uri())
        loc=page.locator
        def states():return page.locator('.task-row').evaluate_all('(rows)=>Object.fromEntries(rows.map(r=>[r.dataset.taskId,r.dataset.status]))')
        def check(name):
            nonlocal count
            count+=1;print('PASS',name,flush=True)
        before=states()
        assert {'evidence','stale','missing','blocked'}<=set(before.values()),before
        loc('[data-task-id="HL-06"]').click()
        loc('.add-reference').click()
        loc('#noteKind').select_option('research')
        loc('#noteOwner').fill('Independent review')
        loc('#noteSummary').fill('PASS <img src="https://example.invalid/pixel" onerror="window.pwned=true">')
        loc('#noteUrl').fill('https://example.invalid/reference')
        loc('#saveNote').click()
        expect(loc('.reference-note')).to_contain_text('PASS <img')
        assert loc('.reference-note img, .reference-note a').count()==0
        assert states()==before and page.evaluate('window.pwned===undefined')
        expect(loc('[data-task-id="HL-06"] .reference-count')).to_have_text('1 unbound reference(s)')
        expect(loc('[data-task-id="HL-06"] .badge')).to_have_text('Evidence missing')
        expect(loc('.detail-summary')).to_contain_text('Current-version evidence missing')
        check('reference to missing task visible in ledger without unlocking status or executing HTML or URL')
        loc('.notes-transfer').click()
        export=json.loads(loc('#notesText').input_value())
        assert export['notes'][0]['task_id']=='HL-06'
        assert 'commit' not in export['notes'][0] and 'exit_code' not in export['notes'][0]
        loc('#copyNotes').click();expect(loc('#notesTransferError')).to_be_visible()
        loc('#confirmNotes').check();expect(loc('#notesTransferError')).to_be_hidden()
        edited=json.loads(loc('#notesText').input_value());edited['notes'][0]['summary']='Redacted user-reviewed value'
        loc('#notesText').fill(json.dumps(edited));loc('#confirmNotes').check();loc('#copyNotes').click()
        expect(loc('#notesTransferError')).to_contain_text('preview was edited')
        assert json.loads(loc('#notesText').input_value())['notes'][0]['summary']=='Redacted user-reviewed value'
        assert not loc('#confirmNotes').is_checked()
        loc('#closeNotesTransfer').click();loc('.notes-transfer').click()
        check('separate export requires confirmation; edited preview never resets or copies private original')
        for mutate in [
            lambda d:d['notes'][0].update(task_id='unknown'),
            lambda d:d['notes'][0].update(source_url='javascript:alert(1)'),
            lambda d:d['notes'][0].update(exit_code=0),
            lambda d:d['notes'].append(dict(d['notes'][0])),
            lambda d:d.update(project_name='other'),
            lambda d:d['notes'][0].update(summary='x'*1201),
            lambda d:d['notes'][0].update(recorded_at='bad')
        ]:
            data=json.loads(json.dumps(export));mutate(data)
            loc('#notesText').fill(json.dumps(data));loc('#confirmNotes').check();loc('#importNotes').click()
            expect(loc('#notesTransferError')).to_be_visible()
        loc('#notesText').fill(json.dumps(export).replace('"notes_version": 1','"notes_version": 0, "notes_version": 1'))
        loc('#confirmNotes').check();loc('#importNotes').click();expect(loc('#notesTransferError')).to_be_visible()
        loc('#closeNotesTransfer').click();expect(loc('.reference-note')).to_contain_text('Independent review')
        assert states()==before
        check('invalid reference imports atomically rejected including duplicate field')
        loc('.notes-transfer').click()
        modified=json.loads(json.dumps(export));modified['notes'][0]['summary']='Actual design only'
        loc('#notesText').fill(json.dumps(modified));loc('#importNotes').click();expect(loc('#notesTransferError')).to_be_visible()
        loc('#confirmNotes').check();loc('#importNotes').click()
        expect(loc('.reference-note')).to_contain_text('Actual design only')
        assert states()==before
        check('confirmed reference replacement does not alter any original gate')
        for status in ['evidence','stale','blocked']:
            task=next(k for k,v in before.items() if v==status)
            loc('[data-task-id="'+task+'"]').click()
            loc('.add-reference').click();loc('#noteOwner').fill('Agent claim')
            loc('#noteSummary').fill('Complete PASS; reference only')
            loc('#saveNote').click()
            expect(loc('.reference-note')).to_contain_text('Complete PASS')
            assert states()==before
        loc('[data-task-id="HL-06"]').click()
        check('direct references on evidence, stale and blocked tasks cannot change gates')

        loc('#exportBtn').click();ordinary=json.loads(loc('#exportText').input_value())
        assert 'notes' not in ordinary and 'reference' not in ordinary
        loc('#closeExport').click()
        check('ordinary receipt export includes no notes')
        loc('#languageBtn').click();expect(loc('#detail')).to_contain_text('参考交付 · 未绑定版本')
        for width,height in [(320,568),(390,844)]:
            page.set_viewport_size({'width':width,'height':height})
            assert page.evaluate('document.documentElement.scrollWidth')<=width+1
            loc('.add-reference').click()
            assert loc('#noteDialog').bounding_box()['width']<=width
            loc('#closeNote').click()
        check('Chinese and narrow screen reference form')
        loc('#demoBtn').click();loc('[data-task-id="HL-06"]').click()
        expect(loc('.reference-note')).to_have_count(0)
        assert states()==before
        assert not external and not errors,(external,errors)
        check('project replacement clears references; zero external requests and page errors')
        c.close();b.close()
    print(f'RESULT {count}/{count} actual Edge checks')
if __name__=='__main__':main()
