import unittest
import threading
import io
import json
import zipfile
import tempfile
from pathlib import Path
import urllib.request as http
from unittest.mock import patch
import visual

class TestStudio(unittest.TestCase):
    def test_editor_quality_tools_are_available(self):
        source=(visual.ROOT/'editor.html').read_text(encoding='utf-8')
        for marker in ('id=smartReview','function scanPage()','id=altText',
                       'id=reviewResults','id=decorative','id=restoreAuto','max-width:760px','data-review-action'):
            self.assertIn(marker,source)

    def test_autosave_requires_session_and_restores_project(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'autosave.json'
            with patch('visual.AUTOSAVE',path):
                with visual.server() as server:
                    threading.Thread(target=server.serve_forever,daemon=True).start()
                    try:
                        url='http://'+server.host
                        with self.assertRaises(http.HTTPError) as err:
                            http.urlopen(url+'/autosave')
                        self.assertEqual(err.exception.code,403)
                        headers={'Origin':url,'X-Studio':visual.TOKEN,
                                 'Content-Type':'application/json'}
                        project={'format':'page-studio-project','version':2,
                                 'pages':[{'url':'https://example.org/','source':'<h1>Saved</h1>'}]}
                        request=http.Request(url+'/autosave',
                            json.dumps({'project':project}).encode(),headers)
                        result=json.loads(http.urlopen(request).read())
                        self.assertTrue(result['saved'])
                        self.assertEqual(path.stat().st_mode & 0o777,0o600)
                        get=http.Request(url+'/autosave',headers={'X-Studio':visual.TOKEN})
                        restored=json.loads(http.urlopen(get).read())
                        self.assertTrue(restored['exists'])
                        self.assertEqual(restored['project']['pages'][0]['source'],'<h1>Saved</h1>')
                    finally:
                        server.shutdown()

    @patch('visual.fetch',return_value=('<h1>Original</h1><script>bad()</script><img src="/logo.jpg">','https://example.org/'))
    def test_local_session(self, fetch):
        with visual.server() as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                url='http://'+server.host
                self.assertIn(visual.TOKEN,http.urlopen(url).read().decode())
                def post(endpoint, data, token=visual.TOKEN):
                    headers={'Origin':url,'X-Studio':token}
                    return http.urlopen(http.Request(url+endpoint,json.dumps(data).encode(),headers)).read()
                with self.assertRaises(http.HTTPError) as err:
                    post('/capture',{},'wrong')
                self.assertEqual(err.exception.code,403)
                page=post('/capture',{'url':'example.org','render':False}).decode()
                self.assertIn('https://example.org/logo.jpg',page)
                self.assertNotIn('bad()',page)
                edited=page.replace('Original','Sister')
                archive=post('/zip',{'source':edited})
                with zipfile.ZipFile(io.BytesIO(archive)) as z:
                    self.assertEqual(z.read('index.html').decode(),edited)
                project={'pages':[{'url':'https://example.org/','source':'<title>Test</title><h1>Test site</h1>'}],
                         'skipped':[],'domain':'example.org','title':'Test site'}
                handoff=post('/handoff',project)
                with zipfile.ZipFile(io.BytesIO(handoff)) as z:
                    self.assertIn('website/index.html',z.namelist())
                    self.assertIn('page-studio-project.json',z.namelist())
                    self.assertIn('AI-EDITOR-BRIEF.md',z.namelist())
            finally:
                server.shutdown()
