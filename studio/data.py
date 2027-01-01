"""Collect everything the scene needs: GitHub activity and the weather.

Only public repositories are ever read for commits, languages and projects, so
nothing private can appear in the picture even if a personal token is used.
Uses nothing outside the Python standard library.
"""
import base64
import json
import sys
import urllib.request

GITHUB_API = "https://api.github.com/graphql"
WEATHER_API = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
               "&current=temperature_2m,weather_code,is_day&timezone=%s")
AGENT = "profile-studio"

PROFILE_QUERY = """
query($login: String!) {
  user(login: $login) {
    id
    login
    name
    avatarUrl(size: 128)
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

REPOS_QUERY = """
query($login: String!, $author: ID!) {
  user(login: $login) {
    repositories(first: 50, privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes {
        name
        description
        isPrivate
        primaryLanguage { name color }
        languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
        defaultBranchRef {
          target {
            ... on Commit {
              history(first: 10, author: {id: $author}) {
                nodes { messageHeadline committedDate }
              }
            }
          }
        }
      }
    }
  }
}
"""


def graphql(token, query, variables):
    body = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request(GITHUB_API, data=body, headers={
        "Authorization": "bearer " + token,
        "Content-Type": "application/json",
        "User-Agent": AGENT,
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        reply = json.load(resp)
    if reply.get("errors"):
        raise SystemExit("GitHub API error: %s" % reply["errors"])
    return reply["data"]


def avatar(url):
    """(content type, base64) for the framed portrait, or None."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": AGENT})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.headers.get("Content-Type", "image/png"), base64.b64encode(resp.read()).decode()
    except Exception as err:
        print("No portrait this time: %s" % err, file=sys.stderr)
        return None


def github(login, token):
    user = graphql(token, PROFILE_QUERY, {"login": login})["user"]
    if user is None:
        raise SystemExit("No GitHub user called %r" % login)
    calendar = user["contributionsCollection"]["contributionCalendar"]
    repos = graphql(token, REPOS_QUERY, {"login": login, "author": user["id"]})
    repos = [r for r in repos["user"]["repositories"]["nodes"] if not r["isPrivate"]]

    sizes, colours, commits = {}, {}, []
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            lang = edge["node"]["name"]
            sizes[lang] = sizes.get(lang, 0) + edge["size"]
            colours[lang] = edge["node"]["color"] or "#8b8b8b"
        # The profile repo only holds this picture, so its commits are noise.
        target = (repo["defaultBranchRef"] or {}).get("target") or {}
        if repo["name"].lower() != login.lower():
            for c in target.get("history", {}).get("nodes", []):
                commits.append({"repo": repo["name"], "message": c["messageHeadline"],
                                "date": c["committedDate"]})
    commits.sort(key=lambda c: c["date"], reverse=True)
    total = sum(sizes.values()) or 1

    return {
        "login": user["login"],
        "name": user["name"] or user["login"],
        "avatar": avatar(user["avatarUrl"]),
        "total": calendar["totalContributions"],
        "days": [[d["date"], d["contributionCount"]]
                 for w in calendar["weeks"] for d in w["contributionDays"]],
        "languages": [{"name": n, "share": s / total, "color": colours[n]}
                      for n, s in sorted(sizes.items(), key=lambda kv: -kv[1])],
        "commits": commits[:12],
        "repos": {r["name"]: {"description": r["description"] or "",
                              "language": r["primaryLanguage"]} for r in repos},
    }


def weather(city):
    """Current conditions, or None so that the picture can still be drawn."""
    url = WEATHER_API % (city["latitude"], city["longitude"], city["timezone"].replace("/", "%2F"))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": AGENT})
        with urllib.request.urlopen(req, timeout=30) as resp:
            now = json.load(resp)["current"]
        return {"code": now["weather_code"], "temperature": round(now["temperature_2m"]),
                "is_day": bool(now["is_day"])}
    except Exception as err:
        print("No weather this time: %s" % err, file=sys.stderr)
        return None
