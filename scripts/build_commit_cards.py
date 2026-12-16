"""Build the two commit cards shown in the Stats section of README.md.

- assets/cards/commit-clock.svg:   commits per hour of day, as a 24-hour radial chart
- assets/cards/commit-weekday.svg: commits per day of week, as horizontal bars

Data: the user's commits in the last year, in every public repository where
GitHub counts them as contributions (GraphQL API). Times are in TIME_ZONE.
The cards use the same size (495 x 220) and colors as the other Stats cards, so they line up with the other cards.

Run from the repository root:
    GITHUB_TOKEN=... python3 scripts/build_commit_cards.py
"""

import json
import math
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

USERNAME = os.environ.get("USERNAME_OVERRIDE") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "zyf265600"
TIME_ZONE = ZoneInfo(os.environ.get("TIME_ZONE", "America/Toronto"))
TOKEN = os.environ["GITHUB_TOKEN"]
OUT_DIR = Path("assets/cards")

# Card style: the github-readme-stats "react" theme, with the profile's blue accent.
W, H = 495, 220
BG, BORDER, TITLE, TEXT, ACCENT = "#20232a", "#e4e2e2", "#2f81f7", "#ffffff", "#2f81f7"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Sans-Serif"


def graphql(query: str, variables: dict) -> dict:
    body = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-commit-cards"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read())
    if "errors" in data:
        raise RuntimeError(data["errors"])
    return data["data"]


def commit_times() -> list[datetime]:
    """Authored times of the user's commits in the last year, in TIME_ZONE."""
    since = datetime.now(timezone.utc) - timedelta(days=365)
    user = graphql("""
        query($login: String!) {
          user(login: $login) {
            id
            contributionsCollection {
              commitContributionsByRepository(maxRepositories: 100) {
                repository { name owner { login } }
              }
            }
          }
        }""", {"login": USERNAME})["user"]
    repos = [r["repository"] for r in user["contributionsCollection"]["commitContributionsByRepository"]]

    times = []
    for repo in repos:
        cursor = None
        while True:
            data = graphql("""
                query($owner: String!, $name: String!, $author: ID!, $since: GitTimestamp!, $after: String) {
                  repository(owner: $owner, name: $name) {
                    defaultBranchRef { target { ... on Commit {
                      history(first: 100, after: $after, since: $since, author: {id: $author}) {
                        nodes { authoredDate }
                        pageInfo { hasNextPage endCursor }
                      }
                    } } }
                  }
                }""", {"owner": repo["owner"]["login"], "name": repo["name"], "author": user["id"],
                       "since": since.isoformat(), "after": cursor})
            ref = data["repository"]["defaultBranchRef"]
            if ref is None:
                break
            history = ref["target"]["history"]
            for node in history["nodes"]:
                t = datetime.fromisoformat(node["authoredDate"].replace("Z", "+00:00"))
                times.append(t.astimezone(TIME_ZONE))
            if not history["pageInfo"]["hasNextPage"]:
                break
            cursor = history["pageInfo"]["endCursor"]
    return times


def card(title: str, body: str, extra_css: str = "") -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img">
<title>{title}</title>
<style>
  .header {{ font: 600 18px {FONT}; fill: {TITLE}; }}
  .stat {{ font: 600 14px {FONT}; fill: {TEXT}; }}
  .value {{ font: 700 14px {FONT}; fill: {ACCENT}; }}
  .small {{ font: 400 11px {FONT}; fill: {TEXT}; opacity: 0.75; }}
  .fade {{ opacity: 0; animation: fade 0.6s ease-in-out forwards; }}
  @keyframes fade {{ to {{ opacity: 1; }} }}
  {extra_css}
</style>
<rect x="0.5" y="0.5" rx="10" width="{W - 1}" height="{H - 1}" fill="{BG}" stroke="{BORDER}" stroke-opacity="1"/>
<text x="25" y="35" class="header">{title}</text>
{body}
</svg>"""


def clock_card(times: list[datetime]) -> str:
    counts = [0] * 24
    for t in times:
        counts[t.hour] += 1
    total = sum(counts)
    peak = max(range(24), key=lambda h: counts[h])
    day = sum(counts[9:18])
    night = sum(counts[h] for h in (22, 23, 0, 1, 2, 3, 4, 5))
    pct = (lambda n: f"{round(100 * n / total)}%") if total else (lambda n: "0%")

    lines = [("Commits (last year)", str(total)),
             ("Most active hour", f"{peak:02d}:00 – {(peak + 1) % 24:02d}:00"),
             ("Daytime (9:00 – 18:00)", pct(day)),
             ("Late night (22:00 – 6:00)", pct(night))]
    # Each item: a small label, with its value in bold underneath.
    text = "".join(
        f'<g class="fade" style="animation-delay:{0.15 * i:.2f}s">'
        f'<rect x="25" y="{58 + 39 * i}" width="3" height="30" rx="1.5" fill="{ACCENT}"/>'
        f'<text x="37" y="{70 + 39 * i}" class="small">{label}</text>'
        f'<text x="37" y="{87 + 39 * i}" class="stat">{value}</text></g>'
        for i, (label, value) in enumerate(lines))

    cx, cy, r_in, r_out = 375, 120, 24, 82
    top = max(counts) or 1
    wedges = []
    for h, c in enumerate(counts):
        r = r_in + (r_out - r_in) * math.sqrt(c / top) if c else r_in + 2
        a0 = math.radians(h * 15 - 90 + 1.2)
        a1 = math.radians((h + 1) * 15 - 90 - 1.2)
        p = (f"M{cx + r_in * math.cos(a0):.2f},{cy + r_in * math.sin(a0):.2f} "
             f"L{cx + r * math.cos(a0):.2f},{cy + r * math.sin(a0):.2f} "
             f"A{r:.2f},{r:.2f} 0 0 1 {cx + r * math.cos(a1):.2f},{cy + r * math.sin(a1):.2f} "
             f"L{cx + r_in * math.cos(a1):.2f},{cy + r_in * math.sin(a1):.2f} "
             f"A{r_in},{r_in} 0 0 0 {cx + r_in * math.cos(a0):.2f},{cy + r_in * math.sin(a0):.2f}Z")
        opacity = 0.35 + 0.65 * (c / top) if c else 0.18
        wedges.append(f'<path class="wedge" style="animation-delay:{0.03 * h:.2f}s" d="{p}" '
                      f'fill="{ACCENT}" fill-opacity="{opacity:.2f}"/>')
    labels = "".join(
        f'<text x="{cx + (r_out + 13) * math.cos(math.radians(h * 15 - 90)):.1f}" '
        f'y="{cy + (r_out + 13) * math.sin(math.radians(h * 15 - 90)) + 4:.1f}" '
        f'class="small" text-anchor="middle">{h}</text>' for h in (0, 6, 12, 18))
    rings = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{TEXT}" '
                    f'stroke-opacity="0.08"/>' for r in (r_in, (r_in + r_out) / 2, r_out))
    css = (f".wedge {{ transform-origin: {cx}px {cy}px; transform: scale(0); "
           f"animation: grow 0.6s ease-out forwards; }} "
           f"@keyframes grow {{ to {{ transform: scale(1); }} }}")
    return card("Commit Clock", text + rings + "".join(wedges) + labels, css)


def weekday_card(times: list[datetime]) -> str:
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    counts = [0] * 7
    for t in times:
        counts[t.weekday()] += 1
    top = max(counts) or 1
    busiest = names[max(range(7), key=lambda d: counts[d])]
    weekend = counts[5] + counts[6]
    total = sum(counts) or 1

    x0, bar_max, y0, step = 70, 330, 62, 21
    rows = []
    for d, c in enumerate(counts):
        y = y0 + step * d
        w = bar_max * c / top
        rows.append(
            f'<text x="25" y="{y + 10}" class="stat">{names[d]}</text>'
            f'<rect x="{x0}" y="{y}" width="{bar_max}" height="12" rx="6" fill="{TEXT}" fill-opacity="0.08"/>'
            f'<rect class="bar" style="animation-delay:{0.07 * d:.2f}s" x="{x0}" y="{y}" '
            f'width="{max(w, 0.1):.1f}" height="12" rx="6" fill="{ACCENT}" '
            f'fill-opacity="{0.45 + 0.55 * c / top:.2f}"/>'
            f'<text x="{x0 + bar_max + 12}" y="{y + 10}" class="value">{c}</text>')
    summary = (f'<text x="{W - 25}" y="35" class="small" text-anchor="end">'
               f'busiest: {busiest} · weekend: {round(100 * weekend / total)}%</text>')
    css = (".bar { transform-box: fill-box; transform-origin: left; transform: scaleX(0); "
           "animation: growx 0.7s ease-out forwards; } "
           "@keyframes growx { to { transform: scaleX(1); } }")
    return card("Commits by Weekday", summary + "".join(rows), css)


def main() -> None:
    times = commit_times()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "commit-clock.svg").write_text(clock_card(times))
    (OUT_DIR / "commit-weekday.svg").write_text(weekday_card(times))
    print(f"{len(times)} commits -> {OUT_DIR}/commit-clock.svg, commit-weekday.svg")


if __name__ == "__main__":
    main()
