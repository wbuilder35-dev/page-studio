import tempfile, unittest, os
from unittest.mock import patch
from studio import main, Path

class Flow(unittest.TestCase):
    @patch('studio.fetch')
    def test_session(self,fetch):
        fetch.return_value=('<h1 onclick="bad()">Hello</h1><script>bad()</script><form><input value="hidden"></form><img src="/a.png"><a href="/more">More</a>','https://example.org/')
        with tempfile.TemporaryDirectory() as tmp:
            prev=os.getcwd()
            try:
                os.chdir(tmp)
                with patch('builtins.input',side_effect=['1','example.org','1','','1','New heading','5','','1','7','8','','0','0']):
                    main()
                output=Path('page.html').read_text()
                self.assertEqual(output.count('New heading'),1)
                self.assertIn('https://example.org/a.png',output)
                self.assertIn('https://example.org/more',output)
                self.assertNotRegex(output,'bad|hidden|<form|<script')
                fetch.assert_called_once_with('https://example.org',False)
            finally:
                os.chdir(prev)
