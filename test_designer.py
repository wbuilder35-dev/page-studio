import tempfile,threading,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright
import visual,os

def open_studio(page, url):
    """Open the local editor without waiting for remote preview assets to finish."""
    page.set_default_timeout(15000)
    page.set_default_navigation_timeout(20000)
    page.goto(url, wait_until='domcontentloaded', timeout=20000)
    page.locator('#editMode').wait_for(state='visible')
    page.locator('iframe').wait_for(state='attached')


class Designer(unittest.TestCase):
 @unittest.skipUnless(Path(os.getenv('CHROMIUM','/usr/bin/chromium')).is_file(),'Chromium required')
 def test_edit_mode_locks_site_navigation_until_preview(self):
  fixture={'url':'https://garden.example/','source':'''<!doctype html><html><head><title>Anchor test</title></head>
  <body style="margin:0;font:16px system-ui">
   <header style="height:90px;padding:20px;position:sticky;top:0;background:#ddd">
    <a id="jump" href="#services">Services</a>
    <button id="topButton" type="button">Top action</button>
    <div id="cookieBanner" style="position:fixed;right:16px;bottom:16px;width:360px;padding:20px;background:#fff;border:1px solid #aaa;z-index:9999">
     <p>We use cookies to improve your experience.</p>
     <button id="acceptCookies" type="button">Accept cookies</button>
    </div>
   </header>
   <main style="height:1500px;padding-top:1100px">
    <section id="services" style="height:400px;background:#eee"><h1>Services section</h1></section>
   </main>
  </body></html>'''}
  with tempfile.TemporaryDirectory() as tmp, \
       patch('visual.LIBRARY',Path(tmp)/'styles'), \
       patch('visual.AUTOSAVE',Path(tmp)/'autosave.json'), \
       patch('visual.page',side_effect=fake_page), \
       visual.server() as srv, sync_playwright() as pw:
   threading.Thread(target=srv.serve_forever,daemon=True).start()
   browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'))
   page=browser.new_page(viewport={'width':1440,'height':900})
   page.set_default_timeout(10000)
   open_studio(page,'http://'+srv.host)
   # The fixture is returned by the mocked /page endpoint; import it before
   # querying its links and buttons inside the preview iframe.
   page.fill('#url',fixture['url'])
   page.click('#capture')
   page.wait_for_function("""() => {
    const doc=document.querySelector('iframe')?.contentDocument
    return doc?.querySelector('#jump') && doc?.querySelector('#topButton') &&
           doc?.querySelector('#acceptCookies')
   }""")
   frame=page.frame_locator('iframe')
   frame.locator('#topButton').evaluate("(el)=>el.addEventListener('click',()=>el.dataset.activated='true')")
   frame.locator('#topButton').click()
   self.assertIsNone(frame.locator('#topButton').get_attribute('data-activated'))
   self.assertIn('#topButton',page.locator('#pick').inner_text())
   self.assertTrue(page.locator('#panel').is_visible())
   scroll=frame.locator('body').evaluate('(el)=>el.ownerDocument.defaultView.scrollY')
   self.assertEqual(scroll,0,'Top-page buttons must be selected, not activated')

   page.keyboard.down('Control')
   control_state=page.evaluate("() => window.__pageStudioControlState?.() || null")
   self.assertTrue(control_state and control_state['held'],
                   'The editor must detect held Control before the preview click. State: '+str(control_state))
   frame.locator('#acceptCookies').click()
   page.keyboard.up('Control')
   page.wait_for_timeout(150)
   cookie_state=page.evaluate("""() => {
    const doc=document.querySelector('iframe')?.contentDocument
    return {
     control:window.__pageStudioControlState?.()||null,
     banner:!!doc?.querySelector('#cookieBanner'),
     status:document.querySelector('#status')?.innerText||''
    }
   }""")
   self.assertFalse(cookie_state['banner'],
                    'Ctrl-click should remove the consent overlay from the edit copy. State: '+str(cookie_state))
   self.assertEqual(page.locator('#editMode').get_attribute('aria-pressed'),'true',
                    'Ctrl-click must keep Edit mode active')
   status_text=page.locator('#status').inner_text()
   self.assertIn('Removed #cookieBanner',status_text,
                 'Ctrl-click must remove the containing banner, not only its button. Status: '+status_text)
   self.assertIn('does not submit consent',status_text)
   page.click('#undo')
   page.wait_for_function("""() =>
    !!document.querySelector('iframe')?.contentDocument?.querySelector('#cookieBanner')
   """)
   page.click('#redo')
   page.wait_for_function("""() =>
    !document.querySelector('iframe')?.contentDocument?.querySelector('#cookieBanner')
   """)

   frame.locator('#jump').click()
   page.wait_for_function("""() =>
    document.querySelector('#pick')?.textContent.includes('#jump')
   """)
   scroll=frame.locator('body').evaluate('(el)=>el.ownerDocument.defaultView.scrollY')
   self.assertEqual(scroll,0,'Ordinary clicks must remain locked after Ctrl-click')
   page.click('#editMode')
   self.assertEqual(page.locator('#editMode').get_attribute('aria-pressed'),'false',
                    'Preview mode must be active before testing navigation')
   self.assertIn('Preview mode',page.locator('#status').inner_text())
   self.assertEqual(frame.locator('#jump').get_attribute('href'),'#services',
                    'Imported in-page links must retain their fragment')
   self.assertIsNotNone(frame.locator('#services').element_handle(),
                        'The imported section target must exist before navigation')
   scroll_metrics=frame.locator('html').evaluate("""el=>{
    const doc=el.ownerDocument
    const scroller=doc.scrollingElement||doc.documentElement
    return {
     scrollHeight:scroller.scrollHeight,
     clientHeight:scroller.clientHeight,
     bodyHeight:doc.body?.scrollHeight||0
    }
   }""")
   self.assertGreater(
    scroll_metrics['scrollHeight'],
    scroll_metrics['clientHeight'],
    'The preview fixture must have a scrollable document. Metrics: '+str(scroll_metrics)
   )
   frame.locator('#jump').click()
   page.wait_for_function("""() => {
    const frame=document.querySelector('iframe')
    const doc=frame?.contentDocument
    const scroller=doc?.scrollingElement||doc?.documentElement
    return doc?.location.hash==='#services' &&
           (frame?.contentWindow?.scrollY>0 || scroller?.scrollTop>0)
   }""",timeout=5000)
   preview_state=page.evaluate("""() => {
    const frame=document.querySelector('iframe')
    const doc=frame?.contentDocument
    const link=doc?.querySelector('#jump')
    const target=doc?.querySelector('#services')
    const scroller=doc?.scrollingElement||doc?.documentElement
    return {
     mode:document.querySelector('#editMode')?.getAttribute('aria-pressed'),
     status:document.querySelector('#status')?.innerText,
     href:link?.getAttribute('href'),
     hash:doc?.location.hash,
     scrollY:frame?.contentWindow?.scrollY,
     scrollTop:scroller?.scrollTop,
     scrollHeight:scroller?.scrollHeight,
     clientHeight:scroller?.clientHeight,
     targetTop:target?.getBoundingClientRect().top
    }
   }""")
   self.assertGreater(max(preview_state['scrollY'] or 0,preview_state['scrollTop'] or 0),0,
                      'Preview navigation should scroll to the section. State: '+str(preview_state))
   browser.close()
   srv.shutdown()

 @unittest.skipUnless(Path(os.getenv('CHROMIUM','/usr/bin/chromium')).is_file(),'Chromium required')
 def test_add_page_tab_workflow(self):
  fixture={'url':'https://garden.example/contact',
           'source':'<!doctype html><html><head><title>Contact</title></head><body><h1>Contact page</h1></body></html>'}
  def fake_page(url,render,origin):
   if url.endswith('/fail'):
    raise ValueError('Simulated import failure')
   title='Contact' if url.endswith('/contact') else 'Fresh start'
   heading='Contact page' if title=='Contact' else 'Fresh website'
   return {'url':url,'source':'<!doctype html><html><head><title>'+title+'</title></head><body><h1>'+heading+'</h1></body></html>'}
  with tempfile.TemporaryDirectory() as tmp, \
       patch('visual.LIBRARY',Path(tmp)/'styles'), \
       patch('visual.AUTOSAVE',Path(tmp)/'autosave.json'), \
       patch('visual.page',side_effect=fake_page), \
       visual.server() as srv, sync_playwright() as pw:
   threading.Thread(target=srv.serve_forever,daemon=True).start()
   browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'))
   page=browser.new_page(viewport={'width':1440,'height':900})
   page.set_default_timeout(10000)
   open_studio(page,'http://'+srv.host)
   self.assertTrue(page.locator('#addPageTab').is_visible())
   self.assertEqual(page.locator('#pageTabs [role="tab"]').count(),0)
   page.click('#capture')
   self.assertTrue(page.locator('#addPageDialog').is_visible())
   page.click('#closeAddPage')
   page.click('#addPageTab')
   self.assertTrue(page.locator('#addPageDialog').is_visible())
   page.fill('#blankPageName','About us')
   page.click('#createBlankPage')
   page.wait_for_function("""() =>
    document.querySelector('#pages')?.options.length===1 &&
    document.querySelector('iframe')?.contentDocument?.title==='About us'
   """)
   self.assertEqual(page.locator('#pageTabs [role="tab"]').count(),1)
   page.click('#addPageTab')
   page.fill('#addPageUrl','https://garden.example/contact')
   page.click('#confirmImportPage')
   page.wait_for_function("""() =>
    document.querySelector('#pages')?.options.length===2 &&
    document.querySelector('iframe')?.contentDocument?.title==='Contact'
   """)
   tabs=page.locator('#pageTabs [role="tab"]')
   self.assertEqual(tabs.count(),2)
   self.assertEqual(tabs.nth(0).inner_text(),'Home')
   self.assertEqual(tabs.nth(1).inner_text(),'Contact')
   tabs.nth(0).click()
   page.wait_for_function("""() =>
    document.querySelector('#pageTabs [role="tab"][aria-selected="true"]')?.dataset.pageIndex==='0'
   """)

   # Cancelling Start over must preserve the existing two-page project.
   page.click('#startOver')
   self.assertTrue(page.locator('#startOverDialog').is_visible())
   self.assertIn('replaces all pages',page.locator('#startOverDialog').inner_text())
   page.click('#cancelStartOver')
   self.assertEqual(page.locator('#pageTabs [role="tab"]').count(),2)

   # A failed import must also preserve the current project.
   page.click('#startOver')
   page.fill('#startOverUrl','https://garden.example/fail')
   page.click('#confirmStartOver')
   page.wait_for_function("() => document.querySelector('#status')?.innerText.includes('existing project is still intact')")
   self.assertEqual(page.locator('#pageTabs [role="tab"]').count(),2)
   page.click('#cancelStartOver')

   # Successful replacement leaves one new Home page and no old page tabs.
   page.click('#startOver')
   page.fill('#startOverUrl','https://garden.example/new-home')
   page.click('#confirmStartOver')
   page.wait_for_function("""() =>
    document.querySelector('#pages')?.options.length===1 &&
    document.querySelector('iframe')?.contentDocument?.title==='Fresh start'
   """)
   self.assertEqual(page.locator('#pageTabs [role="tab"]').count(),1)
   self.assertEqual(page.locator('#pageTabs [role="tab"]').first.inner_text(),'Home')
   self.assertEqual(page.locator('#url').input_value(),'https://garden.example/new-home')
   self.assertEqual(page.locator('#siteDomain').input_value(),'')
   self.assertFalse(page.locator('#startOverDialog').is_visible())
   browser.close()
   srv.shutdown()

 @unittest.skipUnless(Path(os.getenv('CHROMIUM','/usr/bin/chromium')).is_file(),'Chromium required')
 def test_editor(self):
  fixture={'url':'https://garden.example/','source':'<body style="background:#f7f4ed;color:#183f38"><h1 style="font-family:Georgia;font-weight:400">Sample</h1><button style="background:#226858;border-radius:22px">Visit</button></body>'}
  with tempfile.TemporaryDirectory() as tmp,patch('visual.LIBRARY',Path(tmp)/'styles'),patch('visual.page',return_value=fixture),visual.server() as srv,sync_playwright() as pw:
   threading.Thread(target=srv.serve_forever,daemon=True).start()
   b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'))
   p=b.new_page(viewport={'width':1440,'height':900})
   p.set_default_timeout(15000)
   p.set_default_navigation_timeout(20000)
   p.on('pageerror',lambda e:print('BROWSER PAGE ERROR:',e))
   def wait_for_state(label,expression,arg=None):
    print('\n[Page Studio test] Waiting for: '+label,flush=True)
    try:
     p.wait_for_function(expression,arg=arg,timeout=15000)
    except Exception as exc:
     state=p.evaluate("""() => {
      const frame=document.querySelector('iframe')
      const doc=frame?.contentDocument
      const heading=doc?.querySelector('h1')
      return {
       pageCount:document.querySelector('#pages')?.options.length,
       frameReady:!!doc?.body,
       heading:heading?.innerText,
       editable:heading?.getAttribute('contenteditable'),
       image:doc?.querySelector('img')?.src
      }
     }""")
     print('\n[Page Studio test] FAILED STEP: '+label+'\n[Page Studio test] Browser state: '+str(state),flush=True)
     raise AssertionError('Timed out waiting for '+label+'. Current browser state: '+str(state)) from exc
   open_studio(p,'http://'+srv.host)
   p.fill('#url','https://garden.example/')
   p.click('#similar')
   p.fill('#brand','Greenfold')
   p.fill('#headline','Gardens made for living.')
   p.fill('#intro','We create private gardens and outdoor spaces across London.')
   p.fill('#services','Design,Planting,Aftercare')
   f=p.frame_locator('iframe')
   p.click('#generate')
   h=f.locator('h1')
   h.wait_for()
   self.assertIn('Georgia',h.evaluate('e=>getComputedStyle(e).fontFamily'))
   first=f.locator('img').get_attribute('src')
   p.click('#libraryBtn')
   p.click('#generate')
   wait_for_state('second page to appear','document.querySelector("#pages").options.length===2')
   wait_for_state('second page preview to load a new image','s=>document.querySelector("iframe").contentDocument.querySelector("img")?.src!==s',first)
   h.click()
   wait_for_state('heading to be selected in the inspector',"""() =>
    document.querySelector('#panel')?.hidden===false &&
    document.querySelector('#editTextInline')?.disabled===false &&
    document.querySelector('#pick')?.textContent.startsWith('h1')
   """)
   self.assertEqual(p.locator('#pick').inner_text().split('·')[0].strip(),'h1')
   p.click('#editTextInline')
   self.assertEqual(p.locator('#copy').input_value(),'Gardens made for living.')
   p.fill('#copy','A garden of your own.')
   p.click('#apply')
   wait_for_state('edited heading text to be applied',"""() => {
    const heading=document.querySelector('iframe')?.contentDocument?.querySelector('h1')
    return heading?.innerText==='A garden of your own.'
   }""")
   self.assertEqual(h.inner_text(),'A garden of your own.')
   p.select_option('#family','Verdana')
   p.click('#apply')
   self.assertIn('Verdana',h.evaluate('e=>getComputedStyle(e).fontFamily'))
   p.click('#mode')
   cards=f.locator('article')
   cards.first.scroll_into_view_if_needed()
   a,c=[cards.nth(i).bounding_box() for i in (0,2)]
   p.mouse.move(a['x']+5,a['y']+6)
   p.mouse.down()
   p.mouse.move(c['x']+5,c['y']+6,steps=12)
   p.mouse.up()
   moved_translate=cards.first.evaluate('e=>getComputedStyle(e).translate')
   self.assertNotEqual(moved_translate,'none','Drag mode did not reposition the selected card')
   p.click('#undo')
   wait_for_state('undo to restore the card position',"""() => {
    const card=document.querySelector('iframe')?.contentDocument?.querySelector('article')
    return card && getComputedStyle(card).translate==='none'
   }""")
   p.click('#redo')
   wait_for_state('redo to restore the moved card position',"""value => {
    const card=document.querySelector('iframe')?.contentDocument?.querySelector('article')
    return card && getComputedStyle(card).translate===value
   }""",moved_translate)
   p.click('#mode')
   h.click()
   if os.getenv('SCREENSHOT'):
    p.screenshot(path=os.environ['SCREENSHOT'])
   with p.expect_download() as dl:p.click('#zip')
   with zipfile.ZipFile(dl.value.path()) as archive:
    self.assertIn(b'A garden of your own.',archive.read('page-2.html'))
    self.assertNotIn(b'contenteditable',archive.read('page-2.html'))
   p.reload()
   p.click('#libraryBtn')
   p.locator('.card').wait_for()
   b.close()
   srv.shutdown()
