"""In-place text editing of a slide's *source* fragment.

The editor shows the rendered slide; text elements are matched to the source by position among
the "editable" elements (same rule in deck-runtime/runtime.js edit mode). Anything inside a
visual component, an SVG, a code/terminal mockup or a decorative layer is not editable in place —
components are data and are changed through "ask Claude". Edited HTML is reduced to plain text plus
a few inline tags, so component markup, icons and motion attributes always survive."""
import html as htmllib
import re
from html.parser import HTMLParser

EDIT_CLASSES = {'kicker', 'headline', 'lede', 'body', 'caption', 'quote', 'attribution'}
BLOCKED_CLASSES = {'mock-code', 'mock-terminal'}
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
TAG = re.compile(r'''<(/?)([a-zA-Z][a-zA-Z0-9-]*)((?:[^>"']|"[^"]*"|'[^']*')*?)(/?)>|<!--.*?-->''', re.S)
CLASS = re.compile(r'''\bclass\s*=\s*["']([^"']*)["']''')
INLINE_CLASSES = {'accent', 'mark', 'num'}
MAX_HTML = 2000


class EditError(Exception):
    pass


class Node:
    __slots__ = ('tag', 'attrs', 'start', 'inner_start', 'inner_end', 'parent', 'children')

    def __init__(self, tag, attrs, start, inner_start, parent):
        self.tag, self.attrs, self.start, self.inner_start, self.parent = tag, attrs, start, inner_start, parent
        self.inner_end = None
        self.children = []

    @property
    def classes(self):
        found = CLASS.search(self.attrs or '')
        return set(found.group(1).split()) if found else set()


def parse(fragment):
    root = Node('#root', '', 0, 0, None)
    current = root
    for match in TAG.finditer(fragment):
        if match.group(0).startswith('<!--'):
            continue
        closing, tag, attrs, selfclose = match.group(1), match.group(2).lower(), match.group(3), match.group(4)
        if closing:
            node = current
            while node is not root and node.tag != tag:
                node = node.parent
            if node is root:
                continue
            node.inner_end = match.start()
            current = node.parent
            continue
        node = Node(tag, attrs, match.start(), match.end(), current)
        current.children.append(node)
        if tag not in VOID and not selfclose:
            current = node
        else:
            node.inner_end = match.end()
    return root


def _walk(node):
    for child in node.children:
        yield child
        yield from _walk(child)


def _blocked(node):
    n = node.parent
    while n is not None and n.tag != '#root':
        if n.tag in ('figure', 'svg') or n.classes & BLOCKED_CLASSES or 'data-layer="bg"' in (n.attrs or ''):
            return True
        n = n.parent
    return node.tag in ('figure', 'svg')


def _editable_self(node):
    if node.classes & EDIT_CLASSES:
        return True
    parent = node.parent.classes if node.parent else set()
    return ((node.tag == 'li' and 'list' in parent) or (node.tag in ('h3', 'p') and 'card' in parent) or
            (node.tag == 'span' and 'meta' in parent))


def editable_nodes(fragment):
    found = []
    for node in _walk(parse(fragment)):
        if node.inner_end is None or _blocked(node) or not _editable_self(node):
            continue
        ancestor, nested = node.parent, False
        while ancestor is not None:
            if ancestor in found:
                nested = True
                break
            ancestor = ancestor.parent
        if not nested:
            found.append(node)
    return found


def _text(inner):
    return re.sub(r'\s+', ' ', htmllib.unescape(re.sub(r'<[^>]+>', '', inner))).strip()


def editable_texts(fragment):
    return [(n, _text(fragment[n.inner_start:n.inner_end])) for n in editable_nodes(fragment)]


class _Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.stack, self.skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip += 1
            return
        if tag in ('b', 'strong', 'i', 'em'):
            self.out.append(f'<{tag}>')
            self.stack.append(tag)
        elif tag == 'br':
            self.out.append('<br>')
        elif tag == 'span':
            classes = [c for c in (dict(attrs).get('class') or '').split() if c in INLINE_CLASSES]
            if classes:
                extra = ' data-anim="mark"' if 'mark' in classes and dict(attrs).get('data-anim') == 'mark' else ''
                self.out.append(f'<span class="{" ".join(classes)}"{extra}>')
                self.stack.append('span')
            else:
                self.stack.append(None)  # unwrap (studio word-split spans, stray spans)
        else:
            self.stack.append(None) if tag not in ('img', 'input', 'hr', 'wbr') else None

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.skip = max(0, self.skip - 1)
            return
        if tag in ('br', 'img', 'input', 'hr', 'wbr') or not self.stack:
            return
        kept = self.stack.pop()
        if kept:
            self.out.append(f'</{kept}>')

    def handle_data(self, data):
        if not self.skip:
            self.out.append(htmllib.escape(data, quote=False))


def sanitize(markup):
    if not isinstance(markup, str) or len(markup) > MAX_HTML:
        raise EditError('edit.too-long')
    parser = _Sanitizer()
    parser.feed(markup)
    parser.close()
    out = ''.join(parser.out) + ''.join(f'</{t}>' for t in reversed(parser.stack) if t)
    return re.sub(r'\s+', ' ', out).strip()


def apply_text_edits(fragment, edits):
    nodes = editable_nodes(fragment)
    changes = []
    for edit in edits:
        n = edit.get('n') if isinstance(edit, dict) else None
        if not isinstance(n, int) or not 0 <= n < len(nodes):
            raise EditError('edit.bad-index')
        changes.append((nodes[n], sanitize(edit.get('html', ''))))
    for node, new in sorted(changes, key=lambda c: -c[0].inner_start):
        fragment = fragment[:node.inner_start] + new + fragment[node.inner_end:]
    return fragment
