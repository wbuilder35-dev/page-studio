import io
import json
import re
import unittest
import zipfile
from unittest.mock import patch
from bundle import page,bundle,handoff,validate_domain

SITE='https://example.org/'
HOME='''<link rel="stylesheet" href="/css/main.css"><h1>Home</h1>
<a href="about#team">About</a><a href="https://other.org/">Partner</a>
<img src="hero.png"><style>div{background:url(/hero.png)}</style>'''
ABOUT='<h1 id="team">Team</h1><a href="/">Home</a><img src="/hero.png">'
FILES={'css/main.css':(b'@import "theme.css";div{background:url(../hero.png)}','text/css'),
       'css/theme.css':(b'@font-face{src:url("/type.woff2")}','text/css'),
       'hero.png':(b'PNG','image/png'),'type.woff2':(b'FONT','font/woff2')}

class BundleTest(unittest.TestCase):
    @patch('bundle.public',side_effect=lambda url:url)
    @patch('bundle.fetch',side_effect=[(HOME,SITE),(ABOUT,SITE+'about')])
    @patch('bundle.download')
    def test_offline(self,download,fetch,public):
        def fixture(url):
            data,mime=FILES[url.removeprefix(SITE)]
            return data,url,mime
        download.side_effect=fixture
        home=page(SITE,False)
        self.assertEqual(home['links'],[SITE+'about'])
        about=page(home['links'][0],False,SITE)
        about['source']=about['source'].replace('Team','Edited')
        data,n,fail=bundle([home,about],[])
        self.assertEqual((n,fail,download.call_count),(4,0,4))
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertIsNone(z.testzip())
            first=z.read('index.html').decode()
            second=z.read('page-2.html').decode()
            self.assertIn('page-2.html#team',first)
            self.assertIn('href="index.html"',second)
            self.assertIn('Edited',second)
            self.assertIn('https://other.org/',first)
            for name in z.namelist():
                if name.endswith(('.html','.css')):
                    text=z.read(name).decode()
                    self.assertNotIn(SITE,text)
                    for asset in re.findall(r'[a-f0-9]{24}\.\w+',text):
                        self.assertIn('assets/'+asset,z.namelist())
    @patch('bundle.download',side_effect=ValueError('Unavailable'))
    def test_report(self,download):
        data,n,fail=bundle([dict(url=SITE,source=HOME)],['Skipped page'])
        self.assertEqual((n,fail),(0,2))
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertIn(b'Unavailable',z.read('REPORT.txt'))
            self.assertIn(b'Skipped page',z.read('REPORT.txt'))

    @patch('bundle.public',side_effect=lambda url:url)
    @patch('bundle.fetch',return_value=('<picture><source media="(max-width:600px)" srcset="/mobile.png 1x, /big.png 2x"><img src="/fallback.png"></picture>',SITE))
    @patch('bundle.download',side_effect=lambda url:(b'PNG',url,'image/png'))
    def test_picture(self,download,fetch,public):
        item=page(SITE,False)
        self.assertIn('fallback.png',item['source'])
        data,n,fail=bundle([item],[])
        self.assertEqual((n,fail),(3,0))
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            text=z.read('index.html').decode()
            self.assertIn('1x, assets/',text)
            self.assertIn('<img src="assets/',text)

    def test_domain_ready_export(self):
        data,n,fail=bundle([dict(url=SITE,source='<title>Home</title><h1>Home</h1>')],[],
                           site_domain='www.example.com',site_title='Example Site')
        self.assertEqual((n,fail),(0,0))
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertIn('sitemap.xml',z.namelist())
            self.assertIn('robots.txt',z.namelist())
            self.assertIn('DEPLOYMENT.txt',z.namelist())
            page_html=z.read('index.html').decode()
            self.assertIn('https://www.example.com/',page_html)
            self.assertIn('https://www.example.com/sitemap.xml',z.read('robots.txt').decode())
            self.assertIn('Example Site',z.read('site-config.json').decode())

    def test_invalid_domain_rejected(self):
        with self.assertRaises(ValueError):
            validate_domain('example.com/contact')
        with self.assertRaises(ValueError):
            validate_domain('example.com:8080')

    def test_ai_handoff_contains_source_and_runnable_site(self):
        data,n,fail=handoff([dict(url=SITE,source='<title>Home</title><h1>Home</h1>')],[],
                            site_domain='example.com',site_title='Example')
        self.assertEqual((n,fail),(0,0))
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertIn('website/index.html',z.namelist())
            self.assertIn('source-pages/home.html',z.namelist())
            self.assertIn('page-studio-project.json',z.namelist())
            self.assertIn('AI-EDITOR-BRIEF.md',z.namelist())
            project=json.loads(z.read('page-studio-project.json'))
            self.assertEqual(project['domain'],'example.com')
            self.assertIn('Keep index.html',z.read('AI-EDITOR-BRIEF.md').decode())
