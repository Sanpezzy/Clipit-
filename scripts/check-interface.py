"""Exercise keyboard, pending, error and recovery states against an isolated workspace."""
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
PORT = os.getenv("CLIPIT_TEST_PORT", "3196")
URL = f"http://127.0.0.1:{PORT}"
TOKEN = "local-interface-test-token-only-12345"


def check(page):
    # Check wiring even for controls hidden behind prerequisites.
    page.add_init_script("""{
        const events = new WeakMap();
        const register = EventTarget.prototype.addEventListener;
        EventTarget.prototype.addEventListener = function(type, ...args) {
            if (!events.has(this)) events.set(this,new Set());
            events.get(this).add(type);
            return register.call(this,type,...args);
        };
        window.hasAction = (el,type) => !!el && (!!el['on'+type] || !!events.get(el)?.has(type));
    }""")
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.set_default_timeout(60000)
    expect.set_options(timeout=30000)
    for status in (404, 200):
        page.route("**/api/auth/status", lambda route: route.fulfill(status=status, content_type="text/html", body="<html></html>"))
        page.goto(URL)
        expect(page.locator("#workspace-notice")).to_contain_text("/api/auth/status")
        expect(page.locator("#retry-workspace")).to_be_visible()
        page.unroute("**/api/auth/status")
    page.click("#retry-workspace")
    field = page.locator("#auth-form input")
    expect(field).to_be_focused()
    assert page.locator("main").evaluate("el=>el.inert")
    field.fill("x"*32)
    field.press("Enter")
    expect(page.locator("#auth-error")).to_contain_text("Invalid")
    page.route("**/api/auth/session", lambda route: route.fulfill(status=204))
    field.fill(TOKEN)
    field.press("Enter")
    expect(page.locator("#auth-error")).to_contain_text("did not persist")
    page.unroute("**/api/auth/session")
    field.fill(TOKEN)
    field.press("Enter")
    expect(page.locator("#health-pill")).to_contain_text("System online")
    expect(page.locator(".page.active h1")).to_be_focused()
    page.keyboard.press("Tab")
    assert page.evaluate("getComputedStyle(document.activeElement).outlineStyle") != "none"

    for status in (404, 200):
        page.route("**/api/publishing", lambda route: route.fulfill(status=status,content_type="text/html",body="<html></html>"))
        page.click("#refresh")
        expect(page.locator("#workspace-message")).to_contain_text("/api/publishing")
        page.unroute("**/api/publishing")
        page.click("#retry-workspace")
        expect(page.locator("#workspace-notice")).to_be_hidden()
    page.route("**/api/summary", lambda route: route.fulfill(status=503, json={"error":"Try later"}))
    page.click("#refresh")
    expect(page.locator("#workspace-message")).to_contain_text("Try later")
    page.unroute("**/api/summary")
    page.click("#retry-workspace")
    expect(page.locator("#workspace-notice")).to_be_hidden()
    expect(page.locator('#page-hq h1')).to_be_visible()
    def sample_lead(route):
        summary=route.fetch().json()
        summary['opportunities']['leads']=[dict(id="example",title="Reels editor",provider="Freelancer",
            url="https://www.freelancer.com/projects/example",brief="Test brief",pay="USD 90",posted=1)]
        route.fulfill(json=summary)
    page.route("**/api/summary",sample_lead)
    page.click("#refresh")
    expect(page.locator('#hq-leads')).to_contain_text("Reels editor")
    page.unroute("**/api/summary")
    def choose(route):
        assert route.request.post_data_json==dict(id="example",choice="dismiss")
        route.fulfill(json={"task_id":None})
    page.route("**/api/hq/leads",choose)
    page.click('[data-choice=dismiss]')
    expect(page.locator('#hq-leads')).to_contain_text("No current matches")
    page.unroute("**/api/hq/leads")
    page.click('#open-clipit')
    page.click("#start-video")
    expect(page.locator("#upload-form")).to_be_focused()
    expect(page.locator("#suggest-moments")).to_be_disabled()
    expect(page.locator("#clips-list")).to_contain_text("No clips")
    page.route("**/api/footage", lambda route: route.abort())
    page.locator("nav [data-page=discover]").press("Enter")
    expect(page.locator("#retry-footage")).to_be_visible()
    expect(page.locator("#original button[type=submit]")).to_be_disabled()
    page.unroute("**/api/footage")
    page.click("#retry-footage")
    expect(page.locator("#original button[type=submit]")).to_be_enabled()
    page.click('#media-library summary')
    page.select_option('#media-provider','Wikipedia')
    page.route("**/api/library/search",lambda route: route.fulfill(json=[dict(kind='trend',title='Moon',source='https://en.wikipedia.org/wiki/Moon')]))
    page.click('#media-search button[type=submit]')
    expect(page.locator('#media-results h3')).to_have_text("Moon")
    page.click('#media-results button')
    expect(page.locator('#media-query')).to_have_value('Moon')
    expect(page.locator('#media-provider')).to_have_value('NASA video')
    page.click('#media-library summary')
    page.click('#research > summary')
    page.set_input_files('#research-file',dict(name='keywords.csv',mimeType='text/csv',buffer=b'Keyword,Volume,Intent\nfloor thirteen,1240,informational\n'))
    page.click('#research-import')
    expect(page.locator('#research-items')).to_contain_text('floor thirteen')
    page.click('#research > summary')
    page.fill('#original textarea','Why do some elevators skip floor thirteen? My mother built this elevator.')
    page.click('#draft-copy')
    expect(page.locator('#draft-result')).to_contain_text('floor thirteen')
    page.select_option('#hook-style','story')
    page.fill('#original textarea','The room was empty.')
    def suggestion(route):
        assert route.request.post_data_json['mode']=='story'
        route.fulfill(json={'script':'I opened an empty room.'})
    page.route('**/api/humanize',suggestion)
    page.click('#ai-hook')
    expect(page.locator('#rewrite-text')).to_have_text('I opened an empty room.')
    page.select_option('#hook-style','auto')
    expect(page.locator('#rewrite-review')).to_be_hidden()
    page.unroute('**/api/humanize')
    draft = "Here's the thing: I ran in order to escape."
    page.fill('#original textarea',draft)
    page.locator('#clean-script').press('Enter')
    expect(page.locator('#rewrite-text')).to_have_text('I ran to escape.')
    page.click('#apply-edit')
    expect(page.locator('#original textarea')).to_have_value('I ran to escape.')
    page.click('#undo-edit')
    expect(page.locator('#original textarea')).to_have_value(draft)
    page.check('#auto-polish')
    expect(page.locator("#run-discovery")).to_be_disabled()
    page.select_option('#original select[name=kind]',label="Story 3D · Script to animation")
    page.click('#story-plan')
    expect(page.locator('#shot-output p')).to_have_count(9)
    expect(page.locator('#shot-output')).to_contain_text('fox + rabbit')
    page.locator('#lift-story').press('Enter')
    page.click('#story-plan')
    expect(page.locator('#shot-output p')).to_have_count(11)
    expect(page.locator('#shot-output')).to_contain_text('Kit + Original')
    page.locator('#auto-design').press('Enter')
    expect(page.locator('#original textarea')).to_have_value(re.compile(r'^\[ai\] Mum'))
    if os.getenv('CLIPIT_TEST_DIRECTOR'):
        page.click('#story-plan')
        expect(page.locator('#shot-output p')).to_have_count(11,timeout=360000)
    page.locator('#world').press('Enter')
    page.click('#story-plan')
    expect(page.locator('#shot-output p')).to_have_count(11)
    expect(page.locator('#shot-output')).to_contain_text('rabbit + ferryman')
    page.locator('#midnight').press('Enter')
    page.click('#story-plan')
    expect(page.locator('#shot-output p')).to_have_count(12)
    expect(page.locator('#shot-output')).to_contain_text('rabbit + ghost')
    page.fill('#original textarea','Too short')
    page.click('#story-preview')
    expect(page.locator('#preview-status')).to_have_text(re.compile('4–12|Whisper'))
    expect(page.locator('#story-preview')).to_be_enabled()
    page.fill('#original textarea','A robot waved. A fox ran. The bear danced. A cat slept.')
    page.click('#story-plan')
    expect(page.locator('#shot-output p')).to_have_count(4)
    expect(page.locator('#shot-output')).to_contain_text('robot')
    page.click("#series-panel > summary")
    page.select_option('#series select[name=mode]',value='Story 3D',force=True)
    source = page.locator("#source-form input[name=name]")
    source.fill("Keyboard review")
    pending = []
    page.route("**/api/sources",lambda route: pending.append(route))
    source.press("Enter")
    button=page.locator("#source-form button")
    expect(button).to_be_disabled()
    expect(button).to_have_text("Saving…")
    assert len(pending)==1
    pending.pop().fulfill(status=400,json={"error":"Check the name"})
    expect(page.locator("#source-form .feedback")).to_have_text("Check the name")
    expect(source).to_have_value("Keyboard review")
    page.unroute("**/api/sources")
    button.click()
    expect(page.locator("#source-form .feedback")).to_contain_text("Source saved")
    expect(page.locator("#source-permission-form button")).to_be_enabled()
    def connected(route):
        data=route.fetch().json()
        data['trypost']=True
        route.fulfill(json=data)
    page.route('**/api/learning',connected)
    page.locator("nav [data-page=distribution]").press("Enter")
    expect(page.locator('#lab-summary')).to_contain_text('Gathering evidence')
    page.get_by_text('Record published video results',exact=True).click()
    page.route('**/api/trypost/metrics',lambda r:r.fulfill(json=dict(platform='TikTok',views=403,likes=None,evidence='https://example.org/one',date='2026-01-02')))
    page.fill('#trypost-import input','9d3c1f2a-6b4e-4c8a-9f1e-2a7b5c8d0e41')
    page.click('#trypost-import button')
    expect(page.locator('#lab-form [name=views]')).to_have_value('403')
    expect(page.locator('#lab-form [name=likes]')).to_have_value('')
    expect(page.locator('#lab-form [name=confirmed]')).not_to_be_checked()
    page.unroute('**/api/learning')
    page.locator('#lab-toggle').press('Enter')
    expect(page.locator('#lab-title')).to_have_text('Learning paused')
    page.locator('#lab-toggle').press('Enter')
    expect(page.locator('#lab-title')).to_have_text('Learning from auto cuts')
    for width in (1440,390):
        page.set_viewport_size({"width":width,"height":850})
        for route in ("command","discover","clips","distribution","profit","hq","operations"):
            page.locator(f"nav [data-page={route}]").press("Enter")
            expect(page.locator(f"#page-{route} h1")).to_be_focused()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (width,route)
            assert not page.evaluate("""[...document.querySelectorAll('.active.page :is(input,textarea,select)')]
                .some(e=>e.offsetWidth && !e.labels.length && !e.hasAttribute('aria-label'))"""), route
    for select, target in [
        ("#start-original","#original"),
        ('[data-stage="rights"]','#permissions-list'),
        ('[data-stage="analysis"]','#clip-source'),
        ('[data-stage="review"]','#clips-list'),
        ('[data-stage="delivery"]','#distribution-request-form'),
        ('[data-panel="#tasks-list"]','#tasks-list'),
        ('[data-panel="#source-form"]','#source-form'),
    ]:
        page.click('.brand')
        page.click('#open-clipit')
        page.click("#page-command "+select)
        expect(page.locator(target)).to_be_focused(timeout=2500)
    page.click('#add-campaign-shortcut')
    expect(page.locator('#campaign-form input[name=name]')).to_be_focused()
    for target in ('#source-form input[name=name]', '#upload-form'):
        page.click('nav [data-page=operations]')
        page.click(f'#page-operations [data-panel="{target}"]')
        expect(page.locator(target)).to_be_focused()
    page.click('nav [data-page=profit]')
    page.click('[data-open-ledger]')
    expect(page.locator('#ledger-form input[name=amount_cents]')).to_be_focused()
    audit=page.evaluate("""() => {
        const buttons=[...document.querySelectorAll('button')];
        const missing=buttons.filter(b=>!hasAction(b,'click') &&
            !(b.type==='submit' && hasAction(b.form,'submit')) &&
            !(b.type==='reset' && b.form));
        return [buttons.length, missing.map(b=>b.id || b.innerText),
            [...document.querySelectorAll('a[href]')].filter(a=>!a.getAttribute('href') ||
            (a.hash && !document.getElementById(a.hash.slice(1)) &&
            !document.getElementById('page-'+a.hash.slice(1)))).map(a=>a.href)];
    }""")
    print("Buttons inspected, missing actions, broken links", audit)
    assert not audit[1] and not audit[2],audit
    for route in ("command","discover","clips","distribution","profit","hq","operations","operations/"):
        assert page.goto(f"{URL}/{route}").status == 200
        expect(page.locator(f"#page-{route.strip('/')} h1")).to_be_visible()
        expect(page.locator("#health-pill")).to_contain_text("System online")
    page.reload()
    expect(page.locator("#page-operations h1")).to_be_visible()
    assert page.request.get(URL+"/missing-page").status == 404
    assert page.request.get(URL+"/api/missing").status == 404
    expect(page.locator('#team-status')).to_have_text('Monitoring workers')
    expect(page.locator('#team-workers')).to_contain_text('Scheduled delivery')
    page.once('dialog',lambda dialog:dialog.accept('review_footage'))
    page.click('#add-task')
    page.click('[data-finish-task]')
    expect(page.locator('#tasks-list')).to_contain_text('completed')
    page.click('nav [data-page=hq]')
    expect(page.locator('#hq-status')).to_have_text('Monitoring workers')
    page.click('[data-job-entry]')
    assert page.input_value('#ledger-job')
    page.fill('#ledger-form [name=amount_cents]','9000')
    page.select_option('#ledger-form [name=verification]','verified')
    page.fill('#ledger-form [name=evidence_url]','https://example.org/test-receipt')
    page.click('#ledger-form button')
    expect(page.locator('#ledger-form .feedback')).to_contain_text('Entry recorded')
    page.click('nav [data-page=hq]')
    expect(page.locator('#hq-history')).to_contain_text('Profit $90.00')
    for route,panel in [('discover','original'),('operations','permissions-list'),('distribution','distribution-request-form'),('profit','ledger-panel')]:
        page.click(f'#page-hq .hq-actions [data-jump={route}]')
        expect(page.locator('#'+panel)).to_be_focused()
        page.click('nav [data-page=hq]')
    page.click('#hq-policy')
    expect(page.locator('#hq-policy')).to_have_text('Auto edit on · Pause')
    page.reload()
    expect(page.locator('#hq-policy')).to_have_text('Auto edit on · Pause')
    page.click('#hq-policy')
    expect(page.locator('#hq-policy')).to_have_text('Enable auto edit')
    page.click('#hq-policy')
    expect(page.locator('#hq-policy')).to_have_text('Auto edit on · Pause')
    page.click('#page-hq [data-jump=clips]')
    expect(page.locator('#upload-form')).to_be_focused()
    if os.getenv("CLIPIT_TEST_MEDIA"):
        exercise_auto_cut(page)
    expect(page.locator('#team-status')).to_have_text('Monitoring workers')
    page.click('nav [data-page=hq]')
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.click('#office-library summary')
    expect(page.locator('#office-count')).to_contain_text('skill files')
    page.fill('#office-search input','nanobot')
    page.click('#office-search button')
    expect(page.locator('#office-results')).to_contain_text('HKUDS')
    page.click('#office-library summary')
    page.select_option('#office-form select','hq_quote')
    page.fill('#office-form textarea','100, 20, 5')
    page.click('#office-form button')
    expect(page.locator('#hq-history')).to_contain_text('Net $75.00',timeout=15000)
    assert not errors,errors


def exercise_auto_cut(page):
    with tempfile.TemporaryDirectory() as directory:
        video=Path(directory)/'check.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=320x240:rate=24',
                        '-i',str(ROOT/'tests/fixtures/jfk.flac'),'-t','6','-c:v','libx264','-c:a','aac',str(video)],check=True)
        page.set_input_files('#video-file',video)
        page.check('#upload-form [name=rights_confirmed]')
        page.select_option('#upload-form [name=rights_basis]','public_domain')
        page.fill('#upload-form [name=rights_scope]','Local automated testing only')
        page.fill('#upload-form [name=evidence_url]','https://github.com/openai/whisper/tree/main/tests')
        page.click('#upload-form button')
        page.click('#review-upload')
        page.once('dialog',lambda d:d.accept())
        with page.expect_response(lambda r:r.url.endswith('/decide') and r.status==200):
            page.click('[data-permission-decision="approved"]')
        page.goto(URL+'/operations')
        expect(page.locator('#tasks-list')).to_contain_text('render clip',timeout=90000)
        expect(page.locator('#team-action')).to_have_text('Review drafts',timeout=90000)
        page.click('#team-action')
        expect(page.locator('[data-approve]')).to_be_enabled()
        preview=page.locator('#clips-list video')
        expect(preview).to_be_visible()
        assert page.request.get(preview.evaluate('v=>v.src')).status==200
        page.click('[data-copy]')
        expect(page.locator('#copy-editor')).to_be_visible()
        page.click('#copy-cancel')
        assert not page.locator('#copy-editor').is_visible()
        print('Upload, approval, automatic queue after reload, draft and copy editor passed')


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        env=dict(os.environ,CLIPIT_DATA_DIR=folder,CLIPIT_PORT=PORT,CLIPIT_HOST="127.0.0.1",
                 CLIPIT_AUTH_TOKEN=TOKEN,CLIPIT_LIVE_POSTS="0",HQ_SCOUT="0")
        server=subprocess.Popen(["./scripts/start.sh"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("Test server failed to start")
                try:
                    with urlopen(URL, timeout=2):
                        break
                except OSError:
                    time.sleep(.1)
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=shutil.which("chromium"))
                check(browser.new_page(reduced_motion="reduce"))
                browser.close()
            print("Interface checks passed")
        finally:
            server.terminate()
            server.wait()
