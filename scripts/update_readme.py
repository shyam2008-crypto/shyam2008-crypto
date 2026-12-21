# WHAT THIS DOES: rewrites the "latest repos" and "recent activity" blocks of README.md
# from GitHub's API, so my profile shows every new repo without me editing anything.
# Runs from .github/workflows/update-readme.yml every hour (and on demand).
import json
import os
import re
import urllib.request
from datetime import datetime, timezone

USER = "shyam2008-crypto"
SKIP = {USER, "llm-pipeline-explorer", "llm-playground", "digital-detective-8079"}  # already featured
MAX_REPOS = 6
MAX_EVENTS = 6


def get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": USER})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def day(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).strftime("%d %b %Y")


def repos_block():
    repos = get(f"https://api.github.com/users/{USER}/repos?sort=created&direction=desc&per_page=100")
    rows = []
    for r in repos:
        if r["fork"] or r["archived"] or r["name"] in SKIP:
            continue
        desc = (r["description"] or "—").replace("|", "/")
        links = f'<a href="{r["html_url"]}">CODE</a>'
        if r.get("homepage"):
            links = f'<a href="{r["homepage"]}">LIVE DEMO</a> · ' + links
        lang = r["language"] or "—"
        rows.append(f'| **{r["name"]}** | {desc} | {lang} | {day(r["created_at"])} | {links} |')
        if len(rows) == MAX_REPOS:
            break
    if not rows:
        return "_Nothing new yet._"
    head = "| Repo | What it is | Language | Created | Links |\n|---|---|---|---|---|"
    return head + "\n" + "\n".join(rows)


def describe(e):
    p = e.get("payload", {})
    t = e["type"]
    if t == "PushEvent":
        return "Pushed code to"
    if t == "CreateEvent":
        return "Created repository" if p.get("ref_type") == "repository" else f'Created {p.get("ref_type")} in'
    if t == "PullRequestEvent":
        pr = p.get("pull_request") or {}
        if p.get("action") == "closed" and pr.get("merged"):
            return "Got a pull request merged in"
        return "Opened a pull request in" if p.get("action") == "opened" else "Updated a pull request in"
    if t == "IssueCommentEvent":
        return "Commented in"
    if t == "IssuesEvent":
        return "Opened an issue in" if p.get("action") == "opened" else "Updated an issue in"
    if t == "ReleaseEvent":
        return "Published a release in"
    if t == "ForkEvent":
        return "Forked"
    return None


def activity_block():
    events = get(f"https://api.github.com/users/{USER}/events/public?per_page=50")
    lines, seen = [], set()
    for e in events:
        text = describe(e)
        if not text:
            continue
        repo = e["repo"]["name"]
        key = (text, repo, e["created_at"][:10])
        if key in seen:
            continue
        seen.add(key)
        lines.append(f'- {text} [{repo}](https://github.com/{repo}) · {day(e["created_at"])}')
        if len(lines) == MAX_EVENTS:
            break
    return "\n".join(lines) or "_No public activity lately._"


def replace(text, name, body):
    pattern = re.compile(rf"(<!-- {name}:START -->)(.*?)(<!-- {name}:END -->)", re.S)
    return pattern.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(3)}", text)


readme = open("README.md", encoding="utf-8").read()
new = replace(readme, "LATEST_REPOS", repos_block())
new = replace(new, "RECENT_ACTIVITY", activity_block())
if new != readme:
    open("README.md", "w", encoding="utf-8").write(new)
    print("README updated", datetime.now(timezone.utc).isoformat())
else:
    print("No changes")
