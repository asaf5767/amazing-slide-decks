"""Declarative visuals: <figure class="viz" data-viz="<kind>" data-data='<json>'></figure> in a
slide becomes real SVG/HTML at assemble time, styled by the look's tokens and wired for motion
(draw / count / rise). Invalid data never draws nonsense: it becomes <figure class="viz-error">
and the checks report `viz_error`.

Kinds and data:
  line      {"labels": [...], "series": [{"name", "values": [...]}], "unit"?}
  donut     {"items": [{"label", "value" >= 0}], "unit"?}          (2–6 items)
  ring      {"value": 0–100, "label"}
  timeline  {"items": [{"when", "what"}]}                          (2–6)
  flow      {"steps": ["...", ...]}                                (2–5)
  cycle     {"steps": ["...", ...]}                                (3–6)
  funnel    {"items": [{"label", "value"}]}  values must not grow  (2–5)
  matrix    {"x": [low, high], "y": [low, high], "items": [{"label", "x": 0–1, "y": 0–1, "accent"?}]}
  compare   {"left": {"title", "points": [...]}, "right": {"title", "points": [...], "accent"?}}
  pictogram {"icon", "total": 2–40, "filled", "label"}"""
import html as htmllib
import json
import math
import re

FIGURE = re.compile(r'''<figure\b((?:[^>"']|"[^"]*"|'[^']*')*)>\s*</figure>''', re.I | re.S)
KIND = re.compile(r'''\bdata-viz="([a-z-]+)"''')
DATA = re.compile(r'''data-data=(?:'([^']*)'|"([^"]*)")''', re.S)
STYLE = re.compile(r'style="([^"]*)"')


class VizError(Exception):
    pass


def esc(text):
    return htmllib.escape(str(text), quote=True)


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or math.isnan(value):
        raise VizError(f'{name} must be a number')
    return float(value)


def _list(data, key, low, high):
    items = data.get(key)
    if not isinstance(items, list) or not low <= len(items) <= high:
        raise VizError(f'{key}: {low}–{high} items')
    return items


def _fmt(v):
    return str(int(v)) if float(v).is_integer() else f'{v:.1f}'


def line(d, rtl):
    labels = _list(d, 'labels', 2, 12)
    series = _list(d, 'series', 1, 3)
    unit = esc(d.get('unit', ''))
    values = []
    for s in series:
        vals = s.get('values') if isinstance(s, dict) else None
        if not isinstance(vals, list) or len(vals) != len(labels):
            raise VizError('each series needs one value per label')
        values.append([_num(v, 'value') for v in vals])
    flat = [v for vs in values for v in vs]
    lo, hi = min(0, min(flat)), max(flat)
    span = (hi - lo) or 1
    W, H, L, R, T, B = 1600, 600, 40, 120, 70, 70
    x = lambda k: L + (W - L - R) * k / (len(labels) - 1)
    y = lambda v: T + (H - T - B) * (1 - (v - lo) / span)
    parts = [f'<line x1="{L}" y1="{H - B}" x2="{W - R}" y2="{H - B}" class="axis"/>']
    for k, label in enumerate(labels):
        parts.append(f'<text x="{x(k):.0f}" y="{H - 18}" class="lbl" text-anchor="middle">{esc(label)}</text>')
    # End labels: keep them at least 56 units apart so converging lines never stack their numbers.
    ends = sorted(((y(vals[-1]), n) for n, vals in enumerate(values)))
    label_y, last = {}, None
    for ly, n in ends:
        ly = ly if last is None else max(ly, last + 56)
        label_y[n], last = ly, ly
    for n, vals in enumerate(values):
        cls = 'main' if n == 0 else f'alt alt{n}'
        path = 'M' + ' L'.join(f'{x(k):.1f} {y(v):.1f}' for k, v in enumerate(vals))
        parts.append(f'<path d="{path}" class="ln {cls}" data-anim="draw"/>')
        parts.append(f'<circle cx="{x(len(vals) - 1):.1f}" cy="{y(vals[-1]):.1f}" r="12" class="dot {cls}"/>')
        parts.append(f'<text x="{x(len(vals) - 1) + 26:.0f}" y="{label_y[n] + 14:.0f}" class="val {cls}">{_fmt(vals[-1])}{unit}</text>')
    legend = ''
    if len(series) > 1:
        legend = '<div class="viz-legend">' + ''.join(
            f'<span class="{"main" if n == 0 else f"alt alt{n}"}"><i></i>{esc(s.get("name", ""))}</span>' for n, s in enumerate(series)) + '</div>'
    return (f'<div class="viz-line">{legend}<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid meet" dir="ltr">'
            + ''.join(parts) + '</svg></div>')


def donut(d, rtl):
    items = _list(d, 'items', 2, 6)
    vals = [_num(i.get('value') if isinstance(i, dict) else None, 'value') for i in items]
    if any(v < 0 for v in vals) or sum(vals) <= 0:
        raise VizError('values must be positive')
    total = sum(vals)
    r, c = 200, 2 * math.pi * 200
    offset, segs = 0.0, []
    for n, v in enumerate(vals):
        length = c * v / total
        segs.append(f'<circle class="seg s{n}" cx="260" cy="260" r="{r}" stroke-dasharray="{length:.1f} {c:.1f}" '
                    f'stroke-dashoffset="{-offset:.1f}" data-anim="draw" data-delay="{0.2 + n * 0.15:.2f}"/>')
        offset += length
    top = max(range(len(vals)), key=lambda n: vals[n])
    pct = round(100 * vals[top] / total)
    legend = ''.join(f'<li class="s{n}" data-anim="rise"><i></i><span>{esc(i.get("label", ""))}</span><b>{round(100 * vals[n] / total)}%</b></li>'
                     for n, i in enumerate(items))
    return (f'<div class="viz-donut"><div class="dn-chart"><svg viewBox="0 0 520 520"><g transform="rotate(-90 260 260)">{"".join(segs)}</g></svg>'
            f'<div class="dn-center"><b data-anim="count" data-to="{pct}" data-suffix="%">{pct}%</b><span>{esc(items[top].get("label", ""))}</span></div></div>'
            f'<ul class="dn-legend">{legend}</ul></div>')


def ring(d, rtl):
    v = _num(d.get('value'), 'value')
    if not 0 <= v <= 100:
        raise VizError('value must be 0–100')
    c = 2 * math.pi * 200
    return (f'<div class="viz-ring"><svg viewBox="0 0 520 520"><circle class="track" cx="260" cy="260" r="200"/>'
            f'<g transform="rotate(-90 260 260)"><circle class="fill" cx="260" cy="260" r="200" stroke-dasharray="{c * v / 100:.1f} {c:.1f}" data-anim="draw"/></g></svg>'
            f'<div class="rg-center"><b data-anim="count" data-to="{_fmt(v)}" data-suffix="%">{_fmt(v)}%</b><span>{esc(d.get("label", ""))}</span></div></div>')


def timeline(d, rtl):
    items = _list(d, 'items', 2, 6)
    body = ''.join(f'<div class="tl-item" data-anim="rise" data-delay="{0.3 + n * 0.15:.2f}"><b>{esc(i.get("when", ""))}</b><i></i><p>{esc(i.get("what", ""))}</p></div>'
                   for n, i in enumerate(items) if isinstance(i, dict))
    return f'<div class="viz-timeline" style="--n:{len(items)}"><span class="tl-line" data-anim="wipe"></span>{body}</div>'


def flow(d, rtl):
    steps = _list(d, 'steps', 2, 5)
    arrow = f'<i data-icon="{"arrow-left" if rtl else "arrow-right"}" class="flow-arrow"></i>'
    cells = []
    for n, step in enumerate(steps):
        cells.append(f'<div class="flow-step" data-anim="rise" data-delay="{0.2 + n * 0.18:.2f}"><span class="num">{n + 1:02d}</span><p>{esc(step)}</p></div>')
    return '<div class="viz-flow">' + arrow.join(cells) + '</div>'


def cycle(d, rtl):
    steps = _list(d, 'steps', 3, 6)
    n = len(steps)
    nodes = []
    for k, step in enumerate(steps):
        angle = -math.pi / 2 + (2 * math.pi * k / n) * (-1 if rtl else 1)
        x, y = 50 + 38 * math.cos(angle), 50 + 38 * math.sin(angle)
        nodes.append(f'<div class="cy-step" style="left:{x:.1f}%;top:{y:.1f}%" data-anim="scale" data-delay="{0.3 + k * 0.15:.2f}">'
                     f'<span class="num">{k + 1}</span><p>{esc(step)}</p></div>')
    return (f'<div class="viz-cycle"><svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="38" class="cy-ring" data-anim="draw"/></svg>'
            + ''.join(nodes) + '</div>')


def funnel(d, rtl):
    items = _list(d, 'items', 2, 5)
    vals = [_num(i.get('value') if isinstance(i, dict) else None, 'value') for i in items]
    if any(b > a for a, b in zip(vals, vals[1:])) or vals[0] <= 0 or min(vals) < 0:
        raise VizError('funnel values must not grow')
    rows = ''.join(f'<div class="fn-row" data-anim="scale" data-delay="{0.2 + n * 0.15:.2f}" style="width:{max(46, 100 * v / vals[0]):.0f}%">'
                   f'<span>{esc(i.get("label", ""))}</span><b>{_fmt(v)}</b></div>' for n, (i, v) in enumerate(zip(items, vals)))
    return f'<div class="viz-funnel">{rows}</div>'


def matrix(d, rtl):
    xs, ys = d.get('x'), d.get('y')
    if not (isinstance(xs, list) and len(xs) == 2 and isinstance(ys, list) and len(ys) == 2):
        raise VizError('x and y need [low, high] labels')
    items = _list(d, 'items', 1, 8)
    dots = []
    for n, item in enumerate(items):
        x, y = _num(item.get('x'), 'x'), _num(item.get('y'), 'y')
        if not (0 <= x <= 1 and 0 <= y <= 1):
            raise VizError('x and y must be between 0 and 1')
        left = x if not rtl else 1 - x
        dots.append(f'<div class="mx-dot{" accent" if item.get("accent") else ""}" style="left:{left * 100:.0f}%;top:{(1 - y) * 100:.0f}%" '
                    f'data-anim="scale" data-delay="{0.4 + n * 0.12:.2f}"><i></i><span>{esc(item.get("label", ""))}</span></div>')
    return (f'<div class="viz-matrix"><div class="mx-field"><span class="mx-axis x"></span><span class="mx-axis y"></span>{"".join(dots)}</div>'
            f'<span class="mx-lbl x-lo">{esc(xs[0])}</span><span class="mx-lbl x-hi">{esc(xs[1])}</span>'
            f'<span class="mx-lbl y-lo">{esc(ys[0])}</span><span class="mx-lbl y-hi">{esc(ys[1])}</span></div>')


def compare(d, rtl):
    sides = []
    for n, key in enumerate(('left', 'right')):
        side = d.get(key)
        if not isinstance(side, dict) or not isinstance(side.get('points'), list) or not 1 <= len(side['points']) <= 5:
            raise VizError(f'{key} needs a title and 1–5 points')
        points = ''.join(f'<li>{esc(p)}</li>' for p in side['points'])
        sides.append(f'<div class="cmp-side{" accent" if side.get("accent") else ""}" data-anim="rise" data-delay="{0.2 + n * 0.3:.1f}">'
                     f'<h3>{esc(side.get("title", ""))}</h3><ul>{points}</ul></div>')
    vs = '<span class="cmp-vs" data-anim="scale" data-delay="0.4">vs</span>'
    return f'<div class="viz-compare">{sides[0]}{vs}{sides[1]}</div>'


def pictogram(d, rtl):
    total, filled = d.get('total'), d.get('filled')
    if not (isinstance(total, int) and 2 <= total <= 40 and isinstance(filled, int) and 0 <= filled <= total):
        raise VizError('total 2–40 and 0 ≤ filled ≤ total')
    icon = d.get('icon', 'user')
    if not isinstance(icon, str) or not re.fullmatch(r'[a-z0-9-]+', icon):
        raise VizError('bad icon')
    cells = ''.join(f'<i data-icon="{icon}" class="pg-cell{" on" if k < filled else ""}"></i>' for k in range(total))
    return (f'<div class="viz-pictogram"><div class="pg-grid" style="--per-row:{min(10, total)}" data-anim="fade">{cells}</div>'
            f'<p class="pg-label">{esc(d.get("label", ""))}</p></div>')


KINDS = {'line': line, 'donut': donut, 'ring': ring, 'timeline': timeline, 'flow': flow, 'cycle': cycle,
         'funnel': funnel, 'matrix': matrix, 'compare': compare, 'pictogram': pictogram}


def expand(fragment, rtl):
    def swap(match):
        attrs = match.group(1)
        found = KIND.search(attrs)
        if not found:
            return match.group(0)
        kind = found.group(1)
        style = STYLE.search(attrs)
        style_attr = f' style="{style.group(1)}"' if style else ''
        try:
            raw = DATA.search(attrs)
            if not raw:
                raise VizError('data-data is missing')
            data = json.loads(htmllib.unescape(raw.group(1) if raw.group(1) is not None else raw.group(2)))
            if not isinstance(data, dict):
                raise VizError('data-data must be a JSON object')
            if kind not in KINDS:
                raise VizError(f'unknown visual {kind}')
            body = KINDS[kind](data, rtl)
        except (VizError, ValueError, TypeError, AttributeError) as error:
            return f'<figure class="viz-error" data-error="{esc(kind + ": " + str(error))}"{style_attr}></figure>'
        return f'<figure class="viz viz-{kind}-wrap"{style_attr}>{body}</figure>'
    return FIGURE.sub(swap, fragment)
