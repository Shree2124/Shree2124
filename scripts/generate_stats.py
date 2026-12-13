"""Generates glass-style stats SVGs from the GitHub API. No third-party hosts."""
import os, json, math, urllib.request
from html import escape

USER = os.environ.get("GH_USER", "shree2124")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.path.join(os.path.dirname(__file__), "..", "assets")
FONT = "'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif"
MONO = "'JetBrains Mono','Fira Code',Consolas,monospace"

LANG_COLORS = {
    "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "Python": "#3572A5", "Java": "#b07219",
    "C": "#8a94a0", "C++": "#f34b7d", "HTML": "#e34c26", "CSS": "#9b6bff", "SCSS": "#c6538c",
    "Jupyter Notebook": "#DA5B0B", "Shell": "#89e051", "PLpgSQL": "#336790", "Dockerfile": "#384d54",
}
PALETTE = ["#7dd3fc", "#c4b5fd", "#f9a8d4", "#86efac", "#fcd34d", "#fdba74", "#a5b4fc"]


def api(url, payload=None):
    req = urllib.request.Request(url, data=json.dumps(payload).encode() if payload else None)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "profile-stats")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def defs(w, h):
    return f'''<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0a0f1f"/><stop offset="1" stop-color="#0d1117"/></linearGradient>
  <linearGradient id="glass" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".12"/><stop offset="1" stop-color="#fff" stop-opacity=".03"/></linearGradient>
  <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".4"/><stop offset=".5" stop-color="#fff" stop-opacity=".05"/><stop offset="1" stop-color="#7dd3fc" stop-opacity=".3"/></linearGradient>
  <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#7dd3fc"/><stop offset="1" stop-color="#c4b5fd"/></linearGradient>
  <filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="38"/></filter>
  <clipPath id="clip"><rect width="{w}" height="{h}" rx="20"/></clipPath>
</defs>'''


def frame(w, h, title, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">
{defs(w, h)}
<g clip-path="url(#clip)">
  <rect width="{w}" height="{h}" fill="url(#bg)"/>
  <g filter="url(#blur)"><circle cx="{w*0.2}" cy="{h*0.2}" r="80" fill="#38bdf8" opacity=".45"/><circle cx="{w*0.85}" cy="{h*0.85}" r="90" fill="#8b5cf6" opacity=".4"/></g>
  <rect x="14" y="14" width="{w-28}" height="{h-28}" rx="18" fill="url(#glass)" stroke="url(#edge)" stroke-width="1.2"/>
  <text x="38" y="52" font-family="{MONO}" font-size="13" fill="#94a3b8">&gt;_ {escape(title)}</text>
  {body}
</g>
</svg>'''


def fmt(n):
    return f"{n/1000:.1f}k" if n >= 1000 else str(n)


def main():
    user = api(f"https://api.github.com/users/{USER}")
    repos, page = [], 1
    while True:
        batch = api(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r["fork"]]

    stars = sum(r["stargazers_count"] for r in own)
    forks = sum(r["forks_count"] for r in own)

    items = [("Public repos", user["public_repos"]), ("Stars earned", stars),
             ("Forks", forks), ("Followers", user["followers"])]

    if TOKEN:  # contributions need GraphQL + token (available inside Actions)
        try:
            q = {"query": 'query($u:String!){user(login:$u){contributionsCollection{totalCommitContributions totalPullRequestContributions totalIssueContributions contributionCalendar{totalContributions}}}}',
                 "variables": {"u": USER}}
            c = api("https://api.github.com/graphql", q)["data"]["user"]["contributionsCollection"]
            items = [("Contributions (1y)", c["contributionCalendar"]["totalContributions"]),
                     ("Commits (1y)", c["totalCommitContributions"]),
                     ("Pull requests", c["totalPullRequestContributions"]),
                     ("Issues", c["totalIssueContributions"])] + items[:2] + items[3:]
        except Exception as e:
            print("GraphQL skipped:", e)

    # ---- stats card ----
    W, H = 480, 250
    rows = math.ceil(len(items) / 2)
    body = ""
    for i, (label, val) in enumerate(items):
        col, row = i % 2, i // 2
        x, y = 40 + col * 210, 92 + row * 58
        body += f'''<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{i*0.12:.2f}s" dur="0.5s" fill="freeze"/>
  <text x="{x}" y="{y}" font-family="{FONT}" font-size="26" font-weight="700" fill="url(#accent)">{escape(fmt(val))}</text>
  <text x="{x}" y="{y+20}" font-family="{FONT}" font-size="12.5" fill="#94a3b8">{escape(label)}</text></g>'''
    body = body.replace('<g opacity="0">', '<g>')  # static renderers: show everything
    open(os.path.join(OUT, "stats.svg"), "w").write(frame(W, max(H, 100 + rows * 58 + 20), f"{USER} / stats", body))

    # ---- languages card ----
    totals = {}
    for r in own[:60]:
        try:
            for lang, b in api(r["languages_url"]).items():
                totals[lang] = totals.get(lang, 0) + b
        except Exception:
            pass
    top = sorted(totals.items(), key=lambda x: -x[1])[:6]
    s = sum(b for _, b in top) or 1
    body, bar_w = "", 400
    for i, (lang, b) in enumerate(top):
        y = 82 + i * 26
        pct = b / s * 100
        w = max(4, bar_w * pct / 100)
        color = LANG_COLORS.get(lang, PALETTE[i % len(PALETTE)])
        body += f'''<text x="40" y="{y}" font-family="{FONT}" font-size="12.5" fill="#e2e8f0">{escape(lang)}</text>
<text x="440" y="{y}" text-anchor="end" font-family="{MONO}" font-size="12" fill="#94a3b8">{pct:.1f}%</text>
<rect x="40" y="{y+7}" width="{bar_w}" height="5" rx="2.5" fill="#fff" opacity=".07"/>
<rect x="40" y="{y+7}" width="{w:.1f}" height="5" rx="2.5" fill="{color}"><animate attributeName="width" from="0" to="{w:.1f}" begin="{i*0.12:.2f}s" dur="0.9s" fill="freeze"/></rect>'''
    open(os.path.join(OUT, "langs.svg"), "w").write(frame(480, max(250, 100 + len(top) * 26 + 20), f"{USER} / top languages", body))
    print("ok", items, top)


if __name__ == "__main__":
    main()
