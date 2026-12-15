"""Optional Edge test of the real desktop HTML and bridge in a disposable profile."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import discovery
import jobs
import shell_app
from test_discovery import report

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright and Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe').exists(),
                     'Requires Windows Edge and Playwright')
class OnboardingTest(unittest.TestCase):
    def test_first_connection(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(Path, 'home', return_value=root))
        self.enterContext(patch.object(discovery, 'STATE', root/'discovery'))
        self.enterContext(patch.object(jobs, 'ROOT', root/'jobs'))
        src = dict(id='t3', tool='T3', profile='Default', status='detected',
                   path=str(root), capability='inventory')
        (root/'environment-id').write_text('demo')
        self.enterContext(patch('discovery.device', return_value=dict(
            id='a'*32, name='local', system='Windows', fallback=False)))
        self.enterContext(patch('sources.discover', return_value=([src], [])))
        self.enterContext(patch('volumes.discover', return_value=([], [])))
        self.enterContext(patch('connectors.protocol', return_value=False))
        self.enterContext(patch('t3library.bindings', return_value={}))
        read = self.enterContext(patch('t3library.records', return_value=[
            dict(kind='t3', source='T3', title='Old decision', id='t', project='Garden',
                 date='2024-01-01T00:00:00Z', last_activity='2024-01-01T00:00:00Z')]))
        bridge = shell_app.Bridge(None)
        pw = self.enterContext(sync_playwright())
        browser = pw.chromium.launch(channel='msedge', headless=True)
        self.addCleanup(browser.close)
        page = browser.new_page(viewport={'width':990,'height':720})
        page.set_default_timeout(4000)
        page.expose_function('desktopCall', bridge.call)
        page.set_content(shell_app.page())
        page.evaluate("window.pywebview={api:{call:window.desktopCall}};window.dispatchEvent(new Event('pywebviewready'))")
        page.wait_for_function("window.ready && !busy")
        def click(action):
            page.locator('[data-action="'+action+'"]').first.click()
            page.wait_for_function('!busy')
        self.assertFalse(page.locator('nav').is_visible())
        click('try-examples')
        for action in ['quick-options','connector-open','cleanup','ops','quick-open']:
            self.assertFalse(bridge.call(action, {})['ok'])
        click('exit-examples')
        click('pick-apps')
        self.assertFalse(page.locator('[data-quick]').is_checked())
        click('open-apps')
        self.assertIn('Choose', page.locator('#quickError').inner_text())
        read.assert_not_called()
        self.assertFalse((discovery.STATE/'plan.json').exists())
        page.locator('[data-quick]').check()
        click('open-apps')
        self.assertIn('Old decision', page.locator('body').inner_text())
        self.assertFalse((discovery.STATE/'plan.json').exists())
        self.assertFalse(bridge.call('try-examples', {})['ok'])
        click('switch-app')
        page.locator('[data-quick]').check()
        page.locator('#saveQuick').check()
        click('open-apps')
        plan = discovery.STATE/'plan.json'
        saved = discovery.load(plan)
        saved['setup']['preferences']['indexText'] = False
        import json
        plan.write_text(json.dumps(saved))
        before = plan.read_bytes()
        click('switch-app')
        self.assertFalse(page.locator('#saveQuick').count())
        page.locator('[data-quick]').check()
        click('open-apps')
        page.locator('#query').fill('decision')
        page.get_by_text('Old decision',exact=True).first.click()
        page.locator('dialog h2',has_text='Old decision').first.wait_for()
        click('close')
        click('all-chats')
        self.assertTrue(page.locator('nav').is_visible())
        self.assertEqual(plan.read_bytes(), before)
        with patch('sources.discover',return_value=([dict(src,path=str(root/'changed'))],[])):
            with self.assertRaises(PermissionError):
                bridge._service.library.validate(0)
        self.assertEqual(plan.read_bytes(),before)
        self.assertFalse((root/'jobs').exists())

    def test_setup(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(Path, 'home', return_value=root))
        self.enterContext(patch.object(discovery, 'STATE', root/'discovery'))
        self.enterContext(patch.object(jobs, 'ROOT', root/'jobs'))
        fixture = report()
        self.enterContext(patch.object(discovery, 'device', return_value=fixture['device']))
        discovery.save_report(fixture, discovery.STATE)
        bridge = shell_app.Bridge(None)
        pw = self.enterContext(sync_playwright())
        browser = pw.chromium.launch(channel='msedge',headless=True)
        self.addCleanup(browser.close)
        for width in (1360,860):
            page = browser.new_page(viewport={'width':width,'height':790})
            page.set_default_timeout(5000)
            errors = []
            page.on('pageerror', lambda exc: errors.append(str(exc)))
            page.expose_function('desktopCall', bridge.call)
            page.set_content(shell_app.page())
            page.evaluate("window.pywebview={api:{call:window.desktopCall}};window.dispatchEvent(new Event('pywebviewready'))")
            page.wait_for_function("window.ready && !busy")
            def click(action):
                page.locator('[data-action="'+action+'"]').first.click()
            self.assertEqual(page.locator('nav [data-action=nav][title]').count(),5)
            self.assertTrue(page.evaluate("Object.keys(names).every(k=>pageHelp(k).length===3)"))
            click('tools')
            click('page-help')
            page.get_by_text('How to use it',exact=True).wait_for()
            page.get_by_text('What to expect',exact=True).wait_for()
            click('close')
            self.assertTrue(page.is_visible('[data-action=pick-apps]'))
            self.assertFalse(page.locator('.goalCard').count())
            click('try-examples')
            page.wait_for_function('db.tour && !busy')
            self.assertFalse(page.locator('nav [data-v="care"]').count())
            click('tour-search')
            page.get_by_text('Plan the release checklist',exact=True).first.click()
            page.get_by_text('Preview only',exact=True).wait_for()
            self.assertFalse(page.locator('dialog [data-action=read]').count())
            click('close')
            click('exit-examples')
            page.wait_for_function('!db.tour && !busy && !db.rows.length')
            click('tools')
            page.locator('nav [data-v="settings"]').click()
            page.locator('.advanced summary').click()
            page.locator('#content [data-v="discovery"]').click()
            if width!=860:
                page.locator('[data-bucket=device]').check()
            for i in range(1,6):
                page.locator('.setupSteps [data-v="'+str(i)+'"]').click()
                if width==1360 and i in (1,2):
                    page.locator('[data-bucket]').first.check()
                if i==4:
                    page.select_option('[data-pref=interval]', 'daily')
                    page.select_option('[data-pref=hour]', '11')
                    page.select_option('[data-pref=retentionDays]', '30')
                self.assertTrue(page.evaluate("document.body.scrollWidth<=innerWidth && $('content').scrollWidth<=$('content').clientWidth"))
            if width==1360:
                click('setup-save')
            page.get_by_text('Saved on this computer.', exact=False).first.wait_for()
            self.assertFalse(errors)
            self.assertEqual(discovery.load(discovery.STATE/'plan.json')['setup']['preferences']['hour'],11)
            self.assertFalse(jobs.ROOT.exists())
            page.locator('nav [data-v="settings"]').click()
            page.locator('#content [data-v="connectors"]').first.click()
            page.locator('h1',has_text="Connectors").wait_for()
            import json
            from test_chat_export import conversation
            file=root/'conversations.json'
            file.write_text(json.dumps([dict(conversation(),is_archived=False)]))
            with patch.object(bridge._service,'choose',return_value=[file]):
                click('library-export')
                page.locator('h1',has_text="Conversations").wait_for()
                page.get_by_text('Synthetic chat',exact=True).first.click()
                click('read')
                page.locator('#text',has_text='Answer').wait_for()
                self.assertFalse(page.locator('dialog [data-action="launch"]').count())
                click('transfer')
                page.fill('#summary','Decision <b>not markup</b>')
                page.fill('#nextStep','Verify constraints')
                click('transfer-preview')
                page.locator('#draftText',has_text='Verify constraints').wait_for()
                self.assertNotIn('Synthetic chat',page.inner_text('#draftText'))
                self.assertFalse(page.locator('#draftText b').count())
                page.check('#includeLabels')
                self.assertFalse(page.locator('#draftText').count())
                click('transfer-preview')
                page.locator('#draftText',has_text='Synthetic chat').wait_for()
                page.fill('#summary','password=not-real')
                click('transfer-preview')
                page.locator('#noteError',has_text='credentials').wait_for()
                self.assertFalse(page.locator('#draftText').count())
                click('close')
            page.locator('nav [data-v="home"]').click()
            self.assertEqual(page.locator('.goalCard').count(),6)
            for key,target in [('find','sessions'),('group','projects'),('tidy','sessions'),('space','care'),('protect','vault'),('auto','activity')]:
                page.locator('.goalCard[data-v="'+key+'"]').click()
                page.wait_for_function("!busy && page==='"+target+"' && !!$('goalHint')")
                self.assertTrue(page.evaluate("$('content').scrollWidth<=$('content').clientWidth && !modal.open"))
                if key=='find':
                    self.assertTrue(page.evaluate("document.activeElement===q && filter==='History'"))
                if key=='tidy':
                    page.locator('#goalHint [data-action=original-pilot]').click()
                    page.get_by_text('Try archiving without risking your chats',exact=True).wait_for()
                    click('close')
                click('dismiss-goal')
                page.locator('nav [data-v="home"]').click()
            page.locator('nav [data-v="settings"]').click()
            page.locator('#content [data-v="connectors"]').first.click()
            click('library-close')
            page.wait_for_function('db.demo && !busy')
            self.assertFalse(errors)
            source=dict(id='here',tool='T3',profile='Default',path=str(root),status='detected')
            (root/'environment-id').write_text("demo")
            old=dict(kind='t3',source='T3 · Codex',title='Old decision',id='t',project='Garden',
                     date='2024-01-01T00:00:00Z',last_activity='2024-01-01T00:00:00Z')
            with patch('connectors.trusted',return_value=[source]),patch('connectors.protocol',return_value=False), \
                    patch('t3library.bindings',return_value={}),patch('t3library.records',side_effect=lambda folder:[dict(old)]):
                page.evaluate("""async () => {
                  set(await api("connector-open",{ids:["here"],limit:50}));
                  reset("sessions"); draw();
                }""")
                click('sidebars')
                click('sidebar-info')
                click('sidebar-toggle')
                page.wait_for_function("db.sidebar.enabled && active.length===0")
                page.locator('[data-action=filter][data-v=Quiet]').click()
                page.get_by_text('Old decision',exact=True).first.wait_for()
                old['running']=True
                click('refresh')
                page.wait_for_function("active.length===1 && !busy")
                click('sidebars')
                click('sidebar-info')
                click('sidebar-toggle')
                page.wait_for_function("!db.sidebar.enabled && !busy")
                page.locator('nav [data-v="settings"]').click()
                page.locator('#content [data-v="connectors"]').first.click()
                click('library-close')
                page.wait_for_function('db.demo && !busy')
            self.assertFalse(errors)
            src=dict(source,tool='Codex')
            with patch('originals.Review.options',return_value=dict(profiles=[src],receipt=False)), \
                 patch('originals.context',return_value=([src],7)), \
                 patch('originals.protected',return_value=set()), \
                 patch('originals.codex_sidebar.scan',return_value=[dict(id='x',title='<b>demo</b>',activity=1)]), \
                 patch('originals.codex_sidebar.change') as change:
                page.locator('nav [data-v="sessions"]').click()
                click('sidebars')
                click('original-skip')
                click('original-pilot')
                click('original-practice')
                page.get_by_text('Practice passed',exact=True).wait_for()
                with patch('lab19.practice_codex',return_value=dict(status='passed')):
                    click('original-codex-test')
                    page.get_by_text('Both checks passed',exact=True).wait_for()
                    self.assertEqual(page.locator('.practicePass').count(),2)
                    self.assertEqual(page.locator('dialog .notice').count(),0)
                    self.assertTrue(page.evaluate("modal.scrollWidth<=modal.clientWidth"))
                    self.assertIn("You can close",page.inner_text('dialog'))
                    self.assertFalse(page.locator('.pilotExtra ol').is_visible())
                with patch('lab19.cli_resume._executable',side_effect=ValueError):
                    click('original-codex-test')
                    page.get_by_text('No supported Codex installation found.',exact=True).wait_for()
                click('original-report')
                self.assertIn('unavailable',page.input_value('#pilotText'))
                self.assertTrue(page.is_disabled('#pilotCheck0'))
                self.assertIn('Not tested',page.input_value('#pilotText'))
                page.select_option('#pilotApp',label='Codex')
                page.select_option('#pilotCheck0',label='No')
                self.assertIn('Mismatch',page.input_value('#pilotText'))
                page.select_option('#pilotApp',label='Claude Desktop Code')
                self.assertIn('Incomplete',page.input_value('#pilotText'))
                for i in range(5):
                    page.select_option('#pilotCheck'+str(i),label='Yes')
                result=page.input_value('#pilotText')
                self.assertIn('Reported complete',result)
                self.assertNotIn(str(root),result)
                self.assertNotIn('Old decision',result)
                click('original-reset')
                click('original-report')
                self.assertIn('not run',page.input_value('#pilotText'))
                click('close')
                change.assert_not_called()
                click('original-options')
                self.assertFalse(page.is_checked('[data-original-profile]'))
                page.check('[data-original-profile]')
                click('original-preview')
                self.assertFalse(page.is_checked('[data-original-item]'))
                page.check('[data-original-item]')
                click('original-review')
                page.get_by_text('Archive in the original app?',exact=True).wait_for()
                change.assert_not_called()
                click('original-apply')
                page.get_by_text('1 of 1 archived',exact=True).wait_for()
                change.assert_called_once()
            self.assertFalse(errors)
            page.close()
