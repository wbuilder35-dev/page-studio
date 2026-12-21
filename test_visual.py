import unittest
import threading
import io
import json
import zipfile
import urllib.request as http
from unittest.mock import patch
import visual

class TestStudio(unittest.TestCase):
    def test_editor_quality_tools_are_available(self):
        source=(visual.ROOT/'editor.html').read_text(encoding='utf-8')
        for marker in ('id=smartReview','function scanPage()','id=altText',
                       'id=reviewResults','max-width:760px','data-review-action'):
            self.assertIn(marker,source)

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
