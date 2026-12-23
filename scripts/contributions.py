"""Render a GitHub contribution calendar as a lightweight, animated SVG."""

import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape


DESTINATION = Path(__file__).resolve().parents[1] / "assets" / "contributions.svg"
LEVELS = {
    "NONE": "#2a3428",
    "FIRST_QUARTILE": "#455b3b",
    "SECOND_QUARTILE": "#628052",
    "THIRD_QUARTILE": "#87b170",
    "FOURTH_QUARTILE": "#a9da91",
}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

QUERY = """
query Calendar($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays { date weekday contributionCount contributionLevel }
        }
      }
    }
  }
}
"""


def fetch_calendar(login, token):
    request = Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "FaxMachin3-profile-calendar",
        },
        method="POST",
    )
    with urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise RuntimeError(f"GitHub GraphQL returned errors: {result['errors']}")
    return result["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def render(calendar):
    weeks = calendar["weeks"]
    total = calendar["totalContributions"]
    width, height = 920, 212
    left, top, step, size = 64, 63, 15.1, 11
    graph_width = step * (len(weeks) - 1) + size
    first_date = weeks[0]["contributionDays"][0]["date"]
    last_date = weeks[-1]["contributionDays"][-1]["date"]
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title">',
        f'<title id="title">{total:,} GitHub contributions from {first_date} through {last_date}</title>',
        '<style>@media (prefers-reduced-motion: reduce) { .motion { display: none; } }</style>',
        '<rect x="1" y="1" width="918" height="210" rx="7" fill="#171916" stroke="#6f7469"/>',
        '<path d="M24 38H896M24 183H896" stroke="#3e453b"/>',
        '<g font-family="\'Cascadia Mono\', Consolas, \'Liberation Mono\', monospace" font-size="11" fill="#a8ad9b">',
        '<text x="24" y="25">CONTRIBUTION HISTORY</text>',
        f'<text x="896" y="25" text-anchor="end" fill="#d0eac2">{total:,} CONTRIBUTIONS</text>',
    ]
    months = set()
    last_month_x = -100
    for column, week in enumerate(weeks):
        x = left + step * column
        for day in week["contributionDays"]:
            date = day["date"]
            month = date[:7]
            if month not in months:
                months.add(month)
                if x - last_month_x >= 41:
                    label = MONTHS[int(date[5:7]) - 1]
                    svg.append(f'<text x="{x:.1f}" y="54">{label}</text>')
                    last_month_x = x
            y = top + step * day["weekday"]
            color = LEVELS[day["contributionLevel"]]
            count = day["contributionCount"]
            svg.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" rx="2" fill="{color}"><title>{escape(date)}: {count} contributions</title></rect>')
    for weekday, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        y = top + step * weekday + 9
        svg.append(f'<text x="24" y="{y:.1f}">{label}</text>')

    # Keep the calendar legible throughout the scan. Motion is decorative.
    svg.append(f'<rect class="motion" x="{left}" y="60" width="{size}" height="109" rx="3" fill="#d0eac2" opacity=".12"><animate attributeName="x" values="{left};{left + graph_width - size:.1f}" dur="12s" repeatCount="indefinite"/></rect>')
    svg.append(f'<text x="24" y="201">{first_date} — {last_date}</text>')
    svg.append('<text x="732" y="201">LESS</text>')
    for index, color in enumerate(LEVELS.values()):
        svg.append(f'<rect x="772" y="192" transform="translate({index * 16})" width="11" height="11" rx="2" fill="{color}"/>')
    svg.append('<text x="896" y="201" text-anchor="end">MORE</text></g></svg>')
    return "\n".join(svg) + "\n"


if __name__ == "__main__":
    calendar = fetch_calendar(os.environ.get("PROFILE_LOGIN", "FaxMachin3"), os.environ["GITHUB_TOKEN"])
    DESTINATION.write_text(render(calendar), encoding="utf-8")
