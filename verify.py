"""Check a composed demo against the complete AP publisher output."""
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urljoin, urlsplit

AP = 'https://asset-pipeline.a-s-k.studio'
DEMO = 'https://pipeline.a-s-k.studio'
PREFIX = 'assets/pipeline/'
NOTICES = {'notices/asset-pipeline-ASK/LICENSE', 'notices/asset-pipeline-ASK/NOTICE', 'notices/pipeline-artwork.txt'}
FORMAL_TITLE = 'Ceci n’est pas une pipeline'
DESCRIPTOR = 'A prototype identity for asset-pipeline-ASK (AP-ASK).'
VOID = set('area base br col embed hr img input link meta param source track wbr'.split())


class Element:
    def __init__(self, tag, attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def elements(self, tag=None):
        for child in self.children:
            if isinstance(child, Element):
                if tag is None or child.tag == tag:
                    yield child
                yield from child.elements(tag)

    def text(self):
        return ''.join(c if isinstance(c, str) else c.text() for c in self.children)


class Page(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.root = Element('document')
        self.stack = [self.root]
        self.feed(markup)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Element(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Element(tag, attrs))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def one(items, message):
    found = list(items)
    require(len(found) == 1, f'{message}: expected one, found {len(found)}')
    return found[0]


def nav(page):
    return one((e for e in page.root.elements('template')
                if 'surface-nav-source' in e.attrs.get('class', '').split()), 'page navigation source')


def anchor_data(element):
    return [(e.text().strip(), e.attrs['href'], e.attrs.get('target'), e.attrs.get('rel'))
            for e in element.elements('a') if 'href' in e.attrs]


def semantic(element, route, home, demo=False):
    """Preserve nested text and elements, incl. emphasis, hrefs, alt and source-view whitespace."""
    if isinstance(element, str):
        return element if element.strip() else None
    attrs = dict(element.attrs)
    children = element.children
    if demo and home and element.tag in ('p', 'div', 'span') and element.text().strip() == DESCRIPTOR:
        return None
    if home and element.tag == 'h2' and attrs.get('id') == 'ap-ask-title':
        expected = FORMAL_TITLE if demo else 'AP-ASK'
        require(element.text().strip() == expected, f'{route}: display title')
        children = ['AP-ASK']
    if route == 'diagrams/index.html' and element.tag == 'a' and 'route' in attrs.get('class', '').split():
        href = attrs.get('href', '')
        if urljoin(DEMO + '/' + route, href) in (DEMO+'/', DEMO+'/index.html') or href == AP+'/':
            if demo:
                require(href != AP+'/', 'diagram index still navigates to AP instead of the prototype')
            attrs['href'] = 'mirror-home'
    return (element.tag, tuple(sorted(attrs.items())),
            tuple(s for child in children if (s := semantic(child, route, home, demo)) is not None))


def meta(page, attribute, name):
    return one((m.attrs.get('content') for m in page.root.elements('meta')
                if m.attrs.get(attribute) == name), name)


def check_page(rel, before, after, files, index):
    old, new = Page(before), Page(after)
    path = '/' + rel.removesuffix('index.html') if rel.endswith('index.html') else '/' + rel
    canonical = one((e.attrs.get('href') for e in new.root.elements('link')
                     if e.attrs.get('rel') == 'canonical'), 'canonical')
    require(canonical == AP + path, f'{rel}: canonical {canonical}')
    require(meta(new, 'property', 'og:url') == DEMO + path, f'{rel}: og:url')
    share = meta(new, 'property', 'og:image')
    require(share.startswith(DEMO + '/' + PREFIX) and urlsplit(share).path.lstrip('/') in files,
            f'{rel}: share artwork file {share}')
    source_title = one(old.root.elements('title'), 'source document title').text()
    suffix = re.fullmatch(r'(?:AP-ASK|asset-pipeline-ASK)(?: // | — )(.+)', source_title)
    require(suffix is not None, f'{rel}: unrecognized source document title')
    expected_title = f'{FORMAL_TITLE} // {suffix[1]}'
    require(one(new.root.elements('title'), 'document title').text() == expected_title, f'{rel}: formal title')
    require(meta(new, 'property', 'og:site_name') == FORMAL_TITLE, f'{rel}: formal site name')
    require(meta(new, 'property', 'og:title') == expected_title, f'{rel}: Open Graph title')
    require(meta(new, 'name', 'twitter:title') == expected_title, f'{rel}: Twitter title')
    original_ids = {e.attrs['id'] for e in old.root.elements() if 'id' in e.attrs}
    ids = [e.attrs['id'] for e in new.root.elements() if 'id' in e.attrs]
    require(original_ids <= set(ids), f'{rel}: original ids missing {original_ids-set(ids)}')
    require(len(set(ids)) == len(ids), f'{rel}: duplicate id')
    index[rel] = set(ids)
    old_body = one(old.root.elements('body'), 'upstream body')
    new_body = one(new.root.elements('body'), 'prototype body')
    if rel.startswith('diagrams/') and rel != 'diagrams/index.html':
        body_rx = re.compile(r'<body\b[^>]*>[\s\S]*?</body>', re.I)
        require(body_rx.search(before).group() == body_rx.search(after).group(), f'{rel}: native viewer body changed')
    else:
        om = one(old.root.elements('main'), 'upstream main')
        nm = one(new.root.elements('main'), 'prototype main')
        # The outer main can receive a skip-link target. Every original inner element is compared.
        home = rel == 'index.html'
        left = [semantic(child, rel, home) for child in om.children]
        right = [semantic(child, rel, home, demo=True) for child in nm.children]
        require([v for v in left if v is not None] == [v for v in right if v is not None], f'{rel}: main content differs')
        if home:
            require(new_body.text().count(DESCRIPTOR) == 1, f'{rel}: prototype descriptor')
            breadcrumb = one((n for n in new_body.elements('nav') if n.attrs.get('aria-label') == 'Breadcrumb'),
                             'homepage breadcrumb')
            original_crumb = one((n for n in old_body.elements('nav') if n.attrs.get('aria-label') == 'Breadcrumb'),
                                 'upstream homepage breadcrumb')
            require(anchor_data(breadcrumb) == anchor_data(original_crumb), f'{rel}: breadcrumb ancestor links')
            current = one((n for n in breadcrumb.elements() if n.attrs.get('aria-current') == 'page'),
                          'current breadcrumb item')
            require(current.text().strip() == 'pipeline' and current.tag != 'a', f'{rel}: short navigation identity')
        require(anchor_data(nav(old)) == anchor_data(nav(new)), f'{rel}: page navigation destination, label or behavior changed')
        original_external = Counter((u, text, target, link_rel) for text,u,target,link_rel in anchor_data(old_body)
                                    if urlsplit(u).netloc and urlsplit(u).netloc != urlsplit(AP).netloc)
        new_external = Counter((u, text, target, link_rel) for text,u,target,link_rel in anchor_data(new_body))
        require(not (original_external - new_external), f'{rel}: external link text, destination or behavior missing')
    return new


def check_links(rel, page, files, index):
    """Resolve HTML resources and local anchors from the deployed URL, including fragments."""
    for e in page.root.elements():
        urls = []
        if e.tag in ('a', 'link') and 'href' in e.attrs:
            urls.append((e.attrs['href'], e.tag == 'a'))
        if 'src' in e.attrs:
            urls.append((e.attrs['src'], False))
        if e.tag in ('img', 'source'):
            urls.extend((part.strip().split()[0], False) for part in e.attrs.get('srcset', '').split(',') if part.strip())
        for url, anchor in urls:
            absolute = urlsplit(urljoin(DEMO + '/' + rel, url))
            if absolute.netloc != urlsplit(DEMO).netloc or absolute.scheme not in ('https', 'http'):
                continue
            dest = unquote(absolute.path).lstrip('/')
            if not dest or dest.endswith('/'):
                dest += 'index.html'
            if dest not in files and (dest+'/index.html') in files:
                dest += '/index.html'
            require(dest in files, f'{rel}: broken local destination {url}')
            frag = unquote(absolute.fragment)
            if anchor and dest in index and frag:
                require(frag in index[dest], f'{rel}: broken fragment {url}')


def verify(baseline, demo):
    oldfiles = {p.relative_to(baseline).as_posix() for p in baseline.rglob('*') if p.is_file()}
    newfiles = {p.relative_to(demo).as_posix() for p in demo.rglob('*') if p.is_file()}
    require('index.html' in oldfiles and 'read/index.html' in oldfiles, 'missing upstream publisher output')
    require(not (oldfiles-newfiles), f'missing upstream files: {sorted(oldfiles-newfiles)}')
    require(NOTICES <= newfiles, f'missing required notices: {sorted(NOTICES-newfiles)}')
    require(all(p.startswith(PREFIX) or p in NOTICES for p in newfiles-oldfiles),
            'unexpected file outside the presentation asset/notice namespaces')
    pages, index = {}, {}
    for rel in sorted(oldfiles):
        original, composed = baseline/rel, demo/rel
        if rel.endswith('.html'):
            pages[rel] = check_page(rel, original.read_text(), composed.read_text(), newfiles, index)
        else:
            require(original.read_bytes() == composed.read_bytes(), f'{rel}: upstream asset changed')
    viewers = [r for r in pages if r.startswith('diagrams/') and r != 'diagrams/index.html']
    require(len(viewers) == 6, f'expected six AP viewers at this pin; found {len(viewers)}')
    for rel, page in pages.items():
        check_links(rel, page, newfiles, index)
    print(f'parity: {len(oldfiles)} upstream files, {len(pages)} HTML pages, '
          f'{len(oldfiles)-len(pages)} byte-identical resources, {len(viewers)} original viewer bodies, {len(newfiles-oldfiles)} additions')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Usage: python3 verify.py <upstream_site> <composed_site>')
    try:
        verify(Path(sys.argv[1]), Path(sys.argv[2]))
    except ValueError as exc:
        raise SystemExit(str(exc))
