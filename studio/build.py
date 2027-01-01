#!/usr/bin/env python3
"""Draw the profile pictures: the room with its city view, and the shopfronts.

Usage:
    GITHUB_TOKEN=... python3 studio/build.py --user LOGIN --out-dir DIR

What appears in them is set in config.json. Only the standard library is used.
"""
import argparse
import json
import os
import pathlib

import data
import scene
import shops
from themes import THEMES


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--user", required=True, help="GitHub login to draw")
    ap.add_argument("--out-dir", required=True, help="where to write the SVG files")
    args = ap.parse_args()
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        ap.error("the GITHUB_TOKEN environment variable is needed")

    config = json.loads(pathlib.Path(__file__).with_name("config.json").read_text(encoding="utf-8"))
    profile = data.github(args.user, token)
    profile["weather"] = data.weather(config["city"])

    missing = [p["repo"] for p in config["projects"] if p["repo"] not in profile["repos"]]
    if missing:
        raise SystemExit("Not among the public repositories of %s: %s" % (args.user, ", ".join(missing)))

    out = pathlib.Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for theme, colours in THEMES.items():
        pictures = {"room": scene.render(profile, config, colours)}
        for project in config["projects"]:
            name = project["repo"]
            pictures["shop-" + name] = shops.render(name, profile["repos"][name], project.get("display"), colours)
        for name, svg in pictures.items():
            path = out / ("%s-%s.svg" % (name, theme))
            path.write_text(svg, encoding="utf-8")
            print("wrote", path)


if __name__ == "__main__":
    main()
