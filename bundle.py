"""Public site navigation and portable static exports."""
import hashlib
import io
import json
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

def validate_domain(value):
    """Accept a bare public domain name, optionally entered with https://."""
    value=(value or '').strip().lower()
    if not value:
        return ''
    value=re.sub(r'^https?://','',value).rstrip('/')
    if '/' in value or '?' in value or '#' in value or '@' in value or ':' in value:
        raise ValueError('Enter a domain only, for example example.com (no path or port).')
    if len(value)>253 or '.' not in value:
        raise ValueError('Enter a valid domain name, for example example.com.')
    labels=value.split('.')
    if any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',label) for label in labels):
        raise ValueError('The domain contains an invalid name segment.')
    if len(labels[-1])<2 or not labels[-1].isalpha():
        raise ValueError('Enter a domain with a valid suffix, such as .com or .co.uk.')
    return value

def bundle(pages,skipped,site_domain=None,site_title=''):
    """Build a portable static website. Optional domain adds canonical URLs and a sitemap."""
    pages=[dict(p) for p in pages]
    if not pages:
        raise ValueError('Add at least one page before exporting.')
    domain=validate_domain(site_domain)
    title=(site_title or '').strip()[:120]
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
            if domain:
                head=doc.find('head')
                if head is None:
                    head=html.Element('head')
                    doc.insert(0,head)
                canonical='https://'+domain+('/' if p['name']=='index.html' else '/'+p['name'])
                for old in head.xpath('./link[@rel="canonical"]'):
                    old.drop_tree()
                head.append(html.Element('link',rel='canonical',href=canonical))
            archive.writestr(p['name'],html.tostring(doc,encoding='utf-8',doctype='<!doctype html>'))
        count=sum(bool(v) for v in assets.cache.values())
        failures=len(assets.cache)-count
        lines=[f'{len(pages)} pages, {count} local assets, {failures} asset failures.',
               'Extract the entire ZIP. Open index.html or serve the folder locally.',
               'Review online links and asset rights before publishing.',
               *[p['name']+' = '+p['url'] for p in pages], *skipped, *dict.fromkeys(assets.report)]
        if domain:
            urls=['https://'+domain+('/' if p['name']=='index.html' else '/'+p['name']) for p in pages]
            sitemap='<?xml version="1.0" encoding="UTF-8"?>\n' + '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join('<url><loc>'+u+'</loc></url>' for u in urls) + '</urlset>'
            archive.writestr('sitemap.xml',sitemap)
            archive.writestr('robots.txt','User-agent: *\nAllow: /\nSitemap: https://'+domain+'/sitemap.xml\n')
            archive.writestr('site-config.json',json.dumps({'site_name':title,'domain':domain,'pages':[{'file':p['name'],'source_url':p['url']} for p in pages]},ensure_ascii=False,indent=2))
            lines.extend(['','Domain prepared: https://'+domain,'Canonical URLs, sitemap.xml and robots.txt have been included.'])
            archive.writestr('DEPLOYMENT.txt',
                'DOMAIN / HOSTING CHECKLIST\n\n'
                'Upload the CONTENTS of this folder to your static host, keeping index.html at the publish root.\n'
                'In the hosting provider dashboard, add this custom domain: '+domain+'\n'
                'Then copy the exact DNS records supplied by that provider into your domain registrar. DNS targets differ between hosting providers; do not guess them.\n'
                'After DNS verifies, enable HTTPS in the host dashboard and test https://'+domain+'.\n'
                'This export does not register a domain, buy hosting, edit DNS, or publish the files automatically.\n')
        archive.writestr('REPORT.txt','\n'.join(lines))
    return out.getvalue(),count,failures

def handoff(pages,skipped,site_domain=None,site_title=''):
    """Package runnable website, editable source project and an AI-editor brief."""
    pages=[dict(p) for p in pages]
    if not pages:
        raise ValueError('Add at least one page before exporting.')
    domain=validate_domain(site_domain)
    title=(site_title or 'Untitled website').strip()[:120] or 'Untitled website'
    website,assets,failed=bundle(pages,skipped,domain,title)
    project={'format':'page-studio-project','version':2,'site_title':title,
             'domain':domain,'pages':pages,'skipped':list(skipped or [])}
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as archive:
        with zipfile.ZipFile(io.BytesIO(website)) as built:
            for item in built.infolist():
                archive.writestr('website/'+item.filename,built.read(item.filename))
        archive.writestr('page-studio-project.json',json.dumps(project,ensure_ascii=False,indent=2))
        for i,p in enumerate(pages):
            name='home.html' if i==0 else f'page-{i+1}.html'
            archive.writestr('source-pages/'+name,p['source'])
        pages_text='\n'.join(f'- {("Home" if i==0 else "Page "+str(i+1))}: {p.get("url","")} -> website/{"index.html" if i==0 else "page-"+str(i+1)+".html"}'
                             for i,p in enumerate(pages))
        brief=(
            '# Website project handoff\n\n'
            'Project: '+title+'\n'
            'Domain target: '+(('https://'+domain) if domain else 'Not set')+'\n\n'
            '## Included files\n'
            '- page-studio-project.json is the editable Page Studio project backup.\n'
            '- source-pages/ contains the imported editable HTML source.\n'
            '- website/ is the runnable static build with downloaded assets where available.\n'
            '- website/REPORT.txt lists asset failures and links that remain online.\n\n'
            '## Pages\n'+pages_text+'\n\n'
            '## Instructions for an AI coding assistant\n'
            'Treat these files as the source of truth. Inspect the full project before editing. Preserve every page, internal link, responsive layout, asset and user edit. Make requested changes in website/ and keep source-pages/ and the project backup consistent. Do not invent business facts or contact details. Return the complete updated files and explain how to run the website locally. Keep index.html at the website publish root.\n\n'
            '## Run locally\n'
            'Open website/index.html in a browser, or enter the website/ folder and run: python3 -m http.server 8000. Then visit http://127.0.0.1:8000.\n'
            'A local server is recommended because some browsers restrict local file and font loading.\n'
        )
        archive.writestr('AI-EDITOR-BRIEF.md',brief)
        deployment=(
            '# Domain and deployment\n\n'
            +('Target domain: https://'+domain+'\n\n' if domain else 'No domain has been set. Add one in Page Studio and export again if needed.\n\n')
            +'Upload the CONTENTS of website/ to a static hosting provider. Add the custom domain in the host dashboard, then use the exact DNS records supplied by that provider at your registrar. Enable HTTPS after DNS verification. DNS targets vary by provider; do not guess them.\n\n'
            'This package does not register a domain, buy hosting, change DNS, or publish files automatically.\n'
        )
        archive.writestr('DOMAIN-AND-DEPLOYMENT.md',deployment)
        archive.writestr('EXPORT-INFO.txt',
            f'Page Studio AI handoff\nPages: {len(pages)}\nDownloaded assets: {assets}\nAsset failures: {failed}\nDomain: {domain or "Not set"}\n\nRead AI-EDITOR-BRIEF.md for editing instructions.\n')
    return out.getvalue(),assets,failed
