"""Small drawing helpers: a 5x7 pixel font, sprites and SVG shorthands."""
from xml.sax.saxutils import escape

_FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01111 10000 10000 10000 10000 10000 01111", "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01111 10000 10000 10011 10001 10001 01111", "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "11111 00100 00100 00100 00100 00100 11111", "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001", "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001", "N": "10001 11001 10101 10101 10011 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110", "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101", "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110", "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110", "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 11011 10001", "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100", "Z": "11111 00001 00010 00100 01000 10000 11111",
    "0": "01110 10001 10011 10101 11001 10001 01110", "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00110 01000 10000 11111", "3": "11110 00001 00001 01110 00001 00001 11110",
    "4": "00010 00110 01010 10010 11111 00010 00010", "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "01110 10000 10000 11110 10001 10001 01110", "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110", "9": "01110 10001 10001 01111 00001 00001 01110",
    ".": "00000 00000 00000 00000 00000 01100 01100", ",": "00000 00000 00000 00000 00110 00100 01000",
    "-": "00000 00000 00000 01110 00000 00000 00000", "_": "00000 00000 00000 00000 00000 00000 11111",
    "/": "00001 00001 00010 00100 01000 10000 10000", "°": "01100 10010 10010 01100 00000 00000 00000",
    "'": "00100 00100 00000 00000 00000 00000 00000", " ": "00000 00000 00000 00000 00000 00000 00000",
}


def n(value):
    """Shortest sensible text for a coordinate."""
    text = "%.1f" % value
    return text[:-2] if text.endswith(".0") else text


def rect(x, y, w, h, fill, extra=""):
    return '<rect x="%s" y="%s" width="%s" height="%s" fill="%s"%s/>' % (
        n(x), n(y), n(w), n(h), fill, " " + extra if extra else "")


def poly(points, fill, extra=""):
    path = "M" + "L".join("%s %s" % (n(x), n(y)) for x, y in points) + "z"
    return '<path d="%s" fill="%s"%s/>' % (path, fill, " " + extra if extra else "")


def text_width(text, size):
    return (len(text) * 6 - 1) * size


def _runs(rows, size, x, y):
    """Path data for a bitmap, joining neighbouring pixels in a row."""
    out = []
    for r, row in enumerate(rows):
        c = 0
        while c < len(row):
            if row[c]:
                start = c
                while c < len(row) and row[c]:
                    c += 1
                out.append("M%s %sh%sv%sh-%sz" % (n(x + start * size), n(y + r * size),
                                                  n((c - start) * size), n(size), n((c - start) * size)))
            else:
                c += 1
    return "".join(out)


def pixel_text(text, x, y, size, fill, extra=""):
    parts = []
    for k, ch in enumerate(text.upper()):
        glyph = _FONT.get(ch, _FONT[" "]).split()
        parts.append(_runs([[b == "1" for b in row] for row in glyph], size, x + k * 6 * size, y))
    return '<path d="%s" fill="%s"%s/>' % ("".join(parts), fill, " " + extra if extra else "")


def sprite(rows, x, y, size, palette):
    """Draw an ASCII sprite; each letter is looked up in the palette."""
    out = []
    for key, fill in palette.items():
        d = _runs([[ch == key for ch in row] for row in rows], size, x, y)
        if d:
            out.append('<path d="%s" fill="%s"/>' % (d, fill))
    return "".join(out)


def mix(a, b, t):
    a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(p + (q - p) * t) for p, q in zip(a, b))


def luminance(colour):
    r, g, b = (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.299 * r + 0.587 * g + 0.114 * b


def label(text, x, y, size, fill, extra="", mono=False):
    family = ("ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace" if mono
              else "-apple-system,'Segoe UI',Inter,Helvetica,Arial,sans-serif")
    return '<text x="%s" y="%s" font-family="%s" font-size="%s" fill="%s"%s>%s</text>' % (
        n(x), n(y), family, n(size), fill, " " + extra if extra else "", escape(text))


def wrap(text, size, width):
    """Break text into lines that fit, using rough sans-serif letter widths."""
    def measure(part):
        return size * sum(0.34 if c in "iljtfrI.,:;'-() " else 0.9 if c in "mwMW" else 0.72 if c.isupper() else 0.6
                          for c in part)
    lines = [""]
    for word in text.split():
        trial = (lines[-1] + " " + word).strip()
        if measure(trial) > width and lines[-1]:
            lines.append(word)
        else:
            lines[-1] = trial
    return lines
