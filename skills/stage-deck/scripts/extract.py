"""Turn a folder of materials into text the agent can read and cite.

    python extract.py <materials folder> [--out <folder>]

Writes <out>/materials.md: every file as text with locators (L = line, R = spreadsheet row with
columns by letter, Slide, Page), each image with its size, and every file that could not be read
with the reason. Cite these locators in deck.json. Look at the images themselves directly.
Default --out is <materials folder>/.deck.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import materials  # noqa: E402

SKIP = {'.deck', '.git', '__pycache__'}


def col(i):
    s = ''
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def read_folder(folder):
    items = []
    for path in sorted(p for p in Path(folder).rglob('*') if p.is_file() and not SKIP & set(p.relative_to(folder).parts) and not p.name.startswith('.')):
        item = materials.read(path.name, path.read_bytes())
        item['file'] = path.relative_to(folder).as_posix()
        items.append(item)
    return items


def to_markdown(items):
    out = ['# Materials', '', 'Locators: L = line, R = spreadsheet row (columns by letter), Slide, Page.', '']
    for m in items:
        out.append(f'## {m["file"]}')
        if m['status'] != 'read':
            out += [f'NOT READ: {m["reason"]}', '']
            continue
        kind = m['kind']
        if kind == 'text':
            out += [f'L{n}: {line}' for n, line in enumerate(m['lines'], 1) if line.strip()]
        elif kind == 'table':
            for sheet in m['sheets']:
                out.append(f'Sheet: {sheet["name"] or "(csv)"}')
                for r, row in enumerate(sheet['rows'], 1):
                    out.append(f'R{r}: ' + ' | '.join(f'{col(c)}={v}' for c, v in enumerate(row) if str(v).strip()))
        elif kind == 'deck':
            out += [f'Slide {s["n"]}: ' + ' / '.join(s['texts']) for s in m['slides']]
        elif kind == 'pdf':
            out += [f'Page {n}: {text}' for n, text in enumerate(m['pages'], 1) if text]
        elif kind == 'image':
            shape = 'portrait' if m['height'] > m['width'] * 1.05 else ('square' if m['height'] > m['width'] * .95 else 'landscape')
            notes = [m['format'].upper(), shape]
            if m.get('orientation', 1) != 1:
                notes.append('a phone photo stored sideways; the size given is upright, and the build turns it')
            if m.get('animated'):
                notes.append('animated')
            if m['format'] == 'svg':
                notes.append('vector: a logo or diagram, sharp at any size')
            out.append(f'Image, {m["width"]}x{m["height"]} px ({", ".join(notes)}). Look at it.')
        out.append('')
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('folder')
    ap.add_argument('--out')
    args = ap.parse_args()
    folder = Path(args.folder)
    if not folder.is_dir():
        sys.exit(f'Not a folder: {folder}')
    out = Path(args.out) if args.out else folder / '.deck'
    out.mkdir(parents=True, exist_ok=True)
    items = read_folder(folder)
    (out / 'materials.md').write_text(to_markdown(items), encoding='utf-8')
    read = [m for m in items if m['status'] == 'read']
    print(f'Read {len(read)} of {len(items)} files -> {out / "materials.md"}')
    for m in items:
        detail = {'text': lambda: f'{len(m["lines"])} lines', 'table': lambda: f'{sum(len(s["rows"]) for s in m["sheets"])} rows',
                  'deck': lambda: f'{len(m["slides"])} slides', 'pdf': lambda: f'{len(m["pages"])} pages',
                  'image': lambda: f'image {m["width"]}x{m["height"]}'}.get(m.get('kind'), lambda: m.get('reason', ''))()
        print(f'  {"ok " if m["status"] == "read" else "NOT"} {m["file"]}: {detail}')


if __name__ == '__main__':
    main()
