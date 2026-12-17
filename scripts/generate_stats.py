"""
Generates glass-style stats SVGs (streak, overview, activity graph, languages, weekdays)
from the GitHub API. No third-party image hosts.

Env:
  GH_USER        GitHub username
  GITHUB_TOKEN   token (inside Actions this is automatic). Needed for streaks/contribution data.
"""
import os, json, math, datetime as dt, urllib.request
from html import escape

USER = os.environ.get("GH_USER", "shree2124")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
FONT = "'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif"
MONO = "'JetBrains Mono','Fira Code',Consolas,monospace"
TODAY = dt.date.today()

LANG_COLORS = {
    "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "Python": "#4b8bbe", "Java": "#e76f00",
    "C": "#8a94a0", "C++": "#f34b7d", "HTML": "#e34c26", "CSS": "#9b6bff", "SCSS": "#c6538c",
    "Jupyter Notebook": "#DA5B0B", "Shell": "#89e051", "PLpgSQL": "#5b8bb8", "Dockerfile": "#5d7a8c",
}
PALETTE = ["#7dd3fc", "#c4b5fd", "#f9a8d4", "#86efac", "#fcd34d", "#fdba74", "#a5b4fc"]


# ───────────────────────── API helpers ─────────────────────────
def api(url, payload=None):
    req = urllib.request.Request(url, data=json.dumps(payload).encode() if payload else None)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "profile-stats")
    if payload:
        req.add_header("Content-Type", "application/json")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)


def gql(query, variables):
    res = api("https://api.github.com/graphql", {"query": query, "variables": variables})
    if "errors" in res:
        raise RuntimeError(res["errors"])
    return res["data"]


Q_CREATED = "query($u:String!){user(login:$u){createdAt}}"
Q_CAL = """query($u:String!,$from:DateTime!,$to:DateTime!){user(login:$u){contributionsCollection(from:$from,to:$to){
  contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""
Q_YEAR = """query($u:String!){user(login:$u){contributionsCollection{
  totalCommitContributions totalPullRequestContributions totalIssueContributions totalPullRequestReviewContributions}}}"""


def fetch_calendar():
    """Returns ({date: count} for every day since account creation, created_date)."""
    created = dt.date.fromisoformat(gql(Q_CREATED, {"u": USER})["user"]["createdAt"][:10])
    days = {}
    for y in range(created.year, TODAY.year + 1):
        frm = f"{y}-01-01T00:00:00Z"
        to = f"{y}-12-31T23:59:59Z" if y < TODAY.year else dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        cal = gql(Q_CAL, {"u": USER, "from": frm, "to": to})["user"]["contributionsCollection"]["contributionCalendar"]
        for w in cal["weeks"]:
            for d in w["contributionDays"]:
                days[dt.date.fromisoformat(d["date"])] = d["contributionCount"]
    return days, created


def streaks(days):
    """current streak, longest streak (each as (length, start, end))."""
    if not days:
        return (0, None, None), (0, None, None)
    ordered = sorted(days)
    best = (0, None, None)
    run, start = 0, None
    for d in ordered:
        if days[d] > 0:
            if run == 0:
                start = d
            run += 1
            if run > best[0]:
                best = (run, start, d)
        else:
            run = 0
    # current: walk back from today (today with 0 doesn't break the streak yet)
    d = ordered[-1]
    if days[d] == 0 and d == TODAY:
        d -= dt.timedelta(days=1)
    n, end = 0, d
    while days.get(d, 0) > 0:
        n += 1
        d -= dt.timedelta(days=1)
    cur = (n, d + dt.timedelta(days=1) if n else None, end if n else None)
    return cur, best


# ───────────────────────── SVG building blocks ─────────────────────────
def fmt(n):
    return f"{n/1000:.1f}k" if n >= 10000 else f"{n:,}"


def rng(s, e):
    if not s:
        return "—"
    f = (lambda d: f"{d:%b} {d.day}") if s.year == e.year == TODAY.year else (lambda d: f"{d:%b} {d.day}, {d.year}")
    return f"{f(s)} – {f(e)}"


def frame(w, h, title, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(title)}">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0a0f1f"/><stop offset="1" stop-color="#0d1117"/></linearGradient>
  <linearGradient id="glass" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".12"/><stop offset="1" stop-color="#fff" stop-opacity=".03"/></linearGradient>
  <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".4"/><stop offset=".5" stop-color="#fff" stop-opacity=".05"/><stop offset="1" stop-color="#7dd3fc" stop-opacity=".3"/></linearGradient>
  <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#7dd3fc"/><stop offset="1" stop-color="#c4b5fd"/></linearGradient>
  <linearGradient id="accentV" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7dd3fc"/><stop offset="1" stop-color="#8b5cf6"/></linearGradient>
  <linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7dd3fc" stop-opacity=".45"/><stop offset="1" stop-color="#8b5cf6" stop-opacity="0"/></linearGradient>
  <filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="40"/></filter>
  <clipPath id="clip"><rect width="{w}" height="{h}" rx="22"/></clipPath>
</defs>
<g clip-path="url(#clip)">
  <rect width="{w}" height="{h}" fill="url(#bg)"/>
  <g filter="url(#blur)"><circle cx="{w*0.15:.0f}" cy="{h*0.15:.0f}" r="90" fill="#38bdf8" opacity=".4"/><circle cx="{w*0.88:.0f}" cy="{h*0.9:.0f}" r="100" fill="#8b5cf6" opacity=".38"/></g>
  <rect x="12" y="12" width="{w-24}" height="{h-24}" rx="18" fill="url(#glass)" stroke="url(#edge)" stroke-width="1.2"/>
  <text x="38" y="52" font-family="{MONO}" font-size="14" fill="#94a3b8">&gt;_ {escape(title)}</text>
  {body}
</g>
</svg>'''


def save(name, svg):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write(svg)


def text(x, y, s, size, fill="#e2e8f0", weight=400, anchor="start", mono=False, extra=""):
    fam = MONO if mono else FONT
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{fam}" font-size="{size}" font-weight="{weight}" fill="{fill}" {extra}>{escape(str(s))}</text>'


# ───────────────────────── cards ─────────────────────────
def card_streak(days, created):
    W, H = 900, 300
    body = ""
    if days:
        total = sum(days.values())
        cur, best = streaks(days)
        since = f"{created:%b %Y} – Present"
    else:
        total, cur, best, since = None, (0, None, None), (0, None, None), "needs token"
    # columns
    body += '<line x1="300" y1="86" x2="300" y2="262" stroke="#fff" stroke-opacity=".1"/><line x1="600" y1="86" x2="600" y2="262" stroke="#fff" stroke-opacity=".1"/>'
    # total
    body += text(150, 168, fmt(total) if total is not None else "—", 48, "url(#accent)", 700, "middle")
    body += text(150, 244, "Total Contributions", 16, "#e2e8f0", 600, "middle")
    body += text(150, 268, since, 13, "#94a3b8", 400, "middle")
    # current streak ring
    r, cx, cy = 58, 450, 152
    circ = 2 * math.pi * r
    pct = min(1, cur[0] / best[0]) if best[0] else 0
    body += f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#fff" stroke-opacity=".09" stroke-width="11"/>'
    body += f'''<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="url(#accent)" stroke-width="11" stroke-linecap="round" stroke-dasharray="{circ*pct:.1f} {circ:.1f}" transform="rotate(-90 {cx} {cy})">
      <animate attributeName="stroke-dasharray" from="0 {circ:.1f}" to="{circ*pct:.1f} {circ:.1f}" dur="1.2s" fill="freeze"/></circle>'''
    body += text(cx, cy + 14, cur[0], 44, "#ffffff", 700, "middle")
    body += text(cx, cy + 40, "days", 13, "#94a3b8", 400, "middle")
    body += text(cx, 244, "Current Streak", 16, "#e2e8f0", 600, "middle")
    body += text(cx, 268, rng(cur[1], cur[2]), 13, "#94a3b8", 400, "middle")
    # longest
    body += text(750, 168, best[0] if days else "—", 48, "url(#accent)", 700, "middle")
    body += text(750, 244, "Longest Streak", 16, "#e2e8f0", 600, "middle")
    body += text(750, 268, rng(best[1], best[2]), 13, "#94a3b8", 400, "middle")
    save("streak.svg", frame(W, H, f"{USER} / contribution streak", body))


def card_overview(items):
    W, cols, tw, th, gap = 900, 4, 196, 100, 18
    rows = math.ceil(len(items) / cols)
    H = 84 + rows * th + (rows - 1) * gap + 36
    x0 = (W - (cols * tw + (cols - 1) * gap)) / 2
    body = ""
    for i, (label, val) in enumerate(items):
        x = x0 + (i % cols) * (tw + gap)
        y = 78 + (i // cols) * (th + gap)
        body += f'''<g><rect x="{x:.0f}" y="{y}" width="{tw}" height="{th}" rx="16" fill="#fff" fill-opacity=".05" stroke="#fff" stroke-opacity=".12"/>
  <rect x="{x+18:.0f}" y="{y+20}" width="26" height="4" rx="2" fill="url(#accent)"/>
  {text(x+18, y+64, fmt(val), 34, "#ffffff", 700)}
  {text(x+18, y+88, label, 14, "#94a3b8")}</g>'''
    save("overview.svg", frame(W, H, f"{USER} / overview", body))


def card_activity(days):
    W, H = 900, 340
    body = ""
    if not days:
        body += text(W / 2, H / 2, "Contribution graph needs GITHUB_TOKEN (runs inside Actions)", 15, "#94a3b8", 400, "middle")
        return save("activity.svg", frame(W, H, f"{USER} / contributions · last 12 months", body))
    start = TODAY - dt.timedelta(days=52 * 7 - 1)
    weeks = []
    for i in range(52):
        ds = [start + dt.timedelta(days=i * 7 + k) for k in range(7)]
        weeks.append((ds[0], sum(days.get(d, 0) for d in ds)))
    vals = [v for _, v in weeks]
    ymax = max(vals) or 1
    step = 5 if ymax <= 20 else 10 if ymax <= 50 else 20 if ymax <= 100 else 50
    ymax = math.ceil(ymax / step) * step
    gx0, gx1, gy0, gy1 = 76, 862, 92, 268  # plot box
    pts = [(gx0 + i * (gx1 - gx0) / 51, gy1 - v / ymax * (gy1 - gy0)) for i, v in enumerate(vals)]
    for k in range(5):
        y = gy1 - k * (gy1 - gy0) / 4
        body += f'<line x1="{gx0}" y1="{y:.1f}" x2="{gx1}" y2="{y:.1f}" stroke="#fff" stroke-opacity="{.14 if k == 0 else .06}" stroke-dasharray="{"" if k == 0 else "4 6"}"/>'
        body += text(gx0 - 12, y + 4, int(ymax * k / 4), 12, "#64748b", 400, "end", True)
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        mx = (x0 + x1) / 2
        d += f" C{mx:.1f},{y0:.1f} {mx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}"
    area = d + f" L{pts[-1][0]:.1f},{gy1} L{pts[0][0]:.1f},{gy1} Z"
    body += f'<clipPath id="reveal"><rect x="{gx0-4}" y="60" width="{gx1-gx0+12}" height="230"><animate attributeName="width" from="0" to="{gx1-gx0+12}" dur="1.6s" fill="freeze"/></rect></clipPath>'
    body += f'<g clip-path="url(#reveal)"><path d="{area}" fill="url(#area)"/><path d="{d}" fill="none" stroke="url(#accent)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></g>'
    # peak marker
    pi = vals.index(max(vals))
    px, py = pts[pi]
    body += f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5" fill="#0d1117" stroke="#c4b5fd" stroke-width="2.5"/>'
    lx = min(max(px, gx0 + 50), gx1 - 50)
    body += text(lx, max(py - 14, 84), f"peak · {max(vals)}", 12, "#c4b5fd", 600, "middle", True)
    # month labels
    last_m, last_x = None, -999
    for i, (d0, _) in enumerate(weeks):
        if d0.month != last_m and i != 51 and pts[i][0] - last_x >= 40:
            body += text(pts[i][0], gy1 + 24, d0.strftime("%b"), 12, "#64748b", 400, "middle", True)
            last_x = pts[i][0]
        last_m = d0.month
    total = sum(days.get(start + dt.timedelta(days=i), 0) for i in range(52 * 7))
    body += text(862, 52, f"{fmt(total)} contributions · last 12 months", 13, "#94a3b8", 400, "end", True)
    body += text(38, 318, "weekly total", 12, "#475569", 400, "start", True)
    save("activity.svg", frame(W, H, f"{USER} / activity graph", body))


def card_weekdays(days):
    W, H = 440, 340
    body = ""
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    if not days:
        body += text(W / 2, H / 2, "needs GITHUB_TOKEN", 14, "#94a3b8", 400, "middle")
        return save("weekdays.svg", frame(W, H, f"{USER} / weekday activity", body))
    sums = [0] * 7
    for i in range(365):
        d = TODAY - dt.timedelta(days=i)
        sums[d.weekday()] += days.get(d, 0)
    mx = max(sums) or 1
    top = sums.index(max(sums))
    bw, gap, base, hmax = 36, 18, 262, 150
    x0 = (W - (7 * bw + 6 * gap)) / 2
    for i, v in enumerate(sums):
        h = max(4, v / mx * hmax)
        x = x0 + i * (bw + gap)
        fill = "url(#accentV)" if i == top else "#fff"
        op = 1 if i == top else .22
        body += f'''<rect x="{x:.0f}" y="{base-h:.1f}" width="{bw}" height="{h:.1f}" rx="8" fill="{fill}" fill-opacity="{op}">
          <animate attributeName="height" from="0" to="{h:.1f}" begin="{i*0.08:.2f}s" dur="0.8s" fill="freeze"/>
          <animate attributeName="y" from="{base}" to="{base-h:.1f}" begin="{i*0.08:.2f}s" dur="0.8s" fill="freeze"/></rect>'''
        body += text(x + bw / 2, base - h - 9, v, 12, "#e2e8f0" if i == top else "#94a3b8", 600 if i == top else 400, "middle", True)
        body += text(x + bw / 2, base + 24, names[i], 13, "#e2e8f0" if i == top else "#64748b", 400, "middle")
    body += text(W / 2, 318, f"most active day: {['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'][top]}", 13, "#94a3b8", 400, "middle")
    save("weekdays.svg", frame(W, H, f"{USER} / weekday activity", body))


def card_langs(top):
    W, H = 440, 340
    body = ""
    if not top:
        body = text(W / 2, H / 2, "no language data", 14, "#94a3b8", 400, "middle")
        return save("langs.svg", frame(W, H, f"{USER} / top languages", body))
    s = sum(b for _, b in top)
    r, cx, cy, sw = 62, 112, 180, 26
    circ = 2 * math.pi * r
    off = 0
    for i, (lang, b) in enumerate(top):
        frac = b / s
        ln = max(frac * circ - 3, 1)
        color = LANG_COLORS.get(lang, PALETTE[i % len(PALETTE)])
        body += f'''<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-dasharray="{ln:.1f} {circ:.1f}" stroke-dashoffset="{-off:.1f}" transform="rotate(-90 {cx} {cy})" opacity="0">
          <animate attributeName="opacity" from="0" to="1" begin="{i*0.12:.2f}s" dur="0.5s" fill="freeze"/></circle>'''
        off += frac * circ
    body = body.replace('opacity="0">', 'opacity="1">')
    body += text(cx, cy + 6, f"{top[0][1]/s*100:.0f}%", 26, "#ffffff", 700, "middle")
    body += text(cx, cy + 26, top[0][0], 12, "#94a3b8", 400, "middle")
    for i, (lang, b) in enumerate(top):
        y = 112 + i * 34
        color = LANG_COLORS.get(lang, PALETTE[i % len(PALETTE)])
        body += f'<circle cx="214" cy="{y-5}" r="6" fill="{color}"/>'
        body += text(230, y, lang, 15, "#e2e8f0")
        body += text(W - 36, y, f"{b/s*100:.1f}%", 13, "#94a3b8", 400, "end", True)
    save("langs.svg", frame(W, H, f"{USER} / top languages", body))


# ───────────────────────── main ─────────────────────────
def main():
    os.makedirs(OUT, exist_ok=True)
    user = api(f"https://api.github.com/users/{USER}")
    repos, page = [], 1
    while True:
        batch = api(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r["fork"]]

    items = [("Public Repos", user["public_repos"]),
             ("Stars Earned", sum(r["stargazers_count"] for r in own)),
             ("Forks", sum(r["forks_count"] for r in own)),
             ("Followers", user["followers"])]

    days, created = {}, None
    try:
        days, created = fetch_calendar()
        y = gql(Q_YEAR, {"u": USER})["user"]["contributionsCollection"]
        items = [("Commits (1y)", y["totalCommitContributions"]),
                 ("Pull Requests (1y)", y["totalPullRequestContributions"]),
                 ("Issues (1y)", y["totalIssueContributions"]),
                 ("Code Reviews (1y)", y["totalPullRequestReviewContributions"])] + items
    except Exception as e:
        print("GraphQL data skipped:", e)

    totals = {}
    for r in own[:80]:
        try:
            for lang, b in api(r["languages_url"]).items():
                totals[lang] = totals.get(lang, 0) + b
        except Exception:
            pass
    top = sorted(totals.items(), key=lambda x: -x[1])[:6]

    card_streak(days, created)
    card_overview(items)
    card_activity(days)
    card_weekdays(days)
    card_langs(top)
    print("generated: streak, overview, activity, weekdays, langs")


if __name__ == "__main__":
    main()