#!/usr/bin/env python3
"""Local, terminal-only page editor."""
from pathlib import Path
from urllib.parse import urlparse, urljoin
from urllib.request import urlopen, Request
from copy import deepcopy
import re
import sys
import os
from lxml import html, etree

def address(url):
    u = urlparse(url)
    if u.scheme != 'https' or not u.hostname or u.username or u.password:
        raise ValueError('Use a public HTTPS address without credentials.')
    return url

def fetch(url, rendered=False):
    address(url)
    if rendered:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as engine:
            chrome = os.environ.get('CHROMIUM') or '/usr/bin/chromium'
            browser = engine.chromium.launch(executable_path=chrome, headless=True, chromium_sandbox=True)
            page = browser.new_page(service_workers='block')
            response = page.goto(url, wait_until='domcontentloaded', timeout=30000)
            if not response or not response.ok:
                raise ValueError('Could not load that page.')
            page.wait_for_timeout(2000)
            return page.content(), address(page.url)
    with urlopen(Request(url, headers={'User-Agent':'PageStudio/1.0'}), timeout=20) as res:
        if res.headers.get_content_type() != 'text/html':
            raise ValueError('Expected an HTML page.')
        data = res.read(8000001)
        if len(data)>8000000:
            raise ValueError('Page exceeds 8 MB.')
        return data.decode(res.headers.get_content_charset() or 'utf-8','replace'), address(res.url)

def responsive(value, resolve):
    if 'data:' in value:
        return ''
    candidates = []
    for part in re.split(r',', value):
        bits = part.split()
        if not bits or len(bits)>2 or (len(bits)==2 and not re.fullmatch(r'[0-9.]+[wx]',bits[1])):
            continue
        if bits[0].startswith('data:'):
            continue
        path=resolve(bits[0])
        if path:
            candidates.append(' '.join([path,*bits[1:]]))
    return ', '.join(candidates)

def prepare(data, url):
    doc = html.document_fromstring(data, parser=html.HTMLParser(remove_comments=True))
    base = urljoin(url, doc.xpath('//base/@href')[0] if doc.xpath('//base/@href') else '')
    for el in list(doc.iter()):
        tag = el.tag
        if tag=='source' and el.xpath('ancestor::picture'):
            # libxml may nest the fallback img inside the HTML5 void source.
            for child in reversed(list(el)):
                el.addnext(child)
        if tag in 'script iframe frame frameset base object embed input textarea select template noscript audio video foreignobject animate set'.split() or (tag=='link' and el.get('rel','').lower()!='stylesheet'):
            el.drop_tree()
            continue
        if tag=='meta':
            name=(el.get('name') or '').lower()
            equiv=(el.get('http-equiv') or '').lower()
            if el.get('charset') or name in ('viewport','referrer') or equiv in ('content-security-policy','refresh'):
                el.drop_tree()
                continue
        if tag=='form':
            el.drop_tag()
            continue
        for key in list(el.attrib):
            if key.startswith('on') or key in ('action','formaction','ping','srcdoc','contenteditable','autofocus','target','nonce','download','loading'):
                del el.attrib[key]
        if 'srcset' in el.attrib:
            choices=responsive(el.get('srcset'),lambda v:urljoin(base,v) if urljoin(base,v).startswith('https://') else '')
            if choices:
                el.set('srcset',choices)
            else:
                del el.attrib['srcset']
    # Preserve same-page fragment links. lxml's make_links_absolute()
    # otherwise turns href="#section" into "https://host/page#section",
    # which navigates the sandboxed preview away from its own document.
    fragment_links = [
        (el, key, el.get(key))
        for el in doc.iter()
        for key in ('href', 'src', 'xlink:href')
        if (el.get(key) or '').startswith('#')
    ]
    doc.make_links_absolute(base, resolve_base_href=False)
    for el, key, value in fragment_links:
        if el.getparent() is not None:
            el.set(key, value)
    for el in doc.iter():
        for key in ('href','src','xlink:href'):
            if key in el.attrib and not el.get(key).lower().startswith(('https://','data:image/','#')):
                del el.attrib[key]
    head = doc.find('head')
    if head is None:
        head = etree.Element('head')
        doc.insert(0,head)
    head.insert(0,etree.Element('meta',charset='utf-8'))
    head.insert(1,etree.Element('meta',{'http-equiv':'Content-Security-Policy','content':"default-src 'none'; style-src 'unsafe-inline' https:; img-src https: data:; font-src https: data:; form-action 'none'; base-uri 'none'"}))
    head.insert(2,etree.Element('meta',name='viewport',content='width=device-width, initial-scale=1'))
    head.insert(3,etree.Element('meta',name='referrer',content='no-referrer'))
    return doc

def safe(s):
    return ''.join(c if c.isprintable() else ' ' for c in str(s))

def save(doc, path):
    with path.open('xb') as f:
        f.write(html.tostring(doc,encoding='utf-8',doctype='<!doctype html>'))

def edit(doc):
    undo=[]
    while True:
        print('\n1 Text   2 Images   3 Links   4 Colours   5 Duplicate   6 Delete   7 Undo   8 Export   0 Back')
        op=input('studio > ').strip()
        try:
            if op=='0':
                if not undo or input('Leave without exporting changes? [y/N] ').lower()=='y':
                    return
                continue
            if op=='7':
                if undo:
                    doc=undo.pop()
                continue
            if op=='8':
                name=input('New filename [page.html] ').strip() or 'page.html'
                if not re.fullmatch(r'[\w.-]+\.html',name):
                    raise ValueError('Enter a simple .html filename.')
                save(doc, Path(name))
                print('Saved',safe(Path(name).resolve()))
                undo.clear()
                continue
            if op not in list('123456'):
                continue
            if op=='1':
                items=[(s.getparent(),'tail' if s.is_tail else 'text',str(s)) for s in doc.xpath('//body//text()[normalize-space() and not(ancestor::style)]')]
            elif op in ('2','3'):
                attr='src' if op=='2' else 'href'
                items=[(e,attr,e.get(attr,'')) for e in doc.xpath('//img' if op=='2' else '//a')]
            else:
                items=[(e,'',e.text_content()) for e in doc.xpath('//body//*[not(self::style)]')]
            query=input('Filter [Enter for all] ').casefold()
            found=[i for i in items if query in (i[0].tag+' '+i[2]).casefold()]
            for n,(e,k,v) in enumerate(found,1):
                print(f'{n:4}  {e.tag:10} {safe(v.strip()[:75])}')
            if not found:
                print('No matches.')
                continue
            n=int(input('Number [0 cancels] '))
            if not 1<=n<=len(found):
                continue
            el,key,_=found[n-1]
            before=deepcopy(doc)
            if op=='1':
                setattr(el,key,input('Replacement text > '))
            elif op in ('2','3'):
                el.set(key,address(input('New HTTPS URL > ').strip()))
            elif op=='4':
                prop='background-color' if input('Background? [y/N] ').lower()=='y' else 'color'
                colour=input('Colour (#112233) > ')
                if not re.fullmatch('#[a-fA-F0-9]{6}',colour):
                    raise ValueError('Invalid hex colour.')
                el.set('style',el.get('style','')+';'+prop+':'+colour+' !important')
            elif op=='5':
                clone=deepcopy(el)
                clone.tail=None
                el.addnext(clone)
            else:
                el.drop_tree()
            undo=(undo+[before])[-10:]
            print('Updated local copy.')
        except (ValueError,OSError) as exc:
            print(safe(exc))

def main():
    while True:
        menu()
        choice=input('studio > ').strip()
        try:
            if choice=='0':
                break
            if choice=='3':
                path=Path(input('Local HTML file > ')).expanduser()
                edit(prepare(path.read_text(encoding='utf-8'),'https://example.invalid/'))
            elif choice in ('1','2'):
                url=input('Your public website > ').strip()
                if '://' not in url:
                    url='https://'+url
                print('Loading page…')
                data,final=fetch(url,choice=='2')
                doc=prepare(data,final)
                print('Loaded',safe(final))
                edit(doc)
        except Exception as exc:
            print('Could not open page.',safe(exc))

def menu():
    colour=sys.stdout.isatty() and 'NO_COLOR' not in os.environ
    cyan,reset=('\033[96m','\033[0m') if colour else ('','')
    print(cyan+r"""
   ___  ___  _________   /  STUDIO
  / _ \/ _ |/ ___/ __/  /   v1.0
 / ___/ __ / (_ / _/   /
/_/  /_/ |_\___/___/  /
"""+reset)
    print('  [1] Import URL         [2] Render JavaScript page')
    print('  [3] Open saved HTML    [0] Exit')
    print('\n  Only import public pages you own or have permission to edit.\n')

if __name__=='__main__':
    try:
        main()
    except (KeyboardInterrupt,EOFError):
        print('\nClosed.')
