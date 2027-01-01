"""The main picture: a room whose window looks out over a city of contributions."""
import datetime as dt
import hashlib
import math
import random
import re
from xml.sax.saxutils import escape

from pixels import label, luminance, mix, n, pixel_text, poly, rect, sprite, text_width

W, H = 1000, 720
GLASS = (52, 48, 660, 284)                # x, y, width, height of the window glass
STEP_X, ROW_X, ROW_Y = 11.6, -4.6, 6.2    # one week right; one weekday towards us
CITY_X, CITY_Y = 88.0, 248.0              # back-left corner of the city
DEPTH = 0.74                              # how much of its plot a building covers
TALLEST = 150.0
ROAD_Y = 302


def seeded(*parts):
    digest = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return random.Random(int(digest[:16], 16))


def ramp(colours, t):
    span = t * (len(colours) - 1)
    k = min(int(span), len(colours) - 2)
    return mix(colours[k], colours[k + 1], span - k)


def streaks(days):
    """Longest and current runs of days with at least one contribution."""
    longest = run = 0
    for _, count in days:
        run = run + 1 if count else 0
        longest = max(longest, run)
    recent = days[:-1] if days and days[-1][1] == 0 else days   # today is not over yet
    current = 0
    for _, count in reversed(recent):
        if not count:
            break
        current += 1
    return longest, current


def sky_state(weather):
    """Turn a WMO weather code into (kind, words)."""
    code = weather["code"] if weather else 0
    if code in (0, 1):
        return "clear", "clear"
    if code == 2:
        return "partly", "some cloud"
    if code == 3:
        return "cloudy", "cloudy"
    if code in (45, 48):
        return "haze", "hazy"
    if 51 <= code <= 57:
        return "rain", "drizzle"
    if 71 <= code <= 77 or code in (85, 86):
        return "snow", "snow"
    if code >= 95:
        return "storm", "storm"
    return "rain", "rain"


# --------------------------------------------------------------------------
# Out of the window
# --------------------------------------------------------------------------

def draw_sky(th, kind, login):
    x, y, w, h = GLASS
    grey = kind in ("cloudy", "rain", "storm", "snow")
    out = [rect(x, y, w, h, "url(#sky-grey)" if grey else "url(#sky)")]
    rng = seeded(login, "sky")
    if th["night"] and not grey and kind != "haze":
        for k in range(70):
            sx, sy = x + rng.uniform(4, w - 4), y + rng.uniform(4, 170)
            size = rng.choice([1.2, 1.6, 1.6, 2.4])
            twinkle = 'class="tw" style="animation-delay:-%ss"' % n(rng.uniform(0, 5)) if k % 4 == 0 else ""
            out.append(rect(sx, sy, size, size, th["star"],
                            'opacity="%.2f" %s' % (rng.uniform(0.35, 0.95), twinkle)))
    if kind in ("clear", "partly", "haze"):
        ox, oy = x + 330, y + 56
        out.append('<circle cx="%d" cy="%d" r="92" fill="url(#orb)"/>' % (ox, oy))
        blocks = [(-12, -24, 24, 48), (-20, -20, 40, 40), (-24, -12, 48, 24)]   # a pixel-round disc
        out += [rect(ox + a, oy + b, c, d, th["orb"]) for a, b, c, d in blocks]
        if th["night"]:
            out += [rect(ox + a, oy + b, c, d, th["orb_mark"])
                    for a, b, c, d in ((-12, -8, 8, 8), (4, 4, 12, 8), (4, -16, 4, 4), (-8, 12, 4, 4))]
    return out


def draw_rock(th):
    """A granite outcrop behind the city, like the ones around Abuja."""
    base = CITY_Y + 14
    back = [(52, 0), (52, 30), (96, 46), (150, 40), (190, 58), (262, 64), (318, 48), (380, 52),
            (440, 34), (520, 40), (600, 26), (712, 34), (712, 0)]
    dome = [(150, 0), (158, 44), (172, 78), (192, 98), (222, 108), (258, 110), (288, 102), (310, 82),
            (326, 52), (338, 20), (344, 0)]
    out = [poly([(a, base - b) for a, b in back], th["rock"][0]),
           poly([(a, base - b) for a, b in dome], th["rock"][1])]
    for a, top, low in ((196, 92, 40), (226, 104, 58), (262, 104, 34), (292, 92, 50)):
        out.append(rect(a, base - top, 3, top - low, th["rock"][0]))
    return out


def draw_city(th, data):
    days = data["days"]
    peak = max([c for _, c in days] + [1])
    first = dt.date.fromisoformat(days[0][0])
    start = first - dt.timedelta(days=(first.weekday() + 1) % 7)
    weeks, glows, beacons = {}, [], []
    wide = STEP_X * DEPTH
    dx, dy = -ROW_X * DEPTH, -ROW_Y * DEPTH        # from a front corner to the matching back one

    for date, count in days:
        col, row = divmod((dt.date.fromisoformat(date) - start).days, 7)
        x = CITY_X + col * STEP_X + (row + 1) * ROW_X
        y = CITY_Y + (row + 1) * ROW_Y
        rng = seeded(data["login"], date)
        parts = weeks.setdefault(col, [])
        if count:
            t = math.sqrt(count / peak)
            h = 22 + (TALLEST - 22) * t
            front, side, roof = th["front"], th["side"], ramp(th["ramp"], t)
        else:
            h = rng.choice([4, 6, 6, 8, 10, 13])
            front, side, roof = th["quiet_front"], th["quiet_side"], th["quiet_roof"]
        top = y - h
        cap = [(x, top), (x + dx, top + dy), (x + wide + dx, top + dy), (x + wide, top)]
        parts.append(poly([(x + wide, y), (x + wide + dx, y + dy), (x + wide + dx, top + dy), (x + wide, top)], side))
        parts.append(rect(x, top, wide, h, front))
        parts.append(poly(cap, roof))
        if not count:
            continue
        lit = {}
        for floor in range(int((h - 6) // 6)):
            for spot in (1.3, 5.1):
                if rng.random() < 0.62:
                    lit.setdefault(rng.choice(th["lights"]), []).append(
                        "M%s %sh2.2v2.8h-2.2z" % (n(x + spot), n(top + 4 + floor * 6)))
        parts += ['<path d="%s" fill="%s"/>' % ("".join(d), c) for c, d in lit.items()]
        if th["glow"]:
            glows.append(poly(cap, roof))
        if t > 0.9:
            bx, by = x + (wide + dx) / 2, top + dy / 2
            beacons.append(rect(bx - 0.6, by - 10, 1.2, 10, th["side"] if not th["night"] else "#8f8cc4"))
            beacons.append(rect(bx - 1.8, by - 13, 3.6, 3.6, th["beacon"],
                                'class="bk" style="animation-delay:-%ss"' % n(rng.uniform(0, 2))))

    gx, gy, gw, gh = GLASS
    out = [rect(gx, CITY_Y - 4, gw, gy + gh - CITY_Y + 4, th["ground"])]
    # Weeks are drawn left to right, which also keeps nearer buildings in front.
    for col in sorted(weeks):
        out.append('<g class="up" style="animation-delay:%.2fs">%s</g>' % (0.2 + col * 0.035, "".join(weeks[col])))
    late = 'class="in" style="animation-delay:2.4s"'
    if glows:
        out.append('<g %s><g filter="url(#neon)" opacity="%s">%s</g></g>' % (late, th["glow"], "".join(glows)))
    out.append("<g %s>%s</g>" % (late, "".join(beacons)))
    return out


def draw_road(th):
    x, y, w, h = GLASS
    out = [rect(x, ROAD_Y - 4, w, 4, th["kerb"]), rect(x, ROAD_Y, w, y + h - ROAD_Y, th["road"])]
    out.append('<path d="M%d %dH%d" stroke="%s" stroke-width="1.6" stroke-dasharray="12 12"/>'
               % (x, ROAD_Y + 14, x + w, th["lane"]))
    rng = seeded("traffic")
    for lane, heading, count in ((ROAD_Y + 4, -1, 5), (ROAD_Y + 18, 1, 5)):
        for k in range(count):
            paint = th["car"][k % 3]
            lead, tail = (0, 12) if heading < 0 else (12, 0)
            car = (rect(0, 2, 14, 4, paint) + rect(3, 0, 7, 3, paint)
                   + rect(lead, 3, 2, 2, th["car_front"]) + rect(tail, 3, 2, 2, th["car_back"]))
            if th["night"]:
                beam = [(0, 3), (-20, 1), (-20, 8), (0, 5)] if heading < 0 else [(14, 3), (34, 1), (34, 8), (14, 5)]
                car += poly(beam, th["car_front"], 'opacity="0.22"')
            secs = rng.uniform(15, 24)
            out.append('<g transform="translate(%d %d)"><g class="%s" style="animation-duration:%ss;'
                       'animation-delay:-%ss">%s</g></g>'
                       % (x, lane, "cl" if heading < 0 else "cr", n(secs), n(secs * (k + rng.random() * 0.6) / count), car))
    return out


def draw_weather(th, kind):
    x, y, w, h = GLASS
    out = []
    clouds = {"clear": 0, "partly": 3, "haze": 1, "cloudy": 6, "rain": 6, "storm": 7, "snow": 6}[kind]
    rng = seeded("clouds")
    fill = th["cloud_grey"] if kind in ("cloudy", "rain", "storm", "snow") else th["cloud"]
    for k in range(clouds):
        cy, size = y + 14 + (k * 29) % 76, rng.choice([5, 6, 7])
        shape = "".join(rect(a * size, b * size, c * size, d * size, fill)
                        for a, b, c, d in ((3, 0, 5, 1), (2, 1, 9, 1), (0, 2, 14, 2), (1, 4, 11, 1)))
        secs = rng.uniform(70, 120)
        out.append('<g transform="translate(%d %d)" opacity="0.9"><g class="cd" style="animation-duration:%ss;'
                   'animation-delay:-%ss">%s</g></g>' % (x - 110, cy, n(secs), n(secs * (k + 0.4) / max(clouds, 1)), shape))
    if kind == "haze":
        out.append(rect(x, y, w, h, th["haze"], 'opacity="0.42"'))
    if kind in ("rain", "storm", "snow"):
        for layer in range(2):
            drops = []
            for _ in range(90):
                a, b = rng.uniform(0, w), rng.uniform(0, h)
                for lift in (0, -h):       # two copies, so the fall loops without a jump
                    drops.append("M%s %sh3v3h-3z" % (n(x + a), n(y + b + lift)) if kind == "snow"
                                 else "M%s %sh1.6v%dh-1.6z" % (n(x + a), n(y + b + lift), 9 + 4 * layer))
            secs = (7.0, 5.0)[layer] if kind == "snow" else (0.95, 0.7)[layer]
            out.append('<path class="fall" style="animation-duration:%ss" d="%s" fill="%s" opacity="%s"/>'
                       % (secs, "".join(drops), "#ffffff" if kind == "snow" else th["rain"], (0.45, 0.75)[layer]))
    if kind == "storm":
        out.append(rect(x, y, w, h, "#ffffff", 'class="fl" opacity="0"'))
    return out


def draw_window(th, data, kind):
    x, y, w, h = GLASS
    out = [rect(x - 14, y - 14, w + 28, h + 28, th["frame_dark"]),
           rect(x - 12, y - 12, w + 24, h + 24, th["frame"]),
           rect(x - 12, y - 12, w + 24, 3, th["frame_light"])]
    view = draw_sky(th, kind, data["login"]) + draw_rock(th)
    if kind in ("clear", "partly", "cloudy"):
        view += draw_weather(th, kind)            # clouds drift behind the towers
    view += draw_city(th, data) + draw_road(th)
    if kind in ("haze", "rain", "storm", "snow"):
        view += draw_weather(th, kind)            # rain falls in front of them
    view.append(poly([(x + 60, y), (x + 130, y), (x - 20, y + h), (x - 90, y + h)], "#ffffff", 'opacity="0.035"'))
    view.append(poly([(x + 560, y), (x + 585, y), (x + 435, y + h), (x + 410, y + h)], "#ffffff", 'opacity="0.035"'))
    out.append('<g clip-path="url(#glass)">%s</g>' % "".join(view))
    for bar in (x + 216, x + 438):
        out += [rect(bar, y, 6, h, th["frame"]), rect(bar, y, 1.5, h, th["frame_light"])]
    out += [rect(x - 26, y + h + 8, w + 52, 14, th["frame"]), rect(x - 26, y + h + 8, w + 52, 3, th["frame_light"]),
            rect(x - 26, y + h + 22, w + 52, 4, th["frame_dark"])]
    return out


# --------------------------------------------------------------------------
# Inside the room
# --------------------------------------------------------------------------

def draw_walls(th):
    out = [rect(0, 0, W, 634, "url(#wall)")]
    for row in range(13):
        for col in range(21):
            px, py = 16 + col * 48 + (24 if row % 2 else 0), 16 + row * 40
            out.append("M%d %dh4v4h-4z" % (px, py))
    dots = "".join(out[1:])
    out = [out[0], '<path d="%s" fill="%s"/>' % (dots, th["wall_mark"])]
    out += [rect(0, 536, W, 98, th["panel"]), rect(0, 530, W, 6, th["panel_line"])]
    out += [rect(20 + k * 98, 550, 78, 66, "none", 'stroke="%s" stroke-width="2"' % th["panel_line"]) for k in range(10)]
    out += [rect(0, 626, W, 8, th["panel_line"]), rect(0, 634, W, H - 634, th["floor"]),
            rect(0, 634, W, 3, th["floor_edge"])]
    for k, yy in enumerate((656, 680, 704)):
        out.append(rect(0, yy, W, 2, th["floor_line"]))
        out += [rect(a + k * 70, yy - 22, 2, 22, th["floor_line"]) for a in range(40, W, 236)]
    return out


def draw_sign(th, name):
    """The name as a neon tube sign above the shelves."""
    name = name[:12]
    size = min(6, int(226 / (len(name) * 6 - 1)) or 1)
    wide, high = text_width(name, size), 7 * size
    cx = 858
    x, y = cx - wide / 2, 64 - high / 2
    out = [rect(cx - 118, 34, 236, 60, th["sign_back"]),
           rect(cx - 118, 34, 236, 60, "none", 'stroke="%s" stroke-width="3"' % (th["sign"] if th["night"] else th["wood"])),
           rect(cx - 90, 22, 3, 12, th["metal"]), rect(cx + 87, 22, 3, 12, th["metal"])]
    if th["night"]:
        out.append('<g class="nb"><g filter="url(#neon)">%s</g>%s</g>'
                   % (pixel_text(name, x, y, size, th["sign"]), pixel_text(name, x, y, size, th["sign_core"])))
    else:
        out.append(pixel_text(name, x, y, size, th["sign"]))
    return out


def draw_books(th, languages):
    """One book per language; thicker means more code in it."""
    x0, x1, board = 748, 968, 226
    books = [l for l in languages if l["share"] >= 0.01][:7]
    out = [rect(x0 - 6, board, x1 - x0 + 12, 9, th["wood"]), rect(x0 - 6, board, x1 - x0 + 12, 2, th["wood_light"]),
           rect(x0 + 10, board + 9, 8, 8, th["wood_dark"]), rect(x1 - 18, board + 9, 8, 8, th["wood_dark"])]
    if not books:
        return out
    weights = [math.sqrt(b["share"]) for b in books]
    spare = (x1 - x0 - 4) - 20 * len(books) - 2 * (len(books) - 1)
    x = x0 + 2
    for k, (book, weight) in enumerate(zip(books, weights)):
        w = 20 + min(spare * weight / sum(weights), 34)
        h = (98, 92, 102, 100, 94, 90, 98)[k % 7]
        colour = book["color"]
        ink = "#1c1630" if luminance(colour) > 0.55 else "#ffffff"
        name = book["name"].split()[0]
        name = name if len(name) <= 11 else name[:10] + "…"
        out += [rect(x, board - h, w, h, colour), rect(x, board - h, 2, h, mix(colour, "#ffffff", 0.35)),
                rect(x + w - 3, board - h, 3, h, mix(colour, "#000000", 0.25)),
                rect(x, board - h + 6, w, 2, mix(colour, "#000000", 0.25)),
                rect(x, board - 9, w, 2, mix(colour, "#000000", 0.25))]
        out.append('<g transform="translate(%s %s) rotate(-90)">%s</g>'
                   % (n(x + w / 2 + 4.6), n(board - 14), label(name, 0, 0, 12.5, ink, 'font-weight="700"')))
        x += w + 2
    return out


def draw_weather_box(th, city, weather, words):
    """A little LED box on the lower shelf with the temperature outside."""
    x0, x1, board = 748, 968, 336
    out = [rect(x0 - 6, board, x1 - x0 + 12, 9, th["wood"]), rect(x0 - 6, board, x1 - x0 + 12, 2, th["wood_light"]),
           rect(x0 + 10, board + 9, 8, 8, th["wood_dark"]), rect(x1 - 18, board + 9, 8, 8, th["wood_dark"])]
    bx, by, bw, bh = 834, board - 82, 134, 82
    out += [rect(bx, by, bw, bh - 4, th["bezel_light"]), rect(bx + 5, by + 5, bw - 10, bh - 14, th["led_bg"]),
            rect(bx + 10, board - 4, 14, 4, th["bezel"]), rect(bx + bw - 24, board - 4, 14, 4, th["bezel"])]
    out.append(pixel_text(city["name"][:10], bx + 13, by + 13, 1.8, th["led_cool"]))
    if weather:
        out.append(pixel_text("%d°C" % weather["temperature"], bx + 13, by + 32, 2.6, th["led"]))
        out.append(pixel_text(words, bx + 13, by + 57, 1.6, th["led_dim"]))
    else:
        out.append(pixel_text("--°C", bx + 13, by + 32, 2.6, th["led"]))
    return out


def draw_portrait(th, avatar):
    x, y, s = 752, 262, 74
    out = [rect(x, y, s, s, th["wood_dark"]), rect(x + 3, y + 3, s - 6, s - 6, th["wood_light"]),
           rect(x + 7, y + 7, s - 14, s - 14, th["led_bg"])]
    if avatar:
        out.append('<image href="data:%s;base64,%s" x="%d" y="%d" width="%d" height="%d"/>'
                   % (avatar[0], avatar[1], x + 8, y + 8, s - 16, s - 16))
    return out


def draw_scoreboard(th, data):
    """Year total and streaks on an LED board under the window."""
    x, y, w, h = 44, 384, 304, 124
    total = "{:,}".format(data["total"])
    lit = sum(1 for _, c in data["days"] if c)
    longest, current = streaks(data["days"])
    size = min(8, 132 / (len(total) * 6 - 1))
    out = [rect(x, y, w, h, th["bezel"]), rect(x + 3, y + 3, w - 6, h - 6, th["bezel_light"]),
           rect(x + 8, y + 8, w - 16, h - 16, th["led_bg"])]
    out.append(pixel_text(total, x + 22, y + 24, size, th["led"]))
    out.append(pixel_text("contributions", x + 22, y + 88, 1.75, th["led_dim"]))
    rows = ((lit, "days lit"), (current, "day streak"), (longest, "best streak"))
    for k, (value, words) in enumerate(rows):
        yy = y + 24 + k * 30
        value = str(value)
        out.append(pixel_text(value, x + 204 - text_width(value, 2.6), yy, 2.6, th["led_cool"]))
        out.append(pixel_text(words, x + 212, yy + 5, 1.2, th["led_dim"]))
    return out


def tidy(message):
    """Shorten merge commits to the part that says what changed."""
    m = re.match(r"Merge pull request #(\d+) from [^/\s]+/(\S+)", message)
    if m:
        return "merge #%s %s" % (m.group(1), m.group(2).split("/")[-1].replace("-", " "))
    return message


def draw_desk(th, data):
    out = []
    # rug, then the desk with everything that stands on it
    for k, inset in enumerate((0, 10, 20)):
        out.append(rect(420 + inset * 2, 660 + inset / 2, 430 - inset * 4, 40 - inset, th["rug"][k]))
    out += [rect(380, 560, 588, 12, th["wood"]), rect(380, 560, 588, 3, th["wood_light"]),
            rect(380, 572, 588, 5, th["wood_dark"])]
    for lx in (394, 942):
        out += [rect(lx, 577, 12, 77, th["wood_dark"]), rect(lx, 577, 3, 77, th["wood"])]
    out += [rect(848, 577, 86, 46, th["wood"]), rect(852, 581, 78, 17, th["wood_dark"]), rect(852, 601, 78, 17, th["wood_dark"]),
            rect(884, 588, 14, 3, th["lamp"]), rect(884, 608, 14, 3, th["lamp"])]
    # computer under the desk
    out += [rect(420, 590, 40, 64, th["bezel"]), rect(420, 590, 40, 3, th["bezel_light"]),
            rect(428, 600, 24, 3, th["bezel_light"]), rect(428, 607, 24, 3, th["bezel_light"]),
            rect(437, 640, 6, 6, th["led_cool"], 'class="bk"')]

    # monitor
    mx, my, mw, mh = 404, 374, 436, 160
    out += [rect(mx + mw / 2 - 22, my + mh, 44, 20, th["bezel_light"]), rect(mx + mw / 2 - 62, 554, 124, 6, th["bezel"]),
            rect(mx, my, mw, mh, th["bezel"]), rect(mx, my, mw, 2, th["bezel_light"]),
            rect(mx + 8, my + 8, mw - 16, mh - 18, th["screen"])]
    line = 19
    rows = []
    for c in data["commits"][:10]:
        when = dt.date.fromisoformat(c["date"][:10])
        rows.append(("%d %s" % (when.day, when.strftime("%b")), c["repo"], tidy(c["message"])))
    body = []
    for copy in range(2):
        for k, (when, repo, text) in enumerate(rows):
            yy = my + 46 + (copy * len(rows) + k) * line
            room = 49 - 7 - len(repo) - 1
            text = text if len(text) <= room else text[:room - 1].rstrip() + "…"
            body.append('<text x="%d" y="%d" xml:space="preserve"><tspan fill="%s">%s</tspan>'
                        '<tspan fill="%s">%s </tspan>%s</text>'
                        % (mx + 18, yy, th["code_date"], when.ljust(7), th["code_repo"], escape(repo), escape(text)))
    secs = max(len(rows), 1) * 2.6
    out.append('<g clip-path="url(#screen)"><g class="sc" style="--d:-%dpx;animation-duration:%ss" font-family="%s" '
               'font-size="13.6" fill="%s">%s</g></g>'
               % (len(rows) * line, n(secs), "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace",
                  th["code"], "".join(body)))
    out += [rect(mx + 8, my + 8, mw - 16, 20, th["bezel_light"])]
    out += [rect(mx + 16 + k * 11, my + 15, 6, 6, c) for k, c in enumerate(("#ff6b6b", "#ffd166", "#5ce1a5"))]
    out.append(label("latest public commits", mx + 56, my + 22.5, 12, th["code"], 'opacity="0.8"', mono=True))

    # keyboard, mug and lamp
    out += [rect(540, 555, 150, 5, th["metal_dark"])]
    out += [rect(724, 540, 18, 20, th["mug"]), rect(742, 545, 5, 9, "none", 'stroke="%s" stroke-width="2.5"' % th["mug"])]
    out += [rect(728 + k * 6, 524, 2.5, 10, th["mug"], 'class="st" style="animation-delay:-%ss"' % n(k * 1.1)) for k in range(2)]
    out += [rect(874, 554, 50, 6, th["metal_dark"]), rect(897, 448, 5, 106, th["metal"])]
    out.append(poly([(880, 420), (919, 420), (934, 452), (865, 452)], th["lamp"]))
    out.append(rect(865, 449, 69, 3, mix(th["lamp"], "#ffffff", 0.5)))
    return out


def draw_corner(th):
    """Low cabinet with plants, left of the desk."""
    out = [rect(44, 588, 304, 54, th["wood"]), rect(44, 588, 304, 3, th["wood_light"]), rect(44, 638, 304, 4, th["wood_dark"]),
           rect(54, 642, 10, 10, th["wood_dark"]), rect(328, 642, 10, 10, th["wood_dark"])]
    for k in range(3):
        out += [rect(52 + k * 98, 597, 92, 36, th["wood_dark"]), rect(92 + k * 98, 612, 12, 4, th["lamp"])]
    out += [rect(68, 560, 36, 28, th["pot"]), rect(64, 556, 44, 7, th["pot_dark"])]
    leaves = ((80, 524, 6, 32, 0), (64, 530, 18, 8, 1), (60, 522, 10, 10, 0), (86, 520, 18, 8, 0), (98, 513, 10, 10, 1),
              (68, 542, 14, 7, 0), (86, 538, 20, 7, 1), (78, 514, 9, 12, 0))
    out.append('<g class="sw">%s</g>' % "".join(rect(a, b, c, d, th["leaf"][e]) for a, b, c, d, e in leaves))
    # radio
    out += [rect(176, 550, 92, 38, th["frame"]), rect(176, 550, 92, 3, th["frame_light"]), rect(182, 558, 34, 24, th["led_bg"]),
            rect(224, 558, 36, 8, th["led"]), rect(224, 572, 8, 8, th["metal"]), rect(250, 572, 8, 8, th["metal"]),
            rect(256, 530, 2, 20, th["metal"])]
    out += [rect(186 + k * 7, 562, 3, 16, th["metal_dark"]) for k in range(4)]
    out += [rect(290, 568, 20, 20, th["pot_dark"]), rect(294, 552, 5, 16, th["leaf"][0]), rect(301, 556, 5, 12, th["leaf"][1]),
            rect(297, 546, 6, 10, th["leaf"][1])]
    return out


CAT = [
    "..dd.........dd..",
    "..ddd.......ddd..",
    "..dcdd.....ddcd..",
    "..dccddcccddccd..",
    "..ccccdcdcdcccc..",
    ".cccccdcdcdccccr.",
    ".ccccccccccccccr.",
    ".ccccccccccccccr.",
    "..cccccccccccccr.",
    "...sccccccccccr..",
    "...sccccccccccr..",
    "..sccccdcdccccc..",
    "..scccccccccccccr",
    ".scccccdcdcdccccr",
    ".sccccccccccccccr",
    ".scccccdcdcdccccr",
    "scccccccccccccccr",
    "scccccccccccccccr",
    "ssccccccccccccccr",
    ".sssccccccccccrr.",
]


def draw_cat(th):
    """Sitting on the sill with its back to us, watching the traffic."""
    size, sill = 3.6, GLASS[1] + GLASS[3] + 8
    x, y = 118, sill - len(CAT) * size + 2
    palette = {"c": th["cat"], "s": th["cat_shade"], "d": th["cat_dark"], "r": th["cat_rim"]}
    body = '<g class="br" style="transform-origin:149px %dpx">%s</g>' % (sill, sprite(CAT, x, y, size, palette))
    tail = "".join(rect(a, b, c, d, f) for a, b, c, d, f in (
        (162, 332, 10, 26, th["cat"]), (162, 332, 3, 26, th["cat_shade"]), (165, 356, 10, 12, th["cat"]),
        (169, 366, 11, 9, th["cat_dark"])))
    return ['<g class="tl">%s</g>' % tail, body]


# --------------------------------------------------------------------------
# Putting it together
# --------------------------------------------------------------------------

STYLE = """
.up{animation:up .7s cubic-bezier(.2,.9,.3,1.15) both;transform-origin:0 292px}
.in{animation:in 1.2s ease-out both}
.tw{animation:tw 4s ease-in-out infinite}
.bk{animation:bk 1.8s steps(1) infinite}
.cr{animation:cr 18s linear infinite}
.cl{animation:cl 18s linear infinite}
.cd{animation:cd 90s linear infinite}
.fall{animation:fall 1s linear infinite}
.fl{animation:fl 9s linear infinite}
.sc{animation:sc 26s linear infinite}
.nb{animation:nb 7s linear infinite}
.st{animation:st 3.2s ease-in-out infinite}
.sw{animation:sw 6s ease-in-out infinite;transform-origin:84px 556px}
.tl{animation:tl 3.6s ease-in-out infinite;transform-origin:167px 334px}
.br{animation:br 3.6s ease-in-out infinite}
@keyframes up{from{transform:scaleY(.01)}}
@keyframes in{from{opacity:0}}
@keyframes tw{50%{opacity:.1}}
@keyframes bk{50%{opacity:.15}}
@keyframes cr{from{transform:translateX(-40px)}to{transform:translateX(700px)}}
@keyframes cl{from{transform:translateX(700px)}to{transform:translateX(-40px)}}
@keyframes cd{from{transform:translateX(0)}to{transform:translateX(880px)}}
@keyframes fall{to{transform:translateY(284px)}}
@keyframes fl{0%,61%,64%,66%,70%,100%{opacity:0}62%,67%{opacity:.5}}
@keyframes sc{to{transform:translateY(var(--d))}}
@keyframes nb{0%,46%,48%,50%,100%{opacity:1}47%,49%{opacity:.45}}
@keyframes st{0%{opacity:0;transform:translateY(6px)}50%{opacity:.7}100%{opacity:0;transform:translateY(-8px)}}
@keyframes sw{50%{transform:rotate(1.6deg)}}
@keyframes tl{0%,100%{transform:rotate(7deg)}50%{transform:rotate(-9deg)}}
@keyframes br{50%{transform:scaleY(1.018)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def gradient(name, colours):
    stops = "".join('<stop offset="%.2f" stop-color="%s"/>' % (k / (len(colours) - 1), c) for k, c in enumerate(colours))
    return '<linearGradient id="%s" x1="0" y1="0" x2="0" y2="1">%s</linearGradient>' % (name, stops)


def radial(name, colour, strength):
    return ('<radialGradient id="%s"><stop offset="0" stop-color="%s" stop-opacity="%s"/>'
            '<stop offset="1" stop-color="%s" stop-opacity="0"/></radialGradient>' % (name, colour, strength, colour))


def render(data, config, th):
    kind, words = sky_state(data.get("weather"))
    x, y, w, h = GLASS
    lit = sum(1 for _, c in data["days"] if c)
    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" '
         'aria-labelledby="t d">' % (W, H, W, H),
         '<title id="t">%s\'s room</title>' % escape(data["name"]),
         '<desc id="d">A pixel room with a window over a city. Each building is one day of the last year: %s '
         'contributions over %d days.</desc>' % ("{:,}".format(data["total"]), lit),
         "<style>%s</style><defs>" % STYLE.replace("\n", ""),
         gradient("sky", th["sky"]), gradient("sky-grey", th["sky_grey"]), gradient("wall", th["wall"]),
         radial("orb", th["orb_glow"], 0.6), radial("warm", th["lamp"], th["lamp_glow"]),
         radial("cool", th["ramp"][1], 0.28), radial("pink", th["sign"], 0.3),
         '<filter id="neon" x="-30%" y="-60%" width="160%" height="220%"><feGaussianBlur stdDeviation="4.5"/></filter>',
         '<clipPath id="glass">%s</clipPath>' % rect(x, y, w, h, "#000"),
         '<clipPath id="screen">%s</clipPath>' % rect(412, 402, 420, 122, "#000"),
         '<clipPath id="card"><rect width="%d" height="%d" rx="16"/></clipPath></defs>' % (W, H),
         '<g clip-path="url(#card)">']
    s += draw_walls(th)
    if th["night"]:
        s += ['<ellipse cx="382" cy="330" rx="520" ry="230" fill="url(#cool)"/>',
              '<ellipse cx="858" cy="70" rx="200" ry="120" fill="url(#pink)"/>']
    s += draw_window(th, data, kind)
    s += draw_sign(th, config["sign"])
    s += draw_books(th, data["languages"])
    s += draw_portrait(th, data.get("avatar"))
    s += draw_weather_box(th, config["city"], data.get("weather"), words)
    s += draw_scoreboard(th, data)
    s += draw_corner(th)
    if th["lamp_glow"]:
        s += ['<ellipse cx="899" cy="500" rx="180" ry="120" fill="url(#warm)"/>',
              poly([(868, 452), (931, 452), (964, 560), (842, 560)], th["lamp"], 'opacity="0.16"')]
    s += draw_desk(th, data)
    s += draw_cat(th)
    s.append('</g><rect x="1" y="1" width="%d" height="%d" rx="15" fill="none" stroke="%s" stroke-width="2"/></svg>'
             % (W - 2, H - 2, th["border"]))
    return "\n".join(s) + "\n"
