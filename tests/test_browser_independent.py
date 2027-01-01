"""Optional actual browser black-box suite; requires installed Playwright + Chromium.
No automatic browser installation or live network. Use HANDOFFLENS_CHROMIUM to point to installed browser.
"""
import pathlib, json, os, time, hashlib, unittest, sys
try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright=expect=None
ROOT=pathlib.Path(__file__).parents[1]
DEFAULT = ROOT/"index.html" if (ROOT/"index.html").is_file() else ROOT/"ui/index.html"
UI=pathlib.Path(os.environ.get("HANDOFFLENS_UI",DEFAULT)).resolve()
FIX=pathlib.Path(__file__).parent/"fixtures"
FIXTURE=(lambda n:(FIX/(n+".json")).read_text(encoding="utf8"))
class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sync_playwright is None:
            if os.getenv("HANDOFFLENS_REQUIRE_BROWSER") == "1": raise RuntimeError("Required Playwright package not installed; browser untested")
            raise unittest.SkipTest("Optional Playwright package not installed; browser untested")
        cls.p=sync_playwright().start()
        kwargs={"headless":True,"chromium_sandbox":True}
        if os.getenv("HANDOFFLENS_CHROMIUM"):kwargs["executable_path"]=os.environ["HANDOFFLENS_CHROMIUM"]
        try:cls.browser=cls.p.chromium.launch(**kwargs)
        except Exception as error:
            cls.p.stop()
            if os.getenv("HANDOFFLENS_REQUIRE_BROWSER") == "1": raise RuntimeError("Required Chromium unavailable; browser untested") from error
            raise unittest.SkipTest(f"Optional installed Chromium unavailable; browser untested ({type(error).__name__})") from error
    @classmethod
    def tearDownClass(cls):cls.browser.close();cls.p.stop()
    def setUp(self):
        self.context=self.browser.new_context(viewport={"width":1440,"height":900})
        self.external=[];self.errors=[]
        self.context.route("**/*",self.route)
        self.page=self.context.new_page();self.page.on("pageerror",lambda err:self.errors.append(str(err)))
        self.page.goto(UI.as_uri(),wait_until="load")
        expect(self.page.locator("#statTotal")).not_to_have_text("0")
    def route(self,route):
        url=route.request.url
        if url.startswith("http:") or url.startswith("https:"):
            self.external.append(url);route.abort()
        else:route.continue_()
    def tearDown(self):
        try:
            self.assertEqual(self.external,[],"External network requests detected")
            self.assertEqual(self.errors,[],"Unexpected JS exceptions")
        finally:self.context.close()
    def open_import(self):
        self.page.locator("#newImport").click()
        expect(self.page.locator("#bundleInput")).to_be_visible()
    def load(self,text,valid=True):
        self.open_import();self.page.locator("#bundleInput").fill(text)
        self.page.locator("#doImport").click()
        if valid:expect(self.page.locator("#importDialog")).not_to_be_visible()
        else:expect(self.page.locator("#importError")).to_be_visible()
    def row(self,task):
        return self.page.locator(f'.task-row[data-task-id="{task}"]')
    def status(self,task,status):
        expect(self.row(task)).to_have_attribute("data-status",status)
    def test_11_append_export_round_trip(self):
        self.load(FIXTURE("clean"))
        base=json.loads(FIXTURE("clean"));r=dict(base["receipts"][0],id="R-NEW")
        self.page.locator("#appendBtn").click();self.page.locator("#receiptInput").fill(json.dumps(r))
        self.page.locator("#previewAppend").click();expect(self.page.locator("#appendSummary")).to_contain_text("New: 1")
        self.page.locator("#applyAppend").click();self.status("TASK-01","conflict")
        self.page.locator("#exportBtn").click()
        data=self.page.locator("#exportText").input_value();self.assertEqual(len(json.loads(data)["receipts"]),2)
        with self.page.expect_download() as download:
            self.page.locator("#downloadExport").click()
        self.assertEqual(download.value.suggested_filename,"handofflens-bundle.json")
        self.assertEqual(pathlib.Path(download.value.path()).read_text(encoding="utf8"),data)
        self.page.locator("#closeExport").click();self.load(data);self.status("TASK-01","conflict")
    def test_12_append_collision_retains_state(self):
        self.load(FIXTURE("clean"));r=json.loads(FIXTURE("clean"))["receipts"][0];r["agent"]="Other"
        self.page.locator("#appendBtn").click();self.page.locator("#receiptInput").fill(json.dumps(r))
        self.page.locator("#previewAppend").click();expect(self.page.locator("#appendSummary")).to_contain_text("Same ID, different content")
        expect(self.page.locator("#applyAppend")).to_be_disabled()
        self.page.locator("#closeAppend").click();self.status("TASK-01","evidence")
    def fill_new_task(self,index,identifier,title,owner,deps="",checks="unit"):
        row=self.page.locator("#newTaskRows .task-form-row").nth(index)
        for key,value in {"id":identifier,"title":title,"owner":owner,"depends_on":deps,"required_checks":checks}.items():
            row.locator('[data-field="'+key+'"]').fill(value)
    def test_13_new_project_end_to_end(self):
        self.page.locator("#newProjectBtn").click()
        self.page.locator("#newProjectName").fill("Custom QA")
        self.page.locator("#newProjectCommit").fill("a"*40)
        self.page.locator("#newProjectTree").fill("b"*40)
        self.fill_new_task(0,"A","Build","Atlas",checks="unit\nsmoke")
        self.page.locator("#addTaskRow").click()
        self.fill_new_task(1,"B","Review","Birch",deps="A",checks="review")
        self.page.locator("#freezeProject").click()
        expect(self.page.locator("#projectCreateError")).to_contain_text("Confirm replacement")
        self.page.locator("#replaceCurrent").check()
        self.page.locator("#freezeProject").click()
        expect(self.page.locator("#projectDialog")).not_to_be_visible()
        expect(self.page.locator("#sourceTag")).to_have_text("Created locally")
        self.status("A","missing");self.status("B","blocked")
        self.page.locator("#exportBtn").click();data=json.loads(self.page.locator("#exportText").input_value())
        self.assertEqual(data["project"],{"name":"Custom QA","commit":"a"*40,"tree":"b"*40})
        self.assertEqual(data["tasks"][0]["required_checks"],["unit","smoke"])
        self.assertEqual(data["receipts"],[])
    def test_14_new_project_validation_preserves_old(self):
        self.load(FIXTURE("clean"));self.page.locator("#newProjectBtn").click()
        self.page.locator("#newProjectName").fill("Bad project")
        self.page.locator("#newProjectCommit").fill("a"*40)
        self.fill_new_task(0,"A","One","Agent","A")
        self.page.locator("#replaceCurrent").check();self.page.locator("#freezeProject").click()
        expect(self.page.locator("#projectCreateError")).to_contain_text("Dependency cycle")
        self.page.locator("#newTaskRows .task-form-row button").click()
        self.page.locator("#freezeProject").click()
        expect(self.page.locator("#projectCreateError")).to_contain_text("At least one task")
        self.page.locator("#closeProject").click();self.status("TASK-01","evidence")
    def test_15_new_project_mobile_and_delete(self):
        self.page.set_viewport_size({"width":320,"height":568})
        self.page.locator("#newProjectBtn").click()
        self.page.locator("#addTaskRow").click()
        expect(self.page.locator("#newTaskRows .task-form-row")).to_have_count(2)
        self.assertTrue(self.page.locator("#freezeProject").evaluate("(e)=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight}"))
        self.assertTrue(self.page.locator("#closeProject").evaluate("(e)=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight}"))
        self.page.locator("#newTaskRows .task-form-row button").first.click()
        expect(self.page.locator("#newTaskRows .task-form-row")).to_have_count(1)
        self.assertTrue(self.page.locator("#projectDialog").evaluate("(d)=>d.scrollWidth<=d.clientWidth+1"))
        self.page.keyboard.press("Escape")
        expect(self.page.locator("#projectDialog")).not_to_be_visible()
    def test_16_snapshot_freshness_does_not_claim_sync(self):
        expect(self.page.locator("#snapshotText")).to_contain_text("Fictional sample")
        self.load(FIXTURE("clean"));expect(self.page.locator("#snapshotText")).to_contain_text("Base loaded locally")
        expect(self.page.locator("#snapshotText")).to_contain_text("Not synchronized")
        self.page.evaluate("snapshotBaseTick=performance.now()-31*60000;renderSnapshot()")
        expect(self.page.locator("#snapshotNote")).to_have_class("trust snapshot-old")
        expect(self.page.locator("#snapshotText")).to_contain_text("may be old")
        base=json.loads(FIXTURE("clean"));r=dict(base["receipts"][0],id="R-NEW")
        self.page.locator("#appendBtn").click();self.page.locator("#receiptInput").fill(json.dumps(r))
        self.page.locator("#previewAppend").click();self.page.locator("#applyAppend").click()
        expect(self.page.locator("#snapshotText")).to_contain_text("Last receipt added")
        expect(self.page.locator("#snapshotNote")).to_have_class("trust snapshot-old")
        self.page.locator("#exportBtn").click();data=self.page.locator("#exportText").input_value()
        self.assertEqual(set(json.loads(data)),{"schema_version","project","tasks","receipts"})
        self.page.locator("#closeExport").click();self.load(data)
        expect(self.page.locator("#snapshotNote")).not_to_have_class("trust snapshot-old")
        expect(self.page.locator("#snapshotText")).not_to_contain_text("Last receipt added")
        self.page.locator("#languageBtn").click()
        expect(self.page.locator("#snapshotText")).to_contain_text("未与 Notion 或 Git 同步")
    def test_01_sample_first_use(self):
        start=time.monotonic()
        expect(self.page.locator("#sourceTag")).to_contain_text("Sample")
        expect(self.page.locator("#taskList .task-row")).to_have_count(6)
        expect(self.page.locator("#selectedBadge")).to_contain_text("Failed")
        self.assertLess(time.monotonic()-start,30)
    def test_02_actual_mixed_import(self):
        self.load(FIXTURE("mixed"))
        expect(self.page.locator("#projectName")).to_have_text("Synthetic QA")
        expect(self.page.locator("#taskList .task-row")).to_have_count(8)
        expected={"SELF":"self","STALE":"stale","FAIL":"failed","MISSING":"incomplete","BLOCK":"blocked","CLEAN":"evidence","UNREVIEWED":"missing","SELFREVIEW":"review"}
        for t,s in expected.items():self.status(t,s)
        self.row("CLEAN").click()
        expect(self.page.locator("#detail")).to_contain_text("not independently verified")
        expect(self.page.locator("#selectedBadge")).to_have_text("Evidence attached")
    def test_03_fenced_import(self):
        self.load("Notion note\n\n```json\n"+FIXTURE("clean")+"\n```\n")
        self.status("TASK-01","evidence")
    def test_04_invalid_import_keeps_last_valid(self):
        self.load(FIXTURE("mixed"))
        self.load(FIXTURE("cycle"),valid=False)
        self.page.locator("#closeImport").click()
        expect(self.page.locator("#projectName")).to_have_text("Synthetic QA")
        expect(self.page.locator("#taskList .task-row")).to_have_count(8)
    def test_05_xss_becomes_text_and_no_request(self):
        self.load(FIXTURE("xss"))
        expect(self.page.locator("#selectedTitle")).to_contain_text('<svg onload=')
        expect(self.page.locator("#projectName")).to_contain_text("<img")
        self.assertEqual(self.page.locator("#detail img, #detail svg, #selectedTitle svg").count(),0)
        self.assertIsNone(self.page.evaluate("window.__QA_PWNED"))
        self.assertEqual(self.external,[])
    def test_06_log_hash_match_is_not_execution(self):
        self.load(FIXTURE("clean"))
        with self.page.expect_file_chooser() as chooser:
            self.page.locator(".verify-log").click()
        chooser.value.set_files(FIX/"same.log")
        expect(self.page.locator(".hash-result")).to_contain_text("Hash matched")
        expect(self.page.locator(".hash-result")).to_contain_text("not execution proof")
        self.status("TASK-01","evidence")
        with self.page.expect_file_chooser() as chooser:
            self.page.locator(".verify-log").click()
        chooser.value.set_files(FIX/"different.log")
        expect(self.page.locator(".hash-result")).to_contain_text("Hash mismatch")
        self.status("TASK-01","evidence")
    def test_07_filter_and_search(self):
        self.load(FIXTURE("mixed"))
        self.page.locator("#statusFilter").select_option("stale")
        expect(self.page.locator("#taskList .task-row")).to_have_count(1)
        self.status("STALE","stale")
        self.page.locator("#statusFilter").select_option("all")
        self.page.locator("#search").fill("Heidi")
        expect(self.page.locator("#taskList .task-row")).to_have_count(1)
        self.status("SELFREVIEW","review")
    def test_08_file_import(self):
        self.open_import()
        with self.page.expect_file_chooser() as chooser:self.page.locator("#pickBundle").click()
        chooser.value.set_files(FIX/"clean.json")
        expect(self.page.locator("#bundleInput")).to_have_value(FIXTURE("clean"))
        self.page.locator("#doImport").click()
        self.status("TASK-01","evidence")
    def test_09_mobile_no_horizontal_overflow(self):
        self.page.set_viewport_size({"width":390,"height":844})
        self.load(FIXTURE("mixed"))
        self.row("CLEAN").click()
        self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"),391)
        expect(self.page.locator("#selectedBadge")).to_contain_text("Evidence")
        self.page.locator("#newImport").click()
        rect=self.page.locator("#importDialog").bounding_box()
        self.assertGreaterEqual(rect["x"],0)
        self.assertLessEqual(rect["x"]+rect["width"],391)
        self.page.keyboard.press("Escape")
        expect(self.page.locator("#importDialog")).not_to_be_visible()
    def test_10_language_and_prompt(self):
        self.load(FIXTURE("clean"))
        self.page.locator("#languageBtn").click()
        expect(self.page.locator("#selectedBadge")).to_have_text("已附证据")
        self.page.get_by_role("button",name="生成交接提示词").click()
        expect(self.page.locator("#promptText")).to_be_visible()
        self.assertIn("TASK-01",self.page.locator("#promptText").input_value())
        self.assertIn("不能将自报写成独立实测",self.page.locator("#promptText").input_value())
        prompt=self.page.locator("#promptText").input_value()
        self.assertIn("schema_version",prompt)
        self.assertIn("self_reported",prompt)
        self.assertIn("checks",prompt)
        self.assertIn("local_runner",prompt)
        self.page.keyboard.press("Escape");expect(self.page.locator("#promptDialog")).not_to_be_visible()
if __name__=="__main__":
    print("UI candidate SHA-256",hashlib.sha256(UI.read_bytes()).hexdigest(),flush=True)
    unittest.main(verbosity=2)
