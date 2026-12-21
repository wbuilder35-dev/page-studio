"""Kali launcher for the local visual studio."""
from bundle import page, bundle, handoff
import io
import re
import json
import secrets
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from lxml import html
from studio import address, fetch, prepare, safe

ROOT = Path(__file__).resolve().parent
TOKEN = secrets.token_urlsafe(32)

LIBRARY = Path.home()/'.local'/'share'/'page-studio'/'designs'
AUTOSAVE = Path.home()/'.local'/'share'/'page-studio'/'autosave.json'

def designs(req):
    LIBRARY.mkdir(mode=0o700,parents=True,exist_ok=True)
    action=req.get('action','list')
    if action=='save':
        design=req['design']
        data=json.dumps(design)
        if len(data)>8192 or not isinstance(design,dict):
            raise ValueError('Invalid design')
        key=secrets.token_hex(12)
        (LIBRARY/(key+'.json')).write_text(data,encoding='utf-8')
    elif action=='remove':
        if not re.fullmatch('[a-f0-9]{24}',req['key']):
            raise ValueError('Unknown design')
        (LIBRARY/(req['key']+'.json')).unlink(missing_ok=True)
    items=[]
    for path in sorted(LIBRARY.glob('*.json'),key=lambda f:f.stat().st_mtime,reverse=True):
        items.append(dict(key=path.stem,design=json.loads(path.read_text(encoding='utf-8'))))
    return items

def capture(url, render):
    url = url.strip()
    if '://' not in url:
        url = 'https://' + url
    data, final = fetch(address(url), render)
    return html.tostring(prepare(data, final), encoding='unicode')

def package(source):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('index.html', source)
        archive.writestr('README.txt', 'Open index.html to preview. Review all links and replace remote assets before publishing. This static export has no backend.')
    return out.getvalue()

class Studio(BaseHTTPRequestHandler):
    def reply(self, content, mime='text/plain', status=200, extra=None):
        if isinstance(content, str):
            content = content.encode()
        self.send_response(status)
        for k,v in (extra or {}).items():
            self.send_header(k,str(v))
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.headers.get('Host') != self.server.host:
            return self.reply('Missing',status=404)
        if self.path == '/autosave':
            if self.headers.get('X-Studio') != TOKEN:
                return self.reply('Forbidden',status=403)
            if not AUTOSAVE.exists():
                return self.reply(json.dumps({'exists':False}),'application/json')
            try:
                project=json.loads(AUTOSAVE.read_text(encoding='utf-8'))
                return self.reply(json.dumps({'exists':True,'project':project}),'application/json')
            except Exception as exc:
                return self.reply(safe(exc)[:240],status=500)
        if self.path != '/':
            return self.reply('Missing',status=404)
        page = (ROOT/'editor.html').read_text(encoding='utf-8')
        self.reply(page.replace('__SESSION__',TOKEN),'text/html')

    def do_POST(self):
        if (self.headers.get('Host') != self.server.host or
            self.headers.get('Origin') != 'http://'+self.server.host or
            self.headers.get('X-Studio') != TOKEN):
            return self.reply('Forbidden',status=403)
        try:
            length = int(self.headers.get('Content-Length','0'))
            if not 0 < length <= 32000000:
                raise ValueError('Maximum project size is 32 MB.')
            req = json.loads(self.rfile.read(length))
            if self.path == '/designs':
                return self.reply(json.dumps(designs(req)),'application/json')
            if self.path == '/autosave':
                project=req.get('project')
                if not isinstance(project,dict) or not isinstance(project.get('pages'),list) or not project['pages']:
                    raise ValueError('Autosave needs a project with at least one page.')
                data=json.dumps(project,ensure_ascii=False)
                if len(data.encode('utf-8'))>30000000:
                    raise ValueError('Autosave exceeds the 30 MB local limit.')
                AUTOSAVE.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                AUTOSAVE.parent.chmod(0o700)
                temporary=AUTOSAVE.with_name('autosave-'+secrets.token_hex(8)+'.tmp')
                temporary.write_text(data,encoding='utf-8')
                temporary.chmod(0o600)
                temporary.replace(AUTOSAVE)
                return self.reply(json.dumps({'saved':True}),'application/json')
            if self.path == '/page':
                return self.reply(json.dumps(page(req['url'],req['render'],req.get('origin'))),'application/json')
            if self.path == '/bundle':
                data,count,failed=bundle(req['pages'],req.get('skipped',[]),req.get('domain'),req.get('title',''))
                return self.reply(data,'application/zip',extra={'X-Assets':count,'X-Failed':failed})
            if self.path == '/handoff':
                data,count,failed=handoff(req['pages'],req.get('skipped',[]),req.get('domain'),req.get('title',''))
                return self.reply(data,'application/zip',extra={'X-Assets':count,'X-Failed':failed,'Content-Disposition':'attachment; filename=page-studio-ai-handoff.zip'})
            if self.path == '/capture':
                return self.reply(capture(req['url'],req['render'] is True))
            if self.path == '/zip':
                return self.reply(package(req['source']),'application/zip')
            self.reply('Missing',status=404)
        except Exception as exc:
            self.reply(safe(exc)[:360],status=400)

def server():
    httpd = ThreadingHTTPServer(('127.0.0.1',0),Studio)
    httpd.host = '127.0.0.1:'+str(httpd.server_port)
    return httpd

if __name__ == '__main__':
    with server() as httpd:
        url='http://'+httpd.host+'/'
        print('\n  ◩  PAGE STUDIO    /    LOCAL WORKSPACE\n\n ',url,'\n  Ctrl+C to close after exporting.\n',flush=True)
        webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
