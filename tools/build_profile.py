"""Build the reactivepixels org profile images from the RPXL brand kit.

    python tools/build_profile.py <reactivepixels-site>/assets/brand/src

Needs fonttools, skia-pathops and uharfbuzz (the brand kit's own dependencies).
Every letter, bar and stripe is real geometry cut from the brand fonts, so the SVGs
render the same everywhere. Motion is plain CSS inside each SVG and switches off
under prefers-reduced-motion. Without motion every SVG shows its finished state.
"""
import contextlib, importlib.util, io, os, sys, tempfile

import pathops
from fontTools.pens.transformPen import TransformPen

BRAND_SRC = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'profile', 'assets')
os.makedirs(OUT, exist_ok=True)

# Load the brand generator for its geometry helpers. It writes its own kit as a side
# effect, so point that at a throwaway folder.
_argv, sys.argv = sys.argv, ['build_brand.py', tempfile.mkdtemp()]
_spec = importlib.util.spec_from_file_location('build_brand', os.path.join(BRAND_SRC, 'build_brand.py'))
bb = importlib.util.module_from_spec(_spec)
with contextlib.redirect_stdout(io.StringIO()):
    _spec.loader.exec_module(bb)
sys.argv = _argv

fmt, to_d, rect, transformed, union = bb.fmt, bb.to_d, bb.rect, bb.transformed, bb.union
BURNT, ORANGE, MUSTARD = bb.BURNT, bb.ORANGE, bb.MUSTARD

THEMES = {
    'light': dict(ground='#F3E9D6', text='#3B1D0E', head='#5B2A0E', action='#B5410B',
                  muted='#7A5A45', rule='#3B1D0E', rule_o=.16, cursor=BURNT, neutral='#5B2A0E'),
    'dark':  dict(ground='#13121A', text='#EDE6D8', head='#F3E9D6', action='#FF8A00',
                  muted='#A49C8E', rule='#F3E9D6', rule_o=.18, cursor=MUSTARD, neutral='#F3E9D6'),
}

STYLE = (
    '.w{transform-box:fill-box;transform-origin:0 50%;animation:w .6s cubic-bezier(.2,.8,.2,1) both}'
    '.f{animation:f .5s ease-out both}'
    '.t{animation:t 0s steps(1) both}'
    '@keyframes w{from{transform:scaleX(0)}}'
    '@keyframes f{from{opacity:0;transform:translateX(-10px)}}'
    '@keyframes t{from{opacity:0}}'
    '@keyframes b{50%{opacity:0}}'
    '@media (prefers-reduced-motion:reduce){*{animation:none!important}}'
)


# ---------------------------------------------------------------- geometry helpers
def bar_rows(text, colours):
    """Barred Goldman, one path per bar (top to bottom), in 56-high cap space."""
    p, w = bb.text_path(text)
    rows = []
    for i, c in enumerate(colours):
        cut = pathops.op(p, rect(-5, i * (bb.BH + bb.BGAP), w + 10, bb.BH), pathops.PathOp.INTERSECTION)
        rows.append((cut, c))
    return rows, w


def mono_pitch(cap, track):
    return 600 * cap / bb.PLEX.cap + track


def mono_chars(text, cap, track):
    """IBM Plex Mono, one path per visible character. Cap top at y=0."""
    k = cap / bb.PLEX.cap
    pitch = mono_pitch(cap, track)
    cmap = bb.PLEX.tt.getBestCmap()
    out = []
    for i, ch in enumerate(text):
        if ch == ' ':
            continue
        g = pathops.Path()
        bb.PLEX.gs[cmap[ord(ch)]].draw(TransformPen(g.getPen(), (k, 0, 0, -k, i * pitch, cap)))
        out.append((i, g))
    return out, len(text) * pitch - track


def mono(text, cap, track):
    chars, w = mono_chars(text, cap, track)
    return union([g for _, g in chars]), w


def path(p, fill, cls='', delay=None, opacity=None):
    a = f' class="{cls}"' if cls else ''
    a += f' style="animation-delay:{delay:.2f}s"' if delay is not None else ''
    a += f' fill-opacity="{opacity}"' if opacity is not None else ''
    return f'<path fill="{fill}"{a} d="{to_d(p)}"/>'


def at(p, x, y, s=1):
    return transformed(p, s, s, x, y)


def ribbon(x, y, w, h, neutral, delay=None):
    """The ribbon as a rule: four stripes, hairline gaps."""
    out = ''
    for i, (a, b, c) in enumerate(((0, .22, neutral), (.25, .47, BURNT), (.50, .72, ORANGE), (.75, 1, MUSTARD))):
        anim = '' if delay is None else f' class="w" style="animation-delay:{delay + i * .07:.2f}s"'
        out += f'<rect{anim} x="{fmt(x)}" y="{fmt(y + a * h)}" width="{fmt(w)}" height="{fmt((b - a) * h)}" fill="{c}"/>'
    return out


def text_right(text, cap, track, right, y, fill, cls='', delay=None):
    p, w = mono(text, cap, track)
    return path(at(p, right - w, y), fill, cls, delay)


def write(name, w, h, body, title):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {fmt(w)} {fmt(h)}" '
           f'width="{fmt(w)}" height="{fmt(h)}" role="img" aria-label="{title}">'
           f'<title>{title}</title><style>{STYLE}</style>{body}</svg>\n')
    with open(os.path.join(OUT, name), 'w') as f:
        f.write(svg)
    print(f'{name:36s} {len(svg) / 1024:6.1f} KB')


def lockup(t, x, y, k, d0=0.0):
    """Primary stacked lockup, same proportions as the brand kit, built bar by bar."""
    th = THEMES[t]
    mc, bars, n = bb.theme(t)
    M, ratio, lead = bb.M, .68, 17
    s = ratio * M / (112 + lead)
    tx = bb.mark_w(M) + M * .24
    y0 = (M - (112 + lead) * s) / 2
    out = ''
    for i, (p, c) in enumerate(bb.mark_at(0, 0, M, mc)):
        out += path(at(p, x, y, k), c, 'f', d0 + i * .09)
    for line, (word, dy) in enumerate((('REACTIVE', y0), ('PIXELS', y0 + (56 + lead) * s))):
        rows, _ = bar_rows(word, bars)
        for i, (p, c) in enumerate(rows):
            out += path(at(at(p, tx, dy, s), x, y, k), c, 'w', d0 + .3 + line * .14 + i * .06)
    return out


# ---------------------------------------------------------------- header
def header(t):
    th = THEMES[t]
    W, H, X = 1200, 440, 72
    K = 1.5
    body = f'<rect width="{W}" height="{H}" rx="20" fill="{th["ground"]}"/>'
    body += lockup(t, X, 70, K)

    # spec column
    rows = (('RANGE', 'RPXL-001 TO 003'), ('KITS', 'B-SIDE, PIGEON'), ('BASE', 'AUSTRALIA'))
    cx0, cx1, cy, rh = 868, W - X, 84, 50
    for i, (label, value) in enumerate(rows):
        d = 1.0 + i * .12
        y = cy + i * rh
        lab, _ = mono(label, 11, 1.8)
        body += path(at(lab, cx0, y), th['muted'], 'f', d)
        body += text_right(value, 11, 1.8, cx1, y, th['head'], 'f', d)
        body += (f'<rect class="w" style="animation-delay:{d:.2f}s" x="{cx0}" y="{y + 25}" '
                 f'width="{cx1 - cx0}" height="1" fill="{th["rule"]}" fill-opacity="{th["rule_o"]}"/>')

    # tagline, typed
    tag, cap, track, ty, t0, dt = 'SMALL, EXACT SOFTWARE. MOSTLY FOR THE MAC.', 17, 2.4, 300, 1.25, .035
    pitch = mono_pitch(cap, track)
    chars, tw = mono_chars(tag, cap, track)
    for i, g in chars:
        body += path(at(g, X, ty), th['text'], 't', t0 + i * dt)
    n = len(tag)
    cur_x = X + n * pitch + 2
    # The cursor rests at the end of the line and steps there from the start, one character
    # per step. Literal values: var() inside steps() is not reliable in every engine.
    body += (f'<style>.cur{{animation:c {n * dt:.2f}s steps({n}) {t0:.2f}s both}}'
             f'@keyframes c{{from{{transform:translateX({-n * pitch:.1f}px)}}}}'
             f'.blink{{animation:b 1.06s steps(1) {t0 + n * dt:.2f}s infinite}}</style>'
             f'<g class="cur"><rect class="blink" x="{cur_x:.1f}" y="{ty - 3}" '
             f'width="{pitch * .72:.1f}" height="{cap + 6}" fill="{th["cursor"]}"/></g>')

    body += ribbon(X, 368, W - 2 * X, 12, th['neutral'], delay=.15)
    write(f'header-{t}.svg', W, H, body, 'Reactive Pixels. Small, exact software. Mostly for the Mac.')


# ---------------------------------------------------------------- section heads
SECTIONS = (('kits', 'KITS', 'PRINTED BY YOU'),
            ('source', 'SOURCE', 'OPEN, ON GITHUB'))


def section(t, slug, word, eyebrow):
    th = THEMES[t]
    _, bars, _ = bb.theme(t)
    W, H, cap = 1200, 112, 44
    s = cap / 56
    body = ribbon(0, 0, W, 10, th['neutral'], delay=0)
    rows, _ = bar_rows(word, bars)
    for i, (p, c) in enumerate(rows):
        body += path(at(p, 0, 44, s), c, 'w', .25 + i * .06)
    body += text_right(eyebrow, 11, 1.8, W, 44 + cap - 11, th['action'], 'f', .7)
    write(f'section-{slug}-{t}.svg', W, H, body, f'{word.title()}. {eyebrow.capitalize()}')


# ---------------------------------------------------------------- product cards
PRODUCTS = (
    ('eko', 'EKO', 'RPXL-001 / EACH TRACK AT ITS OWN SAMPLE RATE.',
     (('SAMPLE RATE', 'MATCHED PER TRACK'), ('ENGINE', 'RUST'), ('BUILD', 'UNIVERSAL, SIGNED, NOTARIZED'),
      ('LICENCE', 'MIT'), ('PRICE', 'FREE'))),
    ('sparklebios', 'SPARKLEBIOS', 'RPXL-002 / ONE HORN. NOT HOT-SWAPPABLE.',
     (('NETWORK CALLS', '0'), ('MASCOTS', '8'), ('THEMES', '10'), ('HORNS', '1'),
      ('LICENCE', 'MIT OR APACHE-2.0'))),
    ('grooveunit', 'GROOVEUNIT', 'RPXL-003 / LIVES IN THE MENU BAR. PAYS NO RENT.',
     (('PROCESSING', 'ON-DEVICE'), ('SUBSCRIPTIONS', 'NONE'), ('REQUIRES', 'MACOS 14 OR LATER'),
      ('STATUS', 'COMING SOON'))),
)


def card(t, slug, name, signature, specs):
    th = THEMES[t]
    mc, _, n = bb.theme(t)
    light_cols, dark_cols = bb.PRODUCTS[slug][2], bb.PRODUCTS[slug][3]
    cols = (light_cols if t == 'light' else dark_cols)(n)
    W = 560
    rows, ww = bar_rows(name, cols)
    s = min(46 / 56, W / ww)
    wh = 56 * s
    body = ''
    for i, (p, c) in enumerate(rows):
        body += path(at(p, 0, 0, s), c, 'w', .1 + i * .06)

    y = wh + 18
    mh = 20
    for p, c in bb.mark_at(0, y, mh, mc):
        body += path(p, c, 'f', .55)
    sig, _ = mono(signature, 9.5, 1.5)
    body += path(at(sig, bb.mark_w(mh) + 11, y + (mh - 9.5) / 2), th['action'], 'f', .6)

    y += mh + 26
    rh = 36
    body += f'<rect x="0" y="{fmt(y)}" width="{W}" height="1" fill="{th["rule"]}" fill-opacity="{th["rule_o"]}"/>'
    for i, (label, value) in enumerate(specs):
        d = .75 + i * .09
        lab, _ = mono(label, 10, 1.6)
        body += path(at(lab, 0, y + 13), th['muted'], 'f', d)
        body += text_right(value, 10, 1.6, W, y + 13, th['head'], 'f', d)
        y += rh
        body += (f'<rect x="0" y="{fmt(y)}" width="{W}" height="1" fill="{th["rule"]}" '
                 f'fill-opacity="{th["rule_o"]}"/>')
    # Top margin, so the wordmark sits as far from the table cell's top edge as from its sides.
    pad = 10
    write(f'card-{slug}-{t}.svg', W, y + 1 + pad, f'<g transform="translate(0 {pad})">{body}</g>',
          f'{name}, {signature}')


# ---------------------------------------------------------------- footer
def footer(t):
    th = THEMES[t]
    mc, bars, n = bb.theme(t)
    W, H = 1200, 150
    body = ribbon(0, 0, W, 10, th['neutral'])
    items, lw, lh = bb.short(t)
    k = 34 / lh
    x = (W - lw * k) / 2
    for p, c in items:
        body += path(at(p, x, 52, k), c)
    line, w = mono('REACTIVEPIXELS.COM / MADE IN AUSTRALIA', 10, 2)
    body += path(at(line, (W - w) / 2, 112), th['muted'])
    write(f'footer-{t}.svg', W, H, body, 'RPXL. reactivepixels.com. Made in Australia.')


for t in ('light', 'dark'):
    header(t)
    for slug, word, eyebrow in SECTIONS:
        section(t, slug, word, eyebrow)
    for args in PRODUCTS:
        card(t, *args)
    footer(t)
