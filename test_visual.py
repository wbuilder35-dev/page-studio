import unittest
import threading
import io
import json
import zipfile
import urllib.request as http
from unittest.mock import patch
import visual

class TestStudio(unittest.TestCase):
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
            finally:
                server.shutdown()
