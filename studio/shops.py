"""A little shopfront for each project, on the street below the room."""
from xml.sax.saxutils import escape

from pixels import label, luminance, mix, n, pixel_text, poly, rect, text_width, wrap

W, H = 480, 264

STYLE = """
.a{animation:a 2.4s steps(1) infinite}
.b{animation:b 9s steps(12) infinite}
.c{animation:c 2.2s ease-in-out infinite alternate}
.d{animation:d 7s ease-in-out infinite}
.e{animation:e 8s linear infinite}
@keyframes a{50%{opacity:.2}}
@keyframes b{to{transform:translateX(-96px)}}
@keyframes c{to{transform:scaleY(.35)}}
@keyframes d{50%{transform:translate(56px,22px)}}
@keyframes e{0%,49%,51%,100%{opacity:1}50%{opacity:.5}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def logs(x, y, w, h):
    """Log lines, coloured by level."""
    out = [rect(x, y, w, h, "#10162e")]
    levels = ("#5ce1a5", "#7fb8ff", "#5ce1a5", "#ffd166", "#5ce1a5", "#ff6b6b", "#7fb8ff")
    for k, (colour, long) in enumerate(zip(levels, (70, 52, 84, 44, 62, 76, 38))):
        yy = y + 9 + k * 12
        blink = 'class="a" style="animation-delay:-%ss"' % n(k * 0.3) if colour in ("#ff6b6b", "#ffd166") else ""
        out += [rect(x + 8, yy, 14, 6, colour, blink), rect(x + 28, yy, min(long, w - 36), 6, mix(colour, "#10162e", 0.55))]
    return out


def globe(x, y, w, h):
    """A slowly turning globe on a stand."""
    cx, cy, r = x + w / 2, y + 42, 34
    land = ((0, -22, 20, 10), (6, -12, 24, 12), (12, 0, 14, 18), (44, -18, 16, 14), (40, -4, 22, 10), (52, 8, 10, 14),
            (74, -26, 14, 8), (72, 14, 16, 8))
    shapes = "".join(rect(cx - r + a + copy, cy + b, c, d, "#63d297") for copy in (0, 96) for a, b, c, d in land)
    return [rect(x, y, w, h, "#16264a"),
            '<clipPath id="g"><circle cx="%s" cy="%s" r="%s"/></clipPath>' % (n(cx), n(cy), r),
            '<g clip-path="url(#g)">%s<g class="b">%s</g>%s</g>'
            % (rect(cx - r, cy - r, 2 * r, 2 * r, "#3f8fe0"), shapes, rect(cx + 12, cy - r, r, 2 * r, "#0b1a3a", 'opacity="0.28"')),
            rect(cx - 3, cy + r, 6, 8, "#c9a66b"), rect(cx - 18, cy + r + 7, 36, 5, "#c9a66b")]


def game_map(x, y, w, h):
    """A tile map under fog, with a lantern looking around."""
    tiles = ("ggwwggff", "gffwwggg", "ggfgwwgm", "mggcgwwm", "mmggggww", "gmmgffgw")
    colours = {"g": "#6fbf73", "w": "#4a90d9", "f": "#3c8a57", "m": "#9a8f86", "c": "#ffcf70"}
    tw, th = w / 8, h / 6
    board = "".join(rect(x + c * tw, y + r * th, tw + 0.5, th + 0.5, colours[t])
                    for r, row in enumerate(tiles) for c, t in enumerate(row))
    return [board,
            '<mask id="f"><rect x="%s" y="%s" width="%s" height="%s" fill="#fff"/><g class="d"><circle cx="%s" cy="%s" r="25" '
            'fill="#000"/></g></mask>' % (n(x), n(y), n(w), n(h), n(x + 38), n(y + 34)),
            rect(x, y, w, h, "#171a33", 'opacity="0.78" mask="url(#f)"'),
            '<g class="d"><circle cx="%s" cy="%s" r="25" fill="none" stroke="#ffe9b0" stroke-width="4"/>'
            '<path d="M%s %sl15 15" stroke="#ffe9b0" stroke-width="7"/></g>' % (n(x + 38), n(y + 34), n(x + 56), n(y + 52))]


def meters(x, y, w, h):
    """Live bars for a machine's load."""
    out = [rect(x, y, w, h, "#10162e")]
    for k, (colour, tall) in enumerate(zip(("#5ce1a5", "#46e6ff", "#ffd166", "#ff7ab8", "#a98bff"), (56, 38, 66, 46, 30))):
        bx, low = x + 14 + k * (w - 24) / 5, y + h - 12
        out += [rect(bx, low - 68, 13, 68, "#1f2850"),
                rect(bx, low - tall, 13, tall, colour, 'class="c" style="transform-origin:0 %spx;animation-delay:-%ss"'
                     % (n(low), n(k * 0.7)))]
    return out


def crate(x, y, w, h):
    """Fallback for a project without its own window display."""
    cx, cy = x + w / 2, y + h / 2
    return [rect(x, y, w, h, "#10162e"), rect(cx - 28, cy - 22, 56, 50, "#a86d47"), rect(cx - 28, cy - 22, 56, 8, "#c78555"),
            rect(cx - 5, cy - 22, 10, 50, "#ffcf70")]


DISPLAYS = {"logs": logs, "globe": globe, "map": game_map, "meters": meters}


def render(name, repo, display, th):
    lang = repo["language"] or {"name": "", "color": "#8b8b8b"}
    accent = lang["color"] or "#8b8b8b"
    if th["night"] and luminance(accent) < 0.45:
        accent = mix(accent, "#ffffff", 0.35)
    wall = mix(accent, th["brick_base"], th["brick_mix"])
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-labelledby="t d">'
         % (W, H, W, H),
         '<title id="t">%s</title><desc id="d">%s</desc>' % (escape(name), escape(repo["description"])),
         "<style>%s</style>" % STYLE.replace("\n", ""),
         '<defs><clipPath id="k"><rect width="%d" height="%d" rx="14"/></clipPath><filter id="neon" x="-20%%" y="-80%%" '
         'width="140%%" height="260%%"><feGaussianBlur stdDeviation="4"/></filter></defs><g clip-path="url(#k)">' % (W, H)]

    # brick wall, pavement
    s.append(rect(0, 0, W, H, wall))
    bricks = "".join("M%d %dh16v2h-16z" % (c * 40 + (20 if r % 2 else 0) + 6, 8 + r * 12) for r in range(20) for c in range(-1, 12))
    s.append('<path d="%s" fill="%s"/>' % (bricks, mix(wall, "#ffffff" if th["night"] else "#000000", 0.07)))
    s += [rect(0, 242, W, 22, th["pave"]), rect(0, 242, W, 3, th["pave_line"])]
    s += [rect(30 + k * 84, 245, 2, 19, th["pave_line"]) for k in range(6)]

    # sign
    size = min(4.4, 400 / (len(name) * 6 - 1))
    tx, ty = (W - text_width(name, size)) / 2, 39 - 3.5 * size
    s += [rect(20, 14, W - 40, 50, th["card"]),
          rect(20, 14, W - 40, 50, "none", 'stroke="%s" stroke-width="3"' % accent)]
    if th["night"]:
        s.append('<g class="e"><g filter="url(#neon)">%s</g>%s</g>'
                 % (pixel_text(name, tx, ty, size, accent), pixel_text(name, tx, ty, size, mix(accent, "#ffffff", 0.72))))
    else:
        s.append(pixel_text(name, tx, ty, size, mix(accent, "#1c1630", 0.45 if luminance(accent) > 0.55 else 0.1)))

    # awning with a scalloped edge
    stripe = (W - 24) / 16
    for k in range(16):
        c = accent if k % 2 == 0 else "#fff6ea"
        if th["night"]:
            c = mix(c, "#1b1838", 0.18)
        ax = 12 + k * stripe
        s += [rect(ax, 72, stripe + 0.4, 20, c), rect(ax + 3, 92, stripe - 6, 5, c)]
    s.append(rect(12, 72, W - 24, 3, "#000000", 'opacity="0.14"'))

    # window display on the left, what the project does on the right
    s += [rect(22, 108, 132, 126, th["frame_dark"]), rect(26, 112, 124, 118, th["frame"])]
    s += DISPLAYS.get(display, crate)(32, 118, 112, 92)
    s += [rect(26, 214, 124, 5, th["frame_light"]), poly([(44, 118), (62, 118), (38, 210), (32, 210), (32, 164)], "#ffffff", 'opacity="0.08"')]
    s += [rect(166, 108, 294, 126, th["card"], 'rx="4"')]
    lines = wrap(repo["description"] or "No description yet.", 15, 270)
    if len(lines) > 4:
        lines = lines[:4]
        lines[3] = lines[3][:30].rstrip(" ,.") + "…"
    for k, line in enumerate(lines):
        s.append(label(line, 179, 133 + k * 21, 15, th["card_text"]))
    if lang["name"]:
        s += [rect(179, 212, 10, 10, accent if th["night"] else lang["color"]), label(lang["name"], 196, 222, 14, th["card_muted"])]
    s.append('</g><rect x="1" y="1" width="%d" height="%d" rx="13" fill="none" stroke="%s" stroke-width="2"/></svg>'
             % (W - 2, H - 2, th["border"]))
    return "\n".join(s) + "\n"
