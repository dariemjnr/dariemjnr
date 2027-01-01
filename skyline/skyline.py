#!/usr/bin/env python3
"""Draw a GitHub contribution calendar as a night-time city skyline.

Each day of the last year is one building: the more contributions that day,
the taller the building. The result is written as two SVG files, one for
GitHub's dark theme and one for its light theme.

Usage:
    GITHUB_TOKEN=... python3 skyline.py --user LOGIN --out-dir DIR
    python3 skyline.py --data sample.json --out-dir DIR     (offline)

Only the Python standard library is used.
"""
import argparse
import base64
import datetime as dt
import hashlib
import json
import math
import os
import random
import sys
import urllib.request
from xml.sax.saxutils import escape

API = "https://api.github.com/graphql"

CALENDAR_QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    login
    avatarUrl(size: 128)
    followers { totalCount }
    repositories(privacy: PUBLIC, ownerAffiliations: OWNER) { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

STARS_QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    repositories(first: 100, after: $cursor, privacy: PUBLIC,
                 ownerAffiliations: OWNER, isFork: false) {
      pageInfo { hasNextPage endCursor }
      nodes { stargazerCount }
    }
  }
}
"""


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------

def graphql(token, query, variables):
    body = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request(API, data=body, headers={
        "Authorization": "bearer " + token,
        "Content-Type": "application/json",
        "User-Agent": "skyline-banner",
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    if data.get("errors"):
        raise SystemExit("GitHub API error: %s" % data["errors"])
    return data["data"]


def fetch_avatar(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "skyline-banner"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            kind = resp.headers.get("Content-Type", "image/png")
            return kind, base64.b64encode(resp.read()).decode()
    except Exception as err:  # the banner still works without the picture
        print("Could not download the avatar: %s" % err, file=sys.stderr)
        return None, None


def load_from_github(login, token):
    user = graphql(token, CALENDAR_QUERY, {"login": login})["user"]
    if user is None:
        raise SystemExit("No GitHub user called %r" % login)
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [(d["date"], d["contributionCount"])
            for w in cal["weeks"] for d in w["contributionDays"]]

    stars, cursor = 0, None
    while True:
        page = graphql(token, STARS_QUERY, {"login": login, "cursor": cursor})
        repos = page["user"]["repositories"]
        stars += sum(n["stargazerCount"] for n in repos["nodes"])
        if not repos["pageInfo"]["hasNextPage"]:
            break
        cursor = repos["pageInfo"]["endCursor"]

    kind, avatar = fetch_avatar(user["avatarUrl"])
    return {
        "login": user["login"],
        "name": user["name"] or user["login"],
        "followers": user["followers"]["totalCount"],
        "repos": user["repositories"]["totalCount"],
        "stars": stars,
        "total": cal["totalContributions"],
        "avatar_type": kind,
        "avatar_b64": avatar,
        "days": days,
    }


def load_from_file(path):
    with open(path) as fh:
        data = json.load(fh)
    data.setdefault("total", sum(c for _, c in data["days"]))
    return data


def streaks(days):
    """Return (longest, current) runs of days with at least one contribution."""
    longest = run = 0
    for _, count in days:
        run = run + 1 if count > 0 else 0
        longest = max(longest, run)
    current = 0
    items = list(days)
    # A day with nothing yet today should not break the current streak.
    if items and items[-1][1] == 0:
        items = items[:-1]
    for _, count in reversed(items):
        if count == 0:
            break
        current += 1
    return longest, current


# --------------------------------------------------------------------------
# Drawing
# --------------------------------------------------------------------------

THEMES = {
    "dark": {
        "sky": ["#07040f", "#140828", "#24104a", "#3a1766"],
        "border": "#2e1a58",
        "star": "#e9ddff",
        "star_opacity": 0.9,
        "moon": "#fff4d6",
        "moon_glow": "#ffe7a8",
        "moon_shade": "#ecdcb4",
        "haze": "#7a3cff",
        "haze_opacity": 0.35,
        "ground_top": "#1b0d38",
        "ground_left": "#0f0722",
        "ground_front": "#140a2c",
        "lot": "#2d1a5c",
        "lot_opacity": 0.55,
        "side_left": "#150a30",
        "side_front": "#221046",
        "roof_low": "#a574ff",
        "roof_high": "#4ff8ff",
        "windows": ["#ffd873", "#8ff8ff", "#ff8ade", "#ffffff"],
        "window_opacity": 0.95,
        "title": "#f6f0ff",
        "text": "#cdbdf2",
        "muted": "#8e7bc4",
        "big_from": "#5ff6ff",
        "big_to": "#b48cff",
        "panel": "#ffffff",
        "panel_opacity": 0.04,
        "rule": "#ffffff",
        "rule_opacity": 0.08,
        "beacon": "#ff4f7b",
        "bloom": 1.0,
    },
    "light": {
        "sky": ["#e7e1ff", "#efe0fb", "#fbe3ee", "#ffe9dc"],
        "border": "#d8cdf3",
        "star": "#7b63c9",
        "star_opacity": 0.35,
        "moon": "#ffffff",
        "moon_glow": "#ffffff",
        "moon_shade": "#efe8ff",
        "haze": "#b48cff",
        "haze_opacity": 0.35,
        "ground_top": "#cfc2f2",
        "ground_left": "#a896e0",
        "ground_front": "#b8a8e8",
        "lot": "#b5a3ea",
        "lot_opacity": 0.7,
        "side_left": "#34246e",
        "side_front": "#48339a",
        "roof_low": "#9b6bff",
        "roof_high": "#19c9dc",
        "windows": ["#ffcc4d", "#9ff7ff", "#ffb0e6", "#fff6d8"],
        "window_opacity": 0.95,
        "title": "#1f1640",
        "text": "#4b3c80",
        "muted": "#7a6aa8",
        "big_from": "#0fb5cc",
        "big_to": "#7c4dff",
        "panel": "#ffffff",
        "panel_opacity": 0.45,
        "rule": "#4b3c80",
        "rule_opacity": 0.12,
        "beacon": "#ff3d6e",
        "bloom": 0.35,
    },
}

WIDTH, HEIGHT = 1000, 470
FONT = "'Segoe UI', Inter, 'Helvetica Neue', Helvetica, Arial, sans-serif"

# City layout: one column per week, one row per weekday.
ORIGIN = (70.0, 342.0)
U = (15.0, -2.5)   # one week to the right (and slightly back)
V = (7.0, 4.4)     # one weekday forward
MAX_HEIGHT = 92.0
INSET = 0.13


def seeded(*parts):
    digest = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return random.Random(int(digest[:16], 16))


def pt(c, r, h=0.0):
    return (ORIGIN[0] + c * U[0] + r * V[0], ORIGIN[1] + c * U[1] + r * V[1] - h)


def poly(points, fill, extra=""):
    pts = " ".join("%.1f,%.1f" % p for p in points)
    return '<polygon points="%s" fill="%s"%s/>' % (pts, fill, extra)


def mix(a, b, t):
    a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def fmt(n):
    return "{:,}".format(n)


def layout(days):
    """Place each day on the grid as (col, row, date, count)."""
    first = dt.date.fromisoformat(days[0][0])
    start = first - dt.timedelta(days=(first.weekday() + 1) % 7)  # back to Sunday
    cells = []
    for date, count in days:
        d = dt.date.fromisoformat(date)
        offset = (d - start).days
        cells.append((offset // 7, offset % 7, date, count))
    return cells


def building(theme, col, row, date, count, peak, login):
    i = INSET
    a, b = (col + i, row + i), (col + 1 - i, row + i)
    c, d = (col + 1 - i, row + 1 - i), (col + i, row + 1 - i)
    base = [pt(*a), pt(*b), pt(*c), pt(*d)]
    if count <= 0:
        return [poly(base, theme["lot"], ' opacity="%s"' % theme["lot_opacity"])], None

    t = math.sqrt(count / peak)
    h = 7.0 + (MAX_HEIGHT - 7.0) * t
    top = [pt(*a, h), pt(*b, h), pt(*c, h), pt(*d, h)]
    roof = mix(theme["roof_low"], theme["roof_high"], t)
    out = [
        poly([pt(*a), pt(*d), pt(*d, h), pt(*a, h)], theme["side_left"]),
        poly([pt(*d), pt(*c), pt(*c, h), pt(*d, h)], theme["side_front"]),
    ]

    # Lit windows on both visible walls, the same every run for a given day.
    rng = seeded(login, date)
    floors = int((h - 6) // 6.5)
    lights = []
    for f in range(floors):
        z = 5 + f * 6.5
        for u in (0.3, 0.7):
            if rng.random() < 0.42:
                x0, y0 = pt(col + i + (1 - 2 * i) * u, row + 1 - i, z)
                lights.append((x0 - 0.9, y0 - 2.6, rng.choice(theme["windows"])))
        if rng.random() < 0.3:
            x0, y0 = pt(col + i, row + i + (1 - 2 * i) * 0.5, z)
            lights.append((x0 - 0.8, y0 - 2.4, rng.choice(theme["windows"])))
    for x0, y0, colour in lights:
        out.append('<rect x="%.1f" y="%.1f" width="1.8" height="2.4" fill="%s" opacity="%s"/>'
                   % (x0, y0, colour, theme["window_opacity"]))

    out.append(poly(top, roof))
    # A thin bright rim along the roof's front edges.
    out.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="0.7" opacity="0.9"/>'
               % (" ".join("%.1f,%.1f" % p for p in (top[0], top[3], top[2])),
                  mix(roof, "#ffffff", 0.45)))
    return out, (h, top)


def render(data, theme_name):
    th = THEMES[theme_name]
    login = data["login"]
    days = data["days"]
    cells = layout(days)
    cols = max(c for c, _, _, _ in cells) + 1
    peak = max([n for *_, n in cells] + [1])
    longest, current = streaks(days)
    lit = sum(1 for _, n in days if n > 0)

    s = []
    s.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
             'role="img" aria-labelledby="title desc">' % (WIDTH, HEIGHT, WIDTH, HEIGHT))
    s.append('<title id="title">%s on GitHub</title>' % escape(data["name"]))
    s.append('<desc id="desc">%s contributions in the last year, drawn as a city where each '
             'building is one day.</desc>' % fmt(data["total"]))

    # -------- defs
    s.append("<defs>")
    s.append('<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">%s</linearGradient>' % "".join(
        '<stop offset="%.2f" stop-color="%s"/>' % (k / (len(th["sky"]) - 1), col)
        for k, col in enumerate(th["sky"])))
    s.append('<radialGradient id="haze" cx="0.5" cy="0.5" r="0.5">'
             '<stop offset="0" stop-color="%s" stop-opacity="%s"/>'
             '<stop offset="1" stop-color="%s" stop-opacity="0"/></radialGradient>'
             % (th["haze"], th["haze_opacity"], th["haze"]))
    s.append('<radialGradient id="moonglow" cx="0.5" cy="0.5" r="0.5">'
             '<stop offset="0.35" stop-color="%s" stop-opacity="0.55"/>'
             '<stop offset="1" stop-color="%s" stop-opacity="0"/></radialGradient>'
             % (th["moon_glow"], th["moon_glow"]))
    s.append('<linearGradient id="big" x1="0" y1="0" x2="1" y2="0">'
             '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient>'
             % (th["big_from"], th["big_to"]))
    s.append('<filter id="bloom" x="-5%%" y="-20%%" width="110%%" height="140%%">'
             '<feGaussianBlur in="SourceGraphic" stdDeviation="3.6" result="blur"/>'
             '<feComponentTransfer in="blur" result="soft"><feFuncA type="linear" slope="%s"/>'
             '</feComponentTransfer>'
             '<feMerge><feMergeNode in="soft"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
             % th["bloom"])
    s.append('<clipPath id="card"><rect width="%d" height="%d" rx="18"/></clipPath>' % (WIDTH, HEIGHT))
    s.append('<clipPath id="face"><circle cx="64" cy="58" r="26"/></clipPath>')
    s.append("</defs>")

    s.append('<g clip-path="url(#card)">')
    s.append('<rect width="%d" height="%d" fill="url(#sky)"/>' % (WIDTH, HEIGHT))

    # -------- stars
    rng = seeded(login, "stars")
    for k in range(90):
        x, y = rng.uniform(8, WIDTH - 8), rng.uniform(8, 250) ** 1.0
        if 20 < x < 330 and 20 < y < 100:
            continue  # keep the header clear
        r = rng.choice([0.6, 0.8, 0.8, 1.0, 1.3])
        op = th["star_opacity"] * rng.uniform(0.35, 1.0)
        if k % 7 == 0:
            dur = rng.uniform(2.5, 5.5)
            s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" opacity="%.2f">'
                     '<animate attributeName="opacity" values="%.2f;0.1;%.2f" dur="%.1fs" '
                     'repeatCount="indefinite"/></circle>'
                     % (x, y, r, th["star"], op, op, op, dur))
        else:
            s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" opacity="%.2f"/>'
                     % (x, y, r, th["star"], op))

    # -------- moon
    mx, my = 912, 74
    s.append('<circle cx="%d" cy="%d" r="78" fill="url(#moonglow)"/>' % (mx, my))
    s.append('<circle cx="%d" cy="%d" r="27" fill="%s"/>' % (mx, my, th["moon"]))
    for dx, dy, rr in ((-9, -6, 5), (7, 8, 4), (9, -10, 2.5), (-4, 12, 2)):
        s.append('<circle cx="%d" cy="%d" r="%.1f" fill="%s" opacity="0.7"/>'
                 % (mx + dx, my + dy, rr, th["moon_shade"]))

    # -------- glow under the city
    cx0, cy0 = pt(cols / 2, 3.5)
    s.append('<ellipse cx="%.1f" cy="%.1f" rx="520" ry="110" fill="url(#haze)" '
             'transform="rotate(-9 %.1f %.1f)"/>' % (cx0, cy0, cx0, cy0))

    # -------- ground slab
    depth = 9
    g0, g1, g2, g3 = pt(-0.3, -0.3), pt(cols + 0.3, -0.3), pt(cols + 0.3, 7.3), pt(-0.3, 7.3)
    s.append(poly([g0, g3, (g3[0], g3[1] + depth), (g0[0], g0[1] + depth)], th["ground_left"]))
    s.append(poly([g3, g2, (g2[0], g2[1] + depth), (g3[0], g3[1] + depth)], th["ground_front"]))
    s.append(poly([g0, g1, g2, g3], th["ground_top"]))

    # -------- buildings, back to front
    tallest = None
    city = []
    for col, row, date, count in sorted(cells, key=lambda c: (-c[0], c[1])):
        parts, info = building(th, col, row, date, count, peak, login)
        city.extend(parts)
        if info and (tallest is None or info[0] > tallest[0]):
            tallest = info
    s.append('<g filter="url(#bloom)">%s</g>' % "".join(city))

    if tallest:
        h, top = tallest
        tx = (top[0][0] + top[2][0]) / 2
        ty = (top[0][1] + top[2][1]) / 2
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1"/>'
                 % (tx, ty, tx, ty - 14, th["text"]))
        s.append('<circle cx="%.1f" cy="%.1f" r="2.2" fill="%s">'
                 '<animate attributeName="opacity" values="1;0.15;1" dur="1.6s" repeatCount="indefinite"/>'
                 '</circle>' % (tx, ty - 15, th["beacon"]))

    # -------- header
    s.append('<circle cx="64" cy="58" r="29" fill="none" stroke="url(#big)" stroke-width="2.5"/>')
    if data.get("avatar_b64"):
        s.append('<image href="data:%s;base64,%s" x="38" y="32" width="52" height="52" '
                 'clip-path="url(#face)" preserveAspectRatio="xMidYMid slice"/>'
                 % (data.get("avatar_type") or "image/png", data["avatar_b64"]))
    else:
        initials = "".join(w[0] for w in data["name"].split()[:2]).upper() or login[:1].upper()
        s.append('<circle cx="64" cy="58" r="26" fill="%s"/>' % th["side_front"])
        s.append('<text x="64" y="65" text-anchor="middle" font-family="%s" font-size="20" '
                 'font-weight="700" fill="#ffffff">%s</text>' % (FONT, escape(initials)))
    s.append('<text x="108" y="56" font-family="%s" font-size="25" font-weight="700" fill="%s">%s</text>'
             % (FONT, th["title"], escape(data["name"])))
    s.append('<text x="109" y="78" font-family="%s" font-size="14" fill="%s">@%s</text>'
             % (FONT, th["text"], escape(login)))

    # -------- headline number
    s.append('<text x="40" y="140" font-family="%s" font-size="11" font-weight="600" '
             'letter-spacing="3" fill="%s">SKYLINE · LAST 12 MONTHS</text>' % (FONT, th["muted"]))
    s.append('<text x="37" y="196" font-family="%s" font-size="56" font-weight="800" '
             'fill="url(#big)">%s</text>' % (FONT, fmt(data["total"])))
    s.append('<text x="40" y="220" font-family="%s" font-size="14" fill="%s">contributions · '
             '%s %s with the lights on</text>'
             % (FONT, th["text"], fmt(lit), "day" if lit == 1 else "days"))

    # -------- stats row
    top = 404
    s.append('<rect x="0" y="%d" width="%d" height="%d" fill="%s" opacity="%s"/>'
             % (top, WIDTH, HEIGHT - top, th["panel"], th["panel_opacity"]))
    s.append('<line x1="0" y1="%d" x2="%d" y2="%d" stroke="%s" opacity="%s"/>'
             % (top, WIDTH, top, th["rule"], th["rule_opacity"]))
    stats = [
        (fmt(data["stars"]), "STARS EARNED"),
        (fmt(data["followers"]), "FOLLOWERS"),
        (fmt(data["repos"]), "PUBLIC REPOS"),
        (fmt(longest), "LONGEST STREAK"),
        (fmt(current), "CURRENT STREAK"),
    ]
    step = (WIDTH - 80) / len(stats)
    for k, (value, label) in enumerate(stats):
        x = 40 + k * step
        s.append('<text x="%.1f" y="%d" font-family="%s" font-size="22" font-weight="700" fill="%s">%s</text>'
                 % (x, top + 32, FONT, th["title"], value))
        s.append('<text x="%.1f" y="%d" font-family="%s" font-size="10" font-weight="600" '
                 'letter-spacing="1.6" fill="%s">%s</text>' % (x, top + 50, FONT, th["muted"], label))

    s.append("</g>")
    s.append('<rect x="0.5" y="0.5" width="%d" height="%d" rx="17.5" fill="none" stroke="%s"/>'
             % (WIDTH - 1, HEIGHT - 1, th["border"]))
    s.append("</svg>")
    return "\n".join(s) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--user", help="GitHub login to draw")
    ap.add_argument("--data", help="read data from this JSON file instead of GitHub")
    ap.add_argument("--out-dir", default=".", help="where to write the SVG files")
    args = ap.parse_args()

    if args.data:
        data = load_from_file(args.data)
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not (args.user and token):
            ap.error("--user and a GITHUB_TOKEN environment variable are needed")
        data = load_from_github(args.user, token)

    os.makedirs(args.out_dir, exist_ok=True)
    for theme in THEMES:
        path = os.path.join(args.out_dir, "skyline-%s.svg" % theme)
        with open(path, "w") as fh:
            fh.write(render(data, theme))
        print("wrote", path)


if __name__ == "__main__":
    main()
