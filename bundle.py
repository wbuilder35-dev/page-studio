"""Public site navigation and portable static exports."""
import hashlib
import io
import ipaddress
import re
import socket
import zipfile
from urllib.parse import urljoin, urlsplit, urldefrag
from urllib.request import Request, HTTPRedirectHandler, build_opener
from lxml import html
from studio import address, fetch, prepare, responsive

def public(url):
    parts = urlsplit(address(url))
    if parts.port not in (None,443) or any(not ipaddress.ip_address(item[4][0]).is_global
        for item in socket.getaddrinfo(parts.hostname,443,type=socket.SOCK_STREAM)):
        raise ValueError('Only public HTTPS sites on port 443 are supported.')
    return url

def page(url, render, origin=None):
    url=url.strip()
    if '://' not in url:
        url='https://'+url
    if origin and urlsplit(url).netloc!=urlsplit(origin).netloc:
        raise ValueError('Outside project domain')
    data, final=fetch(public(url),render)
    final=urldefrag(final).url
    if origin and urlsplit(final).netloc!=urlsplit(origin).netloc:
        raise ValueError('External redirect')
    doc=prepare(data,final)
    links=[]
    for target in doc.xpath('//a/@href'):
        target=urldefrag(target).url
        parts=urlsplit(target)
        if parts.scheme!='https' or parts.netloc!=urlsplit(final).netloc:
            continue
        if re.search(r'\.(?:jpeg|jpg|gif|png|svg|webp|pdf|zip|mp[34]|mov|docx?|xlsx?|css|js|xml|json)$',parts.path,re.I):
            continue
        if target not in links and target!=final:
            links.append(target)
    return dict(url=final,source=html.tostring(doc,encoding='unicode'),links=links)

class Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req,fp,code,msg,headers,public(newurl))

def download(url):
    req=Request(public(url),headers={'User-Agent':'Mozilla/5.0 PageStudio/2.0'})
    with build_opener(Redirect()).open(req,timeout=12) as res:
        data=res.read(12000001)
        if len(data)>12000000:
            raise ValueError('Asset exceeds 12 MB')
        return data,res.geturl(),res.headers.get_content_type()

CSS=re.compile(r"""(/\*.*?\*/)|(@import\s+)(["'])(.*?)\3|url\(\s*(?:(["'])(.*?)\5|([^)]*?))\s*\)""",re.I|re.S)
TYPES={'text/css':'css','image/jpeg':'jpg','image/png':'png','image/webp':'webp',
       'image/gif':'gif','image/svg+xml':'svg','image/avif':'avif','image/x-icon':'ico',
       'font/woff':'woff','font/woff2':'woff2','font/otf':'otf','font/ttf':'ttf',
       'application/font-woff':'woff','application/vnd.ms-fontobject':'eot'}

class Assets:
    def __init__(self, archive):
        self.archive=archive
        self.cache={}
        self.report=[]
        self.total=0

    def css(self, text, base, nested=False):
        def replace(m):
            if m[1]:
                return m[0]
            raw=m[4] or m[6] or m[7] or ''
            if not raw or raw.startswith(('#','data:')):
                return m[0]
            path=self.get(raw,base,nested)
            return (m[2] or '')+'url("'+path.replace('"','%22')+'")'
        return CSS.sub(replace,text)

    def get(self, raw, base, nested=False):
        if not raw or raw.startswith(('data:','#')):
            return raw
        url,fragment=urldefrag(urljoin(base,raw))
        if url not in self.cache:
            self.cache[url]=None
            try:
                if len(self.cache)>800 or self.total>=150000000:
                    raise ValueError('Project asset limit reached')
                data,final,mime=download(url)
                ext=TYPES.get(mime)
                if not ext and mime=='application/octet-stream':
                    suffix=urlsplit(final).path.rsplit('.',1)[-1].lower()
                    if suffix in TYPES.values():
                        ext=suffix
                if not ext:
                    raise ValueError('Unsupported '+mime)
                self.total+=len(data)
                name=hashlib.sha256(url.encode()).hexdigest()[:24]+'.'+ext
                self.cache[url]=name
                if ext=='css':
                    data=self.css(data.decode('utf-8-sig','replace'),final,True).encode()
                self.archive.writestr('assets/'+name,data)
            except Exception as exc:
                self.cache[url]=None
                self.report.append(f'Asset left online: {url} ({exc})')
        name=self.cache[url]
        path=(('' if nested else 'assets/')+name) if name else url
        return path+('#'+fragment if fragment else '')

def bundle(pages,skipped):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as archive:
        assets=Assets(archive)
        names={}
        for i,p in enumerate(pages):
            p['name']='index.html' if i==0 else f'page-{i+1}.html'
            for url in [p['url'],*p.get('aliases',[])]:
                names[url]=p['name']
        for p in pages:
            base=p['url']
            doc=html.document_fromstring(p['source'])
            for el in doc.xpath('//a[@href] | //area[@href]'):
                target,frag=urldefrag(urljoin(base,el.get('href')))
                if target in names:
                    el.set('href',names[target]+('#'+frag if frag else ''))
                elif target.startswith('https://'):
                    assets.report.append('Online link: '+target)
            for el in doc.xpath('//img[@src]|//link[@href]|//image[@href]|//use[@href]'):
                key='src' if el.tag=='img' else 'href'
                path=assets.get(el.get(key),base)
                el.set(key,path)
                if path.startswith('assets/'):
                    for k in ('crossorigin','integrity','referrerpolicy'):
                        el.attrib.pop(k,None)
            for el in doc.xpath('//*[@srcset]'):
                el.set('srcset',responsive(el.get('srcset'),lambda v:assets.get(v,base)))
            for el in doc.xpath('//style'):
                el.text=assets.css(el.text or '',base)
            for el in doc.xpath('//*[@style]'):
                el.set('style',assets.css(el.get('style'),base))
            for meta in doc.xpath('//meta[@http-equiv="Content-Security-Policy"]'):
                meta.set('content',meta.get('content','').replace('https:',"'self' file: https:"))
            archive.writestr(p['name'],html.tostring(doc,encoding='utf-8',doctype='<!doctype html>'))
        count=sum(bool(v) for v in assets.cache.values())
        failures=len(assets.cache)-count
        lines=[f'{len(pages)} pages, {count} local assets, {failures} asset failures.',
               'Extract the entire ZIP. Open index.html or serve the folder locally.',
               'Review online links and asset rights before publishing.',
               *[p['name']+' = '+p['url'] for p in pages], *skipped, *dict.fromkeys(assets.report)]
        archive.writestr('REPORT.txt','\n'.join(lines))
    return out.getvalue(),count,failures
